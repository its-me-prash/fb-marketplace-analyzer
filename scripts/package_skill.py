#!/usr/bin/env python3
"""Build a self-contained skill zip for claude.ai (Settings → Skills → Upload).

Bundles skills/fb-marketplace-analyzer/SKILL.md together with the fb_analyzer
package so the uploaded skill works standalone, without the rest of the repo.

Usage:
    python scripts/package_skill.py           # writes dist/fb-marketplace-analyzer-skill.zip
"""

import os
import sys
import zipfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_DIR = os.path.join(REPO_ROOT, "skills", "fb-marketplace-analyzer")
PKG_DIR = os.path.join(REPO_ROOT, "fb_analyzer")
OUT_PATH = os.path.join(REPO_ROOT, "dist", "fb-marketplace-analyzer-skill.zip")

# Top-level folder name inside the zip (= skill name)
ZIP_ROOT = "fb-marketplace-analyzer"


def main():
    if not os.path.isfile(os.path.join(SKILL_DIR, "SKILL.md")):
        sys.exit("SKILL.md not found — run from the repo root.")

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)

    with zipfile.ZipFile(OUT_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(os.path.join(SKILL_DIR, "SKILL.md"), f"{ZIP_ROOT}/SKILL.md")

        for root, dirs, files in os.walk(PKG_DIR):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for name in sorted(files):
                if name.endswith((".pyc", ".pyo")):
                    continue
                src = os.path.join(root, name)
                rel = os.path.relpath(src, REPO_ROOT).replace(os.sep, "/")
                zf.write(src, f"{ZIP_ROOT}/{rel}")

    size_kb = os.path.getsize(OUT_PATH) / 1024
    print(f"Built {OUT_PATH} ({size_kb:.0f} KB)")


if __name__ == "__main__":
    main()
