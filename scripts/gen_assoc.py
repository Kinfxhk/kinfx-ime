#!/usr/bin/env python3
"""Build lexicon/hk/kinfx_assoc.dict.yaml: Windows-style association phrases 聯想.

After a single Chinese character is picked, KINFX shows follow-up words whose
first character is the picked one (我 → 們 同 的 …). Windows shows the suffix
only; picking it appends to the already-committed character.

Source words:
  - essay-cantonese.txt (rime-cantonese, CC BY 4.0)
  - essay.txt (rime-essay, LGPL-3.0) — merged at half weight so Cantonese
    spoken words keep page-1 priority while standard Traditional Chinese words
    (e.g. 標籤, 下載, 網頁, 買入) are never buried or dropped
  - jyut6ping3.words.dict.yaml (rime-cantonese, CC BY 4.0) — Cantonese words
    absent from both essays (e.g. 佢哋, 喺度)
  - lexicon/hk/kinfx_assoc_extra.tsv — curated HK/daily/tech/trading supplement

Eligible characters come from schemas/kinfx-quick/kinfx_quick.dict.yaml so
single-letter radicals (火, 十, 女, 廿, 尸, 卜) and HKSCS Cantonese characters
(佢, 喺, 喎) all receive association phrases.

For each first character, keep the top --max words (2–4 chars, by combined
weight) and write their suffix with a code derived from the first character's
code point: hex digits 0–f are mapped to a–p (我 U+6211 → gcbb).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.6.1"
DEFAULT_MAX = 54


def encode_char(ch: str) -> str:
    return "".join(chr(ord("a") + int(d, 16)) for d in format(ord(ch), "x"))


def is_basic_cjk(ch: str) -> bool:
    o = ord(ch)
    return (
        0x3400 <= o <= 0x4DBF
        or 0x4E00 <= o <= 0x9FFF
        or 0xF900 <= o <= 0xFAFF
        or 0x20000 <= o <= 0x3134F
    )


def load_ms_chars(path: Path) -> set[str]:
    """Load 2-letter characters from ms_quick_order.tsv (legacy helper)."""
    out: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        code, _, chars = line.partition("\t")
        if len(code) != 2:
            continue
        for ch in chars.split(" "):
            if ch:
                out.add(ch)
    return out


def load_quick_chars(path: Path) -> set[str]:
    """Load all single CJK characters typable in kinfx_quick.dict.yaml."""
    out: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#") or "\t" not in line:
            continue
        parts = line.split("\t")
        if len(parts) >= 2 and len(parts[0]) == 1 and parts[1].isalpha() and is_basic_cjk(parts[0]):
            out.add(parts[0])
    return out


def load_essay_weights(path: Path) -> dict[str, int]:
    """word -> weight for 2-4 char CJK words from an essay TSV."""
    words: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.rstrip("\r\n").split("\t")
        if len(parts) < 2 or not parts[1].isdigit():
            continue
        word, weight = parts[0], int(parts[1])
        if not (2 <= len(word) <= 4):
            continue
        if not all(is_basic_cjk(ch) for ch in word):
            continue
        words[word] = max(words.get(word, 0), weight)
    return words


def load_jyutping_words(path: Path) -> set[str]:
    """Load 2-4 char CJK words from jyut6ping3.words.dict.yaml."""
    words: set[str] = set()
    in_body = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line == "...":
            in_body = True
            continue
        if not in_body or not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        word = parts[0]
        if 2 <= len(word) <= 4 and all(is_basic_cjk(ch) for ch in word):
            words.add(word)
    return words


def load_assoc_words(path: Path) -> dict[str, list[tuple[str, int]]]:
    """first-char -> [(word, weight)] for 2-4 char CJK words, weight descending."""
    groups: dict[str, dict[str, int]] = defaultdict(dict)
    for word, weight in load_essay_weights(path).items():
        groups[word[0]][word] = max(groups[word[0]].get(word, 0), weight)
    return {k: sorted(v.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0])) for k, v in groups.items()}


def merge_sources(
    allowed_chars: set[str],
    essay_cantonese: dict[str, int],
    essay_rime: dict[str, int] | None = None,
    jyutping_words: set[str] | None = None,
    extras: dict[str, int] | None = None,
) -> dict[str, list[tuple[str, int]]]:
    """Merge open-licensed corpora + curated extras, keeping only typable words."""
    er = essay_rime or {}
    jw = jyutping_words or set()
    ex = extras or {}
    groups: dict[str, dict[str, int]] = defaultdict(dict)
    all_words = set(essay_cantonese.keys()) | set(er.keys()) | jw | set(ex.keys())
    for word in all_words:
        if not all(ch in allowed_chars for ch in word):
            continue
        wt = essay_cantonese.get(word, 0) + (er.get(word, 0) // 2)
        if wt == 0 and word in jw:
            wt = 300 if len(word) == 2 else 150
        if word in ex:
            wt = max(wt, ex[word])
        if wt > 0:
            groups[word[0]][word] = wt
    return {
        head: sorted(items.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0]))
        for head, items in groups.items()
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--essay-cantonese", type=Path, required=True)
    ap.add_argument("--essay-rime", type=Path, default=None)
    ap.add_argument("--jyutping-words", type=Path, default=None)
    ap.add_argument("--extra", type=Path, default=ROOT / "lexicon/hk/kinfx_assoc_extra.tsv")
    ap.add_argument("--quick-dict", type=Path, default=ROOT / "schemas/kinfx-quick/kinfx_quick.dict.yaml")
    ap.add_argument("--ms-order", type=Path, default=None)
    ap.add_argument("--max", type=int, default=DEFAULT_MAX)
    ap.add_argument("--out", type=Path, default=ROOT / "lexicon/hk/kinfx_assoc.dict.yaml")
    args = ap.parse_args()

    if args.ms_order is not None:
        allowed_chars = load_ms_chars(args.ms_order)
    else:
        allowed_chars = load_quick_chars(args.quick_dict)

    ec = load_essay_weights(args.essay_cantonese)
    er = load_essay_weights(args.essay_rime) if args.essay_rime else None
    jw = load_jyutping_words(args.jyutping_words) if args.jyutping_words else None
    ex = load_essay_weights(args.extra) if args.extra and args.extra.exists() else None

    groups = merge_sources(allowed_chars, ec, er, jw, ex)
    rows: list[tuple[str, str, int]] = []
    nchars = 0
    for head, words in sorted(groups.items()):
        nchars += 1
        code = encode_char(head)
        for word, weight in words[: args.max]:
            rows.append((word[1:], code, weight))

    header = (
        "# encoding: utf-8\n"
        "# Generated by scripts/gen_assoc.py — do not hand-edit.\n"
        "# Windows-style association suffixes: text = suffix, code = first char's\n"
        "# code point (hex 0-f → a-p). Source words: essay-cantonese.txt &\n"
        "# jyut6ping3.words.dict.yaml (rime-cantonese, CC BY 4.0), essay.txt\n"
        "# (rime-essay, LGPL-3.0), and kinfx_assoc_extra.tsv. See lexicon/NOTICE.\n"
        f"# Chars: {nchars}; rows: {len(rows)}.\n"
        "\n"
        "---\n"
        f'name: kinfx_assoc\nversion: "{VERSION}"\nsort: by_weight\n'
        "use_preset_vocabulary: false\n"
        "columns:\n  - text\n  - code\n  - weight\n...\n\n"
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(header)
        for text, code, weight in rows:
            fh.write(f"{text}\t{code}\t{weight}\n")
    print(f"wrote {args.out}: {nchars} chars, {len(rows)} suffixes (max {args.max}/char)")


if __name__ == "__main__":
    main()
