import os
import networkx as nx
import torch
from sentence_transformers import SentenceTransformer, util
from rich.console import Console
from rich.table import Table

console = Console()

def find_duplicates(project_name="Trump_GreenLand", threshold=0.85):
    graph_path = os.path.join("data", project_name, "graph", "knowledge_graph.gexf")
    if not os.path.exists(graph_path):
        console.print(f"[red]Graph not found: {graph_path}[/red]")
        return

    console.print(f"📂 Loading Graph: {graph_path}")
    G = nx.read_gexf(graph_path)
    nodes = list(G.nodes())
    console.print(f"   Analyzing {len(nodes)} nodes for similarity...")

    # Load local model
    model = SentenceTransformer("intfloat/e5-large-v2", device="cpu")
    embeddings = model.encode(nodes, convert_to_tensor=True)
    
    # Compute similarity matrix
    cosine_scores = util.cos_sim(embeddings, embeddings)
    
    # Find candidates
    candidates = []
    
    # Use upper triangle to avoid dupes
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            score = cosine_scores[i][j].item()
            if score >= threshold:
                name1, name2 = nodes[i], nodes[j]
                
                reason = "Highly Similar"
                if name1.lower() in name2.lower() or name2.lower() in name1.lower():
                    reason = "Sub-string Match"
                
                candidates.append((name1, name2, score, reason))

    # Sort by score descending (Highest similarity first)
    candidates.sort(key=lambda x: x[2], reverse=True)

    table = Table(title=f"Potential Duplicates (Sim > {threshold}) - Sorted by Score")
    table.add_column("Node A", style="cyan")
    table.add_column("Node B", style="magenta")
    table.add_column("Score", style="green")
    table.add_column("Reason", style="white")

    for c in candidates:
        table.add_row(c[0], c[1], f"{c[2]:.4f}", c[3])

    if candidates:
        console.print(table)
        console.print(f"\n[bold yellow]Found {len(candidates)} potential duplicate pairs.[/bold yellow]")
    else:
        console.print("[green]No duplicates found at this threshold.[/green]")

if __name__ == "__main__":
    find_duplicates()
