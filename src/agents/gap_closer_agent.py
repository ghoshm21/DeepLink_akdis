import os
import json
import requests
import networkx as nx
from rich.console import Console
from src.config import get_llm_config
from src.agents.scout_agent import ScoutAgent
from src.agents.extractor_agent import ExtractorAgent

console = Console()

HYPOTHESIS_TEMPLATES = {
    "financial": "shared investor or financial backer between {a} and {b}",
    "legal": "joint litigation or legal dispute involving {a} and {b}",
    "personnel": "executive or board member who worked at both {a} and {b}",
    "supply_chain": "supply chain relationship or contract between {a} and {b}",
    "geographic": "shared headquarters or operations of {a} and {b}",
    "political": "political donations or lobbying connecting {a} and {b}",
    "partnership": "joint venture or partnership between {a} and {b}",
    "competitive": "market competition or rivalry between {a} and {b}",
}

class GapCloserAgent:
    def __init__(self, project_name="default"):
        self.project_name = project_name
        self.scout = ScoutAgent(project_name=project_name)
        self.cartographer = ExtractorAgent(project_name=project_name)
        self.graph_path = self.cartographer.graph_path
        
        cfg = get_llm_config()
        self.backend = cfg["backend"]
        self.model = cfg["model"]
        self.api_key = os.getenv("GOOGLE_API_KEY")

    def investigate_connection(self, node_a, node_b):
        """
        Main entry point: Tries to bridge the gap between A and B.
        """
        console.print(f"[bold magenta]🕵️ GapCloser: Investigating link between '{node_a}' and '{node_b}'...[/bold magenta]")
        
        # 1. Generate Hypotheses
        queries = self._brainstorm_search_queries(node_a, node_b)
        
        # 2. Primary Source Hunting (New!)
        console.print("[cyan]🦅 Hunting for primary sources (Press Releases/Official Statements)...[/cyan]")
        primary_queries = self._generate_primary_source_queries(node_a, node_b)
        queries.extend(primary_queries)
        
        if not queries:
            console.print("[red]Failed to generate hypotheses.[/red]")
            return False

        # 3. Active Scouting
        console.print(f"[cyan]🚀 Testing {len(queries)} hypotheses via active search...[/cyan]")
        
        # Show the user what we are searching for
        for i, q in enumerate(queries):
            console.print(f"   [dim]Hypothesis {i+1}:[/dim] [italic]'{q}'[/italic]")
            
        new_files = []
        for q in queries:
            # For site: searches, we want high precision, so we trust the top result
            results = self.scout.search(q, max_results=2)
            if results:
                top_hit = results[0]
                path = self.scout.fetch_and_save(top_hit['href'], top_hit['title'])
                if path:
                    new_files.append(path)
        
        if not new_files:
            console.print("[yellow]No new relevant documents found.[/yellow]")
            return False

        # 4. Graph Update
        console.print(f"[green]📝 Digesting {len(new_files)} new documents...[/green]")
        for file_path in new_files:
            self.cartographer.process_file(file_path)
            
        # 5. Verification
        return self._check_connection(node_a, node_b)

    def _generate_primary_source_queries(self, a, b):
        """
        Constructs specific queries to find official announcements.
        """
        queries = []
        
        # Heuristic: Try to find official sites
        # We search for "official website {entity}" implicitly by using the entity name with "site:" or "press release"
        
        # Strategy A: "Press Release" keyword
        queries.append(f'"{a}" "{b}" "press release"')
        queries.append(f'"{a}" "{b}" "announcement"')
        
        # Strategy B: Site-specific guesses (Simple domain heuristic)
        # Convert "Constellation Energy" -> "constellationenergy.com" (simplified guess, search engine handles fuzziness)
        for entity in [a, b]:
            clean_name = entity.lower().replace(" ", "")
            # Try likely domains
            queries.append(f'site:{clean_name}.com "{b}" press release')
            queries.append(f'site:{clean_name}.org "{b}" press release')
            
        return queries

    def _brainstorm_search_queries(self, a, b):
        """
        Generates search queries using both investigative templates and LLM creativity.
        """
        # 1. Template-based Hypotheses (The "Standard Detective" check)
        template_queries = [
            t.format(a=a, b=b) for t in HYPOTHESIS_TEMPLATES.values()
        ]
        
        # 2. LLM-based Hypotheses (The "Creative" check)
        prompt = f"""
        You are a detective.
        Task: We need to find if there is a hidden connection between "{a}" and "{b}".
        
        Brainstorm 3 plausible reasons they might be linked (e.g. specific historical event, hidden conflict, resource competition).
        Convert these into 3 specific search queries.
        
        Format: JSON list of strings. ["query 1", "query 2", "query 3"]
        """
        
        llm_queries = []
        try:
            response_text = ""
            if self.backend == "ollama":
                payload = {
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json"
                }
                resp = requests.post("http://localhost:11434/api/generate", json=payload)
                if resp.status_code == 200:
                    response_text = resp.json().get("response", "")
            
            # Extract JSON
            start = response_text.find('[')
            end = response_text.rfind(']')
            if start != -1 and end != -1:
                llm_queries = json.loads(response_text[start:end+1])
            else:
                # Fallback basics if JSON fails
                llm_queries = [f"{a} {b} connection", f"{a} {b} conflict"]
                
        except Exception as e:
            console.print(f"[red]Hypothesis generation failed: {e}[/red]")
            llm_queries = []

        # 3. Merge and Deduplicate
        all_queries = template_queries + llm_queries
        unique_queries = []
        seen = set()
        
        for q in all_queries:
            normalized = q.lower().strip()
            if normalized not in seen:
                seen.add(normalized)
                unique_queries.append(q)
        
        # Limit to top 10 to avoid over-searching
        return unique_queries[:10]

    def _check_connection(self, a, b):
        """
        Reloads graph and checks if path exists.
        If found, generates and prints a Deep Insight narrative.
        """
        if not os.path.exists(self.graph_path):
            return False
            
        G = nx.read_gexf(str(self.graph_path))
        
        # Check standard names
        if a in G and b in G:
            # Try directed first, then undirected
            try:
                path = nx.shortest_path(G, a, b)
            except nx.NetworkXNoPath:
                try:
                    path = nx.shortest_path(G.to_undirected(), a, b)
                except nx.NetworkXNoPath:
                    path = None
            
            if path:
                console.print(f"[bold green]🎉 SUCCESS! Connection found between {a} and {b}.[/bold green]")
                
                # Generate Deep Insight
                self._print_deep_insight(G, path)
                return True
        
        console.print("[yellow]Gap remains open. No direct path found yet.[/yellow]")
        return False

    def _print_deep_insight(self, G, path):
        """
        Generates and prints a narrative explanation of the found path.
        """
        from rich.panel import Panel
        from rich.markdown import Markdown
        
        # 1. Build the chain string
        chain_str = " → ".join([f"[bold]{n}[/bold]" for n in path])
        
        # 2. Build the narrative
        narrative_parts = []
        for i in range(len(path) - 1):
            u, v = path[i], path[i+1]
            
            # Get edge data (handle undirected lookup)
            edge = G.get_edge_data(u, v) or G.get_edge_data(v, u) or {}
            relation = edge.get('label', 'related to')
            evidence = edge.get('title', '')
            
            narrative_parts.append(f"- **{u}** {relation} **{v}**")
            if evidence:
                # Truncate for display
                snippet = evidence[:100] + "..." if len(evidence) > 100 else evidence
                narrative_parts.append(f"  *\"{snippet}\"*")
        
        # 3. Interpret meaning (Simple rule-based for speed, or could use LLM)
        path_len = len(path) - 1
        interpretation = f"\n**Deep Insight:**\nThis {path_len}-hop connection reveals that [bold]{path[0]}[/bold] affects [bold]{path[-1]}[/bold] through intermediate factors like {', '.join(path[1:-1])}."
        
        full_text = f"**Connection Chain:**\n{chain_str}\n\n" + "\n".join(narrative_parts) + interpretation
        
        console.print(Panel(Markdown(full_text), title="🕵️ Gap Investigation Report", border_style="green"))

if __name__ == "__main__":
    # Test
    gc = GapCloser("apollo_soviet")
    # gc.investigate_connection("Elon Musk", "Greenland")
