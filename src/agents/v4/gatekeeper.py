import os
from typing import Dict, Any
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from src.agents.scout_agent import ScoutAgent
from src.agents.v4.state import InvestigationState

class GatekeeperAgent:
    def __init__(self, model_name: str = "gemini-2.0-flash"):
        self.llm = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=os.getenv("GOOGLE_API_KEY"),
            temperature=0.1 # Low temperature for factual decision making
        )
        # We initialize the existing ScoutAgent
        self.scout = ScoutAgent(project_name="v4_internal")

    def validate_hypothesis(self, state: InvestigationState) -> Dict[str, Any]:
        """
        The Skeptic Node.
        Uses ScoutAgent to check if the hypothesis has any real-world evidence.
        """
        hypothesis = state["current_hypothesis"]
        print(f"   [Gatekeeper] Validating: {hypothesis}")

        # 1. Perform a quick search (Snippets only, no full download)
        search_results = self.scout.search(hypothesis, max_results=5)
        
        if not search_results:
            return {
                "is_hypothesis_valid": False, 
                "gatekeeper_feedback": "No search results found for this hypothesis.",
                "messages": ["Gatekeeper: No search results found."]
            }

        # 2. Format evidence for the LLM
        evidence_context = ""
        for res in search_results:
            evidence_context += f"- Title: {res.get('title')}\n  Snippet: {res.get('body')}\n\n"

        # 3. Ask LLM to judge the evidence
        system_prompt = (
            "You are a Factual Validator. Your job is to determine if a hypothesis is supported "
            "by the provided search snippets. Be skeptical. If the snippets are irrelevant or "
            "don't mention the connection, reject it."
        )
        
        user_msg = (
            f"Hypothesis to verify: {hypothesis}\n\n"
            f"Search Evidence:\n{evidence_context}\n"
            "Is this hypothesis supported by the evidence? \n"
            "Reply with 'VALID' or 'INVALID' followed by a short explanation."
        )

        response = self.llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_msg)
        ])

        
        decision_text = response.content.strip().upper()
        
        
        # Check if the first word is VALID (robust against "This is VALID because...")
        is_valid = decision_text.startswith("VALID")
        
        print(f"   [Gatekeeper] Decision: {'VALID' if is_valid else 'INVALID'} ({len(search_results)} snippets checked)")
        
        return {
            "is_hypothesis_valid": is_valid,
            "gatekeeper_feedback": response.content,
            "messages": [f"Gatekeeper decision: {is_valid}. Reason: {response.content[:100]}..."]
        }