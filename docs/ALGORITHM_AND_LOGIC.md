# Deep Find Connections: Algorithms & Logic Architecture

This document provides a deep technical breakdown of the system's core algorithms, logic flows, and code execution paths.

---

## 1. The V4 Agentic Loop (Detective Board)
**Option:** `Start Detective Board (V4 Agent Loop)`
**File:** `src/workflows/detective_board.py`

This is a **State Machine** built on `LangGraph`. It cycles through four specialized agents until a condition is met.

### A. The Observer (Gap Detection)
*   **Goal:** Find "Structural Holes”—missing links between important entities.
*   **Algorithm:** **Betweenness Centrality**.
    *   *Logic:* It calculates the number of shortest paths passing through each node. High betweenness = "Bridge Node".
    *   *Heuristic:* It identifies two high-centrality nodes ($C_A, C_B$) that have **zero edges** between them ($d(A,B) = \infty$ or > 2 hops).
*   **Code:** `src/agents/v4/observer.py` -> `select_targets()`
    ```python
    betweenness = nx.betweenness_centrality(graph)
    # Pick top 2 disconnected nodes
    ```

### B. The Theorist (Hypothesis Generation)
*   **Goal:** Generate a searchable query from a vague pair of names.
*   **Algorithm:** **Chain-of-Thought Prompting**.
    *   *Logic:* User Input ("Trump", "Greenland", "Mining") -> Refinement Prompt -> "Trump administration seeks rare earth deals in Greenland."
    *   *Dual-Vector Search:* It generates TWO queries:
        1.  **Semantic:** The refined, factual sentence.
        2.  **Keyword:** The raw input string (for keyword matching).
*   **Code:** `src/agents/v4/theorist.py` -> `generate_hypotheses()`

### C. The Gatekeeper (Validation)
*   **Goal:** Fail fast. Don't waste time/tokens on bad theories.
*   **Algorithm:** **Snippet-Level Boolean Classification**.
    *   *Logic:* Search Top 5 Results -> Extract Snippets -> Ask LLM "Does this support X?" -> Output Boolean.
    *   *Optimization:* Uses `Tavily` or `Serper` for sub-second validation.
*   **Code:** `src/agents/v4/gatekeeper.py` -> `validate_hypothesis()`

### D. The Hunter (Deep Extraction)
*   **Goal:** Convert text into structured graph data.
*   **Algorithm:** **Focused Information Extraction (IE)**.
    *   *Logic:* Download Full Text -> Split into Chunks -> LLM Prompt ("Extract relations relevant to X") -> JSON.
    *   *Deduplication:* **Hash-Set Filtering**.
        *   `Hash(Evidence_Snippet) -> Check Set -> Add/Skip`. (O(1) complexity).
*   **Code:** `src/agents/v4/hunter.py` -> `hunt()`

---

## 2. The Janitor (Entity Resolution)
**Option:** Runs automatically in background.
**File:** `src/agents/janitor_agent.py`

*   **Goal:** Merge "Donald Trump" and "President Trump".
*   **Algorithm:** **Vector Space Clustering**.
    1.  **Embedding:** Converts every node label to a 1024-d vector using `intfloat/e5-large-v2`.
    2.  **Similarity:** Calculates Cosine Similarity between all pairs.
    3.  **Topological Check:** Calculates **Jaccard Similarity** of their neighbors.
        *   $J(A,B) = \frac{|N(A) \cap N(B)|}{|N(A) \cup N(B)|}$
    4.  **Decision Logic**:
        *   If `Sim > 0.95`: **Auto-Merge**.
        *   If `Sim > 0.85` AND `Jaccard > 0.1`: **Auto-Merge**.
        *   Else: **Ask LLM**.

---

## 3. The Judge (Verification)
**Option:** Runs on every edge insertion.
**File:** `src/agents/judge.py`

*   **Goal:** Assign a confidence score (0.0 - 1.0).
*   **Algorithm:** **Heuristic Scoring Model**.
    *   *Score Formula:*
        $$ Score = (C_{base} + C_{corroboration}) \times M_{diversity} $$
    *   $C_{base}$: Average domain authority (Set lookup: `.gov`=0.9, `.com`=0.6).
    *   $C_{corroboration}$: +0.1 if relationship matches a synonym dictionary.
    *   $M_{diversity}$: Multiplier for unique domains (2+ sources = 1.2x boost).

---

## 4. The Analyst (Pathfinding)
**Option:** `Generate Feature Story` / `Visualize`
**File:** `src/agents/analyst_agent.py`

*   **Goal:** Find the story.
*   **Algorithm:** **Weighted Shortest Path (Dijkstra)**.
    *   *Weighting:* Edges are weighted by **Inverse Confidence**.
        *   $Weight = \frac{1}{Confidence}$
        *   High confidence = Low weight = "Shorter" path.
    *   *Result:* The algorithm finds the "Most Verified" path, not just the fewest hops.

---

## Summary of Optimization
| Component | Old Way | New Optimized Way | Code |
| :--- | :--- | :--- | :--- |
| **Search** | Sequential Requests | **Parallel Threads** | `scout_agent.py` |
| **Cleaning** | Every file | **Batch Interval (5)** | `extractor_agent.py` |
| **Edge Check** | Linear Scan O(N) | **Hash Set O(1)** | `extractor_agent.py` |
| **Domain Check** | List Scan O(N) | **Frozen Set O(1)** | `judge.py` |
| **Extraction** | Generic | **Hypothesis-Focused** | `hunter.py` |
