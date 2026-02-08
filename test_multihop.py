import sys
import os
sys.path.append(os.getcwd())

from src.agents.deep_analyzer_agent import MultiHopAnalyzer
from rich.console import Console

console = Console()

def test_multihop():
    project_name = "test_v4_journalist"
    analyzer = MultiHopAnalyzer(project_name=project_name)
    
    console.print(f"[bold cyan]Running Multi-Hop Analysis for: {project_name}[/bold cyan]")
    
    # Define the specific query we are interested in
    queries = [
        ("Microsoft", "nuclear energy"),
        ("Amazon", "nuclear energy"),
        ("Sam Altman", "nuclear energy") # Checking if cross-contamination happened or if it's clean
    ]
    
    insights = analyzer.find_interesting_paths(predefined_queries=queries)
    
    for insight in insights:
        console.print(f"\n[bold green]Insight found:[/bold green] {insight.question}")
        console.print(f"Path: {' -> '.join(insight.path)}")
        console.print(f"Confidence: {insight.total_confidence:.2f}")
        console.print(f"Narrative: {insight.insight}")

if __name__ == "__main__":
    test_multihop()
