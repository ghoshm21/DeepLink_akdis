import networkx as nx
from rich.console import Console
from rich.table import Table

console = Console()

def compare_graphs(old_path, new_path):
    console.print(f"[bold]Comparing Graphs:[/bold]")
    console.print(f"Old: {old_path}")
    console.print(f"New: {new_path}\n")

    try:
        G_old = nx.read_gexf(old_path)
        G_new = nx.read_gexf(new_path)
    except Exception as e:
        console.print(f"[red]Error reading graphs: {e}[/red]")
        return

    table = Table(title="Graph Evolution Metrics")
    table.add_column("Metric", style="cyan")
    table.add_column("Old Graph", style="magenta")
    table.add_column("New Graph", style="green")
    table.add_column("Change", style="yellow")

    # Metrics
    nodes_old = G_old.number_of_nodes()
    nodes_new = G_new.number_of_nodes()
    
    edges_old = G_old.number_of_edges()
    edges_new = G_new.number_of_edges()
    
    density_old = nx.density(G_old)
    density_new = nx.density(G_new)
    
    components_old = nx.number_weakly_connected_components(G_old)
    components_new = nx.number_weakly_connected_components(G_new)
    
    avg_deg_old = sum(dict(G_old.degree()).values()) / nodes_old if nodes_old else 0
    avg_deg_new = sum(dict(G_new.degree()).values()) / nodes_new if nodes_new else 0

    table.add_row("Nodes", str(nodes_old), str(nodes_new), f"{nodes_new - nodes_old}")
    table.add_row("Edges", str(edges_old), str(edges_new), f"{edges_new - edges_old}")
    table.add_row("Density", f"{density_old:.5f}", f"{density_new:.5f}", f"{(density_new - density_old):.5f}")
    table.add_row("Components (Islands)", str(components_old), str(components_new), f"{components_new - components_old}")
    table.add_row("Avg Degree", f"{avg_deg_old:.2f}", f"{avg_deg_new:.2f}", f"{(avg_deg_new - avg_deg_old):.2f}")

    console.print(table)
    
    # Check for specific known duplicates
    dupes_to_check = ["President Donald Trump", "Donald Trump", "NATO", "Nato"]
    console.print("\n[bold]Specific Entity Check:[/bold]")
    for name in dupes_to_check:
        in_old = name in G_old
        in_new = name in G_new
        status = "[green]Merged/Gone[/green]" if in_old and not in_new else ("{red}Still Present[/red]" if in_new else "[dim]Not in Graph[/dim]")
        console.print(f"- '{name}': {status}")

if __name__ == "__main__":
    compare_graphs(
        "data/Trump_GreenLand/graph/knowledge_graph_before.gexf",
        "data/Trump_GreenLand/graph/knowledge_graph.gexf"
    )
