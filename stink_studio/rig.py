"""Character space, drawing exposures and authored pose checks for stink/2."""
from bisect import bisect_right
from math import cos, dist, hypot, radians, sin

from .project import IDENT, array, fields, number, require, shape
from .timeline import pose


def compose(parent, child):
    """OpenToonz TAffine product adapted to SVG coefficient order (BSD-3-Clause)."""
    a, b, c, d, x, y = parent
    e, f, g, h, u, v = child
    return (a*e + c*f, b*e + d*f, a*g + c*h, b*g + d*h,
            a*u + c*v + x, b*u + d*v + y)


def project_point(matrix, point):
    """Tahoma2D TAffine point transform adapted for SVG tuples (BSD-3-Clause)."""
    a, b, c, d, x, y = matrix
    u, v = point
    return a*u + c*v + x, b*u + d*v + y


def identifier(value, loc):
    require(isinstance(value, str) and IDENT.fullmatch(value), loc, "expected identifier")


def point(value, loc):
    require(isinstance(value, list) and len(value) == 2, loc, "expected [x, y]")
    for n in value:
        number(n, loc, -20000, 20000)


def named_map(data, loc, limit):
    require(isinstance(data, dict) and 1 <= len(data) <= limit, loc, "invalid map size")
    for name in data:
        identifier(name, loc)
    return data.items()


def check_layer(layer):
    loc = layer["id"]
    if "pivot" in layer:
        point(layer["pivot"], loc + ".pivot")
    if "landmarks" in layer:
        for name, xy in named_map(layer["landmarks"], loc + ".landmarks", 32):
            point(xy, loc + "." + name)
    if "max_step" in layer:
        number(layer["max_step"], loc + ".max_step", 0, 1000000)
        require("landmarks" in layer, loc, "max_step needs landmarks")
    if "limits" in layer:
        limits = layer["limits"]
        require(isinstance(limits, list) and len(limits) == 2, loc, "expected angle limits")
        for n in limits:
            number(n, loc, -3600, 3600)
        for key in layer["keys"]:
            number(key.get("angle", 0), f"{loc} angle at {key['at']}", *limits)
    if "joint" in layer:
        joint = layer["joint"]
        fields(joint, loc + ".joint", ["parent", "anchor"])
        for value in joint.values():
            identifier(value, loc + ".joint")
        require(all("x" not in k and "y" not in k for k in layer["keys"]),
                loc, "attached layers use the parent anchor instead of translation")
    require(("drawings" in layer) == ("exposures" in layer), loc,
            "drawings and exposures must be supplied together")
    if "drawings" in layer:
        for name, shapes in named_map(layer["drawings"], loc + ".drawings", 32):
            require(name != "base", loc, "base is reserved for the original shapes")
            array(shapes, loc + "." + name, 512)
            for i, item in enumerate(shapes):
                shape(item, f"{loc}.{name}[{i}]")


def order(layers):
    """Resolve parent-first transforms without changing the scene's paint order."""
    result = {}
    active = set()

    def visit(name):
        if name in result:
            return
        require(name not in active, name, "cyclic joint")
        active.add(name)
        layer = layers[name]
        if "joint" in layer:
            joint = layer["joint"]
            parent = joint["parent"]
            require(parent in layers, name, "missing parent")
            require(joint["anchor"] in layers[parent].get("landmarks", {}), name, "missing anchor")
            visit(parent)
        active.remove(name)
        result[name] = layer

    for name in layers:
        visit(name)
    return result


def check_character(doc):
    profile = doc["character"]
    fields(profile, "character", ["id", "root", "poses"], ["loop", "clearances"])
    identifier(profile["id"], "character.id")
    identifier(profile["root"], "character.root")
    require(type(profile.get("loop", False)) is bool, "loop", "expected boolean")
    layers = {layer["id"]: layer for layer in doc["layers"]}
    root = profile["root"]
    require(root in layers and "joint" not in layers[root], root, "invalid character root")
    for name, layer in layers.items():
        check_layer(layer)
        if "exposures" in layer:
            array(layer["exposures"], name, 4096)
            last = -1
            for entry in layer["exposures"]:
                fields(entry, name, ["at", "drawing"])
                at = entry["at"]
                number(at, name, 0, doc["frames"]-1, True)
                require(at > last and (last >= 0 or at == 0), name, "invalid exposure timing")
                last = at
                identifier(entry["drawing"], name)
                require(entry["drawing"] == "base" or entry["drawing"] in layer["drawings"],
                        name, "unknown drawing")
    members = {root}
    for name, layer in order(layers).items():
        if "joint" in layer:
            require(layer["joint"]["parent"] in members, name, "joint outside character")
            members.add(name)
    if "clearances" in profile:
        array(profile["clearances"], "clearances", 128)
        pairs = set()
        for rule in profile["clearances"]:
            fields(rule, "clearance", ["a", "b", "min"])
            number(rule["min"], "min", 0, 1000000)
            for label in ("a", "b"):
                path = rule[label]
                require(isinstance(path, str) and path.count(".") == 1,
                        "clearance", "expected part.landmark")
                part, mark = path.split(".")
                require(part in members and mark in layers[part].get("landmarks", {}),
                        "clearance", "unknown landmark")
            pair = frozenset((rule["a"], rule["b"]))
            require(len(pair) == 2 and pair not in pairs, "clearance", "duplicate landmark pair")
            pairs.add(pair)
    array(profile["poses"], "poses", 128)
    seen = set()
    for ref in profile["poses"]:
        fields(ref, "pose", ["id", "at"], ["angles", "drawings"])
        identifier(ref["id"], "pose.id")
        require(ref["id"] not in seen, ref["id"], "duplicate pose")
        seen.add(ref["id"])
        number(ref["at"], ref["id"], 0, doc["frames"]-1, True)
        require("angles" in ref or "drawings" in ref, ref["id"], "empty pose")
        for kind in ("angles", "drawings"):
            if kind in ref:
                for name, value in named_map(ref[kind], ref["id"], 128):
                    require(name in members, name, "unknown character part")
                    if kind == "angles":
                        number(value, name, -3600, 3600)
                    else:
                        identifier(value, name)
                        require(value == "base" or value in layers[name].get("drawings", {}),
                                name, "unknown pose drawing")


def drawing_at(layer, tick):
    if "exposures" not in layer:
        return "base"
    track = layer["exposures"]
    i = bisect_right(track, tick, key=lambda k: k["at"]) - 1
    return track[i]["drawing"]


class Rig:
    def __init__(self, doc):
        require(doc["format"] == "stink/2", "rig", "requires a stink/2 character project")
        self.doc = doc
        self.parts = order({layer["id"]: layer for layer in doc["layers"]})

    def sample(self, tick):
        number(tick, "tick", 0, self.doc["frames"]-1, True)
        state = {}
        for name, layer in self.parts.items():
            p = pose(layer["keys"], tick)
            x, y = p["x"], p["y"]
            joint = layer.get("joint")
            if joint:
                parent = joint["parent"]
                x, y = self.parts[parent]["landmarks"][joint["anchor"]]
            u, v = layer.get("pivot", (0, 0))
            angle = radians(p["angle"])
            a, b = p["scale"]*cos(angle), p["scale"]*sin(angle)
            matrix = (a, b, -b, a, x-a*u+b*v, y-b*u-a*v)
            opacity = p["opacity"]
            if joint:
                matrix = compose(state[parent]["matrix"], matrix)
                opacity *= state[parent]["opacity"]
            require(1e-6 <= hypot(*matrix[:2]) <= 4096 and max(map(abs, matrix[4:])) <= 1e8,
                    f"{name} at {tick}", "world transform exceeds bounds")
            marks = {key: project_point(matrix, xy)
                     for key, xy in layer.get("landmarks", {}).items()}
            state[name] = dict(matrix=matrix, opacity=opacity, landmarks=marks,
                               angle=p["angle"], drawing=drawing_at(layer, tick))
        return state

    def design(self):
        """Stable character features shared across shots. Exclude animation tracks and scenery."""
        root = self.doc["character"]["root"]
        parts = [{k: v for k, v in layer.items() if k not in ("keys", "exposures", "max_step")}
                 for layer in self.doc["layers"] if layer["id"] == root or "joint" in layer]
        return {"id": self.doc["character"]["id"], "root": root, "parts": parts}

    def compare(self, master):
        current = self.design()
        reference = master.design()
        for field in ("id", "root"):
            require(current[field] == reference[field], field, "character differs from master")
        require([p["id"] for p in current["parts"]] == [p["id"] for p in reference["parts"]],
                "character", "parts or paint order differ from master")
        for a, b in zip(current["parts"], reference["parts"]):
            for key in sorted(a.keys() | b.keys()):
                require(a.get(key) == b.get(key), a["id"] + "." + key, "differs from master")

    def audit(self):
        profile = self.doc["character"]
        references = {}
        for ref in profile["poses"]:
            references.setdefault(ref["at"], []).append(ref)
        worst_gap = 0.0
        peaks = {}
        closest = {}
        previous = self.sample(self.doc["frames"] - 1) if profile.get("loop") else None
        for tick in range(self.doc["frames"]):
            frame = self.sample(tick)
            for ref in references.get(tick, []):
                for field in ("angle", "drawing"):
                    for part, expected in ref.get(field + "s", {}).items():
                        actual = frame[part][field]
                        require(actual == expected, f"{ref['id']} at {tick}",
                                f"{part} {field} expected {expected}, got {actual}")
            for name, layer in self.parts.items():
                loc = f"{name} at {tick}"
                current = frame[name]
                if "limits" in layer:
                    number(current["angle"], loc + " angle", *layer["limits"])
                if "joint" in layer:
                    j = layer["joint"]
                    anchor = frame[j["parent"]]["landmarks"][j["anchor"]]
                    pivot = project_point(current["matrix"], layer.get("pivot", (0, 0)))
                    gap = dist(pivot, anchor)
                    require(gap < 1e-6, loc, "detached joint")
                    worst_gap = max(worst_gap, gap)
                if previous:
                    for mark, xy in current["landmarks"].items():
                        step = dist(xy, previous[name]["landmarks"][mark])
                        key = name + "." + mark
                        if key not in peaks or step > peaks[key]["pixels"]:
                            peaks[key] = {"pixels": step, "at": tick}
                        if "max_step" in layer:
                            require(step <= layer["max_step"] + 1e-8, loc,
                                    f"{mark} moved {step:.4f}px, limit {layer['max_step']}")
            for rule in profile.get("clearances", []):
                a, b = rule["a"], rule["b"]
                left, lm = a.split(".")
                right, rm = b.split(".")
                gap = dist(frame[left]["landmarks"][lm], frame[right]["landmarks"][rm])
                pair = a + " / " + b
                require(gap + 1e-8 >= rule["min"], f"{pair} at {tick}",
                        f"clearance {gap:.4f}px below {rule['min']}")
                if pair not in closest or gap < closest[pair]["pixels"]:
                    closest[pair] = {"pixels": gap, "at": tick}
            previous = frame
        return dict(character=profile["id"], frames=self.doc["frames"],
                    joints=sum("joint" in layer for layer in self.parts.values()),
                    poses=len(profile["poses"]), max_gap=worst_gap, peak_steps=peaks, closest=closest)
