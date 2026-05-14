#!/usr/bin/env python3
"""
similar.py — Detect functionally similar code blocks across files using
k-shingling + Jaccard Similarity with a sliding window fingerprint approach.
"""

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from typing import Iterator


# ---------------------------------------------------------------------------
# Language-aware comment strippers
# ---------------------------------------------------------------------------

# Patterns keyed by file extension group
_BLOCK_COMMENT_PATTERNS = {
    "c_style": re.compile(r"/\*.*?\*/", re.DOTALL),
    "python_triple_dq": re.compile(r'""".*?"""', re.DOTALL),
    "python_triple_sq": re.compile(r"'''.*?'''", re.DOTALL),
}
_LINE_COMMENT_PATTERNS = {
    "hash": re.compile(r"#.*"),
    "slash": re.compile(r"//.*"),
}

EXT_MAP = {
    ".py": ("hash", None),
    ".js": ("slash", "c_style"),
    ".ts": ("slash", "c_style"),
    ".jsx": ("slash", "c_style"),
    ".tsx": ("slash", "c_style"),
    ".go": ("slash", "c_style"),
    ".c": ("slash", "c_style"),
    ".cpp": ("slash", "c_style"),
    ".cc": ("slash", "c_style"),
    ".h": ("slash", "c_style"),
    ".hpp": ("slash", "c_style"),
    ".java": ("slash", "c_style"),
    ".rs": ("slash", "c_style"),
    ".rb": ("hash", None),
    ".sh": ("hash", None),
    ".bash": ("hash", None),
}


def _strip_string_literals(text: str) -> str:
    """Replace string contents with placeholder to avoid false token matches."""
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '"_STR_"', text)
    text = re.sub(r"'(?:[^'\\]|\\.)*'", "'_STR_'", text)
    return text


def _strip_python_docstrings(text: str) -> str:
    text = _BLOCK_COMMENT_PATTERNS["python_triple_dq"].sub("", text)
    text = _BLOCK_COMMENT_PATTERNS["python_triple_sq"].sub("", text)
    return text


def strip_comments(source: str, ext: str) -> str:
    """Strip comments and normalise whitespace; preserve logical tokens."""
    line_key, block_key = EXT_MAP.get(ext, ("hash", None))

    if ext == ".py":
        source = _strip_python_docstrings(source)

    if block_key:
        source = _BLOCK_COMMENT_PATTERNS[block_key].sub("", source)

    lines = []
    for line in source.splitlines():
        line = _LINE_COMMENT_PATTERNS[line_key].sub("", line)
        line = line.strip()
        if line:
            lines.append(line)

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Tokeniser
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"[A-Za-z_]\w*|[0-9]+(?:\.[0-9]+)?|[^\s\w]")


def tokenise(text: str) -> list[str]:
    """Extract logical tokens (identifiers, numbers, operators, punctuation)."""
    return _TOKEN_RE.findall(text)


# ---------------------------------------------------------------------------
# k-Shingling
# ---------------------------------------------------------------------------

def shingle(tokens: list[str], k: int) -> set[tuple[str, ...]]:
    """Return the set of k-shingles (k-grams of tokens)."""
    if len(tokens) < k:
        return set()
    return {tuple(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


# ---------------------------------------------------------------------------
# Jaccard Similarity
# ---------------------------------------------------------------------------

def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


# ---------------------------------------------------------------------------
# Window generation
# ---------------------------------------------------------------------------

def sliding_windows(
    lines: list[str], window_size: int, step: int
) -> Iterator[tuple[int, int, list[str]]]:
    """Yield (start_line_1indexed, end_line_1indexed, window_lines)."""
    n = len(lines)
    for start in range(0, max(1, n - window_size + 1), step):
        end = min(start + window_size, n)
        yield start + 1, end, lines[start:end]


# ---------------------------------------------------------------------------
# File loading & fingerprinting
# ---------------------------------------------------------------------------

def load_file(path: Path) -> tuple[list[str], list[str]]:
    """Return (raw_lines, cleaned_lines) for a file."""
    try:
        source = path.read_text(errors="replace")
    except OSError as exc:
        print(f"[warn] cannot read {path}: {exc}", file=sys.stderr)
        return [], []

    ext = path.suffix.lower()
    cleaned = strip_comments(source, ext)
    raw_lines = source.splitlines()
    clean_lines = cleaned.splitlines()
    return raw_lines, clean_lines


def fingerprint_file(
    path: Path,
    window_size: int,
    step: int,
    shingle_k: int,
) -> list[dict]:
    """
    Return list of window fingerprints:
        {file, start, end, shingles: set, tokens: list, raw_snippet: str}
    """
    raw_lines, clean_lines = load_file(path)
    if not clean_lines:
        return []

    records = []
    for start, end, win_lines in sliding_windows(clean_lines, window_size, step):
        text = " ".join(win_lines)
        tokens = tokenise(text)
        shingles = shingle(tokens, shingle_k)
        if not shingles:
            continue

        # raw snippet: same line range from original file
        raw_start = max(0, start - 1)
        raw_end = min(len(raw_lines), end)
        snippet = "\n".join(raw_lines[raw_start:raw_end])

        records.append(
            {
                "file": str(path),
                "start": start,
                "end": end,
                "shingles": shingles,
                "tokens": tokens,
                "raw_snippet": snippet,
            }
        )
    return records


# ---------------------------------------------------------------------------
# Directory traversal
# ---------------------------------------------------------------------------

SUPPORTED_EXTS = set(EXT_MAP.keys())


def collect_files(root: Path, extensions: set[str]) -> list[Path]:
    paths = []
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in extensions:
            paths.append(p)
    return sorted(paths)


# ---------------------------------------------------------------------------
# Core comparison
# ---------------------------------------------------------------------------

def find_matches(
    all_windows: list[dict],
    threshold: float,
) -> list[dict]:
    """
    Compare every window pair (across different files) and collect matches
    above threshold. Uses nested loop with early-exit heuristic.
    """
    matches = []
    n = len(all_windows)

    for i in range(n):
        a = all_windows[i]
        for j in range(i + 1, n):
            b = all_windows[j]

            # Skip windows from the same file
            if a["file"] == b["file"]:
                continue

            # Fast length filter: if sets differ too much, skip expensive ops
            la, lb = len(a["shingles"]), len(b["shingles"])
            if la == 0 or lb == 0:
                continue
            # Lower bound of Jaccard: max(0, 1 - |la-lb|/min(la,lb)) — rough guard
            if min(la, lb) / max(la, lb) < threshold:
                continue

            score = jaccard(a["shingles"], b["shingles"])
            if score >= threshold:
                # Overlap preview: tokens appearing in both windows
                common_tokens = sorted(
                    {t for t in set(a["tokens"]) & set(b["tokens"]) if t.isidentifier()},
                    key=lambda t: a["tokens"].index(t),
                )
                preview = " ".join(common_tokens[:20])

                matches.append(
                    {
                        "similarity": round(score * 100, 2),
                        "source": {
                            "file": a["file"],
                            "start": a["start"],
                            "end": a["end"],
                        },
                        "target": {
                            "file": b["file"],
                            "start": b["start"],
                            "end": b["end"],
                        },
                        "snippet_preview": preview,
                        "source_snippet": a["raw_snippet"],
                        "target_snippet": b["raw_snippet"],
                    }
                )

    return sorted(matches, key=lambda m: m["similarity"], reverse=True)


# ---------------------------------------------------------------------------
# Output formatters
# ---------------------------------------------------------------------------

def _divider(char: str = "─", width: int = 72) -> str:
    return char * width


def format_text(matches: list[dict], show_snippets: bool) -> str:
    if not matches:
        return "No similar code blocks found above the specified threshold.\n"

    lines = [_divider("═"), f"  CODE SIMILARITY REPORT  ({len(matches)} match(es))", _divider("═")]

    for idx, m in enumerate(matches, 1):
        src, tgt = m["source"], m["target"]
        lines += [
            f"\n[{idx}] {m['similarity']}% Similarity",
            _divider(),
            f"  Source : {src['file']}  (lines {src['start']}–{src['end']})",
            f"  Target : {tgt['file']}  (lines {tgt['start']}–{tgt['end']})",
            f"  Shared : {m['snippet_preview'] or '(no identifiers in common)'}",
        ]
        if show_snippets:
            lines += [
                "\n  -- Source snippet --",
                _indent(m["source_snippet"], "  | "),
                "\n  -- Target snippet --",
                _indent(m["target_snippet"], "  | "),
            ]

    lines.append("\n" + _divider("═"))
    return "\n".join(lines) + "\n"


def _indent(text: str, prefix: str) -> str:
    return "\n".join(prefix + l for l in text.splitlines())


def format_json(matches: list[dict], show_snippets: bool) -> str:
    output = []
    for m in matches:
        entry = {
            "similarity_pct": m["similarity"],
            "source": m["source"],
            "target": m["target"],
            "snippet_preview": m["snippet_preview"],
        }
        if show_snippets:
            entry["source_snippet"] = m["source_snippet"]
            entry["target_snippet"] = m["target_snippet"]
        output.append(entry)
    return json.dumps(output, indent=2)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="similar",
        description="Detect functionally similar code blocks via k-shingling + Jaccard Similarity.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  similar ./src
  similar ./src --threshold 0.7 --window 30 --step 10
  similar ./src --output json --show-snippets
  similar ./src --extensions .py .js
        """,
    )
    p.add_argument("directory", type=Path, help="Root directory to scan")
    p.add_argument(
        "--threshold", "-t",
        type=float, default=0.5,
        metavar="FLOAT",
        help="Minimum Jaccard similarity to report (0–1, default: 0.5)",
    )
    p.add_argument(
        "--window", "-w",
        type=int, default=20,
        metavar="N",
        help="Sliding window size in cleaned lines (default: 20)",
    )
    p.add_argument(
        "--step", "-s",
        type=int, default=10,
        metavar="N",
        help="Step size between windows (default: 10)",
    )
    p.add_argument(
        "--shingle-k", "-k",
        type=int, default=5,
        metavar="N",
        help="k for k-shingling (token n-gram size, default: 5)",
    )
    p.add_argument(
        "--output", "-o",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )
    p.add_argument(
        "--show-snippets",
        action="store_true",
        help="Include raw code snippets in output",
    )
    p.add_argument(
        "--extensions", "-e",
        nargs="+",
        metavar="EXT",
        help="File extensions to scan (default: all supported)",
    )
    p.add_argument(
        "--top", "-n",
        type=int, default=None,
        metavar="N",
        help="Show only top N matches",
    )
    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if not args.directory.is_dir():
        parser.error(f"Not a directory: {args.directory}")

    if not (0.0 < args.threshold <= 1.0):
        parser.error("--threshold must be between 0 (exclusive) and 1 (inclusive)")

    extensions = set(args.extensions) if args.extensions else SUPPORTED_EXTS

    # --- Collect files ---
    files = collect_files(args.directory, extensions)
    if not files:
        print(f"No supported files found in {args.directory}", file=sys.stderr)
        sys.exit(1)

    print(f"[info] Scanning {len(files)} file(s)...", file=sys.stderr)

    # --- Fingerprint ---
    all_windows: list[dict] = []
    for f in files:
        wins = fingerprint_file(f, args.window, args.step, args.shingle_k)
        all_windows.extend(wins)
        print(f"[info]   {f}  →  {len(wins)} window(s)", file=sys.stderr)

    print(
        f"[info] Total windows: {len(all_windows)}  "
        f"Pairs to compare: {len(all_windows) * (len(all_windows) - 1) // 2}",
        file=sys.stderr,
    )

    # --- Compare ---
    matches = find_matches(all_windows, args.threshold)

    if args.top:
        matches = matches[: args.top]

    # --- Output ---
    if args.output == "json":
        print(format_json(matches, args.show_snippets))
    else:
        print(format_text(matches, args.show_snippets))


if __name__ == "__main__":
    main()
