# V4 Agentic Architecture: The "Detective Board"

## 1. Overview
The **Deep Find Connections** system is transitioning from a linear pipeline (Scout -> Extract -> Report) to a stateful **Graph Reasoning Loop** powered by **LangGraph**. This architecture mimics a human investigator's workflow: observing gaps, forming hypotheses, validating them quickly, and only then committing resources to deep investigation.

## 2. Core Architecture

### The Feedback Loop
The system operates as a continuous loop of **Observation**, **Hypothesis**, **Validation**, and **Extraction**.

```mermaid
graph TD
    Start([Start Investigation]) --> Observer
    
    subgraph "Reasoning Loop (LangGraph)"
    Observer["Observer Agent<br/>(The Eye)<br/>Finds structural holes in graph"] -->|Gap Identified| Theorist
    Theorist["Theorist Agent<br/>(The Brain)<br/>Generates Hypotheses"] -->|Proposes 3 Theories| Gatekeeper
    Gatekeeper["Gatekeeper Agent<br/>(The Skeptic)<br/>Quick Validation Search"] -->|Decision| Router{Is it worth<br/>pursuing?}
    end
    
    Router -- "No / Dead End" --> Theorist
    Router -- "Yes / Promising" --> Hunter
    
    subgraph "Action Layer (Legacy V3)"
    Hunter["Hunter Agent<br/>(The Hand)<br/>Deep Scraping & Extraction"] -->|New Verified Facts| Judge["Judge Agent<br/>Verify & Score"]
    Judge -->|Update Graph| GraphDB[(NetworkX Graph)]
    end
    
    GraphDB -->|New State| Observer
```

---

## 3. Agent Roles & Responsibilities

### A. The Observer ("The Eye")
*   **Input**: The current `NetworkX` graph.
*   **Role**: Identifies "Structural Holes" or weak paths.
*   **Logic**: 
    *   *Pathfinding*: "The path from Trump to Greenland is 4 hops long. Can we shorten it?"
    *   *Clustering*: "We have a cluster of nodes for 'Nuclear Energy' and 'Microsoft', but no direct edge. Investigate this gap."
*   **Output**: A target pair of nodes (e.g., `Source: Donald Trump`, `Target: Greenland`).

### B. The Theorist ("The Brain")
*   **Input**: Two disconnected nodes.
*   **Role**: Uses the LLM's latent knowledge to brainstorm *why* they might be connected.
*   **Prompt Strategy**: "Generate 3 geopolitical or economic mechanisms that could link [Entity A] and [Entity B]. Prioritize non-obvious connections."
*   **Output**: A list of structured hypotheses (e.g., "Mineral Rights", "Military Basing", "Debt Purchase").

### C. The Gatekeeper ("The Skeptic")
*   **Input**: A specific hypothesis.
*   **Role**: Performs a cheap, low-latency "Ping Search" (1-2 queries) to check for existence.
*   **Logic**: 
    *   *Query*: "Donald Trump Greenland mineral rights news"
    *   *Decision*: If 0 results or low relevance -> **REJECT**. If strong keywords found -> **APPROVE**.
*   **Output**: Boolean `is_worth_investigating`.

### D. The Hunter ("The Hand")
*   **Input**: An approved hypothesis.
*   **Role**: Wraps the existing V3 Pipeline (`Scout` + `Extractor` + `Judge`).
*   **Action**: Performs deep scraping (Trafilatura/Selenium), extracts triples, and verifies them.
*   **Output**: New edges added to the shared Graph State.

---

## 4. Shared State Schema (LangGraph)

This is the data structure that will be passed between agents during the loop.

```python
class InvestigationState(TypedDict):
    # The Global Graph Object
    knowledge_graph: nx.Graph
    
    # Current Investigation Context
    source_node: str
    target_node: str
    
    # The "Thinking" Process
    current_hypotheses: List[str]
    current_hypothesis_index: int
    
    # Research Data
    gatekeeper_evidence: List[str]  # Preliminary findings
    verified_triples: List[Triple]  # Final extracted data
    
    # Loop Control
    steps_taken: int
    max_steps: int
```

---

## 5. Phased Migration Plan

We will implement this incrementally to ensure stability.

### Phase 1: Foundation Setup
*   [ ] Install `langgraph`, `langchain`, `langchain-google-genai`.
*   [ ] Create `src/agents/graph_state.py` to define the schema above.
*   [ ] Create `src/workflows/detective_board.py` (The empty LangGraph shell).

### Phase 2: The Reasoning Core (Theorist & Gatekeeper)
*   [ ] Implement `Theorist` node: Prompt Gemini to generate hypotheses.
*   [ ] Implement `Gatekeeper` node: Use a lightweight search tool (Brave/DuckDuckGo) to validate.
*   [ ] **Test**: Run a script that inputs ("Trump", "Greenland") and asserts that "Minerals" is generated and approved.

### Phase 3: The Observer
*   [ ] Implement `Observer` node using NetworkX algorithms.
*   [ ] **Test**: Load a sample graph and ensure it picks the most disconnected important nodes.

### Phase 4: Integration (The Hunter)
*   [ ] Wrap the existing `src/agents/scout_agent.py` and `extractor_agent.py` into a single `Hunter` node.
*   [ ] Ensure the `Hunter` updates the `knowledge_graph` in the state correctly.

### Phase 5: The Loop
*   [ ] Wire the conditional edges in LangGraph.
*   [ ] Add "Human-in-the-loop" breakpoints (optional: ask user before deep scraping).
