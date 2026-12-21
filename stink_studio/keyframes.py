"""Prepare one PNG or a sorted start/end pair in a fresh directory."""
import shutil
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

from .composition import Composition
from .framing import clamp_highlights, grayscale, layout
from .project import require


def _chunk(tag, body):
    return (struct.pack(">I", len(body)) + tag + body
            + struct.pack(">I", zlib.crc32(tag + body)))


def png(pixels, width, height, gray):
    """8-bit RGB or grayscale, non-interlaced, filter type zero."""
    stride = width if gray else width * 3
    require(len(pixels) == stride*height, "png", "invalid buffer size")
    header = struct.pack(">IIBBBBB", width, height, 8, 0 if gray else 2, 0, 0, 0)
    rows = b"".join(b"\0" + pixels[i:i+stride] for i in range(0, len(pixels), stride))
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header)
            + _chunk(b"IDAT", zlib.compress(rows)) + _chunk(b"IEND", b""))


def _raster(folder, filters, size):
    result = subprocess.run(
        [shutil.which("ffmpeg") or "ffmpeg", "-nostdin", "-v", "error", "-xerror",
         "-i", "input.svg", "-vf", filters, "-frames:v", "1", "-f", "rawvideo",
         "-pix_fmt", "rgb24", "pipe:1"],
        cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, timeout=90)
    require(result.returncode == 0, "frame", result.stderr.decode(errors="replace")[-600:])
    require(len(result.stdout) == size, "frame", "incomplete RGB frame")
    return result.stdout


def prepare(doc, target, *, profile="source", at=0, end=None, prompt=None,
            crop=False, gray=False, sharpen=False):
    ticks = [at]
    require(0 <= at < doc["frames"], "at", "out of range")
    if profile == "pair":
        end = doc["frames"] - 1 if end is None else end
        require(at < end < doc["frames"], "end", "expected a later frame in the project")
        require(prompt and prompt.isprintable() and prompt.strip() and len(prompt) <= 1024,
                "prompt", "pair needs one printable line of up to 1024 characters")
        ticks.append(end)
    else:
        require(end is None and prompt is None, "pair", "end and prompt require the pair profile")
    w, h, filters = layout(doc["width"], doc["height"], profile, crop)
    require(not sharpen or w*h <= 4_194_304, "sharpen", "limit is 4 megapixels")
    target = Path(target)
    require(not target.exists() and not target.is_symlink(), str(target), "destination exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    scene = Composition(doc)
    if scene.rig:
        scene.rig.audit()
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        folder = Path(tmp)
        out = folder / "frames"
        out.mkdir()
        for index, tick in enumerate(ticks):
            (folder / "input.svg").write_bytes(scene.frame(tick))
            rgb = _raster(folder, filters, w*h*3)
            if sharpen:
                detail = _raster(folder, filters + ",unsharp=5:5:0.65:5:5:0", w*h*3)
                rgb = clamp_highlights(rgb, detail, w, h)
            pixels = grayscale(rgb) if gray else rgb
            (out / f"{index:04d}.png").write_bytes(png(pixels, w, h, gray))
        if profile == "pair":
            (out / "prompts.txt").write_bytes((prompt.strip() + "\n").encode("utf-8"))
        require(not target.exists() and not target.is_symlink(), str(target), "destination exists")
        out.rename(target)
    return {"directory": str(target), "profile": profile, "ticks": ticks, "size": [w, h]}
