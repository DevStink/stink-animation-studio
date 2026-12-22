"""Compose and verify the rooftop performance from a single simulation clock."""
from cmath import phase
from math import degrees
from pathlib import Path
import tempfile

from . import __version__, encoding
from .choreography import poses, BEATS, COUNT, axis, pair
from .film import score
from .pipeline import packed, digest, file_digest, filename
from .project import require
from .rooftop import Rooftop
from .synthesis import mix


def sound(doc, states):
    def pan(s, p):
        return round(max(-1, min(1, (p-s["camera"]).real*s["zoom"]/480)), 5)

    events = []
    fabric = []
    for i, s in enumerate(states):
        def add(voice, gain, point):
            events.append(dict(at=i, sound=voice, gain=gain, pan=pan(s, point)))
        for leg in s["legs"]:
            if leg["step"] == i:
                add("step", .195 if i == BEATS["land"] else .099, leg["ankle"])
        prev = states[max(0, i-1)]
        if i and s["contact"] and not prev["contact"]:
            add("touch", .068, s["bug"])
        if i == BEATS["sneeze"]:
            add("sneeze", .143, s["nose"])
        if i == BEATS["release"]:
            add("lift", .083, s["bug"])
        if i == BEATS["burst"]:
            add("burst", .153, s["bug"])
        if i in (BEATS["burst"]+5, BEATS["burst"]+20):
            add("lift", .036, s["bug"])
        if s["blink"] > .85 >= prev["blink"]:
            add("blink", .029, s["head"])
        if 0 < i < COUNT-1 and prev["wing"] > s["wing"] <= states[i+1]["wing"]:
            add("wing", .019 if not s["contact"] else .027, s["bug"])
        if i in (79, 93, 130, 303, 318, 442, 486, 509):
            add("rush", .042 if i < 155 else .033, s["bug"] if i > 400 else s["head"])
        p = s["arms"][1]["wrist"]
        v = abs(p-s["hip"]-prev["arms"][1]["wrist"]+prev["hip"])
        fabric.append((i*800, round(min(.014, v*.00075), 7), pan(s, p)))
    config = doc["audio"]
    score({"soundtrack": config, "fps": 60}, COUNT)
    combined = sorted(config["events"]+events, key=lambda v: v["at"])
    cues = score({"soundtrack": dict(config, events=combined), "fps": 60}, COUNT)
    cues["motions"] = [fabric]
    return cues


def audit(states, edges):
    """Check continuous segments, planted soles, tracked contacts and framing per tick."""
    require(len(states) == COUNT, "motion", "incomplete timeline")
    planted, previous, rows = {}, {}, []
    for i, s in enumerate(states):
        where = f"frame {i}"
        require(i == s["t"], where, "invalid clock")
        drift = stretch = rotation = 0.
        grounded = []
        for kind, size, mid, end in [("arms", 48, "elbow", "wrist"), ("legs", 58, "knee", "ankle")]:
            require(len(s[kind]) == 2, where, "missing limb")
            for j, limb in enumerate(s[kind]):
                for a, b in [("root", mid), (mid, end)]:
                    v = limb[b]-limb[a]
                    stretch = max(stretch, abs(abs(v)-size))
                    require(stretch < 1e-6, where, "segment length changed")
                    key = (kind, j, a)
                    rotation = max(rotation, abs(degrees(phase(v/previous.get(key, v)))))
                    previous[key] = v
        require(rotation < 25, where, "joint discontinuity")
        for j, foot in enumerate(s["legs"]):
            p = foot["ankle"]
            for v in (-17+17j, 30+17j):
                require((p+v*axis(foot["angle"])).imag <= 1e-6, where, "sole below roof")
            if foot["contact"]:
                anchor = planted.setdefault((j, foot["step"]), p.real)
                drift = max(drift, abs(p.real-anchor), abs(p.imag+17), abs(foot["angle"]))
                require(drift < 1e-5, where, "foot sliding or lifted")
                require(p.real+33 <= edges[0] or p.real-17 >= edges[1], where, "unsupported foot")
                grounded.append(j)
        pin = None
        if BEATS["nose"] <= i <= BEATS["sneeze"]:
            pin = s["nose"]
        if BEATS["finger"] <= i <= BEATS["release"]:
            pin = s["arms"][1]["tip"]
        error = 0 if pin is None else abs(pin-s["bug"])
        require(error < 1e-6 and s["contact"] == (pin is not None), where, "broken perch")
        for name in ("head", "bug"):
            screen = (s[name]-s["camera"])*s["zoom"]
            require(abs(screen.real) < 464 and abs(screen.imag) < 254, where, "subject outside frame")
        prior = states[max(i-1, 0)]
        require(abs(s["camera"]-prior["camera"]) < 18 and abs(s["zoom"]-prior["zoom"]) < .08,
                where, "camera jump")
        require(abs(s["bug"]-prior["bug"]) < 26 and abs(s["look"]-prior["look"]) < 7,
                where, "tracking jump")
        rows.append(dict(tick=i, hip=pair(s["hip"]), head=pair(s["head"]), wing=round(s["wing"], 6),
                         camera=pair(s["camera"]), zoom=round(s["zoom"], 6), bug=pair(s["bug"]),
                         planted=grounded, perch=s["contact"], drift=round(drift, 8),
                         stretch=round(stretch, 8), rotation=round(rotation, 5), pin=round(error, 8)))
    return rows


def build(doc):
    states = poses(doc)
    stage = Rooftop(doc, states)
    rows = audit(states, stage.edges)
    cues = sound(doc, states)
    return stage, rows, cues


def assets(doc, rows, cues):
    return {"motion.json": packed(rows)+b"\n", "cues.json": packed(cues)+b"\n",
            "audio.wav": mix(doc["audio"], cues)}


def manifest(doc, hashes, extra, preview, version=__version__):
    return packed(dict(studio=version, project_sha256=digest(packed(doc)),
                       frame_sha256=hashes, assets=extra, preview_sha256=preview))+b"\n"


def summary(hashes, rows, preview):
    return dict(frames=len(hashes), distinct=len(set(hashes)), preview=bool(preview),
                max_segment_error=max(r["stretch"] for r in rows),
                max_rotation=max(r["rotation"] for r in rows),
                max_foot_slide=max(r["drift"] for r in rows),
                max_contact_error=max(r["pin"] for r in rows),
                perched_frames=sum(r["perch"] for r in rows))


def render(doc, target, mp4=False):
    target = Path(target)
    require(not target.exists() and not target.is_symlink(), "render", "destination exists")
    stage, rows, cues = build(doc)
    if mp4:
        require(doc["height"] % 2 == 0, "mp4", "use an even height")
        require(all(encoding.doctor().values()), "mp4", "check local media tools")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp)/"scene"
        work.mkdir()
        total = 0
        hashes = []
        for i in range(COUNT):
            data = stage.frame(i)
            total += len(data)
            require(total <= 512000000, "render", "SVG budget exceeded")
            (work/filename(i)).write_bytes(data)
            hashes.append(digest(data))
        require(len(set(hashes)) == COUNT, "render", "repeated source")
        extra = {}
        for name, data in assets(doc, rows, cues).items():
            (work/name).write_bytes(data)
            extra[name] = digest(data)
        preview = None
        if mp4:
            encoding.hybrid_preview(work, doc)
            preview = file_digest(work/"preview.mp4")
        (work/"manifest.json").write_bytes(manifest(doc, hashes, extra, preview))
        require(not target.exists() and not target.is_symlink(), "render", "destination exists")
        work.rename(target)
    return summary(hashes, rows, preview)


def verify(doc, target, compare=False):
    folder = Path(target)
    require(folder.is_dir() and not folder.is_symlink(), "verify", "expected directory")
    expected = {filename(i) for i in range(COUNT)} | {
        "manifest.json", "motion.json", "audio.wav", "cues.json"}
    video = folder/"preview.mp4"
    require(not compare or video.exists(), "compare", "expected preview.mp4")
    if video.exists():
        expected.add(video.name)
    files = list(folder.iterdir())
    require(all(p.is_file() and not p.is_symlink() for p in files)
            and {p.name for p in files} == expected, "verify", "invalid output files")
    stage, rows, cues = build(doc)
    hashes = []
    for i in range(COUNT):
        h = digest(stage.frame(i))
        require(file_digest(folder/filename(i)) == h, filename(i), "changed frame")
        hashes.append(h)
    extra = {}
    for name, data in assets(doc, rows, cues).items():
        extra[name] = digest(data)
        require(file_digest(folder/name) == extra[name], name, "changed asset")
    preview = file_digest(video) if video.exists() else None
    recorded = file_digest(folder/"manifest.json")
    require(any(recorded == digest(manifest(doc, hashes, extra, preview, v))
                for v in (__version__, "0.6.1")),
            "verify", "manifest mismatch")
    if preview:
        encoding.inspect(folder, doc)
    result = summary(hashes, rows, preview)
    if compare:
        result.update(encoding.compare_frames(folder, doc))
    return result
