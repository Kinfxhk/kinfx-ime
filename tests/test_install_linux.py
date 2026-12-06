import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "install-linux.sh"


class InstallLinuxTest(unittest.TestCase):
    def _run_install(self, tmp: Path, custom_yaml: str | None = None, classicui: str | None = None):
        user_dir = tmp / "user"
        shared_dir = tmp / "shared"
        conf_home = tmp / "config"
        bin_dir = tmp / "bin"
        user_dir.mkdir(parents=True, exist_ok=True)
        shared_dir.mkdir(parents=True, exist_ok=True)
        (conf_home / "fcitx5" / "conf").mkdir(parents=True, exist_ok=True)
        bin_dir.mkdir(parents=True, exist_ok=True)

        # Stub rime_deployer so the script runs end-to-end without system librime-bin.
        deployer = bin_dir / "rime_deployer"
        deployer.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
        deployer.chmod(deployer.stat().st_mode | stat.S_IEXEC)

        # Provide a system default.yaml to verify install-linux.sh does NOT copy/overwrite it.
        (shared_dir / "default.yaml").write_text("schema_list:\n  - schema: luna_pinyin\n", encoding="utf-8")

        if custom_yaml is not None:
            (user_dir / "default.custom.yaml").write_text(custom_yaml, encoding="utf-8")
        if classicui is not None:
            (conf_home / "fcitx5" / "conf" / "classicui.conf").write_text(classicui, encoding="utf-8")

        env = os.environ.copy()
        env["RIME_USER_DIR"] = str(user_dir)
        env["RIME_SHARED_DATA"] = str(shared_dir)
        env["XDG_CONFIG_HOME"] = str(conf_home)
        env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"

        res = subprocess.run(
            ["bash", str(SCRIPT)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        return res, user_dir, conf_home / "fcitx5" / "conf" / "classicui.conf"

    def test_fresh_install_writes_default_custom_and_not_default_yaml(self):
        with tempfile.TemporaryDirectory() as td:
            res, user_dir, classicui = self._run_install(Path(td))
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertFalse((user_dir / "default.yaml").exists())
            dc = (user_dir / "default.custom.yaml").read_text(encoding="utf-8")
            self.assertIn('"schema_list/+":', dc)
            self.assertIn("- schema: kinfx_quick", dc)
            self.assertIn("- schema: kinfx_jyutping", dc)
            cui = classicui.read_text(encoding="utf-8")
            self.assertEqual(
                cui.strip().splitlines()[-2:],
                ["[ClassicUI]", "Vertical Candidate List=True"],
            )

    def test_preserves_existing_schemas_and_creates_backup(self):
        existing = (
            "patch:\n"
            "  schema_list:\n"
            "    - schema: luna_pinyin\n"
            "    - schema: cangjie5\n"
            '  "menu/page_size": 5\n'
        )
        with tempfile.TemporaryDirectory() as td:
            res, user_dir, _ = self._run_install(Path(td), custom_yaml=existing)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertFalse((user_dir / "default.yaml").exists())
            backups = list(user_dir.glob("default.custom.yaml.bak-*"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(encoding="utf-8"), existing)
            dc = (user_dir / "default.custom.yaml").read_text(encoding="utf-8")
            self.assertIn("- schema: luna_pinyin", dc)
            self.assertIn("- schema: cangjie5", dc)
            self.assertIn("- schema: kinfx_quick", dc)
            self.assertIn("- schema: kinfx_jyutping", dc)
            self.assertIn('"menu/page_size": 5', dc)

    def test_only_adds_missing_schema_and_ignores_comments(self):
        existing = (
            "patch:\n"
            "  schema_list:\n"
            "    # - schema: kinfx_jyutping\n"
            "    - schema: kinfx_quick\n"
            "    - schema: luna_pinyin\n"
        )
        with tempfile.TemporaryDirectory() as td:
            res, user_dir, _ = self._run_install(Path(td), custom_yaml=existing)
            self.assertEqual(res.returncode, 0, res.stderr)
            dc = (user_dir / "default.custom.yaml").read_text(encoding="utf-8")
            self.assertEqual(dc.count("    - schema: kinfx_quick"), 1)
            self.assertEqual(dc.count("    - schema: kinfx_jyutping"), 1)
            self.assertIn("- schema: luna_pinyin", dc)

    def test_noop_when_both_schemas_already_present(self):
        existing = (
            "patch:\n"
            '  "schema_list/+":\n'
            "    - schema: kinfx_quick\n"
            "    - schema: kinfx_jyutping\n"
        )
        with tempfile.TemporaryDirectory() as td:
            res, user_dir, _ = self._run_install(Path(td), custom_yaml=existing)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(list(user_dir.glob("default.custom.yaml.bak-*")), [])
            self.assertEqual((user_dir / "default.custom.yaml").read_text(encoding="utf-8"), existing)

    def test_classicui_writes_inside_classicui_section_before_later_section(self):
        conf = (
            "[ClassicUI]\n"
            'Font="Noto Sans 12"\n'
            "\n"
            "[OtherSection]\n"
            "Foo=Bar\n"
        )
        with tempfile.TemporaryDirectory() as td:
            res, _, classicui = self._run_install(Path(td), classicui=conf)
            self.assertEqual(res.returncode, 0, res.stderr)
            text = classicui.read_text(encoding="utf-8")
            self.assertEqual(
                text,
                "[ClassicUI]\n"
                'Font="Noto Sans 12"\n'
                "Vertical Candidate List=True\n"
                "\n"
                "[OtherSection]\n"
                "Foo=Bar\n",
            )

    def test_classicui_creates_section_if_only_other_section_exists(self):
        conf = "[OtherSection]\nFoo=Bar\n"
        with tempfile.TemporaryDirectory() as td:
            res, _, classicui = self._run_install(Path(td), classicui=conf)
            self.assertEqual(res.returncode, 0, res.stderr)
            text = classicui.read_text(encoding="utf-8")
            self.assertIn("[OtherSection]\nFoo=Bar\n", text)
            self.assertIn("[ClassicUI]\nVertical Candidate List=True\n", text)


if __name__ == "__main__":
    unittest.main()
