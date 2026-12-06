#!/usr/bin/env python3
"""Create a new RoboDK Plug-in project from this skill's template.

    python scripts/new_plugin.py <destination folder> --name WeldSeamFinder
        [--title "Weld Seam Finder"] [--author "Your Company"]
        [--identifier com.yourco.plugin.weldseamfinder]

Writes a self-contained qmake project: the renamed template plus a copy of the
robodk_interface sources every plug-in compiles against. Nothing outside the destination
folder is touched, and an existing non-empty folder is refused rather than merged into.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = SKILL_DIR / "assets" / "plugin_template"
INTERFACE_DIR = SKILL_DIR / "assets" / "robodk_interface"

TEMPLATE_NAME = "PluginTemplate"
TEMPLATE_TITLE = "Plugin Template"
TEMPLATE_AUTHOR = "Your Company"
TEMPLATE_IDENTIFIER = "com.example.plugin.plugintemplate"

# Files of the bundled snapshot that describe the snapshot, not the interface.
INTERFACE_SKIP = {"SNAPSHOT.md"}


def split_camel_case(name: str) -> str:
    """WeldSeamFinder -> 'Weld Seam Finder'."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name)


def render(text: str, name: str, title: str, author: str, identifier: str) -> str:
    # Order matters: the identifier and the title contain the name in other spellings.
    text = text.replace(TEMPLATE_IDENTIFIER, identifier)
    text = text.replace(TEMPLATE_TITLE, title)
    text = text.replace(TEMPLATE_AUTHOR, author)
    text = text.replace(TEMPLATE_NAME, name)
    text = text.replace(TEMPLATE_NAME.upper(), name.upper())
    text = text.replace(TEMPLATE_NAME.lower(), name.lower())
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a new RoboDK Plug-in project from the template.")
    parser.add_argument("dest", type=Path, help="folder to create the project in (must not exist, or be empty)")
    parser.add_argument("--name", required=True,
                        help="C++ class and library name in CamelCase, e.g. WeldSeamFinder")
    parser.add_argument("--title", help="name shown to the user and returned by PluginName(); "
                                        "default: the name split into words")
    parser.add_argument("--author", default=TEMPLATE_AUTHOR, help="author / company for manifest.xml")
    parser.add_argument("--identifier", help="unique package identifier; default: com.example.plugin.<name>")
    args = parser.parse_args()

    name = args.name
    if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", name):
        parser.error("--name must be CamelCase letters and digits starting with a capital, e.g. WeldSeamFinder")
    if name == TEMPLATE_NAME:
        parser.error("--name must differ from the template's own name")

    title = args.title or split_camel_case(name)
    identifier = args.identifier or "com.example.plugin.%s" % name.lower()
    if not re.fullmatch(r"[a-z0-9]+(\.[a-z0-9_-]+)+", identifier):
        parser.error("--identifier must look like com.yourco.plugin.name (lowercase, dot-separated)")

    dest = args.dest.expanduser().resolve()
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        print("error: %s already exists and is not empty" % dest, file=sys.stderr)
        return 1
    for folder in (TEMPLATE_DIR, INTERFACE_DIR):
        if not folder.is_dir():
            print("error: missing %s - is this script inside the robodk-plugin skill?" % folder, file=sys.stderr)
            return 1

    dest.mkdir(parents=True, exist_ok=True)

    written = []
    for src in sorted(TEMPLATE_DIR.iterdir()):
        if not src.is_file():
            continue
        target = dest / render(src.name, name, title, args.author, identifier)
        target.write_text(render(src.read_text(encoding="utf-8"), name, title, args.author, identifier),
                          encoding="utf-8")
        written.append(target.name)

    interface_dest = dest / "robodk_interface"
    interface_dest.mkdir()
    for src in sorted(INTERFACE_DIR.iterdir()):
        if src.is_file() and src.name not in INTERFACE_SKIP:
            shutil.copy2(src, interface_dest / src.name)

    print("Created %s" % dest)
    for filename in written:
        print("  %s" % filename)
    print("  robodk_interface/  (%d files)" % len(list(interface_dest.iterdir())))
    print()
    print("PluginName():  %s" % title)
    print("Library name:  %s.dll / lib%s.so / lib%s.dylib" % (name, name, name))
    print()
    print("Next: build it with the Qt version your RoboDK uses, then load it:")
    print("  cd %s && qmake %s.pro && make" % (dest, name))
    print("  python %s <path to the built library> --name \"%s\"" % (SKILL_DIR / "scripts" / "load_plugin.py", title))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
