import pytest
from unittest.mock import MagicMock, patch
from src.agents.v4.gatekeeper import GatekeeperAgent

@pytest.fixture
def mock_scout_results():
    return [
        {"title": "Trump eyes Greenland minerals", "body": "Recent reports suggest Trump is interested in Greenland's rare earth elements."},
        {"title": "Mining in the Arctic", "body": "Greenland has vast untapped mineral resources."}
    ]

def test_gatekeeper_validation_success(mock_scout_results):
    """
    Test that Gatekeeper approves a hypothesis when Scout finds matching snippets.
    """
    with patch("src.agents.scout_agent.ScoutAgent.search", return_value=mock_scout_results):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = "VALID: Multiple sources mention Trump's interest in Greenland minerals."
        
        with patch("langchain_google_genai.ChatGoogleGenerativeAI.invoke", return_value=mock_llm.invoke()):
            agent = GatekeeperAgent()
            state = {"current_hypothesis": "Trump wants Greenland for minerals"}
            
            result = agent.validate_hypothesis(state)
            
            assert result["is_hypothesis_valid"] is True
            assert "VALID" in result["gatekeeper_feedback"]

def test_gatekeeper_validation_failure():
    """
    Test that Gatekeeper rejects a hypothesis when no results are found.
    """
    with patch("src.agents.scout_agent.ScoutAgent.search", return_value=[]):
        agent = GatekeeperAgent()
        state = {"current_hypothesis": "Trump wants Greenland for a golf course on the moon"}
        
        result = agent.validate_hypothesis(state)
        
        assert result["is_hypothesis_valid"] is False
        assert "No search results found" in result["gatekeeper_feedback"]
