import pytest
from unittest.mock import MagicMock, patch
from src.workflows.detective_board import build_detective_graph, END

def test_full_loop_logic():
    """
    Simulates:
    1. Observer picks A->B
    2. Theorist generates [H1, H2]
    3. Gatekeeper rejects H1 -> Loops back
    4. Gatekeeper accepts H2 -> Goes to Hunter
    5. Hunter runs -> Loops back to Observer (or End)
    """
    
    # We don't run the actual graph, we just test the routing logic functions 
    # by importing them directly to verify the state transitions.
    from src.workflows.detective_board import route_after_gatekeeper, route_after_hunter
    
    # 1. Gatekeeper Loop Test
    state = {
        "hypotheses": ["H1", "H2"],
        "current_hypothesis_index": 0,
        "is_hypothesis_valid": False
    }
    
    # Should loop back to gatekeeper to check H2
    assert route_after_gatekeeper(state) == "gatekeeper"
    
    # 2. Gatekeeper Acceptance Test
    state["is_hypothesis_valid"] = True
    assert route_after_gatekeeper(state) == "hunter"
    
    # 3. Hunter Loop Logic (Auto Mode)
    state = {"steps_taken": 1, "max_steps": 5}
    assert route_after_hunter(state) == "observer"
    
    # 4. Hunter Stop Logic (Manual Mode / Max Reached)
    state = {"steps_taken": 1, "max_steps": 1}
    assert route_after_hunter(state) == END

if __name__ == "__main__":
    test_full_loop_logic()
