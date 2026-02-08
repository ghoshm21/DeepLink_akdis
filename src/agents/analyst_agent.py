import networkx as nx
from pyvis.network import Network
import os
import json
from rich.console import Console
from rich.panel import Panel

# Import backend handling (we'll reuse the classes from cartographer or move them to a shared util ideally)
# For now, simplistic import or duplicate logic to keep files self-contained
try:
    import requests
    from google import genai
    HAS_GEMINI = True
except ImportError:
    HAS_GEMINI = False

console = Console()

from src.config import get_llm_config

class AnalystAgent:
    def __init__(self, project_name="default", backend=None, llm_model=None):
        cfg = get_llm_config()
        self.project_name = project_name
        self.graph_path = os.path.join("data", project_name, "graph", "knowledge_graph.gexf")
        self.report_dir = os.path.join("data", project_name, "reports")
        self.viz_dir = os.path.join("data", project_name, "graph")
        
        self.graph = self._load_graph()
        self.backend = backend or cfg["backend"]
        self.llm_model = llm_model or cfg["model"]
        self.api_key = os.getenv("GOOGLE_API_KEY")
        
        # Initialize Gemini if needed
        if self.backend == "gemini" and self.api_key:
            self.gemini_client = genai.Client(api_key=self.api_key)
        
        # Ensure dirs exist
        os.makedirs(self.report_dir, exist_ok=True)
        os.makedirs(self.viz_dir, exist_ok=True)

    def _generate_narrative(self, evidence_text):
        """Uses LLM to summarize the evidence chain into a story."""
        prompt = f"""
        You are an investigative journalist.
        Task: Write a short, compelling paragraph (3-4 sentences) explaining the connection between two entities based ONLY on the evidence below.
        Style: Plain English, accessible to a general audience. Explain *why* they are connected.
        
        Evidence Chain:
        {evidence_text}
        
        Narrative:
        """
        
        try:
            if self.backend == "ollama":
                payload = {
                    "model": self.llm_model,
                    "prompt": prompt,
                    "stream": False
                }
                resp = requests.post("http://localhost:11434/api/generate", json=payload)
                if resp.status_code == 200:
                    return resp.json().get("response", "").strip()
            elif self.backend == "gemini" and self.api_key:
                resp = self.gemini_client.models.generate_content(
                    model=self.llm_model,
                    contents=prompt
                )
                return resp.text.strip()
                
        except Exception as e:
            return f"[Error generating narrative: {e}]"
        
        return "Narrative generation unavailable."

    def _load_graph(self):
        if not os.path.exists(self.graph_path):
            console.print(f"[red]Error: Graph file not found at {self.graph_path}[/red]")
            return nx.DiGraph()
        try:
            return nx.read_gexf(self.graph_path)
        except Exception as e:
            console.print(f"[red]Error reading graph: {e}[/red]")
            return nx.DiGraph()

    def find_connection(self, start_node, end_node):
        """
        Finds the shortest path between two nodes and explains the steps.
        """
        if start_node not in self.graph or end_node not in self.graph:
            console.print(f"[yellow]One or both nodes ('{start_node}', '{end_node}') not found in graph.[/yellow]")
            return None

        try:
            path = nx.shortest_path(self.graph, source=start_node, target=end_node)
            
            # Build narrative
            steps = []
            for i in range(len(path) - 1):
                u, v = path[i], path[i+1]
                edge_data = self.graph[u][v]
                relation = edge_data.get('label', 'connected to')
                evidence = edge_data.get('title', 'No evidence provided')
                source = edge_data.get('source_id', 'Unknown Source')
                
                steps.append(f"[bold cyan]{u}[/bold cyan] --({relation})--> [bold green]{v}[/bold green]\n   [dim]Evidence: {evidence} ({source})[/dim]")
            
            console.print(Panel("\n".join(steps), title=f"Connection: {start_node} to {end_node}"))
            return path
        except nx.NetworkXNoPath:
            console.print(f"[red]No path found between '{start_node}' and '{end_node}'.[/red]")
            return None

    def generate_report(self, start_node, end_node, output_file=None):
        """
        Generates a markdown report of all simple paths between two nodes.
        Uses an UNDIRECTED view of the graph to find correlations.
        """
        if output_file is None:
            output_file = os.path.join(self.report_dir, "investigation_report.md")
            
        if start_node not in self.graph or end_node not in self.graph:
            console.print(f"[red]Nodes not found: {start_node}, {end_node}[/red]")
            return
        
        console.print(f"Generating report for {start_node} <-> {end_node}...")
        
        # Convert to undirected for correlation finding
        undirected_graph = self.graph.to_undirected()
        
        try:
            # Find up to 5 simple paths (to avoid combinatorial explosion)
            paths = list(nx.all_simple_paths(undirected_graph, source=start_node, target=end_node, cutoff=4))
            paths = paths[:5] 
        except nx.NetworkXNoPath:
            console.print("No paths found.")
            return

        md_content = f"# Deep Correlation Report: {start_node} to {end_node}\n\n"
        md_content += f"**Generated on:** {os.popen('date').read().strip()}\n\n"
        
        for idx, path in enumerate(paths):
            md_content += f"## Hypothesis {idx + 1}\n"
            chain_desc = " <-> ".join(path)
            md_content += f"**Chain:** `{chain_desc}`\n\n"
            
            evidence_text = ""
            for i in range(len(path) - 1):
                u, v = path[i], path[i+1]
                
                # Check edge in original graph to see direction
                if self.graph.has_edge(u, v):
                    data = self.graph[u][v]
                    arrow = "-->"
                elif self.graph.has_edge(v, u):
                    data = self.graph[v][u]
                    arrow = "<--"
                else:
                    data = {}
                    arrow = "---"

                md_content += f"- **{u}** {arrow} **{v}** ({data.get('label', 'linked')})\n"
                status = data.get('status', 'Unverified')
                conf = data.get('confidence', 0)
                md_content += f"  - *Verification:* **{status}** (Confidence: {conf})\n"
                md_content += f"  - *Evidence:* \"{data.get('title', 'N/A')}\"\n"
                md_content += f"  - *Source:* `{data.get('source_id', 'Unknown')}`\n"
                
                evidence_text += f"{u} is linked to {v} ({data.get('label')}) because: {data.get('title')}. "

            # --- New Section: Narrative Summary ---
            md_content += "\n### Narrative Summary\n"
            
            console.print(f"   > Generating narrative for Hypothesis {idx + 1}...")
            narrative = self._generate_narrative(evidence_text)
            md_content += f"> {narrative}\n"
                
            md_content += "\n\n---\n"
            
        with open(output_file, 'w') as f:
            f.write(md_content)
            
        console.print(f"[bold green]Report saved to:[/bold green] {output_file}")

    def _collect_path_evidence(self, path):
        """
        Collects detailed evidence (Smart Snippets) for a given path.
        """
        evidence_dossier = []
        for i in range(len(path) - 1):
            u, v = path[i], path[i+1]
            if self.graph.has_edge(u, v):
                edge = self.graph[u][v]
            elif self.graph.has_edge(v, u):
                edge = self.graph[v][u]
            else:
                continue
                
            # Parse evidence list
            ev_list = []
            try:
                raw_ev = edge.get("evidence_list", "[]")
                if isinstance(raw_ev, str):
                    ev_list = json.loads(raw_ev)
                else:
                    ev_list = raw_ev
            except:
                pass
                
            # Format for LLM
            step_evidence = f"### Connection: {u} -> {v} ({edge.get('label')})\n"
            step_evidence += f"**Status:** {edge.get('status', 'Unverified')} (Confidence: {edge.get('confidence', 0)})\n"
            
            # Fallback: If list is empty, try to use the edge title (primary evidence)
            if not ev_list:
                fallback = edge.get('title', '')
                if fallback and len(fallback) > 5:
                    ev_list.append({'snippet': fallback, 'url': edge.get('source_id', 'Unknown')})

            if not ev_list:
                step_evidence += "- [No textual evidence available for this link]\n"
            else:
                for item in ev_list[:5]: # Top 5 snippets per edge
                    snippet = item.get('snippet', '').replace('\n', ' ')
                    url = item.get('url', 'Unknown')
                    step_evidence += f"- \"{snippet}\" [Source: {url}]\n"
            
            evidence_dossier.append(step_evidence)
            
        return "\n".join(evidence_dossier)

    def generate_feature_story(self, start_node, end_node, output_file=None):
        """
        Generates a high-quality 'Investigative Feature Story' report.
        """
        if output_file is None:
            output_file = os.path.join(self.report_dir, "investigation_feature.md")
            
        if start_node not in self.graph or end_node not in self.graph:
            console.print(f"[red]Nodes not found: {start_node}, {end_node}[/red]")
            return

        console.print(f"[bold magenta]Writing Feature Story: {start_node} <-> {end_node}...[/bold magenta]")
        
        # 1. Find Best Path (Strongest Verified or Shortest)
        try:
            path = nx.shortest_path(self.graph, source=start_node, target=end_node)
        except nx.NetworkXNoPath:
            console.print("No path found for story.")
            return

        # 2. Build Dossier
        dossier = self._collect_path_evidence(path)
        
        # 3. Journalist Prompt
        prompt = f"""
        You are an award-winning investigative journalist writing a feature story for a top-tier publication (like NYT or The Economist).
        
        **Subject:** The deep connection between {start_node} and {end_node}.
        
        **Evidence Dossier:**
        {dossier}
        
        **Instructions:**
        Write a comprehensive investigative report. Do NOT just list facts. Weave a narrative.
        
        **Structure:**
        1. **Headline:** Catchy and professional.
        2. **Executive Summary:** The "Bottom Line Up Front".
        3. **The Money Trail:** Follow the investments, contracts, and financial incentives.
        4. **The Deep Connection:** Explain the hidden players or non-obvious links found in the evidence.
        5. **Timeline:** A chronological flow of events (based on dates in the text).
        6. **Implications:** What does this mean for the future?
        
        **Rules:**
        - Use professional journalistic tone.
        - **CITE SOURCES:** Every time you make a claim, put `[Source: domain.com]` next to it.
        - Highlight "Verified" facts vs "Unverified" rumors.
        """
        
        try:
            if self.backend == "gemini" and self.api_key:
                resp = self.gemini_client.models.generate_content(
                    model=self.llm_model,
                    contents=prompt
                )
                story = resp.text
                
                with open(output_file, 'w') as f:
                    f.write(story)
                console.print(f"[bold green]Feature Story saved to:[/bold green] {output_file}")
                
            else:
                console.print("[yellow]Feature Story requires Gemini backend.[/yellow]")
                
        except Exception as e:
            console.print(f"[red]Story generation error: {e}[/red]")

    def visualize(self, output_path=None, min_component_size=3):
        """
        Generates an interactive HTML visualization of the knowledge graph.
        Filters out tiny disconnected components to reduce noise.
        """
        if output_path is None:
            output_path = os.path.join(self.viz_dir, "deep_map.html")
            
        if self.graph.number_of_nodes() == 0:
            console.print("[yellow]Graph is empty. Nothing to visualize.[/yellow]")
            return

        # Create pyvis network (Standard remote CDN for stability)
        net = Network(height="100vh", width="100%", bgcolor="#222222", font_color="white", directed=True, select_menu=True, cdn_resources="remote")
        
        # Filter: Keep only nodes in significant components
        components = list(nx.weakly_connected_components(self.graph))
        nodes_to_keep = set()
        for comp in components:
            if len(comp) >= min_component_size:
                nodes_to_keep.update(comp)
        
        if not nodes_to_keep:
            console.print(f"[yellow]No components larger than {min_component_size} nodes found. Showing all.[/yellow]")
            nodes_to_keep = set(self.graph.nodes())
        else:
            console.print(f"[blue]Visualization: Filtering out {self.graph.number_of_nodes() - len(nodes_to_keep)} noise nodes (isolated islands).[/blue]")

        # Add filtered nodes and edges
        subgraph = self.graph.subgraph(nodes_to_keep)
        
        # Calculate centrality for dynamic sizing
        try:
            d_centrality = nx.degree_centrality(subgraph)
        except:
            d_centrality = {n: 0 for n in subgraph.nodes()}

        for node in subgraph.nodes():
            score = d_centrality.get(node, 0)
            size = 15 + (score * 50)  # Dynamic size based on importance
            net.add_node(node, label=node, title=f"{node}\nConnections: {subgraph.degree(node)}", size=size)
            
        for source, target, data in subgraph.edges(data=True):
            relation = data.get('label', '')
            status = data.get('status', 'Unverified')
            conf = data.get('confidence', 0)
            
            # Color coding
            color = "#00ff00" if "Verified" in status else "#888888"
            width = 1 + (float(conf) * 3)
            
            net.add_edge(source, target, title=f"{relation} ({status}, Confidence: {conf})", label=relation, color=color, width=width)

        # Force-directed physics (Standard configuration - NO custom options to avoid JS errors)
        net.toggle_physics(True)
        # net.show_buttons(filter_=['physics']) # Disabled for stability
        
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        net.save_graph(output_path)
        console.print(f"[bold green]Interactive visualization saved to:[/bold green] {output_path}")

    def list_nodes(self):
        """Lists all unique entities in the graph."""
        nodes = list(self.graph.nodes())
        console.print(f"[blue]Entities in Graph ({len(nodes)}):[/blue] " + ", ".join(nodes[:20]) + ("..." if len(nodes) > 20 else ""))
        return nodes

if __name__ == "__main__":
    # Test stub
    # analyst = Analyst()
    # analyst.list_nodes()
    pass
