# similar.py — Code Similarity Detector

Detect functionally similar code blocks across a directory of source files using **k-shingling** and **Jaccard Similarity** with a sliding window fingerprint approach.

Supports Python, JavaScript/TypeScript, Go, C/C++, Java, Rust, Ruby, and Shell.

---

## How It Works

```
Directory scan
    ↓
Per-file: strip_comments() → tokenise() → sliding_windows()
    ↓
Each window → shingle(tokens, k=5)   [k-shingling]
    ↓
All windows × all windows (cross-file pairs only)
    ↓  fast size-ratio guard  →  skip if min/max < threshold
    ↓  jaccard(A, B) = |A ∩ B| / |A ∪ B|
    ↓  keep matches ≥ threshold
    ↓
Sort by similarity desc → output as text or JSON
```

### Jaccard Similarity

```
J(A, B) = |A ∩ B| / |A ∪ B|
```

Where **A** and **B** are sets of k-shingles (token n-grams) extracted from each sliding window.

### Stages

| Stage | What happens |
|---|---|
| **Comment stripping** | Language-aware removal: `#` for Python/Ruby/Shell; `//` and `/* */` for C/Go/JS/Java/Rust. Python docstrings also stripped. |
| **Tokenisation** | Regex extracts identifiers, numbers, and operators — preserving logical structure, discarding whitespace. |
| **Sliding windows** | Configurable window size (default 20 cleaned lines) advances by step (default 10), producing overlapping fingerprint regions. |
| **k-Shingling** | Each window becomes a set of k-token n-grams (default k=5). Captures local structural patterns. |
| **Jaccard comparison** | Every cross-file window pair is scored. A size-ratio early-exit guard (`min/max < threshold`) prunes obvious mismatches before the set intersection. |
| **Output** | Matches sorted by similarity descending, formatted as human-readable text or JSON. |

---

## Requirements

- Python 3.10+
- No third-party dependencies — pure stdlib (`re`, `json`, `argparse`, `pathlib`)

---

## Usage

```bash
python3 similar.py <directory> [options]
```

### Options

| Flag | Default | Description |
|---|---|---|
| `--threshold`, `-t` | `0.5` | Minimum Jaccard similarity to report (0–1) |
| `--window`, `-w` | `20` | Sliding window size in cleaned lines |
| `--step`, `-s` | `10` | Step size between windows |
| `--shingle-k`, `-k` | `5` | Token n-gram size for shingling |
| `--output`, `-o` | `text` | Output format: `text` or `json` |
| `--show-snippets` | off | Include raw code snippets in output |
| `--extensions`, `-e` | all | Filter by file extensions (e.g. `.py .js .go`) |
| `--top`, `-n` | all | Show only top N matches |

### Examples

```bash
# Basic scan with default settings
python3 similar.py ./src

# Higher threshold, wider windows, JSON output
python3 similar.py ./src --threshold 0.7 --window 30 --step 10 --output json

# Python and JS only, show raw snippets, top 5
python3 similar.py ./src --extensions .py .js --show-snippets --top 5

# Tune for small files (tighter windows, lower k)
python3 similar.py ./src --window 10 --step 5 --shingle-k 3 --threshold 0.4
```

---

## Output

### Text (default)

```
════════════════════════════════════════════════════════════════════════
  CODE SIMILARITY REPORT  (7 match(es))
════════════════════════════════════════════════════════════════════════

[1] 75.94% Similarity
────────────────────────────────────────────────────────────────────────
  Source : samples/auth_v1.py  (lines 1–20)
  Target : samples/auth_v2.py  (lines 1–20)
  Shared : import hashlib hmac time SECRET_KEY def hash_password password
           str salt combined return sha256 encode hexdigest verify_password
```

With `--show-snippets`:

```
  -- Source snippet --
  | import hashlib
  | import hmac
  | def hash_password(password: str, salt: str) -> str:
  |     combined = password + salt
  |     return hashlib.sha256(combined.encode()).hexdigest()

  -- Target snippet --
  | import hashlib
  | import hmac
  | def hash_password(password: str, salt: str) -> str:
  |     combined = password + salt
  |     return hashlib.sha256(combined.encode()).hexdigest()
```

### JSON (`--output json`)

```json
[
  {
    "similarity_pct": 75.94,
    "source": {
      "file": "samples/auth_v1.py",
      "start": 1,
      "end": 20
    },
    "target": {
      "file": "samples/auth_v2.py",
      "start": 1,
      "end": 20
    },
    "snippet_preview": "import hashlib hmac time SECRET_KEY def hash_password ..."
  }
]
```

With `--show-snippets`, each entry also contains `source_snippet` and `target_snippet` string fields.

---

## Supported Languages

| Extension | Comment style stripped |
|---|---|
| `.py` | `#` line comments, `"""` / `'''` docstrings |
| `.js` `.ts` `.jsx` `.tsx` | `//` line, `/* */` block |
| `.go` | `//` line, `/* */` block |
| `.c` `.cpp` `.cc` `.h` `.hpp` | `//` line, `/* */` block |
| `.java` | `//` line, `/* */` block |
| `.rs` | `//` line, `/* */` block |
| `.rb` | `#` line comments |
| `.sh` `.bash` | `#` line comments |

---

## Design Decisions

### Why k-shingling over line diffing?

Line diffing is edit-distance-sensitive — renaming a variable breaks the match. k-shingling on tokens is rename-tolerant at the structural level: `for i in range(n)` and `for idx in range(size)` share many shingles once tokenised.

### Why sliding windows instead of whole-file comparison?

Whole-file comparison misses cases where one function was copy-pasted into a larger file. Windows localise the match to specific line ranges and report exact positions.

### Why the size-ratio early-exit guard?

Before computing the full set intersection (O(min(|A|,|B|))), a cheap integer division check eliminates pairs where `min(|A|,|B|) / max(|A|,|B|) < threshold`. This is a valid lower bound because Jaccard cannot exceed that ratio. Significantly reduces work on large codebases.

### Tuning guide

| Goal | Adjustment |
|---|---|
| Find near-exact copies | `--threshold 0.8+`, `--shingle-k 7` |
| Find structural clones (renamed vars) | `--threshold 0.5`, `--shingle-k 4` |
| Small files / functions | `--window 10 --step 5` |
| Large files / classes | `--window 40 --step 20` |
| Speed up large repos | `--step` = `--window` (no overlap), higher `--threshold` |

---

## Project Structure

```
jaccard-similarity/
├── similar.py          # main CLI tool
└── samples/            # example files for testing
    ├── auth_v1.py
    ├── auth_v2.py
    ├── utils.js
    ├── sorting.go
    └── sorting_alt.go
```
