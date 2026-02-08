import networkx as nx
import json
from rich.console import Console

console = Console()

def find_rich_edges(path):
    try:
        G = nx.read_gexf(path)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        return

    edges = []
    for u, v, data in G.edges(data=True):
        ev_raw = data.get('evidence_list', '[]')
        try:
            ev_list = json.loads(ev_raw)
            if len(ev_list) > 1:
                edges.append((u, v, len(ev_list), ev_list))
        except:
            pass

    # Sort by count descending
    edges.sort(key=lambda x: x[2], reverse=True)

    console.print(f"[bold]Top 3 Multi-Connection Edges:[/bold]\n")
    
    for i in range(min(3, len(edges))):
        u, v, count, ev_list = edges[i]
        console.print(f"[cyan]{i+1}. {u} -> {v} ({count} connections)[/cyan]")
        for item in ev_list:
            console.print(f"   - [dim]{item.get('relation', 'unknown')}:[/dim] {item.get('snippet', '')[:100]}...")
        console.print("")

if __name__ == "__main__":
    find_rich_edges("data/Trump_GreenLand/graph/knowledge_graph.gexf")
