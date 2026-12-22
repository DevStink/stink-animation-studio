"""Publish only a complete run. Rebuild every frame during verification."""
import hashlib
import json
import tempfile
from pathlib import Path
from . import __version__, encoding
from .composition import Composition
from .timeline import plan
from .project import require


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def packed(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def filename(i):
    return f"frame-{i:06}.svg"


def metadata(doc, hashes, preview, version=__version__):
    return {"studio": version, "project_sha256": digest(packed(doc)), "plan": plan(doc),
            "frame_sha256": hashes, "preview_sha256": preview}


def render(doc, target, mp4=False):
    target = Path(target)
    require(not target.is_symlink() and not target.exists(), str(target), "destination exists")
    if mp4:
        missing = [name for name, ok in encoding.doctor().items() if not ok]
        require(not missing, "mp4", f"missing {missing}")
    scene = Composition(doc)
    if scene.rig:
        scene.rig.audit()
    require((len(scene.frame(0)) + 100 * len(doc["layers"])) * doc["frames"] <= 512_000_000,
            "plan", "estimated SVG output exceeds 512 MB")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp) / "stage"
        work.mkdir()
        hashes = []
        total = 0
        for i in range(doc["frames"]):
            data = scene.frame(i)
            total += len(data)
            require(total <= 512_000_000, "render", "SVG output exceeds 512 MB")
            (work / filename(i)).write_bytes(data)
            hashes.append(digest(data))
        preview = None
        if mp4:
            encoding.encode(work, doc)
            preview = file_digest(work / "preview.mp4")
        (work / "manifest.json").write_bytes(packed(metadata(doc, hashes, preview)) + b"\n")
        require(not target.is_symlink() and not target.exists(), str(target), "destination exists")
        work.rename(target)
    return {"directory": str(target), "frames": len(hashes), "mp4": mp4}


def verify(doc, target):
    folder = Path(target)
    require(folder.is_dir() and not folder.is_symlink(), str(folder), "expected a run directory")
    entries = set()
    for path in folder.iterdir():
        require(not path.is_symlink() and path.is_file(), path.name, "unexpected file type")
        entries.add(path.name)
    names = {filename(i) for i in range(doc["frames"])}
    allowed = names | {"manifest.json"}
    if "preview.mp4" in entries:
        allowed.add("preview.mp4")
    require(entries == allowed, "files", f"unexpected or missing {sorted(entries ^ allowed)[:4]}")
    scene = Composition(doc)
    if scene.rig:
        scene.rig.audit()
    hashes = []
    for i in range(doc["frames"]):
        path = folder / filename(i)
        expected = digest(scene.frame(i))
        require(file_digest(path) == expected, path.name, "frame differs from project")
        hashes.append(expected)
    preview = file_digest(folder / "preview.mp4") if "preview.mp4" in entries else None
    expected = packed(metadata(doc, hashes, preview)) + b"\n"
    actual = file_digest(folder / "manifest.json")
    if actual != digest(expected):
        expected = packed(metadata(doc, hashes, preview, "0.2.0")) + b"\n"
    if doc["format"] == "stink/1" and actual != digest(expected):
        expected = packed(metadata(doc, hashes, preview, "0.1.0")) + b"\n"
    require(actual == digest(expected), "manifest", "run mismatch")
    if preview:
        encoding.inspect(folder, doc)
    return {"verified": len(hashes), "preview_checked": bool(preview)}
