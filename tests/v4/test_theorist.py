import pytest
from unittest.mock import MagicMock, patch
from src.agents.v4.state import InvestigationState
from src.agents.v4.theorist import TheoristAgent

@pytest.fixture
def mock_llm_response():
    """Returns a mock object that mimics a LangChain response."""
    mock_resp = MagicMock()
    mock_resp.content = "1. Rare Earth Minerals mining rights\n2. Thule Air Base expansion\n3. Arctic trade routes"
    return mock_resp

def test_theorist_generation(mock_llm_response):
    """
    Test that the agent correctly parses a numbered list from the LLM.
    """
    # 1. Setup Mock
    with patch("langchain_google_genai.ChatGoogleGenerativeAI.invoke", return_value=mock_llm_response):
        agent = TheoristAgent()
        
        # 2. Setup Input State
        state: InvestigationState = {
            "source_node": "Donald Trump",
            "target_node": "Greenland",
            "hypotheses": []
        }
        
        # 3. Run Agent
        result = agent.generate_hypotheses(state)
        
        # 4. Assertions
        assert len(result["hypotheses"]) == 3
        assert "Rare Earth Minerals mining rights" in result["hypotheses"]
        assert "Arctic trade routes" in result["hypotheses"]

def test_theorist_fallback():
    """
    Test that the agent returns default theories if the LLM output is garbage.
    """
    mock_garbage = MagicMock()
    mock_garbage.content = "I cannot answer this."
    
    with patch("langchain_google_genai.ChatGoogleGenerativeAI.invoke", return_value=mock_garbage):
        agent = TheoristAgent()
        state: InvestigationState = {"source_node": "A", "target_node": "B", "hypotheses": []}
        
        result = agent.generate_hypotheses(state)
        
        # Should return the 3 generic fallbacks
        assert len(result["hypotheses"]) == 3
        assert result["hypotheses"][0] == "Direct political influence"
