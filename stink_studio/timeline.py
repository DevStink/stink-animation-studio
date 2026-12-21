"""Sample at integer ticks, independent of render speed."""
from bisect import bisect_right
from .project import CHANNELS, require


def pose(keys, frame):
    i = bisect_right(keys, frame, key=lambda key: key["at"]) - 1
    require(i >= 0, "frame", "negative frame")
    left, right = keys[i], keys[min(i + 1, len(keys) - 1)]
    u = (frame - left["at"]) / max(1, right["at"] - left["at"])
    ease = left.get("ease", "linear")
    if ease == "hold" or right is left:
        u = 0
    elif ease == "smooth":
        u = u * u * (3 - 2 * u)
    return {field: round((1 - u) * left.get(field, default)
                         + u * right.get(field, default), 6)
            for field, (_, _, default) in CHANNELS.items()}


def plan(doc):
    return {"name": doc["name"], "resolution": [doc["width"], doc["height"]],
            "fps": doc["fps"], "frames": doc["frames"],
            "seconds": doc["frames"] / doc["fps"],
            "layers": [layer["id"] for layer in doc["layers"]],
            "keyframes": sum(len(layer["keys"]) for layer in doc["layers"])}
