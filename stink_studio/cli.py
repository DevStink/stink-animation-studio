"""Command-line entry point. Emit machine-readable JSON on stdout."""
import argparse
import json
from pathlib import Path
from importlib.resources import files
import subprocess
import sys

from . import __version__, encoding, pipeline
from .catalog import inventory
from .keyframes import prepare
from .motion import bake
from .environment import stage
from .project import load, read_json
from .rig import Rig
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
    if action in ("engines", "generate", "expose", "check-film"):
        from . import film, generation
        if action == "engines":
            return generation.runtime()
        source = read_json(args.project)
        if action == "check-film":
            return film.verify(source, args.directory, args.sheet or ())
        if action == "expose":
            return film.render(source, args.directory, sheets=args.sheet)
        generation.check_request(source)
        return film.render(source, args.directory, weights=args.weights, first=args.first,
                           last=args.last, offload=args.offload)
    if action in ("hybrid", "check-hybrid"):
        from . import hybrid
        doc = read_json(args.project)
        if action == "hybrid":
            return hybrid.render(doc, args.directory, args.mp4)
        return hybrid.verify(doc, args.directory, compare=args.compare)
    doc = load(args.project)
    if action == "sound":
        return stage(doc, args.audio, args.output, section="audio")
    if action == "stage":
        return stage(doc, args.environment, args.output)
    if action == "bake":
        return bake(doc, args.motion, args.output, args.fps)
    if action == "rig":
        rig = Rig(doc)
        if args.master:
            rig.compare(Rig(load(args.master)))
        if args.at is not None:
            return rig.sample(args.at)
        report = rig.audit()
        if args.master:
            report["master_matched"] = True
        return report
    if action == "prepare":
        return prepare(doc, args.directory, profile=args.profile, at=args.at, end=args.end,
                       prompt=args.prompt, crop=args.cover, gray=args.gray, sharpen=args.sharpen)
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
    sub.add_parser("licenses", help="Show source revisions, licenses and model notes")
    sub.add_parser("engines", help="Inspect the optional video inference runtime")
    for name, help_text in (("generate", "Run local video diffusion"),
                            ("expose", "Assemble a film from animation sheets"),
                            ("check-film", "Check generated frames, sound and encoded video")):
        job = sub.add_parser(name, help=help_text)
        job.add_argument("project", type=Path)
        job.add_argument("directory", type=Path)
        if name == "generate":
            job.add_argument("--weights", required=True, type=Path)
            job.add_argument("--first", type=Path)
            job.add_argument("--last", type=Path)
            job.add_argument("--offload", action="store_true")
        if name in ("expose", "check-film"):
            job.add_argument("--sheet", action="append", type=Path, required=name == "expose")
    sound = sub.add_parser("sound", help="Bind sound cues and a score to a character shot")
    sound.add_argument("project", type=Path)
    sound.add_argument("audio", type=Path)
    sound.add_argument("output", type=Path)
    scene = sub.add_parser("stage", help="Apply a lighting and atmosphere file to a character shot")
    scene.add_argument("project", type=Path)
    scene.add_argument("environment", type=Path)
    scene.add_argument("output", type=Path)
    motion = sub.add_parser("bake", help="Compile motion into an editable character project")
    motion.add_argument("project", type=Path)
    motion.add_argument("motion", type=Path)
    motion.add_argument("output", type=Path)
    motion.add_argument("--fps", type=int, help="Sample at a higher rate without extending the shot")
    rig = sub.add_parser("rig", help="Check every joint and reference pose or inspect one frame")
    rig.add_argument("project", type=Path)
    rig.add_argument("--master", type=Path, help="Compare design and attachments to a reference project")
    rig.add_argument("--at", type=int, help="Return world transforms and landmarks at one tick")
    export = sub.add_parser("prepare", help="Prepare PNG keyframes from a project")
    export.add_argument("project", type=Path)
    export.add_argument("directory", type=Path)
    export.add_argument("--at", type=int, default=0, help="First tick, starting at zero")
    export.add_argument("--profile", default="source",
                        choices=["source", "motion", "pose", "pair", "interpolation"])
    export.add_argument("--end", type=int, help="Last tick for a pair")
    export.add_argument("--prompt", help="One line of motion direction for a pair")
    export.add_argument("--cover", action="store_true", help="Fill the canvas with a centered crop")
    export.add_argument("--gray", action="store_true", help="Export an 8-bit grayscale image")
    export.add_argument("--sharpen", action="store_true", help="Sharpen and limit bright halos")
    for action, help_text in [
        ("init", "Write a new starter project"),
        ("validate", "Check project structure and limits"),
        ("plan", "Show timing, layer order and output dimensions"),
        ("hybrid", "Simulate the rooftop chase"),
        ("check-hybrid", "Rebuild motion, frames and sound"),
        ("render", "Render into a new directory"),
        ("verify", "Regenerate all SVG frames and compare with a run"),
    ]:
        command = sub.add_parser(action, help=help_text)
        command.add_argument("project", type=Path)
        if action in ("render", "verify", "hybrid", "check-hybrid"):
            command.add_argument("directory", type=Path)
        if action == "check-hybrid":
            command.add_argument("--compare", action="store_true", help="Compare every decoded frame to SVG")
        if action in ("render", "hybrid"):
            command.add_argument("--mp4", action="store_true", help="Also encode an H.264 preview")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(execute(args), indent=2))
    except (OSError, ValueError, subprocess.SubprocessError, ZeroDivisionError, ImportError, RuntimeError) as exc:
        print(f"stink: {exc}", file=sys.stderr)
        return 1
    return 0
