import os
import questionary
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from src.agents.scout_agent import ScoutAgent
from src.agents.extractor_agent import ExtractorAgent
from src.agents.analyst_agent import AnalystAgent
from src.agents.gap_closer_agent import GapCloserAgent
from src.agents.judge import JudgeAgent

from src.config import get_llm_config
import logging
from src.workflows.detective_board import build_detective_graph

# Configure File Logging (Initial Global)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

console = Console(record=True) # Enable recording for export if needed

def setup_project_logging(project_name):
    """Redirects logging to the project's log folder."""
    log_dir = os.path.join("data", project_name, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, "run.log")
    
    # Remove existing handlers to avoid duplication/global logging
    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)
        
    # Reconfigure
    logging.basicConfig(
        filename=log_file,
        filemode="a", # Append to keep history for this project
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    logging.info(f"--- Logging switched to {log_file} ---")
    console.print(f"[dim]Logs will be saved to: {log_file}[/dim]")

def log_event(message):
    """Helper to log to file and print to console (optional)"""
    logging.info(message)

def main():
    console.print(Panel.fit("Deep Connection Finder (Turbo Mode)", style="bold magenta"))
    
    # Load defaults
    cfg = get_llm_config()
    default_backend = cfg["backend"]
    default_model = cfg["model"]

    # --- STEP 1: PROJECT SELECTION ---
    existing_projects = [d for d in os.listdir("data") if os.path.isdir(os.path.join("data", d))] if os.path.exists("data") else []
    
    project_choice = "Create New Project"
    if existing_projects:
        project_choice = questionary.select(
            "Select Project:",
            choices=existing_projects + ["Create New Project"]
        ).ask()
    
    if project_choice == "Create New Project":
        project_name = questionary.text("Enter new project name (e.g., 'jfk_assassination'):").ask()
        project_name = "".join([c if c.isalnum() else "_" for c in project_name])
    else:
        project_name = project_choice
        
    # Setup logging for this project
    setup_project_logging(project_name)
    log_event(f"Active Project: {project_name}")
    console.print(f"[green]Active Project: {project_name}[/green]")

    # --- STEP 2: INPUT / DATA GATHERING ---
    action = questionary.select(
        "What to do?",
        choices=[
            "New Investigation (Search & Process)",
            "Start Detective Board (V4 Agent Loop)",
            "Reprocess Existing Data (Graph & Report Only)",
            "Generate Reports Only (Feature Story & Deep Correlation)",
            "Investigate Missing Link (GapCloser)"
        ]
    ).ask()

    # Defaults
    backend = default_backend
    llm_model = default_model

    if action.startswith("Start Detective Board"):
        console.print(Panel("[bold green]Initializing V4 Detective Board...[/bold green]", style="green"))
        
        # 1. Initialize Extractor to handle graph loading/saving
        cart = ExtractorAgent(project_name=project_name, backend=backend, llm_model=llm_model)
        
        mode = questionary.select(
            "Select Mode:",
            choices=["Auto-Detect Gaps (Observer)", "Target Specific Connection (Manual)"]
        ).ask()
        
        manual_source = ""
        manual_target = ""
        manual_mode = False
        user_theory = ""
        
        if "Manual" in mode:
            manual_source = questionary.text("Entity A (Source):").ask()
            manual_target = questionary.text("Entity B (Target):").ask()
            user_theory = questionary.text("Specific Theory/Hunch (Optional, press Enter to skip):").ask()
            manual_mode = True
        
        # 2. Build the Graph
        app = build_detective_graph()
        
        # 3. Initial State
        initial_state = {
            "knowledge_graph": cart.graph,
            "source_node": manual_source,
            "target_node": manual_target,
            "manual_mode": manual_mode,
            "user_hypothesis": user_theory,
            "hypotheses": [],
            "current_hypothesis_index": 0,
            "current_hypothesis": "",
            "gatekeeper_feedback": "",
            "is_hypothesis_valid": False,
            "verified_triples": [],
            "steps_taken": 0,
            "max_steps": 1 if manual_mode else 5,
            "messages": []
        }
        
        # 4. Stream the Workflow
        try:
            final_state = initial_state
            for output in app.stream(initial_state):
                for key, value in output.items():
                    log_event(f"Step '{key}' complete.")
                    # Keep track of the latest state
                    final_state.update(value)
            
            # 5. Save the updated graph
            cart.graph = final_state["knowledge_graph"]
            cart.save_graph()
            
            console.print(f"\n[bold green]Investigation Cycle Complete![/bold green]")
            console.print(f"Graph updated in: data/{project_name}/graph/knowledge_graph.gexf")
            
        except Exception as e:
            console.print(f"[bold red]Workflow Error:[/bold red] {e}")
            log_event(f"Workflow Crash: {e}")
        
        return # Exit after V4 loop

    if action.startswith("Investigate Missing Link"):
        node_a = questionary.text("Entity A (Start):").ask()
        node_b = questionary.text("Entity B (End):").ask()
        
        if node_a and node_b:
            gc = GapCloserAgent(project_name)
            gc.investigate_connection(node_a, node_b)
            return # Exit after specific task

    # Shared Logic for Finding Start/End Nodes
    def get_start_end_nodes(analyst_agent):
        import networkx as nx
        
        G = analyst_agent.graph
        if G.number_of_nodes() < 2:
            return None, None
            
        # 1. Calculate Importance (Degree Centrality)
        centrality = nx.degree_centrality(G)
        
        # 2. Filter & Sort
        # Exclude nodes > 50 chars (likely extracted sentences/junk)
        candidates = [
            n for n in G.nodes() 
            if len(n) < 50 and centrality[n] > 0
        ]
        
        # Sort by centrality (descending)
        sorted_nodes = sorted(candidates, key=lambda n: centrality[n], reverse=True)
        
        if len(sorted_nodes) < 2:
            return None, None

        # 3. Smart Selection based on Project Name
        parts = project_name.split('_')
        parts = [p.lower() for p in parts if len(p) > 2]
        
        start = None
        end = None
        
        # Find best 'Start' node (matches project name)
        for n in sorted_nodes:
            if any(p in n.lower() for p in parts):
                start = n
                break
        
        # Fallback if no project match
        if not start:
            start = sorted_nodes[0]
            
        # Find best 'End' node (matches project name BUT is not start)
        for n in sorted_nodes:
            if n != start and any(p in n.lower() for p in parts):
                end = n
                break
                
        # Fallback: Just pick the next most important node
        if not end:
            for n in sorted_nodes:
                if n != start:
                    end = n
                    break
                    
        return start, end

    if action.startswith("Generate Reports Only") or action.startswith("Reprocess Existing Data"):
        
        # If "Reprocess", re-read all raw files and rebuild the graph
        if "Reprocess" in action:
            console.print("\n[bold blue]Reprocessing Entire Dataset (Re-extraction)...[/bold blue]")
            cart = ExtractorAgent(project_name=project_name, backend=backend, llm_model=llm_model)
            
            raw_dir = cart.raw_dir
            if os.path.exists(raw_dir):
                files = [f for f in os.listdir(raw_dir) if f.endswith(".txt")]
                if files:
                    if questionary.confirm("Do you want to clear the existing graph first for a clean start?").ask():
                        if os.path.exists(cart.graph_path):
                            os.remove(cart.graph_path)
                            cart.graph = nx.DiGraph()
                    
                    console.print(f"Re-extracting from {len(files)} files...")
                    for filename in files:
                        cart.process_file(os.path.join(raw_dir, filename))
                else:
                    console.print("[yellow]No text files found in raw directory.[/yellow]")
            else:
                console.print("[red]Raw directory not found.[/red]")
        
        console.print("\n[bold blue]Generating Visualizations & Reports...[/bold blue]")
        analyst = AnalystAgent(project_name=project_name, backend=backend, llm_model=llm_model)
        analyst.visualize()
        
        start, end = get_start_end_nodes(analyst)
        
        if start and end:
            console.print(f"[cyan]Targeting report for: {start} <-> {end}[/cyan]")
            analyst.generate_report(start, end)
            analyst.generate_feature_story(start, end)
        else:
            console.print("[yellow]Not enough nodes to generate a report.[/yellow]")
            
        console.print(f"\n[bold green]Success![/bold green]")
        console.print(f"Graph: data/{project_name}/graph/deep_map.html")
        console.print(f"Reports: data/{project_name}/reports/")
        return

    if action.startswith("New Investigation"):
        obj_a = questionary.text("Enter Object A (e.g., 'Donald Trump'):").ask()
        obj_b = questionary.text("Enter Object B (e.g., 'Greenland'):").ask()
        
        if obj_a and obj_b:
            log_event(f"Starting Investigation: {obj_a} <-> {obj_b}")
            
            # Initialize Intelligent Scout
            scout = ScoutAgent(project_name=project_name, backend=backend, llm_model=llm_model)
            
            # 1. Generate Plan
            queries = scout.generate_investigation_plan(obj_a, obj_b)
            log_event(f"Initial Plan: {queries}")
            
            # 2. Execute Recursive Plan (Search -> Enrich -> Search)
            with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=False) as progress:
                
                # Phase 1: Initial Broad Search
                all_results = []
                task_search = progress.add_task("[cyan]Running Search Plan (Phase 1)...", total=len(queries))
                
                for q in queries:
                    progress.console.print(f"   > Searching: '{q}'")
                    # Increased volume: 10 results per query
                    res = scout.search(q, max_results=10)
                    all_results.extend(res)
                    progress.advance(task_search)
                
                log_event(f"Phase 1 Complete. Raw Results: {len(all_results)}")

                # Phase 2: Enrichment (Recursive Discovery)
                progress.console.print("[bold cyan]Analyzing results for missing links...[/bold cyan]")
                new_queries = scout.enrich_investigation_plan(all_results, obj_a, obj_b)
                log_event(f"Enriched Queries: {new_queries}")
                
                if new_queries:
                    task_enrich = progress.add_task("[magenta]Running Enriched Search (Phase 2)...", total=len(new_queries))
                    for q in new_queries:
                        progress.console.print(f"   > Deep Searching: '{q}'")
                        res = scout.search(q, max_results=5) # More targeted
                        all_results.extend(res)
                        progress.advance(task_enrich)
                
                log_event(f"Phase 2 Complete. Total Raw Results: {len(all_results)}")

                # 3. Deduplicate by URL
                unique_results = list({r.get('href', ''): r for r in all_results if r.get('href')}.values())
                progress.console.print(f"Found {len(unique_results)} unique, relevant articles.")
                
                # Phase 3: Smart Filtering (The "Scout" Filter)
                # Filter down to top 20 High-Value Targets
                targets = scout.filter_results(unique_results, obj_a, obj_b)
                log_event(f"Filtered Targets: {len(targets)}")
                
                # Download Phase (The "Sniper")
                task_dl = progress.add_task("[green]Downloading content...", total=len(targets))
                success_count = 0
                for item in targets:
                    url = item.get('href')
                    if not url: continue
                    
                    title = item.get('title', 'Unknown')
                    progress.console.print(f"   > [dim]Fetching:[/dim] {title[:50]}...")
                    
                    path = scout.fetch_and_save(url, title)
                    
                    if path:
                        progress.console.print(f"     [bold green]✓ Success:[/bold green] Saved to {os.path.basename(path)}")
                        success_count += 1
                        log_event(f"Downloaded: {url}")
                    else:
                        progress.console.print(f"     [bold red]✗ Failed:[/bold red] Could not extract text from {url}")
                        log_event(f"Failed: {url}")
                        
                    progress.advance(task_dl)
                log_event(f"Download Phase Complete. Success: {success_count}/{len(targets)}")
    
    # --- STEP 3: AUTOMATED PIPELINE (Cartographer -> Analyst) ---
    console.print("\n[bold blue]--- Starting Pipeline ---[/bold blue]")
    
    # Cartographer (Now ExtractorAgent)
    cart = ExtractorAgent(project_name=project_name, backend=backend, llm_model=llm_model)
    raw_dir = cart.raw_dir
    if not os.path.exists(raw_dir) or not os.listdir(raw_dir):
        console.print("[red]No data to process. Exiting.[/red]")
        return

    files = [f for f in os.listdir(raw_dir) if f.endswith(".txt")]
    console.print(f"Processing {len(files)} files with {llm_model}...")
    
    for filename in files:
        file_path = os.path.join(raw_dir, filename)
        # We rely on Cartographer's internal logging
        cart.process_file(file_path)

    # Analyst (Now AnalystAgent)
    console.print("\n[bold blue]Generating Visualizations & Report...[/bold blue]")
    analyst = AnalystAgent(project_name=project_name, backend=backend, llm_model=llm_model)
    analyst.visualize()
    
    start, end = get_start_end_nodes(analyst)
    if start and end:
        # Auto-find a relevant connection to report on
        console.print(f"[cyan]Targeting report for: {start} <-> {end}[/cyan]")
        analyst.generate_report(start, end)
        analyst.generate_feature_story(start, end)
    
    console.print(f"\n[bold green]Success![/bold green]")
    console.print(f"Graph: data/{project_name}/graph/deep_map.html")
    console.print(f"Report: data/{project_name}/reports/investigation_report.md")
    console.print(f"Feature Story: data/{project_name}/reports/investigation_feature.md")

if __name__ == "__main__":
    main()