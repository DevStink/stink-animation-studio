"""A constrained vector backend. Input cannot reference external media or scripts."""
from html import escape
from .timeline import pose
from .project import require


def element(s):
    style = f'fill="{s["fill"]}" opacity="{s.get("opacity", 1)}"'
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
        w, h = doc["width"], doc["height"]
        self.start = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
                      f'viewBox="0 0 {w} {h}"><title>{escape(doc["name"])}</title>'
                      f'<rect width="{w}" height="{h}" fill="{doc["background"]}"/>')
        self.layers = [(layer["id"], layer["keys"], "".join(map(element, layer["shapes"])))
                       for layer in doc["layers"]]

    def frame(self, tick):
        require(type(tick) is int and 0 <= tick < self.doc["frames"], "tick", "out of range")
        out = [self.start]
        for name, keys, content in self.layers:
            p = pose(keys, tick)
            out.append(f'<g id="{name}" opacity="{p["opacity"]}" transform="'
                       f'translate({p["x"]} {p["y"]}) rotate({p["angle"]}) scale({p["scale"]})">'
                       f'{content}</g>')
        return ("".join(out) + "</svg>\n").encode()
