#!/usr/bin/env python3
"""Generate kinfx_quick.dict.yaml in Microsoft Quick (速成) order.

Order source: schemas/kinfx-quick/ms_quick_order.tsv, the full candidate list
of every code as Windows 11 Pro shows it (captured with tools/mscapture).
Each code's rows are written in that order and the dict uses `sort: original`,
so librime shows the Windows sequence on every page. The zx symbol menu
places common HK punctuation before the captured symbols.

Coverage: characters that Windows does not list on a code but Cangjie 5 /
the rime-quick supplement do (HK glyphs such as 㗎, 𠻹 and Ext-A/B forms) are
appended after the Windows list in HK frequency order. Windows never shows
them, so they cannot move a Windows slot.

Weights are informational (phrase encoding picks each character's best code):
the essay frequency, so 我 keeps hi as its main code and 網 keeps vv.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DENYLIST = frozenset({"丂", "丄", "丅", "丆", "丏", "丒", "丗"})
VERSION = "0.4.1"


def load_weights(path: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) < 2 or len(parts[0]) != 1:
            continue
        try:
            w = int(float(parts[1]))
        except ValueError:
            continue
        if w > out.get(parts[0], 0):
            out[parts[0]] = w
    return out


def combined_weight(ch: str, essay: dict[str, int], canto: dict[str, int]) -> int:
    return essay.get(ch, 0) + canto.get(ch, 0) * 5


def is_cjk(ch: str) -> bool:
    o = ord(ch)
    return (
        0x3400 <= o <= 0x4DBF  # Ext-A
        or 0x4E00 <= o <= 0x9FFF
        or 0xF900 <= o <= 0xFAFF
        or 0x20000 <= o <= 0x3134F  # Ext-B..G (HKSCS lives in B)
    )


def is_simplified_only(ch: str, trad_ok: set[str]) -> bool:
    return ch not in trad_ok


def load_ms_order(path: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        code, _, chars = line.partition("\t")
        seen: set[str] = set()
        row: list[str] = []
        for ch in chars.split(" "):
            if ch and ch not in seen:
                seen.add(ch)
                row.append(ch)
        out[code] = row
    return out


def load_cangjie(path: Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8")
    body = text.split("\n...", 1)[1] if "\n..." in text else text
    out: list[tuple[str, str]] = []
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 2 or len(parts[0]) != 1:
            continue
        base = parts[1].split("'")[0]
        if not re.fullmatch(r"[a-z]+", base) or base.startswith("z"):
            continue
        q = base if len(base) == 1 else base[0] + base[-1]
        out.append((parts[0], q))
    return out


def build_rows(
    ms: dict[str, list[str]],
    cangjie: list[tuple[str, str]],
    essay: dict[str, int],
    canto: dict[str, int],
    extra_min_weight: int = 1,
) -> tuple[list[tuple[str, str, int]], dict[str, int]]:
    """Rows in final order: per code, Windows list then frequency-ordered extras."""
    ms_chars = {ch for row in ms.values() for ch in row}
    extras: dict[str, dict[str, int]] = {}
    for ch, code in cangjie:
        if ch in DENYLIST or not is_cjk(ch):
            continue
        if ch in ms.get(code, ()):
            continue
        w = combined_weight(ch, essay, canto)
        # Glyphs Windows lists somewhere are real; for unseen glyphs require
        # some HK/essay usage so that unencoded Extension noise stays out.
        if ch not in ms_chars and w < extra_min_weight:
            continue
        slot = extras.setdefault(code, {})
        slot[ch] = max(slot.get(ch, 0), w)
    stats = {"ms": 0, "extra": 0}
    real = set(cangjie)
    rows: list[tuple[str, str, int]] = []
    codes = sorted(set(ms) | set(extras))
    for code in codes:
        # Windows lists are kept verbatim (even rare components such as 丂),
        # so every slot matches 微軟速成. DENYLIST only filters the HK tail.
        # A glyph Windows shows on a code Cangjie does not give it (網 on vd)
        # gets weight 0, so phrase encoding still picks its real code (vv).
        for ch in ms.get(code, []):
            w = combined_weight(ch, essay, canto) if (ch, code) in real or not real else 0
            rows.append((ch, code, w))
            stats["ms"] += 1
        tail = sorted(extras.get(code, {}).items(), key=lambda kv: (-kv[1], kv[0]))
        for ch, w in tail:
            rows.append((ch, code, w))
            stats["extra"] += 1
    return rows, stats


# Cangjie 3/5 alternate Quick codes. Appended after each code's Windows rows
# at weight 0 so phrase encoding keeps the primary code and page 1 never moves.
VARIANT_CODES: list[tuple[str, str]] = [
    ("青", "qm"),
    ("清", "em"),
    ("情", "pm"),
    ("請", "ym"),
    ("精", "fm"),
    ("戶", "is"),
    ("所", "il"),
    ("既", "hu"),
    ("即", "hl"),
    ("高", "yb"),
    ("搞", "qr"),
    ("稿", "hr"),
    ("並", "tt"),
    ("姊", "vl"),
    ("奔", "jt"),
    ("夠", "pn"),
    ("瓦", "mn"),
    ("解", "nh"),
    ("過", "yb"),
    ("齊", "yl"),
    ("齒", "yu"),
    ("肉", "ob"),
    ("為", "bf"),
    ("爲", "if"),
]

# HKSCS Cantonese glyphs missing from the Windows capture. Quick code is
# Cangjie 5 first+last (Jackchows/Cangjie5). Weight 1 on the primary code,
# 0 on a second reading so phrase encoding picks one code.
HKSCS_CODES: list[tuple[str, str, int]] = [
    ("𠹌", "rp", 1),
    ("𥍉", "bj", 1),
    ("𢵄", "qa", 1),
    ("𤆬", "hf", 1),
    ("𥚃", "ig", 1),
    ("𥚃", "mg", 0),
    ("𨑨", "ya", 1),
    ("𨑨", "xa", 0),
    ("𩟔", "of", 1),
    ("𩠈", "np", 1),
    ("𠻗", "rb", 1),
    ("𢺋", "tq", 1),
    ("𤜯", "ke", 1),
    ("𥌎", "bb", 1),
    ("𥌎", "xb", 0),
    ("𥠥", "hd", 1),
    ("𥯤", "hq", 1),
]

# The shipped zx menu puts HK punctuation before the Windows trio (‵︱︾).
ZX_PREFIX = "，。、；：「」『』（）【】《》！？…—·～→←↑↓✓✗★☆●○■□▲△◆◇€£￥°℃㎡±×÷≠≤≥＋－＝①②③④⑤⑥⑦⑧⑨⑩©®™"


def overlay_rows() -> list[tuple[str, str, int]]:
    rows = [(ch, code, 0) for ch, code in VARIANT_CODES]
    rows.extend(HKSCS_CODES)
    rows.extend((ch, "zx", 0) for ch in "※〇")
    return rows


def append_overlays(
    rows: list[tuple[str, str, int]],
    extras: list[tuple[str, str, int]] | None = None,
) -> list[tuple[str, str, int]]:
    """Insert overlay rows after the last existing row of the same code.

    A code Windows does not list is appended. Only the built-in zx punctuation
    precedes captured candidates.
    """
    seen = {(ch, code) for ch, code, _w in rows}
    if extras is None:
        extras = overlay_rows()
        prefix = [(ch, "zx", 0) for ch in ZX_PREFIX if (ch, "zx") not in seen]
        start = next((i for i, row in enumerate(rows) if row[1] == "zx"), len(rows))
        rows = rows[:start] + prefix + rows[start:]
    extra_by_code: dict[str, list[tuple[str, str, int]]] = {}
    for ch, code, w in extras:
        if (ch, code) in seen:
            continue
        seen.add((ch, code))
        extra_by_code.setdefault(code, []).append((ch, code, w))
    if not extra_by_code:
        return rows
    last = {}
    for i, (_ch, code, _w) in enumerate(rows):
        last[code] = i
    out: list[tuple[str, str, int]] = []
    emitted: set[str] = set()
    for i, row in enumerate(rows):
        out.append(row)
        code = row[1]
        if last.get(code) == i and code in extra_by_code:
            out.extend(extra_by_code[code])
            emitted.add(code)
    for code, tail in extra_by_code.items():
        if code not in emitted:
            out.extend(tail)
    return out


def assert_ms_order(rows: list[tuple[str, str, int]], ms: dict[str, list[str]]) -> None:
    grouped: dict[str, list[str]] = {}
    for ch, code, _w in rows:
        grouped.setdefault(code, []).append(ch)
    bad = []
    for code, want in ms.items():
        got = grouped.get(code, [])
        if code == "zx" and got[: len(want)] != want:
            want = [ch for ch in ZX_PREFIX if ch not in want] + want
        if got[: len(want)] != want:
            bad.append(code)
    if bad:
        raise SystemExit("Windows order lost on: " + " ".join(bad[:20]))


HEADER = """# encoding: utf-8
# Generated by scripts/gen_quick_dict.py — do not hand-edit.
# Sucheng / Microsoft Quick: Cangjie first + last code.
# Row order per code = Windows 11 Pro 微軟速成 full candidate list
# (schemas/kinfx-quick/ms_quick_order.tsv), then HK glyphs Windows lacks
# (Cangjie 5 / rime-quick supplement) in essay + 5x essay-cantonese order.
# `sort: original` keeps that row order on every page.
# Weights are essay frequency only (used to pick each glyph's main code).
# Licenses: NOTICE, third_party/rime-quick/LICENSE (LGPL-3.0 upstream).

---
name: kinfx_quick
version: "{version}"
sort: original
use_preset_vocabulary: false
columns:
  - text
  - code
  - weight
...

"""


def merge_single(ms: dict[str, list[str]], text: str):
    """Add one-letter fallback rows that the capture lacks.

    Two-letter rows are not allowed (the capture is the only source there).
    Any row whose code is also captured must match the capture's first slots.
    Returns (merged table, list of (code, fallback, capture) conflicts).
    """
    out = dict(ms)
    conflicts = []
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        code, _, chars = line.partition("\t")
        want = list(dict.fromkeys(chars.rstrip("\r\n").replace(" ", "")))
        if code in ms:
            got = ms[code][: len(want)]
            if got != want:
                conflicts.append((code, "".join(want), "".join(got)))
        elif len(code) == 1:
            out[code] = want
        else:
            conflicts.append((code, "".join(want), "(not captured; 2-letter rows must come from the capture)"))
    return out, conflicts


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cangjie", type=Path, default=Path("/usr/share/rime-data/cangjie5.dict.yaml"))
    p.add_argument(
        "--supplement",
        type=Path,
        default=ROOT / "third_party/rime-quick/quick5.supplement.dict.yaml",
    )
    p.add_argument("--essay", type=Path, default=Path("/usr/share/rime-data/essay.txt"))
    p.add_argument(
        "--essay-cantonese",
        type=Path,
        default=Path("/usr/share/rime-data/essay-cantonese.txt"),
    )
    p.add_argument("--ms-order", type=Path, default=ROOT / "schemas/kinfx-quick/ms_quick_order.tsv")
    p.add_argument(
        "--single",
        type=Path,
        default=ROOT / "schemas/kinfx-quick/win_quick_top9.tsv",
        help="fallback for single-letter codes (Windows shows them only after Space)",
    )
    p.add_argument("--out", type=Path, default=ROOT / "schemas/kinfx-quick/kinfx_quick.dict.yaml")
    args = p.parse_args()

    ms = load_ms_order(args.ms_order)
    if args.single.exists():
        ms, conflicts = merge_single(ms, args.single.read_text(encoding="utf-8"))
        if conflicts:
            for code, want, got in conflicts:
                print(f"conflict {code}: {args.single.name}={want} capture={got}")
            raise SystemExit(f"{args.single} disagrees with {args.ms_order}; the capture wins, fix the fallback")
    essay = load_weights(args.essay)
    canto = load_weights(args.essay_cantonese)
    cangjie: list[tuple[str, str]] = []
    for src in (args.cangjie, args.supplement):
        if src.exists():
            cangjie.extend(load_cangjie(src))
        else:
            print(f"skip missing {src}")
    rows, stats = build_rows(ms, cangjie, essay, canto)
    before = len(rows)
    rows = append_overlays(rows)
    stats["overlay"] = len(rows) - before
    assert_ms_order(rows, ms)
    with args.out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(HEADER.format(version=VERSION))
        for ch, code, w in rows:
            f.write(f"{ch}\t{code}\t{w}\n")
    print(
        f"wrote {args.out}: {len(rows)} rows "
        f"(windows {stats['ms']}, hk extras {stats['extra']}, "
        f"overlays {stats.get('overlay', 0)}, codes {len({r[1] for r in rows})})"
    )


if __name__ == "__main__":
    main()
