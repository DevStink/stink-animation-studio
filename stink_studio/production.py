"""Private preflight, resumable paired sampling and checked assembly for Rooftop Chase."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from . import __version__, encoding, fidelity, film, generation
from .direction import compile_edit, key, reference, validate_art
from .pipeline import digest, file_digest, packed
from .project import read_json, require
from .synthesis import mix

SPEC = dict(width=1280, height=720, fps=60, frames=600, audio=True)
NAMES = ("direction", "hybrid", "film")


def fresh(path):
    require(not path.exists() and not path.is_symlink(), path, "destination exists")


def write(folder, name, obj):
    (folder/name).write_bytes(packed(obj)+b"\n")


def build(docs):
    plan = compile_edit(*[docs[n] for n in NAMES])
    files = {name+".json": packed(obj)+b"\n" for name, obj in {**docs, **plan}.items()}
    files["audio.wav"] = mix(docs["hybrid"]["audio"], plan["cues"])
    return plan, files


def pack(root, examples, original):
    dest = root/"plan"
    fresh(dest)
    docs = {n: read_json(examples/f"rooftop-chase.{n}.json") for n in NAMES}
    plan, files = build(docs)
    art = validate_art(plan, root/"art")
    film.verify(docs["film"], original)
    for a in plan["anchors"]:
        require(art[reference(a["tick"])] == file_digest(original/film.frame(a["source"])),
                "art", "wrong source comparison")
    profiles = fidelity.review_art(plan, root/"art")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)/"plan"
        stage.mkdir()
        for name, data in files.items():
            (stage/name).write_bytes(data)
        write(stage, "profiles.json", profiles)
        write(stage, "lock.json", dict(studio=__version__, art=art, clock=SPEC,
              profiles=file_digest(stage/"profiles.json"),
              files={n: digest(b) for n, b in files.items()}))
        fresh(dest)
        stage.rename(dest)
    return summary(plan)


def summary(plan):
    return dict(keys=len(plan["anchors"]), takes=len(plan["takes"]),
                generated_budget=sum(t["job"]["frames"] for t in plan["takes"]),
                timeline=len(plan["motion"]), events=len(plan["cues"]["events"]),
                samples=plan["cues"]["samples"])


def verify(root):
    path = root/"plan"
    require(path.is_dir() and not path.is_symlink(), "plan", "missing directory")
    docs = {n: read_json(path/(n+".json")) for n in NAMES}
    plan, files = build(docs)
    names = {*files, "lock.json", "profiles.json"}
    require({p.name for p in path.iterdir()} == names and all(
        p.is_file() and not p.is_symlink() for p in path.iterdir()), "plan", "unexpected files")
    lock = read_json(path/"lock.json")
    art = validate_art(plan, root/"art")
    require(lock == dict(studio=__version__, art=art, clock=SPEC,
                         profiles=file_digest(path/"profiles.json"),
                         files={n: digest(b) for n, b in files.items()}), "plan", "lock mismatch")
    for name, data in files.items():
        require(file_digest(path/name) == digest(data), name, "changed file")
    return plan, art


def location(root, take):
    return root/"takes"/f'{take["id"]:02}'


def check_pair(take, source, art, snapshot):
    require(source["snapshot_sha256"] == snapshot, "take", "checkpoint changed")
    for edge, field in (("first", "image_sha256"), ("last", "last_image_sha256")):
        require(source[field] == art[key(take[edge])], "take", f"different {edge} image")


def records(root, plan, art, snapshot=None, partial=False):
    out = {}
    for take in plan["takes"]:
        path = location(root, take)
        if partial and not path.exists() and not path.is_symlink():
            continue
        film.verify(take["job"], path)
        rec = read_json(path/"manifest.json")
        source = rec["source"]
        snapshot = snapshot or source["snapshot_sha256"]
        check_pair(take, source, art, snapshot)
        out[take["id"]] = rec
    return out


def sample(root, plan, art, weights, offload, selected):
    require(selected is None or 0 <= selected < len(plan["takes"]), "take", "unknown index")
    require(not (root/"takes").is_symlink(), "takes", "linked directory")
    require(weights.is_dir(), "checkpoint", "missing weights")
    done = records(root, plan, art, partial=True)
    chosen = [t for t in plan["takes"] if selected in (None, t["id"])]
    pending = [t for t in chosen if t["id"] not in done]
    if pending:
        session = generation.Session(weights, "endpoints", offload)
        snapshot = session.info["snapshot_sha256"]
    else:
        snapshot = generation.checkpoint(weights, "endpoints")["snapshot_sha256"]
    for rec in done.values():
        require(rec["source"]["snapshot_sha256"] == snapshot, "resume", "checkpoint changed")
    for t in pending:
        path = location(root, t)
        print(f'Sampling take {t["id"]:02}', flush=True)
        result = film.render(t["job"], path, weights=weights, first=root/"art"/key(t["first"]),
                             last=root/"art"/key(t["last"]), offload=offload, session=session)
        check_pair(t, result["source"], art, snapshot)
        film.verify(t["job"], path)
    return dict(sampled=[t["id"] for t in pending], reused=len(chosen)-len(pending))


def assembly(root, plan, art, dest, replay=False):
    if replay:
        require(dest.is_dir() and not dest.is_symlink(), "movie", "missing directory")
    else:
        fresh(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
    recs = records(root, plan, art)
    hashes = [recs[r["take"]]["frame_sha256"][r["local"]] for r in plan["motion"]]
    require(len(set(hashes)) == SPEC["frames"], "movie", "repeated source frame")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = dest if replay else Path(tmp)/"movie"
        if not replay:
            folder.mkdir()
            for r in plan["motion"]:
                path = location(root, plan["takes"][r["take"]])
                shutil.copyfile(path/film.frame(r["local"]), folder/film.frame(r["tick"]))
            shutil.copyfile(root/"plan/audio.wav", folder/"audio.wav")
            film.encode(folder, SPEC)
        names = {film.frame(i) for i in range(len(hashes))} | {"audio.wav", "preview.mp4"}
        if replay:
            names.update(("manifest.json", "review.json"))
        require({p.name for p in folder.iterdir()} == names and all(
            p.is_file() and not p.is_symlink() for p in folder.iterdir()), "movie", "wrong files")
        for i, expected in enumerate(hashes):
            require(file_digest(folder/film.frame(i)) == expected, film.frame(i), "changed frame")
        wav = file_digest(root/"plan/audio.wav")
        require(file_digest(folder/"audio.wav") == wav, "movie", "changed audio")
        encoding.inspect(folder, SPEC)
        export = encoding.compare_frames(folder, SPEC, png=True)
        review = fidelity.review_movie(folder, plan, root/"art")
        receipt = dict(studio=__version__, plan=file_digest(root/"plan/lock.json"),
                       sources=[digest(packed(r)) for r in recs.values()], frame_sha256=hashes,
                       audio_sha256=wav, preview_sha256=file_digest(folder/"preview.mp4"),
                       review_sha256=digest(packed(review)), clock=SPEC, export=export)
        if replay:
            require(read_json(folder/"manifest.json") == receipt and
                    read_json(folder/"review.json") == review, "movie", "changed review or manifest")
        else:
            write(folder, "review.json", review)
            write(folder, "manifest.json", receipt)
            fresh(dest)
            folder.rename(dest)
    return dict(export=export, flagged=len(review["inspect"]), status="awaiting visual review")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="op", required=True)
    for op in ("pack", "check", "sample", "finish", "verify"):
        parser = commands.add_parser(op)
        parser.add_argument("root", type=Path)
        if op == "pack":
            parser.add_argument("--examples", type=Path, default=Path("examples"))
            parser.add_argument("--original", type=Path, required=True)
        if op == "sample":
            parser.add_argument("--weights", type=Path, required=True)
            parser.add_argument("--offload", action="store_true")
            group = parser.add_mutually_exclusive_group(required=True)
            group.add_argument("--take", type=int)
            group.add_argument("--all", action="store_true")
        if op in ("finish", "verify"):
            parser.add_argument("dest", type=Path)
    args = cli.parse_args()
    root = args.root
    try:
        if args.op == "pack":
            result = pack(root, args.examples, args.original)
        else:
            plan, art = verify(root)
            if args.op == "check":
                result = summary(plan)
            elif args.op == "sample":
                result = sample(root, plan, art, args.weights, args.offload, args.take)
            else:
                result = assembly(root, plan, art, args.dest, args.op == "verify")
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, ImportError) as err:
        cli.error(str(err))


if __name__ == "__main__":
    main()
