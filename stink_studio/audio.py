"""Compile drawing changes, joint speed and prop contact on the picture clock."""
from math import dist

from .project import array, fields, number, require
from .rig import Rig, identifier, point, project_point

RATE = 48000
DURATIONS = {"wing": .094, "blink": .065, "touch": .95, "lift": .63,
             "step": .21, "rush": .48, "sneeze": .36, "burst": .8,
             "keys": 1.6, "bass": .84, "pluck": .95, "kick": .37, "brush": .23, "hat": .077}


def sample_at(tick, rate):
    """Nearest sample from absolute time. Never accumulate rounded frame lengths."""
    return (2*tick*RATE + rate)//(2*rate)


def check_audio(doc):
    a = doc["audio"]
    fields(a, "audio", ["format", "seed", "level", "space"],
           ["wind", "city", "motions", "triggers", "score"])
    require(a["format"] == "stink/audio/1", "audio", "unknown format")
    require(len(a) > 4, "audio", "add a sound layer")
    number(a["seed"], "seed", 0, 2**32-1, True)
    number(a["level"], "level", 0, 8)
    number(a["space"], "space", 0, 1)
    for name in ("wind", "city"):
        number(a.get(name, 0), name, 0, 1)
    require(doc["frames"] <= 120*doc["fps"], "audio", "maximum shot length is 120 seconds")
    layers = {p["id"]: p for p in doc["layers"]}

    def layer(name):
        identifier(name, "layer")
        require(name in layers, name, "unknown audio layer")
        return layers[name]

    def tracks(name, limit):
        if name in a:
            array(a[name], name, limit)
        return a.get(name, [])

    for m in tracks("motions", 4):
        fields(m, "motion", ["layer", "offset", "speed", "gain"])
        layer(m["layer"])
        point(m["offset"], "offset")
        number(m["speed"], "speed", 1, 100000)
        number(m["gain"], "gain", 0, 1)
    for t in tracks("triggers", 24):
        require(isinstance(t, dict), "trigger", "expected an object")
        common = ["layer", "gain", "sound"]
        if "drawing" in t:
            fields(t, "drawing cue", common + ["drawing"], ["speed"])
            if "speed" in t:
                number(t["speed"], "speed", 1, 100000)
            target = layer(t["layer"])
            identifier(t["drawing"], "drawing")
            require(t["drawing"] in ("base", *target.get("drawings", {})),
                    "drawing", "unknown exposure")
        else:
            fields(t, "contact cue", common + ["part", "landmark", "offset", "edge", "distance"])
            layer(t["layer"])
            parent = layer(t["part"])
            identifier(t["landmark"], "landmark")
            require(t["landmark"] in parent.get("landmarks", {}), "audio", "unknown landmark")
            point(t["offset"], "offset")
            number(t["distance"], "distance", 0, 4096)
            require(t["edge"] in ("enter", "leave"), "edge", "unknown transition")
        require(t["sound"] in ("wing", "blink", "touch", "lift"), "trigger", "unknown sound")
        number(t["gain"], "gain", 0, 1)
    if "score" in a:
        score = a["score"]
        fields(score, "score", ["clock", "gain", "notes"])
        clock = score["clock"]
        number(clock, "clock", 1, RATE, True)
        number(score["gain"], "gain", 0, 1)
        array(score["notes"], "notes", 2048)
        for note in score["notes"]:
            fields(note, "note", ["at", "voice", "pitch", "gain", "pan"])
            number(note["at"], "at", 0, clock*120, True)
            require(sample_at(note["at"], clock) < sample_at(doc["frames"], doc["fps"]),
                    "note", "outside shot")
            require(note["voice"] in ("keys", "bass", "pluck", "kick", "brush", "hat"),
                    "note", "unknown voice")
            number(note["pitch"], "pitch", 20, 100, True)
            number(note["gain"], "gain", 0, 1)
            number(note["pan"], "pan", -1, 1)


def compile_cues(doc):
    a = doc["audio"]
    rig = Rig(doc)
    fps, frames = doc["fps"], doc["frames"]
    total = sample_at(frames, fps)
    loop = doc["character"].get("loop", False)
    events, curves = [], [[] for m in a.get("motions", [])]
    cost = 0

    def add(sample, sound, gain, pan, **details):
        nonlocal cost
        cost += round(DURATIONS[sound]*RATE)
        require(cost <= 32000000, "audio", "voice budget exceeded")
        events.append(dict(sample=sample, sound=sound, gain=round(gain, 7),
                           pan=round(pan, 7), **details))

    def active(t, state):
        source = state[t["layer"]]
        if "drawing" in t:
            return source["drawing"] == t["drawing"]
        part = t["part"]
        mark = rig.parts[part]["landmarks"][t["landmark"]]
        local = [u+v for u, v in zip(mark, t["offset"])]
        xy = project_point(state[part]["matrix"], local)
        return dist(xy, source["matrix"][4:]) <= t["distance"]

    def pan(x):
        return .78*max(-1, min(1, 2*x/doc["width"]-1))

    prev = rig.sample(frames-1) if loop else None
    for tick in range(frames):
        state = rig.sample(tick)
        sample = sample_at(tick, fps)
        for t in a.get("triggers", []):
            now = active(t, state)
            before = prev is not None and active(t, prev)
            source = state[t["layer"]]
            if before != now and now == (t.get("edge", "enter") == "enter"):
                gain = t["gain"]*source["opacity"]
                if "speed" in t and prev:
                    velocity = fps*dist(source["matrix"][4:], prev[t["layer"]]["matrix"][4:])
                    gain *= .42+.58*min(1, velocity/t["speed"])
                add(sample, t["sound"], gain, pan(source["matrix"][4]),
                    frame=tick, layer=t["layer"], edge=t.get("edge", "enter"))
        for m, curve in zip(a.get("motions", []), curves):
            part = state[m["layer"]]
            xy = project_point(part["matrix"], m["offset"])
            last = project_point(prev[m["layer"]]["matrix"], m["offset"]) if prev else xy
            speed = dist(xy, last)*fps
            gain = m["gain"]*part["opacity"]*min(1, speed/m["speed"])**1.4
            curve.append([sample, round(gain, 7), round(pan(xy[0]), 7)])
        prev = state
    if "score" in a:
        score = a["score"]
        for n in score["notes"]:
            add(sample_at(n["at"], score["clock"]), n["voice"], n["gain"]*score["gain"],
                n["pan"], pitch=n["pitch"])
    return dict(rate=RATE, samples=total, loop=loop, events=sorted(events, key=lambda e: e["sample"]),
                motions=curves)
