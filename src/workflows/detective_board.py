from typing import TypedDict, Literal
from langgraph.graph import StateGraph, END
from rich.console import Console
from rich.panel import Panel

from src.agents.v4.state import InvestigationState
from src.agents.v4.observer import ObserverAgent
from src.agents.v4.theorist import TheoristAgent
from src.agents.v4.gatekeeper import GatekeeperAgent
from src.agents.v4.hunter import HunterAgent

console = Console()

# --- Node Wrappers (The "Runners") ---
# These functions wrap the agent classes to fit the LangGraph call signature

def run_observer(state: InvestigationState):
    console.print(Panel("[bold cyan]The Eye:[/bold cyan] Looking for structural gaps in the graph...", style="cyan"))
    agent = ObserverAgent()
    return agent.select_targets(state)

def run_theorist(state: InvestigationState):
    source = state.get("source_node")
    target = state.get("target_node")
    console.print(f"[bold magenta]The Brain:[/bold magenta] Generating hypotheses connecting [yellow]{source}[/yellow] and [yellow]{target}[/yellow]...")
    
    agent = TheoristAgent()
    result = agent.generate_hypotheses(state)
    # Reset index for the new batch of hypotheses
    result["current_hypothesis_index"] = 0
    return result

def run_gatekeeper(state: InvestigationState):
    hypotheses = state.get("hypotheses", [])
    index = state.get("current_hypothesis_index", 0)
    
    if index >= len(hypotheses):
        return {"is_hypothesis_valid": False, "messages": ["No more hypotheses to check."]}

    current_hypothesis = hypotheses[index]
    
    console.print(f"[bold yellow]The Skeptic:[/bold yellow] Validating Hypothesis {index+1}/{len(hypotheses)}: [italic]'{current_hypothesis}'[/italic]...")
    
    # Update state to reflect what we are checking
    state["current_hypothesis"] = current_hypothesis
    
    agent = GatekeeperAgent()
    result = agent.validate_hypothesis(state)
    
    # Ensure current_hypothesis is passed to the next node (Hunter)
    result["current_hypothesis"] = current_hypothesis
    
    if result["is_hypothesis_valid"]:
        console.print("[bold green]   > VALIDATED![/bold green] Evidence found. It is worth pursuing.")
    else:
        console.print("[bold red]   > REJECTED.[/bold red] No sufficient evidence found.")
        # Prepare for next iteration if this one failed
        result["current_hypothesis_index"] = index + 1
        
    return result

def run_hunter(state: InvestigationState):
    hypothesis = state.get("current_hypothesis")
    console.print(f"[bold red]The Hand:[/bold red] Deep searching and extracting data for: [italic]'{hypothesis}'[/italic]...")
    
    agent = HunterAgent()
    result = agent.hunt(state)
    
    # Increment step counter
    result["steps_taken"] = state.get("steps_taken", 0) + 1
    console.print(f"[dim]Cycle {result['steps_taken']}/{state.get('max_steps', 5)} complete.[/dim]")
    
    return result

# --- Conditional Logic (The "Router") ---

def route_after_gatekeeper(state: InvestigationState) -> Literal["hunter", "gatekeeper", END]:
    """
    Decides where to go after the Gatekeeper checks a hypothesis.
    """
    if state.get("is_hypothesis_valid"):
        return "hunter"
    
    # If invalid, check if we have more hypotheses to try
    hypotheses = state.get("hypotheses", [])
    index = state.get("current_hypothesis_index", 0)
    
    if index < len(hypotheses):
        # Loop back to check the next one
        return "gatekeeper"
        
    # If all rejected, end (or loop back to Theorist in V2)
    return END

def route_after_observer(state: InvestigationState) -> Literal["theorist", END]:
    if state.get("source_node") and state.get("target_node"):
        return "theorist"
    return END

def route_after_hunter(state: InvestigationState) -> Literal["observer", END]:
    """
    Checks if we have reached the maximum number of investigation cycles.
    """
    steps = state.get("steps_taken", 0)
    max_steps = state.get("max_steps", 5)
    
    if steps >= max_steps:
        console.print("[bold green]Maximum investigation steps reached. Finishing workflow.[/bold green]")
        return END
    
    return "observer"

# --- Graph Construction ---

def build_detective_graph():
    workflow = StateGraph(InvestigationState)

    # 1. Add Nodes
    workflow.add_node("observer", run_observer)
    workflow.add_node("theorist", run_theorist)
    workflow.add_node("gatekeeper", run_gatekeeper)
    workflow.add_node("hunter", run_hunter)

    # 2. Add Edges
    workflow.set_entry_point("observer")
    
    # Observer -> Theorist (if targets found)
    workflow.add_conditional_edges(
        "observer",
        route_after_observer,
        {
            "theorist": "theorist",
            END: END
        }
    )

    # Theorist -> Gatekeeper (Always check the theory)
    workflow.add_edge("theorist", "gatekeeper")

    # Gatekeeper -> Hunter (if valid) OR Self (retry) OR End
    workflow.add_conditional_edges(
        "gatekeeper",
        route_after_gatekeeper,
        {
            "hunter": "hunter",
            "gatekeeper": "gatekeeper",
            END: END
        }
    )

    # Hunter -> Observer (Loop back to find the next gap!) OR End (if max steps)
    workflow.add_conditional_edges(
        "hunter",
        route_after_hunter,
        {
            "observer": "observer",
            END: END
        }
    )

    return workflow.compile()
