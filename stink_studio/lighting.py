"""Vector stage. Project geometry stays in local space and lights in canvas space."""
from functools import lru_cache, partial
from math import cos, hypot, sin, tau

from . import atmosphere as fx
from .atmosphere import n
from .rig import project_point


@lru_cache(maxsize=1024)
def rgb(color):
    return tuple(int(color[i:i+2], 16) for i in (1, 3, 5))


def hex_color(values):
    return "#" + "".join(f"{max(0, min(255, round(v))):02X}" for v in values)


def mix(a, b, weight):
    return hex_color(x + (y-x)*weight for x, y in zip(rgb(a), rgb(b)))


def illuminate(base, color, strength):
    """Screen reflected light with a weaker response on near-black ink."""
    channels = rgb(base)
    gain = strength*(.06+.94*max(channels)/255)
    return hex_color(v + (255-v)*gain*(lamp/255) + gain*.44*(lamp-v)
                     for v, lamp in zip(channels, rgb(color)))


def local_point(matrix, xy):
    a, b, _, _, u, v = matrix
    x, y = xy[0]-u, xy[1]-v
    return (a*x+b*y)/(a*a+b*b), (a*y-b*x)/(a*a+b*b)


def transform(matrix):
    return "matrix(" + " ".join(format(v, ".15g") for v in matrix) + ")"


def resolve_light(spec, state, t):
    if not spec:
        return None
    part = state[spec["layer"]]
    center = project_point(part["matrix"], spec["offset"])
    pulse = 1-spec["pulse"]*(.5-.5*cos(tau*t*spec["cycles"]))
    return dict(center=center, power=spec["power"]*part["opacity"]*pulse,
                color=spec["color"], radius=spec["radius"], bloom=spec["bloom"])


def reflected(tag, fill, surface, matrix, light, height):
    base = mix(fill, surface["ambient"], surface["amount"]*(.32+.68*max(rgb(fill))/255))
    if not light or not surface["response"]:
        hi = mix(base, surface["rim"], .16*surface["amount"])
        lo = mix(base, "#090B35", .46*surface["amount"])
        x1, y1 = local_point(matrix, (.15*height, 0))
        x2, y2 = local_point(matrix, (.55*height, height))
        gradient = (f'<linearGradient id="_{tag}" gradientUnits="userSpaceOnUse" '
                    f'x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}">'
                    + fx.stops([(0, hi, 1), (.49, base, 1), (1, lo, 1)]) + '</linearGradient>')
        return f"url(#_{tag})", gradient
    x, y = local_point(matrix, light["center"])
    radius = light["radius"]/hypot(*matrix[:2])
    power = light["power"]*surface["response"]
    samples = [(u, illuminate(base, light["color"], min(1, power*weight)), 1)
               for u, weight in [(0, 1), (.16, .77), (.35, .39), (.62, .135), (1, 0)]]
    gradient = (f'<radialGradient id="_{tag}" gradientUnits="userSpaceOnUse" '
                f'cx="{n(x)}" cy="{n(y)}" r="{radius:.10g}">{fx.stops(samples)}</radialGradient>')
    return f"url(#_{tag})", gradient


def shadow_shift(spec, center, light):
    dx, dy = spec["offset"]
    if light and spec["travel"]:
        x, y = center[0]-light["center"][0], center[1]-light["center"][1]
        r = hypot(x, y)
        # Soft falloff and a finite direction field through the source center.
        strength = max(0, 1-r/light["radius"])**2*min(1, light["power"])
        gain = spec["travel"]*strength/hypot(r, 22)
        dx, dy = dx+gain*x, dy+gain*y
    return dx, dy


def silhouette(name, matrix, artwork, opacity):
    return (f'<g id="_shape-{name}" opacity="{n(opacity)}" transform="{transform(matrix)}">'
            + artwork + '</g>')


def instance(name, color, dx, dy, opacity):
    return (f'<use xlink:href="#_shape-{name}" transform="translate({n(dx)} {n(dy)})" '
            f'fill="{color}" opacity="{n(opacity)}"/>')


def projected_shadow(spec, center, light):
    dx, dy = shadow_shift(spec, center, light)
    radius = spec["softness"]
    taps = [(0, 0, 1)]
    if radius:
        taps = [(0, 0, .32)]
        for i in range(4):
            angle = tau*i/4 + .3
            taps.append((radius*cos(angle), radius*sin(angle), .17))
    # Optical depths sum to one full cast in the interior, with a soft penumbra.
    return "".join(instance(spec["caster"], spec["color"], dx+x, dy+y,
                            1-(1-spec["opacity"])**weight) for x, y, weight in taps)


class Stage:
    def __init__(self, doc, element):
        self.doc = doc
        self.cfg = cfg = doc["environment"]
        self.w, self.h = doc["width"], doc["height"]
        self.element = partial(element, paint=True)
        self.planes = {p["layer"]: p for p in cfg.get("planes", [])}
        self.surfaces = {name: g for g in cfg.get("surfaces", []) for name in g["layers"]}
        self.shadows = {}
        self.casters = set()
        for s in cfg.get("shadows", []):
            self.shadows.setdefault(s["receiver"], []).append(s)
            self.casters.add(s["caster"])
        self.emitters = {}
        for kind in ("smoke", "particles"):
            for i, emitter in enumerate(cfg.get(kind, [])):
                self.emitters.setdefault(emitter.get("before"), []).append((kind, i, emitter))

    def emit(self, before, t):
        # Reduce the phase before adding offsets so whole cycles are bit-identical.
        t %= 1
        out = []
        for kind, i, e in self.emitters.get(before, []):
            tag = kind + str(i)
            seed = self.cfg["seed"] + i*101
            if kind == "smoke":
                out.append(fx.plume(e, tag, seed+17, t))
            else:
                out.append(fx.motes(e, tag, seed+31, self.w, self.h, t))
        return "".join(out)

    def paint(self, tick, state):
        cfg, w, h = self.cfg, self.w, self.h
        t = tick / self.doc["frames"]
        light = resolve_light(cfg.get("light"), state, t)
        defs, out = [], []
        sky = cfg.get("sky")
        if light:
            defs.append(fx.radial("bloom", light["color"]))
        for layer in self.doc["layers"]:
            name = layer["id"]
            out.append(self.emit(name, t))
            if sky and name == sky["replace"]:
                out.append(f'<g id="{name}">{fx.sky(sky, cfg["seed"], w, h, t)}</g>')
                continue
            part = state[name]
            drawing = part["drawing"]
            shapes = layer["shapes"] if drawing == "base" else layer["drawings"][drawing]
            is_source = bool(light and cfg["light"]["layer"] == name)
            if is_source and "replace_halo" in cfg["light"]:
                halo = cfg["light"]["replace_halo"]
                shapes = [s for s in shapes if not (s["kind"] == "ellipse" and
                          s["fill"] == halo and s.get("opacity", 1) < 1)]
            matrix, opacity = part["matrix"], part["opacity"]
            surface = self.surfaces.get(name)
            plane = self.planes.get(name)
            if surface:
                # Reuse the current drawing for the backlit edge and the shadow.
                if surface["width"] or name in self.casters or name in self.shadows:
                    geometry = "".join(self.element(s, inherit=True)
                                       for s in shapes)
                    defs.append(silhouette(name, matrix, geometry, opacity))
                if surface["width"]:
                    width = surface["width"]
                    out.append(instance(name, surface["rim"], -width*.58, -width, .92))
            if is_source and light["bloom"]:
                x, y = light["center"]
                r = light["radius"]*.44
                out.append(fx.haze("bloom", x, y, r*.45, r*.45, min(.6, light["power"]*light["bloom"]*1.32)))
                out.append(fx.haze("bloom", x, y, r, r, min(1, light["power"]*light["bloom"])))
            if plane:
                # Expand around the canvas center to keep a panned skyline edge covered.
                drift = plane["drift"]
                pad = abs(drift)
                dx = drift*sin(tau*t)-pad
                out.append(f'<g transform="translate({n(dx)} 0) scale({n(1+2*pad/w)} 1)">')
            out.append(f'<g id="{name}" opacity="{opacity}" transform="{transform(matrix)}">')
            palette = {}
            for index, shape in enumerate(shapes):
                fill = shape["fill"]
                if fill not in palette:
                    if surface:
                        tag = f"lit-{name}-{len(palette)}"
                        palette[fill], gradient = reflected(tag, fill, surface, matrix, light, h)
                        defs.append(gradient)
                    elif plane:
                        palette[fill] = mix(fill, plane["tint"], plane["amount"])
                    else:
                        palette[fill] = fill
                if plane and plane.get("windows") == fill:
                    # Different banks of lit windows vary slowly over a whole loop.
                    phase = index * 1.618 + cfg["seed"] % 31
                    pulse = .82 + .18*cos(tau*t*(1+index%3)+phase)
                    out.append(self.element({**shape, "opacity": shape.get("opacity", 1)*pulse,
                                             "fill": "#FFD691" if index%4 else "#7AE8FF"}))
                else:
                    out.append(self.element({**shape, "fill": palette[fill]}))
            out.append('</g>')
            if plane:
                out.append('</g>')
                if plane["mist"]:
                    defs.append(fx.radial("mist-"+name, plane["tint"]))
                    out.append(fx.haze("mist-"+name, w*.5, h*.8, w, h*.45, plane["mist"]))
            if name in self.shadows:
                defs.append(f'<mask id="_mask-{name}" maskUnits="userSpaceOnUse" '
                            f'x="0" y="0" width="{w}" height="{h}">'
                            + instance(name, "#FFFFFF", 0, 0, 1) + '</mask>')
                out.append(f'<g mask="url(#_mask-{name})">')
                for s in self.shadows[name]:
                    caster = state[s["caster"]]["matrix"]
                    out.append(projected_shadow(s, caster[4:], light))
                out.append('</g>')
        out.append(self.emit(None, t))
        if "vignette" in cfg:
            out.append(fx.vignette(w, h, cfg["vignette"]))
        return ('<g xmlns:xlink="http://www.w3.org/1999/xlink"><defs>' + "".join(defs)
                + '</defs>' + "".join(out) + '</g>')
