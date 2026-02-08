from typing import List, Dict, Any, TypedDict, Annotated
import networkx as nx
from operator import add

class InvestigationState(TypedDict):
    """
    The Shared State Schema for the V4 Detective Board.
    This dict is passed between agents (nodes) in the LangGraph.
    """
    
    # --- Context ---
    # The Global Graph Object (The "Board")
    # We use 'Any' for NetworkX graph to avoid pickling issues in some environments,
    # but logically it is nx.Graph
    knowledge_graph: Any 
    
    # The current targets we are trying to connect
    source_node: str
    target_node: str
    
    # If True, Observer will skip finding a new target for one cycle
    manual_mode: bool
    
    # Optional: A specific theory provided by the user to investigate first
    user_hypothesis: str
    
    # --- The "Thinking" Process (Theorist) ---
    # List of generated hypotheses. 
    # Overwritten each cycle to prevent accumulation.
    hypotheses: List[str]
    
    # Index of the hypothesis currently being checked
    current_hypothesis_index: int
    
    # The specific hypothesis we are currently validating
    current_hypothesis: str
    
    # --- Validation Data (Gatekeeper) ---
    # Preliminary search snippets (quick checks)
    gatekeeper_feedback: str
    is_hypothesis_valid: bool
    
    # --- Extraction Data (Hunter) ---
    # Final verified triples found
    verified_triples: Annotated[List[Dict], add]
    
    # --- Loop Control ---
    steps_taken: int
    max_steps: int
    messages: Annotated[List[str], add]  # For logging agent thoughts
