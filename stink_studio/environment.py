"""Declarative lighting and atmosphere for character projects."""
from copy import deepcopy
import os
from pathlib import Path
import tempfile

from .pipeline import packed
from .project import MAX_BYTES, array, color, fields, number, read_json, require, validate
from .rig import Rig, identifier, point


def check_environment(doc):
    spec = doc["environment"]
    fields(spec, "environment", ["format", "seed"],
           ["sky", "planes", "light", "surfaces", "shadows", "smoke", "particles", "vignette"])
    require(spec["format"] == "stink/environment/1", "environment", "unsupported format")
    number(spec["seed"], "seed", 0, 2**32-1, True)
    layers = {p["id"]: p for p in doc["layers"]}
    actor = {doc["character"]["root"]} | {n for n, p in layers.items() if "joint" in p}
    order = list(layers)
    background = set()
    lit = set()

    def ref(name):
        identifier(name, "layer")
        require(name in layers, name, "unknown environment layer")
        return name

    def scenery(name):
        ref(name)
        require(name not in actor and name not in background, name, "expected unique scenery")
        background.add(name)

    def unit(value, loc):
        number(value, loc, 0, 1)

    def size(n, field):
        number(n, field, 1, 8192)

    def entries(key, limit):
        if key in spec:
            array(spec[key], key, limit)
        return spec.get(key, [])

    if "sky" in spec:
        sky = spec["sky"]
        fields(sky, "sky", ["replace", "top", "horizon", "base", "moon", "radius", "color", "stars"])
        scenery(sky["replace"])
        require(order[0] == sky["replace"], "sky", "replace the backmost layer")
        for name in ("top", "horizon", "base", "color"):
            color(sky[name], name)
        point(sky["moon"], "moon")
        size(sky["radius"], "radius")
        number(sky["stars"], "stars", 0, 512, True)
    for plane in entries("planes", 64):
        fields(plane, "plane", ["layer", "drift", "tint", "amount", "mist"], ["windows"])
        if "windows" in plane:
            color(plane["windows"], "windows")
        scenery(plane["layer"])
        number(plane["drift"], "drift", -doc["width"]/4, doc["width"]/4)
        color(plane["tint"], "tint")
        unit(plane["amount"], "amount")
        unit(plane["mist"], "mist")
    if "light" in spec:
        light = spec["light"]
        fields(light, "light", ["layer", "offset", "radius", "color", "power", "cycles", "pulse", "bloom"],
               ["replace_halo"])
        require(ref(light["layer"]) not in background, "light", "source cannot drift independently")
        if "replace_halo" in light:
            color(light["replace_halo"], "replace_halo")
            require(light["layer"] not in actor,
                    "light", "only scenery halo ellipses may be replaced")
        point(light["offset"], "offset")
        size(light["radius"], "radius")
        color(light["color"], "color")
        number(light["power"], "power", 0, 4)
        number(light["cycles"], "cycles", 1, 32, True)
        unit(light["pulse"], "pulse")
        unit(light["bloom"], "bloom")
    for group in entries("surfaces", 32):
        fields(group, "surface", ["layers", "ambient", "amount", "response", "rim", "width"])
        array(group["layers"], "layers", 128)
        for name in group["layers"]:
            require(ref(name) not in background and name not in lit, name, "conflicting surface")
            lit.add(name)
        for name in ("ambient", "rim"):
            color(group[name], name)
        unit(group["amount"], "amount")
        number(group["response"], "response", 0, 3)
        number(group["width"], "rim width", 0, 24)
    for shadow in entries("shadows", 12):
        fields(shadow, "shadow", ["caster", "receiver", "offset", "softness", "color", "opacity", "travel"])
        a, b = ref(shadow["caster"]), ref(shadow["receiver"])
        require(a in lit and b in lit and order.index(a) > order.index(b),
                "shadow", "caster must paint in front of a lit receiver")
        point(shadow["offset"], "shadow offset")
        number(shadow["softness"], "softness", 0, 64)
        color(shadow["color"], "shadow")
        unit(shadow["opacity"], "opacity")
        number(shadow["travel"], "travel", 0, 128)
    for key in ("smoke", "particles"):
        for emitter in entries(key, 8):
            common = ["color", "opacity", "count", "cycles", "wind", "rise", "size"]
            fields(emitter, key, common + (["origin", "spread"] if key == "smoke" else []),
                   ["before"])
            if "before" in emitter:
                ref(emitter["before"])
            color(emitter["color"], key)
            unit(emitter["opacity"], "opacity")
            number(emitter["cycles"], "cycles", 1, 16, True)
            number(emitter["count"], "count", 1, 64 if key == "smoke" else 160, True)
            number(emitter["wind"], "wind", -8192, 8192)
            size(emitter["rise"], "rise")
            size(emitter["size"], "size")
            if key == "smoke":
                point(emitter["origin"], "origin")
                number(emitter["spread"], "spread", 0, 4096)
    if "vignette" in spec:
        unit(spec["vignette"], "vignette")


def stage(doc, path, output, *, section="environment"):
    require(section in ("environment", "audio"), "stage", "unsupported section")
    require(doc["format"] == "stink/2", "stage", "requires a character project")
    output = Path(output)
    require(not output.exists() and not output.is_symlink(), str(output), "destination exists")
    staged = deepcopy(doc)
    staged[section] = read_json(path)
    validate(staged)
    rig = Rig(staged)
    rig.compare(Rig(doc))
    rig.audit()
    if section == "audio":
        from .audio import compile_cues
        cues = compile_cues(staged)
    data = packed(staged) + b"\n"
    require(len(data) <= MAX_BYTES, "stage", "project exceeds 2 MB")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / "scene.json"
        candidate.write_bytes(data)
        os.link(candidate, output)
    if section == "audio":
        return {"project": str(output), "samples": cues["samples"], "rate": cues["rate"],
                "events": len(cues["events"]), "motion_tracks": len(cues["motions"])}
    return {"project": str(output), "frames": staged["frames"], "master_matched": True,
            "effects": sorted(set(staged["environment"]) - {"format", "seed"})}
