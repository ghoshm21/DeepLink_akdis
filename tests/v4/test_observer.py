import pytest
import networkx as nx
from src.agents.v4.state import InvestigationState
from src.agents.v4.observer import ObserverAgent

def test_observer_finds_gap():
    """
    Scenario: Two clusters.
    Cluster 1: A centered around 'King'
    Cluster 2: B centered around 'Queen'
    No connection between King and Queen.
    Observer should pick King and Queen.
    """
    g = nx.Graph()
    
    # Cluster 1
    g.add_edge("King", "Peasant1")
    g.add_edge("King", "Peasant2")
    g.add_edge("King", "Knight")
    
    # Cluster 2
    g.add_edge("Queen", "Servant1")
    g.add_edge("Queen", "Servant2")
    
    state: InvestigationState = {
        "knowledge_graph": g,
        "source_node": "",
        "target_node": ""
    }
    
    agent = ObserverAgent()
    update = agent.select_targets(state)
    
    # Order doesn't matter (u, v) or (v, u)
    targets = {update["source_node"], update["target_node"]}
    assert "King" in targets
    assert "Queen" in targets

def test_observer_ignores_connected():
    """
    If the top nodes are already connected, pick the next best pair.
    """
    g = nx.Graph()
    # Triangle (Strongly connected)
    g.add_edge("A", "B")
    g.add_edge("B", "C")
    g.add_edge("A", "C")
    
    # D is isolated but connected to C
    g.add_edge("C", "D")
    
    # Centrality: C=3, A=2, B=2, D=1
    # Top nodes: C, A, B
    # C-A connected? Yes.
    # C-B connected? Yes.
    # A-B connected? Yes.
    # Next best: C-D (connected).
    # Next best: A-D (path len 2). This is the gap.
    
    state = {"knowledge_graph": g}
    agent = ObserverAgent()
    update = agent.select_targets(state)
    
    targets = {update["source_node"], update["target_node"]}
    assert "A" in targets or "B" in targets
    assert "D" in targets
