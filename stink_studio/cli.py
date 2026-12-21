"""Command-line entry point. Emit machine-readable JSON on stdout."""
import argparse
import json
from pathlib import Path
from importlib.resources import files
import subprocess
import sys

from . import __version__, encoding, pipeline
from .catalog import inventory
from .project import load
from .timeline import plan


def execute(args):
    action = args.command
    if action == "doctor":
        return encoding.doctor()
    if action == "licenses":
        return inventory()
    if action == "init":
        data = files(__package__).joinpath("starter.json").read_bytes()
        with args.project.open("xb") as out:
            out.write(data)
        return {"created": str(args.project)}
    doc = load(args.project)
    if action == "validate":
        return {"valid": True, "format": doc["format"]}
    if action == "plan":
        return plan(doc)
    if action == "render":
        return pipeline.render(doc, args.directory, args.mp4)
    return pipeline.verify(doc, args.directory)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="stink", description="STINK Animation Studio")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Check local rendering capabilities")
    sub.add_parser("licenses", help="List third-party candidates and open licensing questions")
    for action, help_text in [
        ("init", "Write a new starter project"),
        ("validate", "Check project structure and limits"),
        ("plan", "Show timing, layer order and output dimensions"),
        ("render", "Render into a new directory"),
        ("verify", "Regenerate all SVG frames and compare with a run"),
    ]:
        command = sub.add_parser(action, help=help_text)
        command.add_argument("project", type=Path)
        if action in ("render", "verify"):
            command.add_argument("directory", type=Path)
        if action == "render":
            command.add_argument("--mp4", action="store_true", help="Also encode a silent H.264 preview")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(execute(args), indent=2))
    except (OSError, ValueError, subprocess.SubprocessError, ZeroDivisionError) as exc:
        print(f"stink: {exc}", file=sys.stderr)
        return 1
    return 0
