"""Periodic atmospheric emitters. All positions are functions of shot time."""
from math import cos, pi, sin, tau
from random import Random


def n(value):
    return f"{value:.4f}".rstrip("0").rstrip(".") or "0"


def stops(samples):
    return "".join(f'<stop offset="{n(u)}" stop-color="{color}" stop-opacity="{n(alpha)}"/>'
                   for u, color, alpha in samples)


def radial(name, color):
    return (f'<radialGradient id="_{name}">'
            + stops([(0, color, 1), (.3, color, .71), (.65, color, .22), (1, color, 0)])
            + '</radialGradient>')


def haze(name, x, y, rx, ry, opacity, angle=0):
    return (f'<ellipse fill="url(#_{name})" fill-opacity="{n(opacity)}" cx="0" cy="0" '
            f'rx="{n(rx)}" ry="{n(ry)}" transform="translate({n(x)} {n(y)}) rotate({n(angle)})"/>')


def disc(x, y, radius, color, opacity):
    return (f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(radius)}" '
            f'fill="{color}" fill-opacity="{n(opacity)}"/>')


def sky(spec, seed, w, h, t):
    rng = Random(seed)
    x, y = spec["moon"]
    r, color = spec["radius"], spec["color"]
    out = ['<defs><linearGradient id="_sky" x2="0" y2="1">',
           stops([(0, spec["top"], 1), (.65, spec["horizon"], 1), (1, spec["base"], 1)]),
           '</linearGradient>', radial("moon", color), radial("horizon", spec["base"]),
           '</defs>', f'<rect width="{w}" height="{h}" fill="url(#_sky)"/>',
           haze("horizon", w*.58, h*.78, w*.67, h*.45, .9)]
    for _ in range(spec["stars"]):
        sx, sy, a, phi = rng.random()*w, rng.random()*h*.68, rng.random(), rng.random()
        opacity = (.55+.24*sin(tau*(t*(1+int(a*3))+phi)))*(1-sy/h)
        out.append(disc(sx, sy, .35+a**3*1.2, color, opacity))
    out.extend([haze("moon", x, y, r*4.2, r*4.2, .17),
                haze("moon", x, y, r*1.7, r*1.7, .55),
                disc(x, y, r, color, 1)])
    for _ in range(18):
        a, distance = rng.random()*tau, r*.78*rng.random()**.5
        out.append(disc(x+distance*cos(a), y+distance*sin(a), r*rng.uniform(.025, .19),
                        spec["horizon"], rng.uniform(.03, .10)))
    return "".join(out)


def plume(e, tag, seed, t):
    """Advect expanding soft eddies along a wind-bent rising column."""
    rng = Random(seed)
    out = [f'<defs>{radial(tag, e["color"])}</defs>']
    x, y = e["origin"]
    for i in range(e["count"]):
        phase, bias, speed = rng.random(), rng.uniform(-1, 1), rng.uniform(.78, 1.22)
        age = (i/e["count"] + e["cycles"]*t) % 1
        # Faster travel as hot vapor rises, with smooth fade at both cycle boundaries.
        lift = .6*age + .4*age**2
        curl = tau*(1.45*age - t + .17*sin(tau*(age+t)))
        size = e["size"] * speed * (.46 + age*1.35)
        alpha = e["opacity"] * sin(pi*age)**2 * (1-.5*age)
        cx = x + e["wind"]*age + e["spread"]*(bias*age + .44*sin(curl))
        cy = y - e["rise"]*lift + size*.19*cos(tau*(phase+age))
        angle = 38*sin(curl + phase)
        out.append(haze(tag, cx, cy, size*1.6, size, alpha, angle))
        out.append(haze(tag, cx+size*.46*cos(curl), cy+size*.38*sin(curl),
                        size*1.15, size*.41, alpha*.58, -angle))
    # A thinning streamline winds around the column. Widened, translucent
    # strokes soften the core while leaving the outer eddies diffuse.
    grad = "_" + tag + "-veil"
    alpha = e["opacity"]
    samples = [(u, e["color"], min(1, alpha*weight)) for u, weight in
               ((0, 0), (.2, .32), (.56, .92), (.82, .8), (1, 0))]
    out.append(f'<defs><linearGradient id="{grad}" x2="0" y2="1">'
               + stops(samples) + '</linearGradient></defs>')
    for strand in (0, 1):
        path = []
        for i in range(65):
            u = i/64
            theta = tau*(u*1.7 - t*e["cycles"] + strand*.16)
            dx = e["spread"]*(.7*sin(theta)+.26*sin(2*theta+1.1))*(.5+u)
            dy = e["size"]*.47*cos(theta)
            xx = x+e["wind"]*u+dx
            yy = y-e["rise"]*u+dy
            path.append(("M" if not i else "L")+n(xx)+" "+n(yy))
        out.append(f'<path id="_{tag}-w{strand}" fill="none" d="{" ".join(path)}"/>')
        for width, strength in ((.09, .21), (.25, .23), (.5, .18), (.9, .12)):
            sw = width*e["size"]*(1-.38*strand)
            out.append(f'<use xlink:href="#_{tag}-w{strand}" stroke="url(#{grad})" '
                       f'stroke-opacity="{strength}" stroke-width="{n(sw)}" '
                       'stroke-linejoin="round"/>')
    return "".join(out)


def motes(e, tag, seed, w, h, t):
    rng = Random(seed)
    out = [f'<defs>{radial(tag, e["color"])}</defs>']
    for _ in range(e["count"]):
        age = (rng.random() + t*e["cycles"]) % 1
        wave = tau*(t + rng.random())
        x = w*rng.random() + e["wind"]*(age-.5) + 12*sin(wave)
        y = h*rng.random() - e["rise"]*(age-.5) + 7*cos(wave)
        alpha = e["opacity"]*sin(pi*age)**2*(.73+.27*sin(wave*3))
        radius = e["size"]*(.15+.85*rng.random()**3)
        out.append(haze(tag, x, y, radius*4, radius*4, alpha*.62))
        if radius < 3:
            out.append(disc(x, y, radius, e["color"], alpha))
    return "".join(out)


def vignette(w, h, opacity):
    colors = [(0, "#090823", 0), (.55, "#090823", 0), (1, "#090823", opacity)]
    return ('<defs><radialGradient id="_vignette" r=".72">' + stops(colors)
            + f'</radialGradient></defs><rect width="{w}" height="{h}" fill="url(#_vignette)"/>')
