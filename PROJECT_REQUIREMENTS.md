# Project Requirements: Deep Find Connections (V4 Agentic Architecture)

## 1. Primary Objective
**The "Autonomous Digital Detective"**
To build an advanced OSINT agent that behaves like a team of specialized investigators. Unlike traditional search tools that return links, this system operates as a **State Machine**, forming hypotheses, validating them against evidence, and recursively updating a Knowledge Graph until a "Deep Connection" is exposed and verified.

## 2. Problem Statement & Solution
*   **The "Context" Problem:** Search engines return keywords, not answers.
    *   *Solution:* **The Theorist Agent.** It uses LLMs to brainstorm *why* two entities might be connected (e.g., "Financial leverage," "Political favor") before searching.
*   **The "Cost/Noise" Problem:** Deep scraping is slow and expensive.
    *   *Solution:* **The Gatekeeper Agent.** It acts as a filter, performing cheap "Snippet Checks" (Serper/Tavily) to kill bad theories before expensive resources are deployed.
*   **The "Fragmented Identity" Problem:** "Trump" and "Donald J. Trump" appear as different nodes.
    *   *Solution:* **The Janitor Agent.** Uses Vector Embeddings (`e5-large-v2`) and Graph Topology (Jaccard Similarity) to merge entities with 99% precision.

## 3. Functional Requirements (The V4 Detective Board)

### A. The Detective Loop (LangGraph Core)
The system must operate as a cyclic graph with the following nodes:
1.  **Observer (The Eye):**
    *   *Algorithm:* Betweenness Centrality.
    *   *Function:* Identifies "Structural Gaps" (disconnected clusters) in the graph and sets them as targets for the next cycle.
2.  **Theorist (The Brain):**
    *   *Function:* Generates precise, falsifiable hypotheses.
    *   *Dual-Vector Strategy:* Generates both a "Refined Hypothesis" (Natural Language) and a "Raw Query" (Keywords) to maximize recall.
3.  **Gatekeeper (The Skeptic):**
    *   *Function:* "Fail Fast."
    *   *Validation:* Fetches top 5 snippets (Google/Serper). If the evidence doesn't support the theory, the loop aborts or tries the next hypothesis immediately.
4.  **Hunter (The Hand):**
    *   *Function:* "Deep Dive."
    *   *Execution:* Downloads full content (HTML/PDF) using resilient scraping (`Crawl4AI` / `Trafilatura`).
    *   *Focused Extraction:* Instructs the LLM to extract *only* relationships relevant to the validated hypothesis to reduce noise.

### B. Verification & Quality Control
1.  **The Judge (Fact-Checker):**
    *   *Algorithm:* Heuristic Scoring `(Domain_Trust + Consensus)`.
    *   *Requirement:* Every edge must have a `confidence` score (0.0-1.0). Trusted domains (`.gov`, `reuters`) boost the score; verified consensus (2+ sources) marks it "Verified."
2.  **The Janitor (Entity Resolution):**
    *   *Requirement:* Must run periodically (Batch Interval: 5 files) to merge duplicates.
    *   *Efficiency:* Uses Hash Sets for O(1) deduplication of evidence snippets.

### C. Reporting & Visualization
1.  **The Analyst (Reporter):**
    *   *Pathfinding:* Uses `Weighted Shortest Path` (Weight = 1/Confidence) to find the most *verified* connection, not just the shortest.
    *   *Feature Story:* Generates a journalistic report citing specific evidence.
    *   *Interactive Map:* Outputs a `pyvis` HTML file with dynamic sizing (Degree Centrality) and search filtering.

## 4. Technical Constraints
*   **Rate Limits:** Must strictly adhere to API limits (e.g., 15 RPM for Gemini Free Tier) using a Thread-Safe Rate Limiter with Exponential Backoff.
*   **Local-First:** Core embedding and graph logic must run locally (NetworkX, SentenceTransformers) to minimize API costs.
*   **Resilience:** Must handle 429/503 errors gracefully without crashing the long-running loop.

## 5. Success Metrics
*   **Autonomy:** The system can run for 5+ cycles without user intervention, finding connections the user didn't explicitly ask for.
*   **Precision:** "Verified" edges have >95% accuracy (human eval).
*   **Efficiency:** Zero redundant downloads. Zero redundant LLM calls for known facts.
