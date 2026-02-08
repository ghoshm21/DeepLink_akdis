import os
import json
import networkx as nx
import requests
from rich.console import Console
from src.utils.rate_limiter import rate_limiter
from src.utils import chunk_text

# Try importing google-genai, handle if missing
try:
    from google import genai
    HAS_GEMINI = True
except ImportError:
    HAS_GEMINI = False

console = Console()

class LLMBackend:
    def __init__(self):
        self.consecutive_failures = 0
        
    def generate(self, prompt):
        raise NotImplementedError
        
    def _handle_error(self):
        self.consecutive_failures += 1
        if self.consecutive_failures >= 3:
            raise RuntimeError("CRITICAL: Circuit Breaker Tripped! Too many LLM failures. Stopping to save quota/tokens.")
            
    def _handle_success(self):
        self.consecutive_failures = 0

class GeminiBackend(LLMBackend):
    def __init__(self, api_key, model_name='gemini-2.0-flash'):
        super().__init__()
        if not HAS_GEMINI:
            raise ImportError("google-genai library not installed.")
        self.client = genai.Client(api_key=api_key)
        self.model_name = model_name

    def generate(self, prompt, response_schema=None):
        import time
        max_retries = 3
        
        for attempt in range(max_retries + 1):
            try:
                # Use centralized rate limiter
                rate_limiter.acquire_sync("gemini_free")
                
                config = {}
                if response_schema:
                    config['response_mime_type'] = 'application/json'
                    config['response_schema'] = response_schema
                    
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=config
                )
                self._handle_success()
                return response.text
                
            except Exception as e:
                # Check for 429 in error message or type
                error_str = str(e)
                if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                    if attempt < max_retries:
                        wait_time = 15 * (2 ** attempt) # Increased to 15s, 30s, 60s for safety
                        console.print(f"[yellow]Gemini 429 (Busy). Retrying in {wait_time}s...[/yellow]")
                        time.sleep(wait_time)
                        continue
                
                # If not 429 or retries exhausted
                self._handle_error()
                console.print(f"[red]Gemini API Error: {e}[/red]")
                return ""

class OllamaBackend(LLMBackend):
    def __init__(self, model_name="llama3"):
        super().__init__()
        self.model_name = model_name
        self.api_url = "http://localhost:11434/api/generate"

    def generate(self, prompt, response_schema=None):
        rate_limiter.acquire_sync("ollama")
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False,
            "format": "json" 
        }
        try:
            response = requests.post(self.api_url, json=payload)
            response.raise_for_status()
            self._handle_success()
            return response.json().get("response", "")
        except Exception as e:
            self._handle_error()
            console.print(f"[red]Ollama API Error: {e}[/red]")
            return ""

from src.config import get_llm_config
from src.utils import clean_text_minimal
from src.agents.judge import JudgeAgent
from src.agents.janitor_agent import JanitorAgent
from src.models import ExtractionResult, EntityResolutionResult
from pydantic import ValidationError

class ExtractorAgent:
    def __init__(self, project_name="default", backend=None, llm_model=None):
        cfg = get_llm_config()
        self.project_name = project_name
        self.graph_path = os.path.join("data", project_name, "graph", "knowledge_graph.gexf")
        self.raw_dir = os.path.join("data", project_name, "raw")
        self.graph = self._load_graph()
        self.judge = JudgeAgent()
        self.janitor = JanitorAgent()
        
        # Initialize LLM Backend
        final_backend = backend or cfg["backend"]
        final_model = llm_model or cfg["model"]
        self.max_tokens = cfg.get("max_tokens", 4000)
        
        # Optimization: Periodic Cleaning
        self._files_since_clean = 0
        self._clean_interval = 5
        
        if final_backend == "gemini":
            api_key = os.getenv("GOOGLE_API_KEY")
            if not api_key:
                console.print("[yellow]Warning: GOOGLE_API_KEY not found. Switching to Ollama Backend.[/yellow]")
                # Fallback to local model if key is missing
                self.llm = OllamaBackend(model_name="llama3") 
            else:
                self.llm = GeminiBackend(api_key, model_name=final_model)
        elif final_backend == "ollama":
            self.llm = OllamaBackend(model_name=final_model)
        else:
            raise ValueError(f"Unknown backend: {final_backend}")

    def _load_graph(self):
        if os.path.exists(self.graph_path):
            try:
                return nx.read_gexf(self.graph_path)
            except Exception:
                console.print("[yellow]Could not read existing graph. Starting fresh.[/yellow]")
        return nx.DiGraph()

    def save_graph(self):
        # Ensure dir exists
        os.makedirs(os.path.dirname(self.graph_path), exist_ok=True)
        nx.write_gexf(self.graph, self.graph_path)
        console.print(f"[green]Graph saved to {self.graph_path} with {self.graph.number_of_nodes()} nodes.[/green]")

    def process_file(self, file_path):
        console.print(f"Reading file: {file_path}")
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
        except Exception as e:
            console.print(f"[red]Error reading file: {e}[/red]")
            return

        # Parse Metadata (Source URL) if present
        source_url = os.path.basename(file_path) # Default
        if text.startswith("Source: "):
            lines = text.split('\n')
            source_url = lines[0].replace("Source: ", "").strip()
            # Remove metadata lines from text sent to LLM to avoid confusion
            if "---\n" in text:
                text = text.split("---\n", 1)[1]

        # Chunking Strategy: Handle large files via sliding window
        chunks = chunk_text(text, max_tokens=self.max_tokens)
        
        if len(chunks) > 1:
            console.print(f"[dim]   > Split into {len(chunks)} chunks (Context Limit: {self.max_tokens})[/dim]")

        all_triples = []
        for i, chunk in enumerate(chunks):
            # Pass chunk context to extraction
            triples = self._extract_triples(chunk)
            all_triples.extend(triples)
            
        self._update_graph(all_triples, source_id=source_url)
        
        # Optimization: Auto-clean periodically (not every file)
        self._files_since_clean += 1
        if self._files_since_clean >= self._clean_interval:
            self.clean_graph()
            self._files_since_clean = 0
        
        self.save_graph()

    def clean_graph(self):
        """
        Performs Entity Resolution and Noise Pruning.
        """
        console.print("[yellow]Running Graph Cleaner (The Janitor)...[/yellow]")
        
        # 1. Standardize All Node Names
        mapping = {}
        for node in self.graph.nodes():
            clean_name = clean_text_minimal(node)
            if clean_name and clean_name != node:
                mapping[node] = clean_name
        
        # 2. Standardization Map (Manual aliases)
        alias_map = {
            "Trump": "Donald Trump",
            "President Trump": "Donald Trump",
            "US": "United States",
            "USA": "United States",
            "America": "United States",
            "Nato": "NATO",
            "Arctic region": "Arctic Region",
            "Greenlanders": "Greenland"
        }
        
        for node in self.graph.nodes():
            if node in alias_map:
                mapping[node] = alias_map[node]
                
        if mapping:
            console.print(f"   > Normalizing {len(mapping)} entity names...")
            try:
                self.graph = nx.relabel_nodes(self.graph, mapping, copy=True)
            except Exception as e:
                console.print(f"[red]Relabel error: {e}[/red]")

        # 3. Pruning (Garbage Collection)
        nodes_to_remove = []
        for node in list(self.graph.nodes()):
            # A. Detect Non-ASCII (Standardized cleaning should handle this, but as safety)
            if not str(node).isascii():
                nodes_to_remove.append(node)
                continue
            
            # B. Detect Stopwords/Generic junk
            if str(node).lower() in ['he', 'she', 'it', 'they', 'i', 'we', 'who', 'that', 'this']:
                nodes_to_remove.append(node)
                continue
                
        if nodes_to_remove:
            console.print(f"   > Pruning {len(nodes_to_remove)} garbage nodes...")
            self.graph.remove_nodes_from(nodes_to_remove)

        # 4. Deep Semantic Cleaning (Janitor Agent V2)
        if self.graph.number_of_nodes() > 10:
            self.graph = self.janitor.clean_graph(self.graph, project_context=self.project_name)

    def _extract_triples(self, text, focus=None):
        base_instruction = "Extract all significant relationships from the following text into a structured list."
        if focus:
            base_instruction = (
                f"Extract relationships specifically relevant to this hypothesis: '{focus}'. "
                "Ignore unrelated facts unless they provide crucial context."
            )
            
        prompt = f"""
        {base_instruction}
        Focus on Causal, Competitive, Temporal, and Structural links.
        Extract ONLY relationships that have clear textual evidence.
        Ensure every relationship has a verbatim evidence quote.
        
        Text:
        {text[:15000]} 
        """
        
        try:
            # Use Pydantic schema for Gemini (native) or JSON mode for Ollama
            response_text = self.llm.generate(prompt, response_schema=ExtractionResult)
            
            if not response_text:
                console.print("[red]LLM returned empty response (likely 429 or filter). Skipping chunk.[/red]")
                return []

            # Parse with Pydantic
            result = ExtractionResult.model_validate_json(response_text)
            
            # Convert back to list of dicts for graph update
            return [rel.model_dump() for rel in result.relationships]
            
        except ValidationError as e:
            console.print(f"[red]Pydantic Validation Error: {e}[/red]")
            return []
        except Exception as e:
            console.print(f"[red]Extraction Error: {e}[/red]")
            return []

    def _update_graph(self, triples, source_id="unknown"):
        count = 0
        for item in triples:
            src = item.get("source")
            tgt = item.get("target")
            rel = item.get("relation")
            ev = item.get("evidence", "")
            
            # Enforce evidence: The AnalystAgent needs this snippet to write the report
            if src and tgt and rel and ev:
                # Add nodes (idempotent)
                self.graph.add_node(src)
                self.graph.add_node(tgt)
                
                # Check if edge already exists
                if self.graph.has_edge(src, tgt):
                    edge_data = self.graph[src][tgt]
                    # Update evidence list (load from JSON if it's a string)
                    ev_raw = edge_data.get("evidence_list", "[]")
                    if isinstance(ev_raw, str):
                        evidence_list = json.loads(ev_raw)
                    else:
                        evidence_list = ev_raw
                        
                    # Optimized deduplication using hash set
                    existing_hashes = {hash(e.get('snippet', '')) for e in evidence_list}
                    if hash(ev) not in existing_hashes:
                        evidence_list.append({"url": source_id, "snippet": ev, "relation": rel})
                        edge_data["evidence_list"] = json.dumps(evidence_list)
                else:
                    # New edge
                    evidence_list = [{"url": source_id, "snippet": ev, "relation": rel}]
                    self.graph.add_edge(src, tgt, label=rel, title=ev, source_id=source_id, evidence_list=json.dumps(evidence_list))
                
                # Run Judge on this specific edge to update confidence
                # Pass the actual list to the judge
                current_ev_list = json.loads(self.graph[src][tgt]["evidence_list"]) if isinstance(self.graph[src][tgt]["evidence_list"], str) else self.graph[src][tgt]["evidence_list"]
                v_results = self.judge.verify_connection(src, tgt, rel, current_ev_list)
                self.graph[src][tgt]["confidence"] = v_results["confidence"]
                self.graph[src][tgt]["verified"] = str(v_results["verified"]) # GEXF prefers strings
                self.graph[src][tgt]["status"] = v_results["status"]
                
                count += 1
        
        console.print(f"[blue]Extracted {count} relationships from {source_id}.[/blue]")

if __name__ == "__main__":
    # Test
    # cart = Cartographer(backend="ollama", llm_model="llama3")
    pass
