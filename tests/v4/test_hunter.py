import pytest
import networkx as nx
from unittest.mock import MagicMock, patch
from src.agents.v4.hunter import HunterAgent
from src.agents.v4.state import InvestigationState

@pytest.fixture
def mock_scout():
    with patch("src.agents.v4.hunter.ScoutAgent") as MockScout:
        instance = MockScout.return_value
        # Mock search results
        instance.search.return_value = [
            {"href": "http://test.com/1", "title": "Test Article"}
        ]
        # Mock fetch_and_save (return a dummy path)
        instance.fetch_and_save.return_value = "dummy_path.txt"
        yield instance

@pytest.fixture
def mock_extractor():
    with patch("src.agents.v4.hunter.ExtractorAgent") as MockExtractor:
        instance = MockExtractor.return_value
        # Mock extraction results
        instance._extract_triples.return_value = [
            {"source": "Trump", "target": "Greenland", "relation": "wants to buy", "evidence": "News report"}
        ]
        yield instance

def test_hunter_workflow(mock_scout, mock_extractor):
    """
    Test that Hunter searches, extracts, and updates the graph.
    """
    # 1. Setup
    agent = HunterAgent()
    state: InvestigationState = {
        "current_hypothesis": "Trump wants Greenland",
        "knowledge_graph": nx.DiGraph()
    }
    
    # Mock file open since Hunter tries to read the "saved" file
    with patch("builtins.open", new_callable=MagicMock):
        # 2. Run
        result = agent.hunt(state)
    
    # 3. Verify Graph Update
    g = result["knowledge_graph"]
    assert g.has_edge("Trump", "Greenland")
    assert g["Trump"]["Greenland"]["relation"] == "wants to buy"
    
    # 4. Verify Interactions
    mock_scout.search.assert_called_once()
    mock_extractor._extract_triples.assert_called_once()
