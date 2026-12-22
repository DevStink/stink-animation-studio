"""Compile a motion score into an ordinary, independently renderable stink/2 shot."""
import os
import tempfile
from copy import deepcopy
from math import dist
from pathlib import Path

from .kinematics import curve, equivalent, solve, spring
from .pipeline import packed
from .project import MAX_BYTES, array, fields, number, read_json, require, validate
from .rig import Rig, identifier, named_map, point, project_point
from .timeline import pose


def keys_at(track, channels, length):
    array(track, "keys", 4096)
    times = []
    for key in track:
        fields(key, "key", ["at", *channels])
        t = key["at"]
        number(t, "at", 0, length, True)
        require(t > times[-1] if times else t == 0, "keys", "start at zero and increase")
        times.append(t)
    return times


def offset(layer, landmark):
    require(landmark in layer.get("landmarks", {}), layer["id"], "unknown landmark")
    return complex(*layer["landmarks"][landmark]) - complex(*layer.get("pivot", (0, 0)))


def rewrite(layer, **tracks):
    """Preserve all untouched channels, even when the old layer had sparse keys."""
    result = []
    for tick in range(len(next(iter(tracks.values())))):
        key = pose(layer["keys"], tick)
        for field, values in tracks.items():
            key[field] = round(values[tick], 6)
        if "joint" in layer:
            del key["x"], key["y"]
        for field in ("opacity", "scale"):
            if key[field] == 1:
                del key[field]
        result.append({"at": tick, **key})
    layer["keys"] = result


class Compiler:
    def __init__(self, source, score):
        fields(score, "motion", ["format", "name", "character"],
               ["gestures", "reaches", "springs", "props", "pins", "poses"])
        require(score["format"] == "stink/motion/1", "motion", "unknown format")
        self.master = Rig(source)
        self.doc = deepcopy(source)
        self.doc["name"] = score["name"]
        profile = self.doc["character"]
        require(profile["id"] == score["character"], "motion", "different character")
        if "poses" in score:
            profile["poses"] = deepcopy(score["poses"])
        self.n = self.doc["frames"]
        self.loop = profile.get("loop", False)
        require(self.n <= 4096, "frames", "bake supports up to 4096 ticks")
        for field, limit in (("gestures", 32), ("reaches", 8), ("springs", 32),
                             ("props", 16), ("pins", 16)):
            if field in score:
                array(score[field], field, limit)
        if "props" in score:
            for prop in score["props"]:
                require(isinstance(prop, dict) and "joint" not in prop, "prop", "expected scenery")
            self.doc["layers"].extend(deepcopy(score["props"]))
        self.rig = Rig(validate(self.doc))
        self.parts = self.rig.parts
        self.props = {p["id"] for p in score.get("props", [])}
        self.written = set()
        self.protected = set()
        self.goals = []
        self.contacts = []

    def layer(self, name):
        identifier(name, "part")
        require(name in self.parts, name, "unknown layer")
        return self.parts[name]

    def claim(self, name):
        layer = self.layer(name)
        require(name not in self.written and name not in self.protected,
                name, "conflicting driver or late dependency")
        self.written.add(name)
        return layer

    def gesture(self, op):
        fields(op, "gesture", ["bank", "keys", "curve"], ["delay"])
        parts = None
        for title, angles in named_map(op["bank"], "bank", 128):
            for name, angle in named_map(angles, title, 128):
                layer = self.layer(name)
                number(angle, name, *layer.get("limits", [-3600, 3600]))
            if parts is None:
                parts = list(angles)
            require(set(angles) == set(parts), title, "incomplete pose")
        keys = op["keys"]
        times = keys_at(keys, ["pose"], self.n)
        poses = []
        for key in keys:
            title = key["pose"]
            identifier(title, "pose")
            require(title in op["bank"], title, "unknown pose")
            poses.append(op["bank"][title])
        if "delay" in op:
            for name, delay in named_map(op["delay"], "delay", 128):
                require(name in parts, name, "delay outside gesture")
                number(delay, "delay", 0, self.n-1, True)
        for name in parts:
            delay = op.get("delay", {}).get(name, 0)
            values = curve(times, [p[name] for p in poses], self.n, op["curve"], self.loop)
            if delay:
                prefix = values[-delay:] if self.loop else [values[0]]*delay
                values = prefix + values[:-delay]
            rewrite(self.claim(name), angle=values)

    def reach(self, op):
        fields(op, "reach", ["upper", "lower", "end", "bend", "curve", "keys"])
        upper = self.claim(op["upper"])
        lower = self.claim(op["lower"])
        require("joint" in upper and lower.get("joint", {}).get("parent") == upper["id"],
                "reach", "expected adjacent attached bones")
        identifier(op["end"], "end")
        require(op["bend"] in ("cw", "ccw"), "bend", "choose cw or ccw")
        sign = 1 if op["bend"] == "cw" else -1
        first = offset(upper, lower["joint"]["anchor"])
        second = offset(lower, op["end"])
        base = upper["joint"]["parent"]
        ancestor = base
        while ancestor:
            self.protected.add(ancestor)
            ancestor = self.parts[ancestor].get("joint", {}).get("parent")
        times = keys_at(op["keys"], ["xy"], self.n)
        for key in op["keys"]:
            point(key["xy"], "target")
        axes = [curve(times, [k["xy"][i] for k in op["keys"]], self.n, op["curve"], self.loop)
                for i in (0, 1)]
        goals = list(zip(*axes))
        tracks = [[], []]
        for tick, xy in enumerate(goals):
            parent = self.rig.sample(tick)[base]
            origin = parent["landmarks"][upper["joint"]["anchor"]]
            axis = complex(*parent["matrix"][:2])
            target = (complex(*xy)-complex(*origin)) / axis
            scale = pose(upper["keys"], tick)["scale"]
            ratio = pose(lower["keys"], tick)["scale"]
            loc = f"{upper['id']} at {tick}"
            angles = solve(first*scale, second*scale*ratio, target, sign, loc)
            for layer, angle, track in zip((upper, lower), angles, tracks):
                prev = track[-1] if track else layer["keys"][0].get("angle", 0)
                track.append(equivalent(angle, prev, layer.get("limits", (-3600, 3600)),
                                        f"{layer['id']} at {tick}"))
        for layer, track in zip((upper, lower), tracks):
            require(not self.loop or abs(track[-1]-track[0]) <= 180, "reach", "loop discontinuity")
            rewrite(layer, angle=track)
        self.goals.append((lower["id"], op["end"], goals))

    def follow(self, op):
        fields(op, "spring", ["part", "driver", "hz", "damping", "gain", "bias"])
        layer = self.claim(op["part"])
        driver = self.layer(op["driver"])
        require(driver != layer, "spring", "cannot follow itself")
        self.protected.add(op["driver"])
        number(op["gain"], "gain", -20, 20)
        number(op["bias"], "bias", -3600, 3600)
        number(op["hz"], "hz", 0.05, self.doc["fps"]/2)
        number(op["damping"], "damping", 0.05, 0.9999)
        goals = [op["bias"] + op["gain"]*pose(driver["keys"], i)["angle"]
                 for i in range(self.n)]
        rewrite(layer, angle=spring(goals, self.doc["fps"], op["hz"], op["damping"], self.loop))

    def pin(self, op):
        fields(op, "pin", ["prop", "part", "landmark", "offset", "curve", "keys"], ["path_curve"])
        prop = self.layer(op["prop"])
        parent = self.layer(op["part"])
        identifier(op["landmark"], "landmark")
        require(prop["id"] in self.props and parent["id"] not in self.props,
                "pin", "attach a new prop to an existing part")
        require(all(name != prop["id"] for name, *_ in self.contacts), "pin", "duplicate prop")
        point(op["offset"], "offset")
        times = keys_at(op["keys"], ["weight"], self.n)
        weights = [key["weight"] for key in op["keys"]]
        for value in weights:
            number(value, "weight", 0, 1)
        mix = curve(times, weights, self.n, op["curve"], self.loop)
        mark = parent.get("landmarks", {}).get(op["landmark"])
        require(mark is not None, "pin", "unknown landmark")
        local = [u+v for u, v in zip(mark, op["offset"])]
        free = None
        if "path_curve" in op:
            poses = prop["keys"]
            free = [curve([k["at"] for k in poses], [k.get(axis, 0) for k in poses],
                          self.n, op["path_curve"], self.loop) for axis in ("x", "y")]
        xs, ys, contact = [], [], {}
        for tick, weight in enumerate(mix):
            matrix = self.rig.sample(tick)[op["part"]]["matrix"]
            xy = project_point(matrix, local)
            p = pose(prop["keys"], tick)
            if free:
                p["x"], p["y"] = free[0][tick], free[1][tick]
            xs.append(p["x"]*(1-weight)+xy[0]*weight)
            ys.append(p["y"]*(1-weight)+xy[1]*weight)
            if weight == 1:
                contact[tick] = xy
        require(contact, "pin", "no fully attached frame")
        rewrite(prop, x=xs, y=ys)
        self.contacts.append((prop["id"], contact))

    def finish(self):
        require(self.written or self.contacts, "motion", "no motion operations")
        validate(self.doc)
        self.rig.compare(self.master)
        audit = self.rig.audit()
        reach_error = contact_error = 0.0
        for tick in range(self.n):
            state = self.rig.sample(tick)
            for name, end, goals in self.goals:
                error = dist(state[name]["landmarks"][end], goals[tick])
                require(error < 0.001, f"{name} at {tick}", "missed IK target")
                reach_error = max(reach_error, error)
            for prop, contact in self.contacts:
                if tick in contact:
                    pivot = self.parts[prop].get("pivot", (0, 0))
                    actual = project_point(state[prop]["matrix"], pivot)
                    error = dist(actual, contact[tick])
                    require(error < 0.001, f"{prop} at {tick}", "lost contact")
                    contact_error = max(contact_error, error)
        return dict(frames=self.n, fps=self.doc["fps"], joints=audit["joints"], master_matched=True,
                    driven_angles=len(self.written), reach_checks=len(self.goals)*self.n,
                    max_reach_error_px=reach_error, max_contact_error_px=contact_error,
                    contact_frames={name: len(track) for name, track in self.contacts})


def resample(source, score, fps):
    """Move authored events to the new timebase before evaluating any controls."""
    old = source["fps"]
    number(fps, "fps", old, 120, True)
    length = source["frames"]
    require(length*fps % old == 0, "fps", "duration needs an integral frame count")
    require(length*fps // old <= 4096, "fps", "bake exceeds 4096 ticks")
    doc, motion = deepcopy(source), deepcopy(score)
    require(isinstance(motion, dict), "motion", "expected object")

    def convert(value, limit):
        number(value, "tick", 0, limit, True)
        return (2*value*fps + old) // (2*old)

    def track(entries, limit):
        array(entries, "track", 4096)
        for key in entries:
            require(isinstance(key, dict) and "at" in key, "key", "missing time")
            key["at"] = convert(key["at"], limit)

    for name in ("gestures", "reaches", "pins"):
        if name in motion:
            array(motion[name], name, 32)
            for op in motion[name]:
                require(isinstance(op, dict) and "keys" in op, name, "expected keys")
                track(op["keys"], length)
                if "delay" in op:
                    for part, delay in named_map(op["delay"], "delay", 128):
                        op["delay"][part] = convert(delay, length-1)
    if "props" in motion:
        array(motion["props"], "props", 16)
    for layer in doc["layers"] + motion.get("props", []):
        require(isinstance(layer, dict) and "keys" in layer, "layer", "expected keys")
        track(layer["keys"], length)
        if "exposures" in layer:
            track(layer["exposures"], length-1)
        if "max_step" in layer:
            number(layer["max_step"], "max_step", 0, 1000000)
            layer["max_step"] *= old / fps
    track(doc["character"]["poses"], length-1)
    if "poses" in motion:
        track(motion["poses"], length-1)
    doc["frames"], doc["fps"] = length*fps // old, fps
    return doc, motion


def compile_motion(source, score, fps=None):
    require(source["format"] == "stink/2", "motion", "requires a character project")
    if fps is not None:
        source, score = resample(source, score, fps)
    compiler = Compiler(source, score)
    for name, apply in (("gestures", compiler.gesture), ("reaches", compiler.reach),
                        ("springs", compiler.follow), ("pins", compiler.pin)):
        for op in score.get(name, []):
            apply(op)
    report = compiler.finish()
    return compiler.doc, report


def bake(source, path, output, fps=None):
    output = Path(output)
    require(not output.exists() and not output.is_symlink(), str(output), "destination exists")
    doc, report = compile_motion(source, read_json(path), fps)
    data = packed(doc) + b"\n"
    require(len(data) <= MAX_BYTES, "bake", "project exceeds 2 MB")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / "shot.json"
        staged.write_bytes(data)
        os.link(staged, output)
    return {"project": str(output), **report}
