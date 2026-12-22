"""A constrained vector backend. Input cannot reference external media or scripts."""
from html import escape
from .timeline import pose
from .rig import Rig
from .project import require


def element(s, *, paint=False, inherit=False):
    alpha = "fill-opacity" if paint else "opacity"
    fill = "" if inherit else f'fill="{s["fill"]}" '
    style = f'{fill}{alpha}="{s.get("opacity", 1)}"'
    if s["kind"] == "path":
        return f'<path {style} d="{s["d"]}"/>'
    if s["kind"] == "ellipse":
        attrs = " ".join(f'{k}="{s[k]}"' for k in ("cx", "cy", "rx", "ry"))
        return f'<ellipse {style} {attrs}/>'
    return (f'<text {style} x="{s["x"]}" y="{s["y"]}" font-size="{s["size"]}" '
            f'text-anchor="middle" font-weight="bold" font-family="sans-serif">'
            f'{escape(s["text"])}</text>')


class Composition:
    def __init__(self, doc):
        self.doc = doc
        self.stage = None
        if "environment" in doc:
            from .lighting import Stage
            self.stage = Stage(doc, element)
        self.rig = Rig(doc) if doc["format"] == "stink/2" else None
        w, h = doc["width"], doc["height"]
        self.start = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
                      f'viewBox="0 0 {w} {h}"><title>{escape(doc["name"])}</title>'
                      f'<rect width="{w}" height="{h}" fill="{doc["background"]}"/>')
        if self.stage:
            return
        self.drawings = {layer["id"]: {key: "".join(map(element, shapes))
                                      for key, shapes in layer.get("drawings", {}).items()}
                         for layer in doc["layers"]}
        self.layers = [(layer["id"], layer["keys"], "".join(map(element, layer["shapes"])))
                       for layer in doc["layers"]]

    def frame(self, tick):
        require(type(tick) is int and 0 <= tick < self.doc["frames"], "tick", "out of range")
        out = [self.start]
        state = self.rig.sample(tick) if self.rig else None
        if self.stage:
            return (self.start + self.stage.paint(tick, state) + "</svg>\n").encode()
        for name, keys, content in self.layers:
            if state:
                part = state[name]
                matrix = " ".join(format(v, ".15g") for v in part["matrix"])
                if part["drawing"] != "base":
                    content = self.drawings[name][part["drawing"]]
                out.append(f'<g id="{name}" opacity="{part["opacity"]}" '
                           f'transform="matrix({matrix})">{content}</g>')
                continue
            p = pose(keys, tick)
            out.append(f'<g id="{name}" opacity="{p["opacity"]}" transform="'
                       f'translate({p["x"]} {p["y"]}) rotate({p["angle"]}) scale({p["scale"]})">'
                       f'{content}</g>')
        return ("".join(out) + "</svg>\n").encode()
