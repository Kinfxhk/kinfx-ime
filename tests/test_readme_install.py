#!/usr/bin/env python3
"""Install docs must offer current main, and keep the v0.5.12 zips labelled."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
WINDOWS = ROOT / "docs" / "WINDOWS.md"
PACK = ROOT / "scripts" / "pack-windows-share.ps1"

MAIN_SOURCE_ZIP = "https://github.com/Kinfxhk/kinfx-ime/archive/refs/heads/main.zip"
CLONE = "git clone https://github.com/Kinfxhk/kinfx-ime.git"
WIN_ZIP = "https://github.com/Kinfxhk/kinfx-ime/releases/download/v0.5.12/kinfx-ime-windows-share.zip"
MAC_ZIP = "https://github.com/Kinfxhk/kinfx-ime/releases/download/v0.5.12/kinfx-ime-macos.zip"
# No v0.6.0 or v0.6.1 platform package was uploaded. These URLs must stay absent.
ABSENT_PLATFORM_ZIPS = (
    "https://github.com/Kinfxhk/kinfx-ime/releases/download/v0.6.0/kinfx-ime-windows-share.zip",
    "https://github.com/Kinfxhk/kinfx-ime/releases/download/v0.6.0/kinfx-ime-macos.zip",
    "https://github.com/Kinfxhk/kinfx-ime/releases/download/v0.6.1/kinfx-ime-windows-share.zip",
    "https://github.com/Kinfxhk/kinfx-ime/releases/download/v0.6.1/kinfx-ime-macos.zip",
)


def _install_section(text: str) -> str:
    start = text.index("## 安裝\n")
    end = text.index("## 三個平台的分別", start)
    return text[start:end]


class ReadmeInstallTests(unittest.TestCase):
    def test_current_engine_installs_from_main(self):
        text = README.read_text(encoding="utf-8")
        section = _install_section(text)
        self.assertIn(CLONE, section)
        self.assertIn(MAIN_SOURCE_ZIP, section)
        self.assertIn("install-windows.ps1", section)
        self.assertIn("scripts/install-macos.sh", section)
        self.assertIn("scripts/install-linux.sh", section)
        self.assertIn("pack-windows-share.ps1", section)
        self.assertIn("Invoke-WebRequest -Uri " + MAIN_SOURCE_ZIP, section)
        self.assertIn("v0.6.1", section)
        self.assertIn("https://github.com/Kinfxhk/kinfx-ime/releases/tag/v0.6.1", section)
        self.assertIn("kinfx_quick.cin", section)
        # The numbered Windows and macOS steps run the checkout scripts
        # before they mention the old packaged zips.
        win = section.index("### Windows 11")
        mac = section.index("### macOS")
        linux = section.index("### Linux")
        self.assertLess(section.index("install-windows.ps1", win), section.index(WIN_ZIP, win))
        self.assertLess(section.index("install-macos.sh", mac), section.index(MAC_ZIP, mac))
        self.assertIn("./scripts/install-linux.sh", section[linux:])

    def test_packaged_zips_stay_labelled_v0512(self):
        text = README.read_text(encoding="utf-8")
        section = _install_section(text)
        self.assertIn("v0.5.12", section)
        self.assertIn(WIN_ZIP, section)
        self.assertIn(MAC_ZIP, section)
        self.assertIn("最後一套已上架的平台 zip（v0.5.12）", section)
        for url in ABSENT_PLATFORM_ZIPS:
            self.assertNotIn(url, text)

    def test_english_summary_matches(self):
        text = README.read_text(encoding="utf-8")
        english = text[text.index("## English"):]
        self.assertIn(CLONE, english)
        self.assertIn(MAIN_SOURCE_ZIP, english)
        self.assertIn("scripts/install-windows.ps1", english)
        self.assertIn("scripts/install-macos.sh", english)
        self.assertIn("scripts/install-linux.sh", english)
        self.assertIn(WIN_ZIP, english)
        self.assertIn(MAC_ZIP, english)
        self.assertIn("v0.5.12", english)
        self.assertIn("v0.6.1", english)
        self.assertIn("kinfx_quick.cin", english)
        for url in ABSENT_PLATFORM_ZIPS:
            self.assertNotIn(url, english)


class WindowsDocTests(unittest.TestCase):
    def test_windows_doc_points_at_main_and_labels_the_old_zip(self):
        text = WINDOWS.read_text(encoding="utf-8")
        self.assertIn(MAIN_SOURCE_ZIP, text)
        self.assertIn(WIN_ZIP, text)
        self.assertIn("v0.5.12", text)
        self.assertIn("pack-windows-share.ps1", text)
        self.assertIn("v0.6.1", text)
        self.assertIn("kinfx_quick.cin", text)
        for url in ABSENT_PLATFORM_ZIPS:
            self.assertNotIn(url, text)

    def test_local_windows_pack_blurb_names_main_and_v0512(self):
        text = PACK.read_text(encoding="utf-8")
        self.assertIn("kinfx_quick.schema.yaml", text)
        self.assertIn("https://github.com/Kinfxhk/kinfx-ime", text)
        self.assertIn("v0.5.12", text)
        self.assertIn("v0.6.1", text)
        self.assertIn("kinfx_quick.cin", text)
        self.assertNotIn("版本見 GitHub Releases", text)
        for url in ABSENT_PLATFORM_ZIPS:
            self.assertNotIn(url, text)


if __name__ == "__main__":
    unittest.main()
