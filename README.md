# 🕵️ DeepLink: Agentic Knowledge Discovery & Intelligence System

> **The Autonomous AI Detective: Uncovering hidden, evidence-backed correlations between entities.**

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Architecture](https://img.shields.io/badge/Architecture-LangGraph%20V4-purple)
![Database](https://img.shields.io/badge/GraphDB-Neo4j%20%7C%20NetworkX-green)
![License](https://img.shields.io/badge/License-MIT-grey)

**DeepLink** is an advanced autonomous investigative engine. Unlike standard search tools, it operates as a **Multi-Agent System**, utilizing a team of specialized AI agents to brainstorm theories, validate hunches, hunt for evidence, and build a verified Knowledge Graph to reveal non-obvious geopolitical and corporate networks.

---

## 📸 The "Deep Map" Visualization

*Every investigation generates an interactive, force-directed Knowledge Graph (`.html`), allowing you to explore connections dynamically.*

*(Placeholder for Screenshot: Imagine a graph connecting 'Elon Musk' -> 'Andreessen Horowitz' -> 'Crypto Markets' -> 'Dogecoin')*

---

## 🚀 Key Capabilities (V4)

### 🧠 The Agentic Core ("The Detective Board")
The system is driven by a recursive **LangGraph State Machine** that mimics a real investigation lifecycle using five distinct agents:

1.  **👁️ The Observer (Gap Detection):** Scans the graph for "Structural Holes" (disconnected clusters) and autonomously sets investigation targets using Betweenness Centrality.
2.  **💡 The Theorist (Reasoning):** Uses Chain-of-Thought prompting to brainstorm precise, falsifiable hypotheses (e.g., *"Does entity A fund entity B?"*) and dual-vector search queries.
3.  **🛡️ The Gatekeeper (Validation):** A cost-efficient "Skeptic" that performs quick checks (via **Serper/Tavily**) to validate theories before expensive resources are committed.
4.  **🏹 The Hunter (Execution):** The "Deep Diver." Downloads full documents, extracts schema-aware relationships, and deduplicates evidence using **Crawl4AI / Trafilatura**.
5.  **🧹 The Janitor (Maintenance):** A rigorous **4-Pass Entity Resolution** engine that merges duplicates (e.g., "Trump" == "President Donald Trump") using Token Overlap and Vector Embeddings (`e5-large-v2`).

### 🌐 Diverse Intelligence Sources
*   **Google Search (Serper.dev):** High-speed, broad coverage.
*   **GDELT Project:** Global event database.
*   **Brave Search:** Privacy-focused web indexing.
*   **Wikipedia:** Contextual grounding.

### 🏛️ Enterprise-Grade Graph Database
*   **Neo4j Integration:** Native support for loading graphs into **Neo4j** for advanced Cypher queries and visualization.
*   **NetworkX (Local):** Fast, file-based graph storage (`.gexf`) for portability.

---

## 🏗️ System Architecture

```mermaid
graph TD
    subgraph "Agentic Loop (The Detective Board)"
        Observer[👁️ Observer Agent] -->|Target| Theorist[💡 Theorist Agent]
        Theorist -->|Hypothesis| Gatekeeper[🛡️ Gatekeeper Agent]
        Gatekeeper -->|Valid?| Hunter[🏹 Hunter Agent]
        Gatekeeper -->|Invalid?| Theorist
        Hunter -->|Evidence| GraphDB[(Knowledge Graph)]
    end

    subgraph "Quality Control Agents"
        GraphDB -->|Raw Nodes| Janitor[🧹 Janitor Agent]
        Janitor -->|Merged Entities| Judge[⚖️ Judge Agent]
        Judge -->|Confidence Score| GraphDB
    end

    subgraph "Analysis & Output"
        GraphDB -->|Pathfinding| Analyst[🧠 Analyst Agent]
        Analyst -->|Interactive Map| HTML[Deep Map.html]
        Analyst -->|Investigative Report| Report[Feature Story.md]
        GraphDB -->|Sync| Neo4j[Neo4j Database]
    end
```

---

## ⚡ Quick Start

This project uses `uv` for lightning-fast dependency management.

### 1. Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/DeepLink_akdis.git
cd DeepLink_akdis

# Install dependencies
uv sync
```

### 2. Configuration

Create a `.env` file with your API keys:

```bash
cp .env.example .env
```

**Required Keys:**
*   `GOOGLE_API_KEY` (Gemini 2.0 Flash) - *The Brain*
*   `SERPER_API_KEY` (or `BRAVE_API_KEY`) - *The Eyes*

### 3. Run an Investigation

```bash
uv run main.py
```

### 4. (Optional) Run Neo4j
To use the advanced graph database:
```bash
docker run --name neo4j-investigation -p 7474:7474 -p 7687:7687 -d --env NEO4J_AUTH=neo4j/password123 neo4j:latest
uv run python Neo4j_test/load_gexf_to_neo4j.py
```

---

## 🎮 Execution Menu Guide

The `main.py` interface offers powerful tools:

### 1. Start Detective Board (V4 Agent Loop)
**The Core Engine.**
*   **Manual Mode:** You act as the Lead Detective. You say "Check Musk and Dogecoin for manipulation," and the agents execute that specific mission.
*   **Auto-Pilot:** The Observer finds gaps automatically. ("We know X and Y are important, but how do they connect? Investigating...")

### 2. New Investigation (Search & Extract)
**The Data Hoover.**
*   Best for starting from scratch. It generates a massive search plan (15+ queries), downloads everything, and builds a base graph.

### 3. Reprocess Existing Data
**The Refiner.**
*   If you change the code or want to apply the new **4-Pass Janitor** to old data, run this. It rebuilds the graph from your raw text files without spending API credits on search.

### 4. Visualize Graph
**The Map.**
*   Generates `deep_map.html`. Features dynamic node sizing (bigger = more important), physics controls, and full-text search.

---

## 📂 Example Case Study: Trump ↔ Greenland

**User Hunch:** *"mining company"*

**System Execution:**
1.  **Theorist:** Refines hunch to *"Trump administration officials are seeking rare earth mineral rights in Greenland."*
2.  **Gatekeeper:** Finds news about "KoBold Metals" and "Tanbreez Mining". **VALID.**
3.  **Hunter:** Downloads 20+ articles. Extracts:
    *   `Trump` --(proposed buying)--> `Greenland`
    *   `Greenland` --(rich in)--> `Rare Earths`
    *   `China` --(dominates)--> `Rare Earth Market`
    *   `US State Dept` --(funded)--> `Aerial Survey of Greenland`
4.  **Janitor:** Merges "President Donald Trump" -> "Donald Trump".
5.  **Analyst:** Writes a feature story explaining the geopolitical strategy to counter China.

---

## 🗺️ Roadmap

*   [x] **V4 Architecture:** Full LangGraph state machine.
*   [x] **Neo4j Support:** Native graph database integration.
*   [x] **Entity Resolution:** 4-Pass Deterministic Clustering.
*   [ ] **V5:** "Schema-Aware Extraction" (Pre-fetching nodes to prevent duplicates).
*   [ ] **MCP Server:** Expose graph to Claude Desktop.

---

## 📄 License

[MIT](LICENSE)