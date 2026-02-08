import pytest
import networkx as nx
from src.agents.v4.state import InvestigationState

def test_state_initialization():
    """
    Test 1: Can we create a valid State object?
    This ensures our TypedDict definition is valid python.
    """
    graph = nx.Graph()
    state: InvestigationState = {
        "knowledge_graph": graph,
        "source_node": "Trump",
        "target_node": "Greenland",
        "hypotheses": [],
        "current_hypothesis": "",
        "gatekeeper_feedback": "",
        "is_hypothesis_valid": False,
        "verified_triples": [],
        "steps_taken": 0,
        "max_steps": 5,
        "messages": []
    }
    
    assert state["source_node"] == "Trump"
    assert isinstance(state["knowledge_graph"], nx.Graph)
    assert state["steps_taken"] == 0

def test_state_immutability_simulation():
    """
    Test 2: Simulating how LangGraph updates state.
    LangGraph creates new state snapshots. We manually simulate an update 
    to ensure the keys align.
    """
    initial_state: InvestigationState = {
        "knowledge_graph": nx.Graph(),
        "source_node": "A",
        "target_node": "B",
        "hypotheses": [],
        "current_hypothesis": "",
        "gatekeeper_feedback": "",
        "is_hypothesis_valid": False,
        "verified_triples": [],
        "steps_taken": 0,
        "max_steps": 5,
        "messages": []
    }
    
    # Simulate an Agent Update (Theorist adds a hypothesis)
    update = {"hypotheses": ["Minerals"]}
    
    # In a real LangGraph, this merging happens automatically based on the 'Annotated' type.
    # Here we just check logical consistency.
    new_state = initial_state.copy()
    new_state["hypotheses"] = initial_state["hypotheses"] + update["hypotheses"]
    
    assert "Minerals" in new_state["hypotheses"]
    assert len(new_state["hypotheses"]) == 1
