"""Publish a generated video or expose externally drawn cels with a shared film clock."""
import re
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from . import __version__, encoding, generation
from .audio import RATE, DURATIONS, sample_at
from .pipeline import packed, digest, file_digest
from .project import array, fields, number, read_json, require
from .synthesis import mix


def program(doc):
    if isinstance(doc, dict) and doc.get("format") == "stink/generation/1":
        generation.check_request(doc)
        return [(0, i) for i in range(doc["frames"])]
    fields(doc, "film", ["format", "fps", "width", "height", "shots"], ["soundtrack"])
    require(doc["format"] == "stink/film/1", "film", "unknown format")
    number(doc["fps"], "fps", 1, 60, True)
    for name in ("width", "height"):
        number(doc[name], name, 16, 2048, True)
        require(doc[name] % 2 == 0, name, "expected even size")
    array(doc["shots"], "shots", 32)
    timeline = []
    for index, shot in enumerate(doc["shots"]):
        fields(shot, "shot", ["rows", "columns", "inset", "exposures"], ["prompt"])
        if "prompt" in shot:
            text = shot["prompt"]
            require(isinstance(text, str) and 0 < len(text) <= 5000 and text.isprintable(),
                    "prompt", "expected a line of art direction")
        for name in ("rows", "columns"):
            number(shot[name], name, 1, 16, True)
        number(shot["inset"], "inset", 0, 64, True)
        array(shot["exposures"], "exposures", 256)
        for pair in shot["exposures"]:
            require(isinstance(pair, list) and len(pair) == 2, "exposure", "expected [cel, ticks]")
            cell, length = pair
            number(cell, "cel", 0, shot["rows"]*shot["columns"]-1, True)
            number(length, "ticks", 1, doc["fps"]*3, True)
            timeline.extend([(index, cell)]*length)
            require(len(timeline) <= min(1800, doc["fps"]*60), "film", "timeline too long")
    require(2 <= len(set(timeline)) <= 360, "film", "expected 2 to 360 source cels")
    require(len(set(timeline))*doc["width"]*doc["height"] <= 300000000, "film", "frame budget")
    return timeline


def score(doc, frames):
    cfg = doc["soundtrack"]
    fields(cfg, "soundtrack", ["seed", "level", "space", "events"], ["wind", "city"])
    number(cfg["seed"], "seed", 0, 2**32-1, True)
    number(cfg["level"], "level", 0, 8)
    for name in ("space", "wind", "city"):
        number(cfg.get(name, 0), name, 0, 1)
    array(cfg["events"], "events", 1024)
    events = []
    budget = 0
    for cue in cfg["events"]:
        fields(cue, "event", ["at", "sound", "gain", "pan"], ["pitch"])
        number(cue["at"], "at", 0, frames-1, True)
        number(cue["gain"], "gain", 0, 1)
        number(cue["pan"], "pan", -1, 1)
        number(cue.get("pitch", 69), "pitch", 20, 100, True)
        require(isinstance(cue["sound"], str) and cue["sound"] in DURATIONS, "sound", "unknown")
        budget += round(DURATIONS[cue["sound"]]*RATE)
        require(budget <= 32000000, "score", "voice budget exceeded")
        events.append(dict(cue, sample=sample_at(cue["at"], doc["fps"])))
    return dict(rate=RATE, samples=sample_at(frames, doc["fps"]), loop=False,
                motions=[], events=events)


def cell_rect(size, shot, cell):
    w, h = size
    pad = shot["inset"]
    cols, rows = shot["columns"], shot["rows"]
    row, col = divmod(cell, cols)
    x, y = col*w//cols+pad, row*h//rows+pad
    width, height = (col+1)*w//cols-pad-x, (row+1)*h//rows-pad-y
    require(min(width, height) >= 16, "sheet", "too small for grid and inset")
    return width, height, x, y


def decode_sheet(path):
    require(path.is_file() and path.stat().st_size <= 32000000, "sheet", "expected a local PNG")
    data = path.read_bytes()
    require(len(data) >= 33 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR",
            "sheet", "expected PNG")
    w, h = struct.unpack(">II", data[16:24])
    require(16 <= w <= 8192 and 16 <= h <= 8192 and w*h <= 20000000, "sheet", "invalid size")
    return data, (w, h)


def extract(doc, source, rect, dst):
    crop = ":".join(map(str, rect))
    w, h = doc["width"], doc["height"]
    vf = (f"format=rgb24,crop={crop},scale={w}:{h}:force_original_aspect_ratio=increase:"
          f"flags=lanczos,crop={w}:{h},setsar=1")
    args = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", "-f", "image2pipe",
            "-c:v", "png", "-i", "pipe:0", "-vf", vf, "-frames:v", "1", "-threads", "1",
            "-f", "image2", "-update", "1", str(dst)]
    result = subprocess.run(args, input=source, capture_output=True, timeout=60)
    require(result.returncode == 0 and dst.is_file(), "sheet", result.stderr.decode(errors="replace")[-500:])


def encode(folder, spec):
    opts = ["-an"]
    if "audio" in spec:
        opts = ["-i", "audio.wav", "-map", "0:v", "-map", "1:a", "-c:a", "aac",
                "-b:a", "384k", "-movie_timescale", str(RATE)]
    encoding.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", "-framerate",
                  str(spec["fps"]), "-start_number", "0", "-i", "frame-%06d.png", *opts,
                  "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "15", "-movflags",
                  "+faststart", "preview.mp4"], folder)
    encoding.inspect(folder, spec)


def clock(doc, timeline):
    spec = {k: doc[k] for k in ("width", "height", "fps")}
    spec["frames"] = len(timeline)
    if "soundtrack" in doc:
        spec["audio"] = True
    return spec


def frame(i):
    return f"frame-{i:06d}.png"


def render(doc, target, *, sheets=(), weights=None, first=None, last=None, offload=False, session=None):
    timeline = program(doc)
    spec = clock(doc, timeline)
    cues = score(doc, len(timeline)) if "audio" in spec else None
    target = Path(target)
    require(not target.exists() and not target.is_symlink(), "film", "destination exists")
    require(shutil.which("ffmpeg") and shutil.which("ffprobe"), "film", "missing media tools")
    generated = "mode" in doc
    if generated:
        require(not sheets, "film", "generation does not take exposure sheets")
    else:
        require(len(sheets) == len(doc["shots"]) and not any([weights, first, last, offload, session]),
                "film", "supply exactly one PNG sheet per shot and no inference options")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp)/"film"
        work.mkdir()
        if generated:
            frames, info = generation.infer(doc, weights, first, last, offload, session=session)
            for i, picture in enumerate(frames):
                picture.save(work/frame(i), format="PNG")
        else:
            info = {"sheet_sha256": []}
            cache = {}
            active = None
            for i, (index, cell) in enumerate(timeline):
                if active != index:
                    source, size = decode_sheet(sheets[index])
                    info["sheet_sha256"].append(digest(source))
                    active = index
                key = (index, cell)
                if key in cache:
                    os.link(cache[key], work/frame(i))
                else:
                    rect = cell_rect(size, doc["shots"][index], cell)
                    extract(doc, source, rect, work/frame(i))
                    cache[key] = work/frame(i)
        hashes = [file_digest(work/frame(i)) for i in range(len(timeline))]
        require(len(set(hashes)) > 1, "film", "all frames identical")
        manifest = dict(studio=__version__, project_sha256=digest(packed(doc)),
                        source=info, frame_sha256=hashes, clock=spec)
        if cues:
            data = mix(doc["soundtrack"], cues)
            (work/"audio.wav").write_bytes(data)
            manifest["audio_sha256"] = digest(data)
        encode(work, spec)
        manifest["preview_sha256"] = file_digest(work/"preview.mp4")
        (work/"manifest.json").write_bytes(packed(manifest)+b"\n")
        require(not target.exists() and not target.is_symlink(), "film", "destination exists")
        work.rename(target)
    return {"frames": len(timeline), "distinct": len(set(hashes)), "clock": spec, "source": info}


def validate_source(doc, source):
    require(isinstance(source, dict), "source", "expected input record")

    def sha(value):
        return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)

    if "shots" in doc:
        fields(source, "source", ["sheet_sha256"])
        hashes = source["sheet_sha256"]
        require(isinstance(hashes, list) and len(hashes) == len(doc["shots"]) and
                all(map(sha, hashes)), "source", "invalid sheet records")
        return
    keys = ["snapshot_sha256"]
    if doc["mode"] != "text":
        keys.append("image_sha256")
    if doc["mode"] == "endpoints":
        keys.append("last_image_sha256")
    fields(source, "source", [*keys, "pipeline", "packages", "cuda", "bfloat16", "offload"])
    expected = "WanPipeline" if doc["mode"] == "text" else "WanImageToVideoPipeline"
    require(all(sha(source[k]) for k in keys) and source["pipeline"] == expected
            and source["cuda"] is True and source["bfloat16"] is True
            and isinstance(source["offload"], bool) and isinstance(source["packages"], dict)
            and all(source["packages"].get(k) for k in ("diffusers", "torch", "transformers")),
            "source", "invalid inference record")


def replay(doc, timeline, sheets, recorded, hashes):
    require("shots" in doc and len(sheets) == len(doc["shots"]),
            "film", "supply one original sheet per shot")
    with tempfile.TemporaryDirectory() as temp:
        active = None
        seen = set()
        for i, key in enumerate(timeline):
            if key in seen:
                continue
            index, cell = key
            if active != index:
                data, size = decode_sheet(sheets[index])
                require(digest(data) == recorded[index], "source", "sheet changed")
                active = index
            dst = Path(temp)/frame(i)
            extract(doc, data, cell_rect(size, doc["shots"][index], cell), dst)
            require(file_digest(dst) == hashes[i], frame(i), "replay differs")
            seen.add(key)


def verify(doc, folder, sheets=()):
    timeline = program(doc)
    spec = clock(doc, timeline)
    folder = Path(folder)
    require(folder.is_dir() and not folder.is_symlink(), "film", "expected directory")
    files = {frame(i) for i in range(len(timeline))} | {"manifest.json", "preview.mp4"}
    if "audio" in spec:
        files.add("audio.wav")
    entries = list(folder.iterdir())
    require({f.name for f in entries} == files and all(f.is_file() and not f.is_symlink()
            for f in entries), "film", "unexpected or missing assets")
    m = read_json(folder/"manifest.json")
    require(isinstance(m, dict) and m.get("project_sha256") == digest(packed(doc))
            and m.get("clock") == spec, "film", "project mismatch")
    require(m.get("studio") in (__version__, "0.6.1", "0.6.0"), "film", "unexpected manifest version")
    validate_source(doc, m.get("source"))
    hashes = [file_digest(folder/frame(i)) for i in range(len(timeline))]
    require(hashes == m.get("frame_sha256") and len(set(hashes)) > 1, "film", "changed frame")
    seen = {}
    for i, key in enumerate(timeline):
        require(hashes[i] == seen.setdefault(key, hashes[i]), frame(i), "inconsistent cel")
        if i == 0 or hashes[i] != hashes[i-1]:
            _, size = decode_sheet(folder/frame(i))
            require(size == (spec["width"], spec["height"]), frame(i), "wrong frame size")
    if sheets:
        replay(doc, timeline, sheets, m["source"].get("sheet_sha256"), hashes)
    if "audio" in spec:
        audio = mix(doc["soundtrack"], score(doc, len(timeline)))
        require(m.get("audio_sha256") == digest(audio) == file_digest(folder/"audio.wav"),
                "film", "audio mismatch")
    require(m.get("preview_sha256") == file_digest(folder/"preview.mp4"), "film", "preview mismatch")
    encoding.inspect(folder, spec)
    return {"verified": len(hashes), "distinct": len(set(hashes)),
            "preview_checked": True, "sheets_replayed": len(sheets)}
