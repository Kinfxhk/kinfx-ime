#!/usr/bin/env bash
# Install KINFX 中英混打輸入法 schemas into a RIME user directory (Fcitx5 default).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TARGET="${RIME_USER_DIR:-${HOME}/.local/share/fcitx5/rime}"
SYS="${RIME_SHARED_DATA:-/usr/share/rime-data}"
mkdir -p "$TARGET"

echo "Installing KINFX schemas → $TARGET"

# Base presets from system (needed for import_preset / essay / tonal jyutping)
for f in essay.txt essay-cantonese.txt key_bindings.yaml punctuation.yaml symbols.yaml \
         luna_pinyin.dict.yaml luna_quanpin.schema.yaml luna_pinyin.schema.yaml \
         jyut6ping3.dict.yaml jyut6ping3.chars.dict.yaml jyut6ping3.words.dict.yaml \
         jyut6ping3.phrase.dict.yaml jyut6ping3.lettered.dict.yaml jyut6ping3.maps.dict.yaml \
         jyut6ping3.schema.yaml \
         jyutping.dict.yaml jyutping.lettered.dict.yaml jyutping.phrase.dict.yaml \
         jyutping.schema.yaml pinyin.yaml zhuyin.yaml; do
  if [[ -f "$SYS/$f" ]]; then
    if [[ -L "$TARGET/$f" || -f "$TARGET/$f" ]]; then
      :
    else
      ln -s "$SYS/$f" "$TARGET/$f" || cp -a "$SYS/$f" "$TARGET/$f"
      echo "  + $f"
    fi
  else
    echo "  ! missing $SYS/$f"
  fi
done

DC="$TARGET/default.custom.yaml" python3 - << 'PY'
from datetime import datetime
from pathlib import Path
import os
import re
import shutil
import sys

dc = Path(os.environ["DC"])
schemas = ["kinfx_quick", "kinfx_jyutping"]

if not dc.exists():
    lines = ["# KINFX: add schemas to the Rime list\n", "patch:\n", '  "schema_list/+":\n']
    lines.extend(f"    - schema: {s}\n" for s in schemas)
    dc.write_text("".join(lines), encoding="utf-8")
    print("  wrote default.custom.yaml (schema_list/+: kinfx_quick, kinfx_jyutping)")
    sys.exit(0)

text = dc.read_text(encoding="utf-8")
missing = [
    s for s in schemas
    if not re.search(rf"^[ \t]*-[ \t]*schema:[ \t]*{re.escape(s)}[ \t]*(?:#.*)?$", text, re.M)
]
if not missing:
    print("  default.custom.yaml already lists kinfx_quick, kinfx_jyutping (kept)")
    sys.exit(0)

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
shutil.copy2(dc, f"{dc}.bak-{stamp}")

list_re = re.compile(r'^([ \t]+)"?schema_list(?:/[+])?"?:[ \t]*(?:#.*)?$', re.M)
inline_re = re.compile(r'^[ \t]+"?schema_list(?:/[+])?"?:', re.M)
patch_re = re.compile(r'^patch:[ \t]*(?:#.*)?$', re.M)

m_list = list_re.search(text)
if m_list:
    indent = m_list.group(1) + "  "
    ins = "".join(f"{indent}- schema: {s}\n" for s in missing)
    pos = m_list.end()
    if pos < len(text) and text[pos:pos + 1] == "\n":
        pos += 1
        new_text = text[:pos] + ins + text[pos:]
    else:
        new_text = text[:pos] + "\n" + ins + text[pos:]
elif inline_re.search(text):
    print(f"ERROR: {dc} has an inline schema_list; add {', '.join(missing)} by hand", file=sys.stderr)
    sys.exit(1)
elif patch_re.search(text):
    m_patch = patch_re.search(text)
    ins = '  "schema_list/+":\n' + "".join(f"    - schema: {s}\n" for s in missing)
    pos = m_patch.end()
    if pos < len(text) and text[pos:pos + 1] == "\n":
        pos += 1
        new_text = text[:pos] + ins + text[pos:]
    else:
        new_text = text[:pos] + "\n" + ins + text[pos:]
else:
    prefix = text if (not text or text.endswith("\n")) else text + "\n"
    new_text = prefix + 'patch:\n  "schema_list/+":\n' + "".join(f"    - schema: {s}\n" for s in missing)

dc.write_text(new_text, encoding="utf-8")
print(f"  added {', '.join(missing)} to default.custom.yaml (backup kept)")
PY

cp -a "$ROOT/schemas/kinfx-quick/kinfx_quick.schema.yaml" "$TARGET/"
cp -a "$ROOT/schemas/kinfx-quick/kinfx_quick.dict.yaml" "$TARGET/"
cp -a "$ROOT/schemas/kinfx-quick/kinfx_phrase.schema.yaml" "$TARGET/"
cp -a "$ROOT/schemas/kinfx-quick/kinfx_en.schema.yaml" "$TARGET/"
cp -a "$ROOT/schemas/kinfx-quick/kinfx_names.schema.yaml" "$TARGET/"
cp -a "$ROOT/schemas/kinfx-quick/kinfx_assoc.schema.yaml" "$TARGET/"
cp -a "$ROOT/lexicon/hk/kinfx_capture.txt" "$TARGET/"
cp -a "$ROOT/lexicon/en/kinfx_en_unsafe.txt" "$TARGET/"
cp -a "$ROOT/lexicon/en/kinfx_en_names.txt" "$TARGET/"
cp -a "$ROOT/schemas/kinfx-jyutping/kinfx_jyutping.schema.yaml" "$TARGET/"
# Phrase / English tables stay licensed under lexicon/NOTICE. Flat copy: rime
# compiles dictionary names from the user-data directory, not from subfolders.
cp -a "$ROOT/lexicon/hk/kinfx_quick_phrase.dict.yaml" "$TARGET/"
cp -a "$ROOT/lexicon/hk/kinfx_hk_words.dict.yaml" "$TARGET/"
cp -a "$ROOT/lexicon/hk/kinfx_hk_idioms.dict.yaml" "$TARGET/"
cp -a "$ROOT/lexicon/hk/kinfx_assoc.dict.yaml" "$TARGET/"
cp -a "$ROOT/lexicon/en/kinfx_en.dict.yaml" "$TARGET/"
cp -a "$ROOT/lexicon/en/kinfx_names.dict.yaml" "$TARGET/"
mkdir -p "$TARGET/lua"
cp -a "$ROOT/schemas/rime.lua" "$TARGET/rime.lua"
cp -a "$ROOT/schemas/lua/win_quick.lua" "$TARGET/lua/win_quick.lua"
cp -a "$ROOT/schemas/lua/phrase_mix.lua" "$TARGET/lua/phrase_mix.lua"
cp -a "$ROOT/schemas/lua/english_mix.lua" "$TARGET/lua/english_mix.lua"
cp -a "$ROOT/schemas/lua/assoc.lua" "$TARGET/lua/assoc.lua"
# v0.4 dropped the Lua-heap lexicon loaders. Remove stale copies.
rm -f "$TARGET/lua/melt_eng.lua" "$TARGET/lua/lexicon_index.lua"
echo "  + kinfx_quick + native phrase/en/assoc tables + lua (win_quick, phrase_mix, english_mix, assoc)"

# One-arg `rime_deployer --build "$TARGET"` reuses the user dir as shared data
# and silently fails to load punctuation/key_bindings. Always pass shared data.
if [[ ! -d "$SYS" ]]; then
  echo "ERROR: shared rime data dir not found: $SYS" >&2
  exit 1
fi
if command -v rime_deployer >/dev/null; then
  echo "Deploying with rime_deployer --build $TARGET $SYS"
  rime_deployer --build "$TARGET" "$SYS"
else
  echo "ERROR: rime_deployer not found; install librime-bin" >&2
  exit 1
fi

# Vertical candidate list is a Fcitx5 classicui setting, not a librime page.
# Squirrel/Weasel read schema style/horizontal: false instead.
CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/fcitx5/conf"
mkdir -p "$CONF_DIR"
CONF_DIR="$CONF_DIR" python3 - << 'PY'
from pathlib import Path
import os
import re

p = Path(os.environ["CONF_DIR"]) / "classicui.conf"
text = p.read_text(encoding="utf-8") if p.exists() else ""
key = "Vertical Candidate List"
line = key + "=True"
note = (
    "# KINFX default: vertical candidates (Windows Quick).\n"
    "# Flex: set False for a horizontal list. See docs/CONFIG.md.\n"
)

if not text.strip():
    new_text = note + "[ClassicUI]\n" + line + "\n"
else:
    lines = text.splitlines(keepends=True)
    hdr_re = re.compile(r"^[ \t]*\[ClassicUI\][ \t]*$")
    sec_re = re.compile(r"^[ \t]*\[[^\]]+\][ \t]*$")
    key_re = re.compile(rf"^[ \t]*{re.escape(key)}=.*$")
    idx = next((i for i, ln in enumerate(lines) if hdr_re.match(ln.rstrip("\r\n"))), None)
    if idx is not None:
        end = next((j for j in range(idx + 1, len(lines)) if sec_re.match(lines[j].rstrip("\r\n"))), len(lines))
        k_idx = next((j for j in range(idx + 1, end) if key_re.match(lines[j].rstrip("\r\n"))), None)
        if k_idx is not None:
            lines[k_idx] = line + "\n"
        else:
            ins = end
            while ins > idx + 1 and lines[ins - 1].strip() == "":
                ins -= 1
            if ins > 0 and not lines[ins - 1].endswith("\n"):
                lines[ins - 1] += "\n"
            lines.insert(ins, line + "\n")
        new_text = "".join(lines)
    else:
        sep = "" if text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
        new_text = text + sep + "[ClassicUI]\n" + line + "\n"

p.write_text(new_text, encoding="utf-8")
print(f"  classicui: {key}=True ({p})")
PY

echo "Done. Fcitx5 → 中州韻 → KINFX 中英混打輸入法 · 速成 (schema_id: kinfx_quick)"
echo "Mixed input default: uppercase Latin inline (no mode switch). See README."
echo "Select: vertical list, 9 per page, Space=page, 1-9/Enter=commit, Tab=expand."
echo "Hot-favorites wrap page is on by default. See docs/WIN_QUICK_SELECT.md."
echo "Fcitx5 classicui does not override page size; it shows the librime page."
echo "Short English words need a Left Shift tap; Fcitx5 binds it by default."
echo "Run scripts/linux-free-left-shift.sh to free it (--undo restores)."
echo "Candidate UX: below caret (docs/ARCHITECTURE.md §4; visual check needs display)."
