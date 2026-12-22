"""Compile cinematic cuts, painted anchors and a 60 Hz performance into paired takes."""
from pathlib import Path
from math import dist
from . import film, hybrid
from .choreography import COUNT, BEATS, pair
from .generation import check_request
from .pipeline import digest
from .project import number, require, fields, array


def guide(state):
    """World-space reference. The sight line and camera belong to the blocking pass."""
    out = {name: pair(state[name]) for name in ("nose", "hip", "head", "camera", "bug")}
    for k in ("lean", "look", "tuft", "cord", "tail", "wing", "blink", "zoom"):
        out[k] = round(state[k], 6)
    for field, joints in (("arms", ("root", "elbow", "wrist", "tip")),
                          ("legs", ("root", "knee", "ankle"))):
        out[field] = [{**{j: pair(limb[j]) for j in joints}, "angle": round(limb["angle"], 5),
                       **{k: limb[k] for k in ("contact", "step", "opening") if k in limb}}
                      for limb in state[field]]
    return out


def travel(control, shot):
    """Screen travel of the performers visible in this camera setup."""
    if shot <= 1:
        points = [control["hip"], control["head"]]
        points.extend(arm["wrist"] for arm in control["arms"])
        points.extend(leg["ankle"] for leg in control["legs"])
    elif shot <= 3:
        points = [control["nose"], control["head"], control["bug"]]
    elif shot == 4:
        points = [control["arms"][1]["tip"], control["bug"]]
    else:
        points = [control["bug"]]
    return [tuple((v-c)*control["zoom"] for v, c in zip(pt, control["camera"])) for pt in points]


def cadence(controls, rows, a, b, shot):
    points = [travel(p, shot) for p in controls[a:b+1]]
    speeds = [sum(map(dist, u, v))/len(u) for u, v in zip(points, points[1:])]
    total = sum(speeds)
    elapsed = 0
    for i, speed in enumerate(speeds, 1):
        elapsed += speed
        rows[a+i]["speed"] = round(speed, 6)
        rows[a+i]["progress"] = round(elapsed/total if total else i/(b-a), 6)
    if total < 5 or b-a < 12:
        return ""
    halfway = next(t-a for t in range(a+1, b+1) if rows[t]["progress"] >= .5)
    if halfway < .40*(b-a):
        return "Carry most movement early, then ease out."
    if halfway > .60*(b-a):
        return "Begin gently and accelerate into the final movement."
    return ""


def describe(start, end, states, cues):
    hits = [e["at"] for e in cues["events"] if e["sound"] == "step" and start < e["at"] <= end]
    parts = []
    if end <= BEATS["land"] and hits:
        parts.append("Timed footfalls at " + ", ".join(
            f"{round(100*(t-start)/(end-start))}%" for t in hits) + " of this shot.")
    if all(s["contact"] for s in states[start:end+1]):
        target = "nose" if end <= BEATS["sneeze"] else "fingertip"
        parts.append(f"Keep butterfly feet on the same {target} throughout.")
    if end < BEATS["finger"] and max(s["blink"] for s in states[start:end+1]) > .93:
        parts.append("Let the eyelids close naturally with the action.")
    return " ".join(parts)


def caption(value):
    require(isinstance(value, str) and value.isprintable() and value.strip(), "direction", "bad text")
    return value


def compile_edit(edit, motion, source):
    fields(edit, "edit", ["format", "seed", "steps", "guidance", "style", "negative", "shots"])
    require(edit["format"] == "stink/direction/1", "edit", "unknown format")
    number(edit["seed"], "seed", 0, 2**32-100, True)
    original = film.program(source)
    array(edit["shots"], "shots", 6)
    require(len(edit["shots"]) == len(source["shots"]) == 6, "edit", "expected six shots")
    stage, rows, cues = hybrid.build(motion)
    controls = [guide(s) for s in stage.states]
    for row in rows:
        row.update(shot=None, take=None, sample=row["tick"]*800)
    anchors, takes = [], []
    cursor = 0
    for index, shot in enumerate(edit["shots"]):
        fields(shot, "shot", ["name", "keys", "actions", "join"])
        caption(shot["name"])
        join = shot["join"]
        require(type(join) is bool and (not join or index > 0), "shot", "invalid join")
        keys, actions = shot["keys"], shot["actions"]
        array(keys, "keys", 10)
        array(actions, "actions", 9)
        require(len(keys) == len(actions)+1, "shot", "one direction per pair")
        for j, key in enumerate(keys):
            require(isinstance(key, list) and len(key) == 2, "key", "expected tick and original cel")
            tick, frame = key
            number(tick, "tick", 0, COUNT-1, True)
            number(frame, "source frame", 0, len(original)-1, True)
            if j == 0:
                require(tick == cursor-int(join), "cut", "gap or overlap")
                if join:
                    require(anchors[-1]["source"] == frame, "join", "different shared key")
                    continue
            require(original[frame][0] == index, "source", "wrong shot")
            if j:
                require(tick > keys[j-1][0] and frame > keys[j-1][1], "key", "unordered action")
            anchors.append(dict(tick=tick, source=frame, shot=index))
        for j, action in enumerate(actions):
            a, b = keys[j][0], keys[j+1][0]
            shared = bool(j or join)
            extra = (a-b) % 4
            require(not shared or extra == 0, "join", "shared anchor off latent grid")
            size = b-a+extra+1
            if not shared:
                rows[a].update(speed=0, progress=0)
            pace = cadence(controls, rows, a, b, index)
            line = " ".join(filter(None, [caption(action), describe(a, b, stage.states, cues),
                                         pace, caption(edit["style"])]))
            job = dict(format="stink/generation/1", mode="endpoints", width=1280, height=720,
                       fps=60, frames=size, seed=edit["seed"]+len(takes), steps=edit["steps"],
                       guidance=edit["guidance"], prompt=line, negative=caption(edit["negative"]))
            check_request(job)
            take = dict(id=len(takes), shot=index, first=a, last=b, trim=extra+int(shared),
                        start=cursor, cut=not shared, job=job)
            require(cursor+size-take["trim"] == b+1, "timing", "sample mismatch")
            for t in range(cursor, b+1):
                rows[t].update(shot=index, take=len(takes), local=t-a+extra,
                               cut=not shared and t == cursor)
            takes.append(take)
            cursor = b+1
    require(cursor == COUNT and set(BEATS.values()) <= {a["tick"] for a in anchors},
            "timeline", "incomplete timeline or missing performance beat")
    return dict(takes=takes, anchors=anchors, motion=rows, controls=controls, cues=cues)


def key(t):
    return f"key-{t:03}.png"


def reference(t):
    return f"ref-{t:03}.png"


def art_list(plan):
    return ["turnaround.png", "roof.png"] + [
        name(a["tick"]) for a in plan["anchors"] for name in (key, reference)]


def validate_art(plan, path):
    """The pack carries private masters, source comparisons and no executable configuration."""
    path = Path(path)
    expected = set(art_list(plan))
    require(path.is_dir() and not path.is_symlink() and {p.name for p in path.iterdir()} == expected,
            "art", "incomplete or unexpected files")
    result = {}
    for name in sorted(expected):
        p = path/name
        require(not p.is_symlink(), "art", "linked image")
        data, (w, h) = film.decode_sheet(p)
        if name.startswith("key-"):
            require(w >= 1280 and h >= 720 and abs(w/h-16/9) < .02, name, "expected wide master")
        elif name.startswith("ref-"):
            require((w, h) == (1152, 768), name, "expected original shot")
        result[name] = digest(data)
    hashes = [result[k] for k in result if k.startswith("key-")]
    require(len(hashes) == len(set(hashes)), "art", "repeated painted anchor")
    return result
