# Deep Find Connections: Example Walkthrough

This guide explains the system's logic by walking through a real investigation: **"How is Elon Musk connected to Dogecoin?"**

---

## 1. The Setup
You run `uv run main.py` and select **"Start Detective Board (V4 Agent Loop)"**.
You choose **"Target Specific Connection (Manual)"**.

*   **Input Entity A:** `Elon Musk`
*   **Input Entity B:** `Dogecoin`
*   **Hunch:** `Crypto market manipulation`

---

## 2. The Brain (Theorist Agent)
**What happens:** The AI doesn't just search for "Musk Dogecoin". It thinks like a detective.

*   **Logic:** It uses an LLM to "Refine" your hunch into a factual statement.
*   **Refinement:**
    *   *Input:* "Crypto market manipulation"
    *   *Output (Hypothesis 1):* "Elon Musk uses social media platforms to artificially influence the price of Dogecoin."
*   **Dual-Vector Logic:** It knows LLMs can be too specific, so it *also* creates a "dumb" keyword search.
    *   *Output (Hypothesis 2):* "Elon Musk Dogecoin Crypto market manipulation"

**Why this matters:** Searching for the *hypothesis* yields news articles ("Musk Sued for Manipulation"). Searching for *keywords* yields Reddit threads and forums. You get both.

---

## 3. The Skeptic (Gatekeeper Agent)
**What happens:** Before spending time/money reading 50 articles, the system checks if the theory is even plausible.

*   **Action:** It runs a fast Google Search (Serper) for Hypothesis 1.
*   **Result:** It finds snippet: *"Investors sue Musk for insider trading of Dogecoin..."*
*   **Logic:** The LLM reads the snippet.
    *   *Prompt:* "Does this text support the theory that Musk influences Dogecoin?"
    *   *Answer:* **VALID**.
*   **Outcome:** The gate opens. The system proceeds to the "Hunter". If it had found nothing, it would have skipped to Hypothesis 2.

---

## 4. The Hand (Hunter Agent)
**What happens:** Now the heavy lifting begins.

*   **Action:** It downloads the full text of the top 5 articles found by the Gatekeeper.
*   **Focused Extraction Logic:** It doesn't just "summarize". It sends the text to the LLM with a *Lens*.
    *   *Lens:* "Extract ONLY facts related to **Musk influencing Dogecoin**."
*   **Result:** It ignores the part of the article about Musk's rockets or battery factories. It captures:
    *   *Fact:* "Musk changed Twitter logo to Doge."
    *   *Fact:* "Dogecoin price rose 30% after tweet."

---

## 5. The Judge (Verification Logic)
**What happens:** As facts are added, they are scored.

*   **Fact:** "Musk owns Dogecoin."
*   **Source:** `random-crypto-blog.com`
*   **Logic:**
    *   *Domain Check:* Is it in the "Trusted Set" (Reuters, BBC)? **No.**
    *   *Score:* 0.3 (Low Confidence).
*   **New Fact:** "Musk owns Dogecoin." (Same fact, new source)
    *   *Source:* `bbc.com`
    *   *Logic:* Trusted Domain? **Yes.**
    *   *Consensus:* We now have 2 independent sources.
    *   *New Score:* **0.95 (Verified)**.

---

## 6. The Janitor (Cleanup Logic)
**What happens:** The graph is messy. We have nodes for "Elon", "Musk", "Elon R. Musk".

*   **Logic:** Vector Embeddings.
    *   The system converts words to numbers (vectors).
    *   "Elon Musk" and "Elon Reeve Musk" have vectors that point in almost the same direction (Cosine Similarity > 0.95).
*   **Action:** It merges them into one node: **Elon Musk**. All connections are preserved.

---

## 7. The Analyst (Report)
**What happens:** You ask for a "Feature Story".

*   **Logic:** Weighted Shortest Path.
    *   The system looks for a path from Musk to Dogecoin.
    *   It prefers **Green edges** (Verified, Score 0.9) over **Gray edges** (Rumor, Score 0.3).
*   **Result:** It ignores the rumor that "Musk created Dogecoin" (Low score) and focuses on "Musk promoted Dogecoin" (High score).
*   **Output:** A factual, cited report explaining exactly how the connection works.
