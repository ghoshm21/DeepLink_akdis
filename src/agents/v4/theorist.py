import os
from typing import Dict, List, Any
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from src.agents.v4.state import InvestigationState

class TheoristAgent:
    def __init__(self, model_name: str = "gemini-2.0-flash"):
        self.llm = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=os.getenv("GOOGLE_API_KEY"),
            temperature=0.7
        )

    def generate_hypotheses(self, state: InvestigationState) -> Dict[str, Any]:
        """
        The Thinking Node.
        Generates plausible hypotheses connecting Source and Target.
        Prioritizes user_hypothesis if provided.
        """
        source = state["source_node"]
        target = state["target_node"]
        existing_hypotheses = state.get("hypotheses", [])
        user_theory = state.get("user_hypothesis")

        count_needed = 2 if user_theory else 3

        # System Prompt: The Persona
        system_prompt = (
            "You are a Senior Intelligence Analyst. Your goal is to uncover hidden, "
            "non-obvious connections between two entities (people, organizations, or countries). "
            "Focus on: Geopolitics, Finance, Military Strategy, and Resource Extraction.\n"
            f"Output strictly a list of {count_needed} short (max 10 words), keyword-rich hypotheses suitable for a search engine."
        )

        # Human Prompt: The Task
        user_msg = (
            f"Generate {count_needed} distinct hypotheses connecting '{source}' and '{target}'.\n"
            f"Avoid these already known theories: {existing_hypotheses}\n\n"
            "Keep them under 15 words each.\n"
            "Format:\n"
            "1. [Theory 1]\n"
            "2. [Theory 2]"
        )
        if not user_theory:
            user_msg += "\n3. [Theory 3]"

        # Call LLM
        response = self.llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_msg)
        ])

        # Parse Output
        raw_text = response.content
        new_hypotheses = []
        
        # If user provided a theory, refine it first
        if user_theory:
            refine_prompt = (
                f"You are an intelligence refiner. Refine the following user hunch into a single, concise, "
                f"factual hypothesis statement suitable for search.\n\n"
                f"Investigation Context: '{source}' <-> '{target}'\n"
                f"User Hunch: '{user_theory}'\n\n"
                f"Output ONLY the refined statement. Maintain the connection between the two entities."
            )
            try:
                refine_resp = self.llm.invoke(refine_prompt)
                refined_theory = refine_resp.content.strip().strip('"')
                new_hypotheses.append(refined_theory)
                
                # ALSO add the raw keyword query for broad coverage
                raw_combined = f"{source} {target} {user_theory}"
                if raw_combined.lower() != refined_theory.lower():
                    new_hypotheses.append(raw_combined)
                    
            except Exception:
                # Fallback to raw input if refinement fails
                new_hypotheses.append(f"{source} {target} {user_theory}")
        
        import re
        # Match: "1. text", "1) text", "- text", "• text", "* text"
        pattern = r'(?:^|\n)\s*(?:\d+[\.\)]\s*|[-•*]\s*)(.+?)(?=\n|$)'
        matches = re.findall(pattern, raw_text, re.MULTILINE)
        
        for match in matches:
            clean = match.strip()
            if clean and len(clean) > 5:  # Filter noise
                new_hypotheses.append(clean)

        # Fallback if parsing fails
        if not new_hypotheses:
            new_hypotheses = ["Direct political influence", "Financial investment ties"]
            # Ensure user theory is at least preserved if everything else failed
            if user_theory and user_theory not in new_hypotheses:
                 new_hypotheses.insert(0, user_theory)

        # Clear the user hypothesis so we don't repeat it in the next loop
        return {"hypotheses": new_hypotheses, "user_hypothesis": None}
