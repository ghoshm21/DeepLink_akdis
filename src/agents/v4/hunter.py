import os
import networkx as nx
from typing import Dict, Any
from src.agents.v4.state import InvestigationState
from src.agents.scout_agent import ScoutAgent
from src.agents.extractor_agent import ExtractorAgent

class HunterAgent:
    def __init__(self, project_name="v4_internal"):
        self.project_name = project_name
        self.scout = ScoutAgent(project_name=project_name)
        # We reuse ExtractorAgent but purely for its LLM extraction logic
        self.extractor = ExtractorAgent(project_name=project_name)

    def hunt(self, state: InvestigationState) -> Dict[str, Any]:
        """
        The Hand Node.
        Performs deep research on the validated hypothesis and updates the graph.
        """
        hypothesis = state["current_hypothesis"]
        graph = state["knowledge_graph"]
        if graph is None:
            graph = nx.DiGraph()

        print(f"   [Hunter] Investigating hypothesis: '{hypothesis}'")

        # 1. Deep Search (Download full content)
        results = self.scout.search(hypothesis, max_results=3)
        
        # 2. Extract Triples & Update Graph
        new_triples = []
        self.extractor.graph = graph
        
        for res in results:
            url = res.get("href")
            if not url: continue
            
            try:
                file_path = self.scout.fetch_and_save(url, res.get("title", "untitled"))
                if file_path:
                    with open(file_path, "r", encoding="utf-8") as f:
                        text = f.read()
                    
                    extracted = self.extractor._extract_triples(text, focus=hypothesis)
                    if extracted:
                        self.extractor._update_graph(extracted, source_id=url)
                        new_triples.extend(extracted)
            except Exception as e:
                print(f"   [Hunter] Error processing {url}: {e}")

        # The extractor may have normalized the graph or added edges
        updated_graph = self.extractor.graph
        
        # Run Janitor ONCE after all files are processed to clean the results
        print(f"   [Hunter] Running Janitor to clean new connections...")
        updated_graph = self.extractor.janitor.clean_graph(updated_graph, project_context=self.project_name)
        
        # Increment step counter in the return dict (will be merged by LangGraph)
        # Note: We don't increment here directly if using state reducer, but simpler to return it.
        
        print(f"   [Hunter] Cycle complete. Data extraction and verification finished.")

        return {
            "knowledge_graph": updated_graph,
            "verified_triples": new_triples,
            "messages": [f"Hunter processed {len(results)} sources for '{hypothesis}'"]
        }