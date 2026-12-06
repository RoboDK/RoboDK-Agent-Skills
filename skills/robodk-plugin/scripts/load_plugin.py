#!/usr/bin/env python3
"""Load a built RoboDK Plug-in into a headless RoboDK and talk to it, unattended.

    python scripts/load_plugin.py <library> --name "<PluginName()>"
        [--command Ping] [--command "Benchmark=UR10e"] [--open station.rdk] [--timeout 60]

What it checks, in order:
  1. RoboDK accepts the library (wrong Qt version, wrong compiler or a debug/release mix fail here).
  2. Each --command gets an answer from PluginCommand(). "Name=value" passes a value.
  3. The plug-in unloads again without taking RoboDK down.

It starts its own RoboDK (ROBODK_AI=noui unless ROBODK_AI is already set) and closes it at the
end, so an open RoboDK is never touched. The library is loaded by path: nothing is installed.

Exit code 0 only if every step worked. A plug-in that hangs is killed after --timeout seconds,
together with the RoboDK it was loaded into; without that, PluginCommand() would wait forever.

Requires robodk-api's bundled copy of the `robodk` package; it is found automatically when
this skill sits next to the robodk-api skill.
"""

from __future__ import annotations

import argparse
import os
import sys
import threading
from pathlib import Path


def _bootstrap_api() -> None:
    """Put robodk-api's bundled `robodk` package on sys.path (sibling-skill lookup)."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "robodk-api" / "assets" / "robodk-api"
        if (candidate / "robodk" / "robolink.py").exists():
            sys.path.insert(0, str(candidate))
            return
    # Not found: fall through and let the import raise a normal ImportError.


_bootstrap_api()
from robodk import robolink  # noqa: E402

LIBRARY_SUFFIXES = {".dll", ".so", ".dylib"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Load a RoboDK Plug-in into a headless RoboDK and test it.")
    parser.add_argument("library", type=Path, help="the built plug-in library (.dll, .so or .dylib)")
    parser.add_argument("--name", required=True,
                        help="the string the plug-in's PluginName() returns (not the file name)")
    parser.add_argument("--command", action="append", default=[], metavar="CMD[=VALUE]",
                        help="command to send with PluginCommand(); repeatable. Default: Ping")
    parser.add_argument("--open", dest="station", type=Path, help="open this .rdk before sending commands")
    parser.add_argument("--timeout", type=float, default=60.0,
                        help="seconds before a hung run is killed (default: 60)")
    args = parser.parse_args()

    library = args.library.expanduser().resolve()
    if not library.is_file():
        parser.error("no such file: %s" % library)
    if library.suffix.lower() not in LIBRARY_SUFFIXES:
        parser.error("%s is not a .dll, .so or .dylib" % library.name)
    station = None
    if args.station:
        station = args.station.expanduser().resolve()
        if not station.is_file():
            parser.error("no such station file: %s" % station)
    commands = args.command or ["Ping"]

    os.environ.setdefault("ROBODK_AI", "noui")
    failures = []
    state = {"rdk": None}

    def watchdog() -> None:
        print("\nFAIL: no answer after %.0f s - the plug-in (or RoboDK) hangs. Killing RoboDK." % args.timeout,
              flush=True)
        rdk = state["rdk"]
        process = getattr(rdk, "NEW_INSTANCE", None) if rdk is not None else None
        if process is not None and hasattr(process, "kill"):
            try:
                process.kill()
            except Exception:
                pass
        os._exit(3)

    timer = threading.Timer(args.timeout, watchdog)
    timer.daemon = True
    timer.start()

    try:
        with robolink.Robolink() as RDK:
            state["rdk"] = RDK
            print("RoboDK %s" % RDK.Version())

            if not RDK.PluginLoad(str(library)):
                print("FAIL: RoboDK refused to load %s" % library)
                print("      Usual causes: built with a different Qt version or compiler than RoboDK,")
                print("      a debug build in a release RoboDK, or a stale library. RoboDK's own")
                print("      console output above says which.")
                return 1
            print("loaded:   %s" % library.name)

            if station is not None:
                if not RDK.AddFile(str(station)).Valid():
                    print("FAIL: could not open %s" % station)
                    return 1
                print("opened:   %s" % station.name)

            for entry in commands:
                command, _, value = entry.partition("=")
                answer = RDK.PluginCommand(args.name, command, value)
                shown = "%s=%s" % (command, value) if value else command
                if answer:
                    print("command:  %s -> %s" % (shown, answer))
                else:
                    print("FAIL:     %s -> (empty answer)" % shown)
                    failures.append(shown)

            if not RDK.PluginLoad(str(library), 0):
                print("FAIL: the plug-in did not unload")
                failures.append("unload")
            else:
                print("unloaded: %s" % library.name)
    finally:
        timer.cancel()

    if failures:
        print("\n%d step(s) failed: %s" % (len(failures), ", ".join(failures)))
        if any(f != "unload" for f in failures):
            print("An empty answer means no loaded plug-in is called %r, or it does not handle that command."
                  % args.name)
        return 1

    print("\nOK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
