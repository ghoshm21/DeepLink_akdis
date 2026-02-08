import sys
import os
import questionary
from rich.console import Console

# Add project root to path
sys.path.append(os.getcwd())

from src.agents.analyst_agent import AnalystAgent

console = Console()

def run():
    # 1. Project Selection
    existing_projects = [d for d in os.listdir("data") if os.path.isdir(os.path.join("data", d))]
    if not existing_projects:
        console.print("[red]No data found in 'data/' directory.[/red]")
        return

    project_name = questionary.select(
        "Select Project:",
        choices=existing_projects
    ).ask()

    if not project_name:
        return

    # 2. Node Inputs
    start_node = questionary.text("Entity A (Start):", default="Donald Trump").ask()
    end_node = questionary.text("Entity B (End):", default="Greenland").ask()

    if not start_node or not end_node:
        console.print("[red]Both nodes are required.[/red]")
        return

    # 3. Generate Story
    console.print(f"\n[bold magenta]Generating Feature Story for {start_node} <-> {end_node}...[/bold magenta]")
    agent = AnalystAgent(project_name=project_name)
    agent.generate_feature_story(start_node, end_node)

if __name__ == "__main__":
    run()
