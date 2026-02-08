import networkx as nx
from rich.console import Console
from rich.table import Table
import os

console = Console()

def compare_three_graphs(path1, path2, path3):
    paths = [path1, path2, path3]
    labels = ["Old (Greedy)", "Broken (Over-merged)", "Current (Safe 4-Pass)"]
    graphs = []

    console.print("[bold]Comparing Graph Versions:[/bold]")
    
    for p in paths:
        if os.path.exists(p):
            try:
                graphs.append(nx.read_gexf(p))
            except Exception as e:
                console.print(f"[red]Error reading {p}: {e}[/red]")
                graphs.append(None)
        else:
            console.print(f"[yellow]File not found: {p}[/yellow]")
            graphs.append(None)

    table = Table(title="Graph Evolution Metrics")
    table.add_column("Metric", style="cyan")
    
    for i, label in enumerate(labels):
        if graphs[i]:
            table.add_column(label, style="green")
        else:
            table.add_column(f"{label} (Missing)", style="dim")

    # Metrics
    metrics = ["Nodes", "Edges", "Density", "Components", "Avg Degree"]
    
    for metric in metrics:
        row = [metric]
        for G in graphs:
            if G:
                if metric == "Nodes": val = str(G.number_of_nodes())
                elif metric == "Edges": val = str(G.number_of_edges())
                elif metric == "Density": val = f"{nx.density(G):.5f}"
                elif metric == "Components": val = str(nx.number_weakly_connected_components(G))
                elif metric == "Avg Degree": 
                    val = f"{sum(dict(G.degree()).values()) / G.number_of_nodes():.2f}"
                row.append(val)
            else:
                row.append("-")
        table.add_row(*row)

    console.print(table)
    
    # Entity Check
    console.print("\n[bold]Key Entity Check:[/bold]")
    entities = ["Donald Trump", "President Donald Trump", "Greenland", "Trump", "NATO", "Nato"]
    
    check_table = Table(show_header=True)
    check_table.add_column("Entity")
    for i, label in enumerate(labels):
        if graphs[i]:
            check_table.add_column(label)
            
    for ent in entities:
        row = [ent]
        for G in graphs:
            if G:
                status = "[green]Present[/green]" if ent in G else "[red]Missing[/red]"
                row.append(status)
            else:
                row.append("-")
        check_table.add_row(*row)
        
    console.print(check_table)

if __name__ == "__main__":
    compare_three_graphs(
        "data/Trump_GreenLand/graph/knowledge_graph_before_4pass.gexf",
        "data/Trump_GreenLand/graph/knowledge_graph_with_4pass.gexf", 
        "data/Trump_GreenLand/graph/knowledge_graph.gexf"
    )
