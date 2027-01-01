#!/usr/bin/env python3
"""gen_assoc.py: suffix grouping and the hex 0-f -> a-p char encoding."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import gen_assoc as gen


class EncodeTest(unittest.TestCase):
    def test_base_assoc_skips_invalid_codes_without_aliasing_real_heads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "assoc.dict.yaml"
            base.write_text(
                "---\n...\n日\tgcq\t9000\n日\tagcba\t8000\n日\tgcba\t200\n"
                f"呀\t{gen.encode_char('𠻹')}\t500\n",
                encoding="utf-8",
            )
            self.assertEqual(gen.load_base_assoc_weights(base), {"成日": 200, "𠻹呀": 500})

    def test_encode_char(self) -> None:
        self.assertEqual(gen.encode_char("我"), "gcbb")  # U+6211
        self.assertEqual(gen.encode_char("好"), "fjhn")  # U+597D
        self.assertEqual(gen.encode_char("一"), "eoaa")  # U+4E00

    def test_roundtrip_suffix_lookup_code(self) -> None:
        # The code only depends on the FIRST character; the suffix is the rest.
        self.assertEqual(gen.encode_char("我"), gen.encode_char("我"))
        self.assertNotEqual(gen.encode_char("我"), gen.encode_char("你"))


class AssocWordsTest(unittest.TestCase):
    def test_groups_by_first_char_and_sorts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            essay = Path(tmp) / "essay.txt"
            essay.write_text(
                "我地\t50000\n我想\t40000\n我睇\t30000\n你好\t90000\n"
                "我們\t1000\n我行\t80000\n",
                encoding="utf-8",
            )
            groups = gen.load_assoc_words(essay)
            self.assertEqual(groups["我"], [("我行", 80000), ("我地", 50000), ("我想", 40000), ("我睇", 30000), ("我們", 1000)])
            self.assertEqual(groups["你"], [("你好", 90000)])

    def test_skips_single_char_and_long_words(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            essay = Path(tmp) / "essay.txt"
            essay.write_text("我\t99999\n一二三四五\t88888\n", encoding="utf-8")
            groups = gen.load_assoc_words(essay)
            self.assertEqual(groups, {})


class MsCharsTest(unittest.TestCase):
    def test_load_ms_chars(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            order = Path(tmp) / "ms.tsv"
            order.write_text("vd\t好 她 妹\nhi\t凡 么\n", encoding="utf-8")
            chars = gen.load_ms_chars(order)
            self.assertIn("好", chars)
            self.assertIn("凡", chars)
            # single-letter codes are skipped (capture is 2-letter only)
            self.assertNotIn("vd", chars)

    def test_load_quick_chars_includes_single_letter_and_hkscs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            qd = Path(tmp) / "quick.dict.yaml"
            qd.write_text("火\tf\t100\n佢\tos\t100\n喺\tro\t100\n", encoding="utf-8")
            chars = gen.load_quick_chars(qd)
            self.assertEqual(chars, {"火", "佢", "喺"})

    def test_merge_sources_combines_corpora_and_extras(self) -> None:
        allowed = {"標", "準", "籤", "佢", "哋", "火", "鍋"}
        merged = gen.merge_sources(
            allowed_chars=allowed,
            essay_cantonese={"標準": 3000, "標籤": 355},
            essay_rime={"標準": 58000, "標籤": 16000, "火鍋": 4500},
            jyutping_words={"佢哋"},
            extras={"佢哋": 50000},
        )
        self.assertEqual([w for w, _ in merged["標"]], ["標準", "標籤"])
        self.assertEqual(merged["火"], [("火鍋", 2250)])
        self.assertEqual(merged["佢"], [("佢哋", 50000)])


class GeneratedAssocDictTest(unittest.TestCase):
    def test_biao_has_qian_on_first_page_and_radicals_and_cantonese_covered(self) -> None:
        assoc_path = ROOT / "lexicon/hk/kinfx_assoc.dict.yaml"
        by_code: dict[str, list[str]] = {}
        for line in assoc_path.read_text(encoding="utf-8").splitlines():
            parts = line.split("\t")
            if len(parts) == 3 and parts[2].isdigit():
                by_code.setdefault(parts[1], []).append(parts[0])
        self.assertIn("籤", by_code.get(gen.encode_char("標"), [])[:9])
        for ch in ("火", "十", "女", "佢", "喺"):
            self.assertGreater(len(by_code.get(gen.encode_char(ch), [])), 0, f"missing assoc for {ch}")


if __name__ == "__main__":
    unittest.main()
