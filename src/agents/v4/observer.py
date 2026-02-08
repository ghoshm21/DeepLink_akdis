import networkx as nx
from typing import Dict, Any
from src.agents.v4.state import InvestigationState

class ObserverAgent:
    def __init__(self):
        # In the future, we can inject specific strategies here 
        # (e.g., "Find Cut Vertices" or "Find Weakest Link")
        pass

    def select_targets(self, state: InvestigationState) -> Dict[str, Any]:
        """
        The Eye Node.
        Analyzes the graph to find the next most valuable missing link.
        """
        # Manual Mode Override
        if state.get("manual_mode"):
            print(f"   [Observer] Manual mode active. Respecting user targets: '{state.get('source_node')}' <-> '{state.get('target_node')}'")
            return {"manual_mode": False}

        graph = state["knowledge_graph"]
        
        # Scenario 1: Empty Graph (Day 1)
        # If graph is empty, we can't observe gaps. We rely on user input 
        # that should have been set in the initial state.
        if graph is None or graph.number_of_nodes() < 2:
            print("   [Observer] Graph too small. Relying on initial user targets.")
            return {} # No state update needed, stick with initial

        # Scenario 2: Graph Exists - Find Structural Holes
        # Logic: Find the two most central nodes that are NOT connected
        # and have no short path (len > 2)
        
        # Calculate Centrality (Importance)
        # Degree centrality is fast. For larger graphs, use eigen or betweenness.
        centrality = nx.degree_centrality(graph)
        
        # Sort nodes by importance
        top_nodes = [n for n, d in sorted(graph.degree(), key=lambda x: x[1], reverse=True)[:5]]
        
        if not top_nodes:
            print("   [Observer] Graph is empty or has no connected nodes.")
            return {}
            
        print(f"   [Observer] Analyzing gaps between top entities: {top_nodes}")
        
        best_pair = None
        max_score = -1
        
        # Compare top nodes pairwise
        for i in range(len(top_nodes)):
            for j in range(i + 1, len(top_nodes)):
                u, v = top_nodes[i], top_nodes[j]
                
                # Check if edge exists
                if graph.has_edge(u, v):
                    continue
                    
                # Check path length
                try:
                    path_len = nx.shortest_path_length(graph, u, v)
                except nx.NetworkXNoPath:
                    path_len = 999 # Infinite
                    
                # We want pairs that are:
                # 1. Important (high centrality sum)
                # 2. Distant (high path len)
                score = (centrality[u] + centrality[v]) * path_len
                
                if score > max_score:
                    max_score = score
                    best_pair = (u, v)
        
        if best_pair:
            u, v = best_pair
            print(f"   [Observer] Identified structural gap between '{u}' and '{v}'. Investigating.")
            return {
                "source_node": u,
                "target_node": v,
                "current_hypothesis": None, # Reset for new cycle
                "messages": [f"Observer selected new targets: {u} <-> {v}"]
            }
            
        print("   [Observer] No significant gaps found.")
        return {}
