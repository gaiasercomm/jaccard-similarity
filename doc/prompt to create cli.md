To get a precise tool from an AI agent, you need to define the **tokenization strategy** (how it reads code) and the **comparison logic** (how it maps similarities back to line numbers).

Since Jaccard Similarity usually operates on "sets," you need to tell the agent to use a **Sliding Window** approach. This allows the tool to find similar blocks *inside* files, rather than just saying "File A is like File B."

---

### The "Expert" Prompt

> **System Role:** You are a Senior Tooling Engineer specializing in static code analysis.
> **Task:** Create a Python-based CLI tool that identifies functionally similar code blocks across a directory of files (supporting multiple languages like Python, JS, Go, C++) using Jaccard Similarity which implements k-shingling.
> **Technical Requirements:**
> 1. **Preprocessing:** The script must strip comments and whitespace but preserve logical tokens (keywords, variable names, functions).
> 2. **Sliding Window Analysis:** Instead of comparing whole files, implement a sliding window (e.g., 20 lines per window) to generate "fingerprints" for specific code blocks.
> 3. **Comparison Engine:** Use Jaccard Similarity (
> $$J(A, B) = \frac{|A \cap B|}{|A \cup B|}$$
> 
> 
> ) to compare every window in every file against all others.
> 4. **Scalability:** Since I have multiple files, ensure it uses nested loops efficiently.
> 5. **Precision Output:** The output must be a clean report (or JSON) formatted as follows:
> * **Match Percentage:** (e.g., 85% Similarity)
> * **Target Block:** Filename, Start Line, End Line
> * **Source Block:** Filename, Start Line, End Line
> * **Snippet Preview:** A brief preview of the overlapping logic.
> 
> 
> 
> 
> **Constraints:** Do not use heavy vector databases. Stick to standard libraries (like `re`, `collections`, `itertools`) or lightweight math libraries like `numpy`.

---

### Why this prompt works

* **Sliding Window:** By asking for a "window," you ensure the agent doesn't just give you a file-to-file comparison. It will break `FileA.py` into chunks and compare those chunks to `FileB.py`. This is how you find a specific duplicated function buried in a 2,000-byte file.
* **Tokenization:** Specifying "strip comments" ensures that two functions aren't marked as "different" just because one has a comment and the other doesn't.
* **Language Agnostic:** By focusing on regex-based tokenization (`\w+`), the tool will work on almost any C-style, Pythonic, or web-based language.

### Expected Logic the Agent should generate:

The agent should provide a script that looks roughly like this:

1. **A "Shingling" Function:** Converts a block of code into a set of unique n-grams or tokens.
2. **A Comparison Loop:** Iterates through `File[i]` and `File[j]`.
3. **A Threshold Filter:** Only reports matches where the Jaccard score is > 0.7 (or a user-defined limit).

### Pro-Tip for using the resulting code:

If the agent's code is too "fuzzy," ask it to **"implement k-shingling."** This means instead of comparing individual words, it compares sequences of 3-5 words. This significantly reduces "false positives" (like two files being flagged just because they both use a lot of `if/else` statements).

---
Final prompt:
You are a Senior Tooling Engineer specializing in static code analysis.
  your task is to Create a Python-based CLI tool that identifies functionally similar code blocks across a directory of files (supporting
  multiple languages like Python, JS, Go, C++) using Jaccard Similarity which implements k-shingling. The script must strip comments and
  whitespace but preserve logical tokens (keywords, variable names, functions). Instead of comparing whole files, implement a sliding window
  (e.g., 20 lines per window) to generate "fingerprints" for specific code blocks. Use Jaccard Similarity (J(A, B) = \frac{|A \cap B|}{|A \cup
  B|}) to compare every window in every file against all others.
  Since I have multiple files, ensure it uses nested loops efficiently.The output must be a clean report (or JSON) formatted as follows:
  Match Percentage (e.g., 85% Similarity), Target Block (Filename, Start Line, End Line), Source Block (Filename, Start Line, End Line) and
  Snippet Preview (A brief preview of the overlapping logic).
  Constraints: Do not use heavy vector databases. Stick to standard libraries (like `re`, `collections`, `itertools`) or lightweight math
  libraries like `numpy`.