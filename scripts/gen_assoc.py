#!/usr/bin/env python3
"""Build lexicon/hk/kinfx_assoc.dict.yaml: Windows-style association phrases 聯想.

After a single Chinese character is picked, KINFX shows follow-up words whose
first character is the picked one (我 → 們 同 的 …). Windows shows the suffix
only; picking it appends to the already-committed character.

Source words:
  - essay-cantonese.txt (rime-cantonese, CC BY 4.0) or --base-assoc baseline
  - essay.txt (rime-essay, LGPL-3.0) — merged at half weight so Cantonese
    spoken words keep page-1 priority while standard Traditional Chinese words
    (e.g. 標籤, 下載, 網頁, 買入) are never buried or dropped
  - jyut6ping3.words.dict.yaml (rime-cantonese, CC BY 4.0)
  - kinfx_hk_words.dict.yaml & kinfx_hk_idioms.dict.yaml (optional HK supplement)
  - lexicon/hk/kinfx_assoc_extra.tsv — curated HK/daily/tech/trading supplement

Also applies:
  - Reviewed HK glyph variant aliasing (為↔爲, 眾↔衆, 啟↔啓, 群↔羣, 裡↔裏,
    温↔溫, 枱↔檯, 恒↔恆, 滙↔匯) so HK forms never return empty or sparse menus
  - Fiction / web-novel / rare transliteration demotion so names like 小貞, 俾斯麥,
    若凝見, 金玉麟 never pollute page 1–2

For each first character, keep the top --max words (2–4 chars, by combined
weight) and write their suffix with a code derived from the first character's
code point: hex digits 0–f are mapped to a–p (我 U+6211 → gcbb).
"""
from __future__ import annotations

import argparse
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.6.2"
DEFAULT_MAX = 54

# Reviewed HK / orthodox glyph pairs (hk_form, variant_twins).
# Mirror phrases across pairs so HK head chars (e.g. 為, 眾, 啟, 裡, 温, 枱)
# inherit full frequency-weighted associations, and normalize internal variants
# in suffixes to the preferred HK form.
HK_VARIANT_GROUPS: tuple[tuple[str, str], ...] = (
    ("為", "爲"),
    ("眾", "衆"),
    ("啟", "啓"),
    ("群", "羣"),
    ("裡", "裏"),
    ("温", "溫"),
    ("枱", "檯"),
    ("恒", "恆"),
    ("滙", "匯"),
)

HK_TO_VARIANT = {hk: var for hk, var in HK_VARIANT_GROUPS}
VARIANT_TO_HK = {var: hk for hk, var in HK_VARIANT_GROUPS}

# Also mirror spoken-Cantonese 畀 -> 俾 collocations at slightly lower weight when
# 俾 lacks everyday phrases (keep genuine 俾/畀 extras above them).
MIRROR_HEAD_FALLBACK: dict[str, tuple[str, float]] = {
    "俾": ("畀", 0.9),
}

# Known corpus noise: web-novel/fiction character names and rare transliterations.
NOISE_WORDS: frozenset[str] = frozenset(
    {
        "小貞",
        "小熙",
        "小柔",
        "小倩",
        "小敏",
        "王胤瀅",
        "周景臻",
        "張家琪",
        "張俊謙",
        "陳志豪",
        "李志強",
        "金玉麟",
        "若凝見",
        "若凝",
        "俾斯麥",
        "俾路支",
        "俾路支省",
        "俾格米",
        "畀小貞",
        "俾小貞",
        "俾若凝見",
        "俾金玉麟",
        "俾晝作夜",
        "俾夜作晝",
        "俾倪",
    }
)

NOISE_SUFFIXES: frozenset[str] = frozenset(
    {
        "斯麥",
        "路支",
        "路支省",
        "格米",
        "若凝見",
        "金玉麟",
        "王胤瀅",
        "周景臻",
        "張家琪",
        "張俊謙",
        "小貞",
    }
)


def encode_char(ch: str) -> str:
    return "".join(chr(ord("a") + int(d, 16)) for d in format(ord(ch), "x"))


def decode_code(code: str) -> str:
    # One a-p letter per hex digit, with no padding. A 'q' would expand to "10".
    if not re.fullmatch(r"a|[b-p][a-p]{0,5}", code):
        raise ValueError(f"invalid association code: {code!r}")
    return chr(int("".join(format(ord(c) - ord("a"), "x") for c in code), 16))


def is_basic_cjk(ch: str) -> bool:
    o = ord(ch)
    return (
        0x3400 <= o <= 0x4DBF
        or 0x4E00 <= o <= 0x9FFF
        or 0xF900 <= o <= 0xFAFF
        or 0x20000 <= o <= 0x3134F
    )


def normalize_hk_word(word: str) -> str:
    return "".join(VARIANT_TO_HK.get(ch, ch) for ch in word)


def is_noise_word(word: str) -> bool:
    if word in NOISE_WORDS:
        return True
    if word[1:] in NOISE_SUFFIXES:
        return True
    return False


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


def load_dict_yaml_weights(path: Path) -> dict[str, int]:
    """Load word -> weight (2-4 char CJK words) from a Rime .dict.yaml file."""
    words: dict[str, int] = {}
    in_body = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line == "...":
            in_body = True
            continue
        if not in_body or not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 3 or not parts[2].isdigit():
            continue
        word, weight = parts[0], int(parts[2])
        if 2 <= len(word) <= 4 and all(is_basic_cjk(ch) for ch in word):
            words[word] = max(words.get(word, 0), weight)
    return words


def load_base_assoc_weights(path: Path) -> dict[str, int]:
    """Reconstruct head+suffix -> weight from an existing kinfx_assoc.dict.yaml."""
    words: dict[str, int] = {}
    in_body = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line == "...":
            in_body = True
            continue
        if not in_body or not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) != 3 or not parts[2].isdigit():
            continue
        suffix, code, wt_s = parts
        try:
            head = decode_code(code)
        except ValueError:
            continue
        word = head + suffix
        if 2 <= len(word) <= 4 and all(is_basic_cjk(ch) for ch in word):
            words[word] = max(words.get(word, 0), int(wt_s))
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
    hk_supplement: dict[str, int] | None = None,
    apply_hk_variants: bool = False,
) -> dict[str, list[tuple[str, int]]]:
    """Merge open-licensed corpora + curated extras, keeping only typable words."""
    er = essay_rime or {}
    jw = jyutping_words or set()
    ex = extras or {}
    hk = hk_supplement or {}
    groups: dict[str, dict[str, int]] = defaultdict(dict)
    all_words = set(essay_cantonese.keys()) | set(er.keys()) | jw | set(ex.keys()) | set(hk.keys())

    def put_word(word: str, wt: int) -> None:
        if wt <= 0 or not (2 <= len(word) <= 4):
            return
        if is_noise_word(word):
            return
        if not all(ch in allowed_chars for ch in word):
            return
        prev = groups[word[0]].get(word, 0)
        if wt > prev:
            groups[word[0]][word] = wt

    for word in all_words:
        wt = essay_cantonese.get(word, 0) + (er.get(word, 0) // 2)
        if word in hk:
            wt = max(wt, hk[word])
        if wt == 0 and word in jw:
            wt = 300 if len(word) == 2 else 150
        if word in ex:
            wt = max(wt, ex[word])
        if wt <= 0:
            continue
        if is_noise_word(word):
            continue

        if all(ch in allowed_chars for ch in word):
            put_word(word, wt)

        if apply_hk_variants:
            norm = normalize_hk_word(word)
            if norm != word and all(ch in allowed_chars for ch in norm):
                put_word(norm, wt)
            head = word[0]
            # Mirror HK head -> variant twin too when both are typable so neither breaks.
            if head in HK_TO_VARIANT and HK_TO_VARIANT[head] in allowed_chars:
                alt = HK_TO_VARIANT[head] + word[1:]
                put_word(alt, int(wt * 0.9))

    if apply_hk_variants:
        for dst_head, (src_head, factor) in MIRROR_HEAD_FALLBACK.items():
            if dst_head not in allowed_chars or src_head not in groups:
                continue
            for word, wt in list(groups[src_head].items()):
                mirrored = dst_head + word[1:]
                put_word(mirrored, int(wt * factor))

    return {
        head: sorted(items.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0]))
        for head, items in groups.items()
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--essay-cantonese", type=Path, default=None)
    ap.add_argument("--base-assoc", type=Path, default=None)
    ap.add_argument("--essay-rime", type=Path, default=None)
    ap.add_argument("--jyutping-words", type=Path, default=None)
    ap.add_argument("--hk-words", type=Path, default=None)
    ap.add_argument("--hk-idioms", type=Path, default=None)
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

    if args.essay_cantonese is not None:
        ec = load_essay_weights(args.essay_cantonese)
    else:
        base_path = args.base_assoc or (ROOT / "lexicon/hk/kinfx_assoc.dict.yaml")
        ec = load_base_assoc_weights(base_path)

    er = load_essay_weights(args.essay_rime) if args.essay_rime else None
    jw = load_jyutping_words(args.jyutping_words) if args.jyutping_words else None
    ex = load_essay_weights(args.extra) if args.extra and args.extra.exists() else None
    hk: dict[str, int] = {}
    if args.hk_words and args.hk_words.exists():
        for w, wt in load_dict_yaml_weights(args.hk_words).items():
            hk[w] = max(hk.get(w, 0), wt)
    if args.hk_idioms and args.hk_idioms.exists():
        for w, wt in load_dict_yaml_weights(args.hk_idioms).items():
            hk[w] = max(hk.get(w, 0), wt)

    groups = merge_sources(
        allowed_chars,
        ec,
        er,
        jw,
        ex,
        hk_supplement=hk or None,
        apply_hk_variants=True,
    )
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
