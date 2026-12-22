"""Load the declarative, self-contained project format. No executable hooks."""
import json
import re
from pathlib import Path

MAX_BYTES = 2_000_000
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
NUM = r"-?(?:0|[1-9]\d{0,4})(?:\.\d{1,4})?"
# Explicit absolute commands only. Bound the grammar as well as overall size.
COMMAND = re.compile(rf"(?:[ML] {NUM} {NUM}|Q(?: {NUM}){{4}}|C(?: {NUM}){{6}}|Z)", re.ASCII)
IDENT = re.compile(r"[a-z][a-z0-9_-]{0,47}")
CHANNELS = {"x": (-20000, 20000, 0), "y": (-20000, 20000, 0),
            "angle": (-3600, 3600, 0), "scale": (0.001, 32, 1),
            "opacity": (0, 1, 1)}


def require(test, location, why):
    if not test:
        raise ValueError(f"{location}: {why}")


def fields(item, location, required, optional=()):
    require(isinstance(item, dict), location, "expected an object")
    missing = set(required) - item.keys()
    unknown = item.keys() - set(required) - set(optional)
    require(not missing, location, f"missing {sorted(missing)}")
    require(not unknown, location, f"unknown {sorted(unknown)}")


def number(value, location, low, high, integer=False):
    types = (int,) if integer else (int, float)
    require(type(value) in types and low <= value <= high, location,
            f"expected {'integer' if integer else 'number'} in [{low}, {high}]")


def array(item, location, limit):
    require(isinstance(item, list) and 1 <= len(item) <= limit,
            location, f"expected 1 to {limit} entries")


def color(value, location):
    require(isinstance(value, str) and COLOR.fullmatch(value), location, "expected #RRGGBB")


def path_data(value, location):
    require(isinstance(value, str) and len(value) <= 8192 and value.startswith("M "),
            location, "expected an absolute path starting with M")
    start = 0
    while True:
        part = COMMAND.match(value, start)
        require(part, location, f"invalid vector command at offset {start}")
        if part.end() == len(value):
            break
        require(value[part.end()] == " ", location, "separate commands with spaces")
        start = part.end() + 1


def shape(item, loc):
    require(isinstance(item, dict), loc, "expected a shape")
    kind = item.get("kind")
    spec = {"path": ["d"], "ellipse": ["cx", "cy", "rx", "ry"],
            "label": ["text", "x", "y", "size"]}
    require(isinstance(kind, str) and kind in spec, loc, "unknown shape kind")
    fields(item, loc, ["kind", "fill", *spec[kind]], ["opacity"])
    color(item["fill"], loc + ".fill")
    number(item.get("opacity", 1), loc + ".opacity", 0, 1)
    for name in spec[kind]:
        v = item[name]
        if name == "d":
            path_data(v, loc + ".d")
        elif name == "text":
            require(isinstance(v, str) and 1 <= len(v) <= 100 and v.isprintable(),
                    loc + ".text", "expected 1 to 100 printable characters")
        else:
            minimum = 0.001 if name in ("size", "rx", "ry") else -20000
            number(v, loc + "." + name, minimum, 20000)


def validate(doc):
    v2 = isinstance(doc, dict) and doc.get("format") == "stink/2"
    fields(doc, "project", ["format", "name", "width", "height", "fps", "frames",
                            "background", "layers"] + (["character"] if v2 else []),
           ["environment", "audio"] if v2 else [])
    require(doc["format"] in ("stink/1", "stink/2"), "format", "expected stink/1 or stink/2")
    require(isinstance(doc["name"], str) and 1 <= len(doc["name"]) <= 100
            and doc["name"].isprintable(), "name", "expected a printable title")
    for axis in ("width", "height"):
        number(doc[axis], axis, 16, 4096, True)
        require(doc[axis] % 2 == 0, axis, "expected even dimension")
    number(doc["fps"], "fps", 1, 120, True)
    number(doc["frames"], "frames", 1, 18000, True)
    color(doc["background"], "background")
    array(doc["layers"], "layers", 128)
    ids = set()
    for n, layer in enumerate(doc["layers"]):
        loc = f"layers[{n}]"
        options = ["pivot", "landmarks", "joint", "limits", "max_step", "drawings", "exposures"]
        fields(layer, loc, ["id", "shapes", "keys"], options if v2 else [])
        name = layer["id"]
        require(isinstance(name, str) and IDENT.fullmatch(name) and name not in ids,
                loc + ".id", "expected a unique layer identifier")
        ids.add(name)
        array(layer["shapes"], loc + ".shapes", 512)
        for j, item in enumerate(layer["shapes"]):
            shape(item, f"{loc}.shapes[{j}]")
        array(layer["keys"], loc + ".keys", 4096)
        last = -1
        for j, key in enumerate(layer["keys"]):
            k = f"{loc}.keys[{j}]"
            fields(key, k, ["at"], [*CHANNELS, "ease"])
            number(key["at"], k + ".at", 0, doc["frames"], True)
            require(key["at"] > last and (j or key["at"] == 0), k,
                    "keys must start at zero and increase strictly")
            last = key["at"]
            require(key.get("ease", "linear") in ("linear", "smooth", "hold"),
                    k + ".ease", "expected linear, smooth or hold")
            for field, (lo, hi, _) in CHANNELS.items():
                if field in key:
                    number(key[field], k + "." + field, lo, hi)
    if v2:
        from .rig import check_character
        check_character(doc)
        if "environment" in doc:
            from .environment import check_environment
            check_environment(doc)
        if "audio" in doc:
            from .audio import check_audio
            check_audio(doc)
    return doc


def _unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "JSON", f"duplicate field {key!r}")
        result[key] = value
    return result


def read_json(path):
    path = Path(path)
    require(path.is_file(), str(path), "expected a regular project file")
    with path.open("rb") as handle:
        data = handle.read(MAX_BYTES + 1)
    require(len(data) <= MAX_BYTES, "project", "over 2 MB")
    try:
        doc = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
    except RecursionError as exc:
        raise ValueError("project is nested too deeply") from exc
    return doc


def load(path):
    return validate(read_json(path))
