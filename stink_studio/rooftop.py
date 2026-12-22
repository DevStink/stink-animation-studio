"""Persistent skyline, roof geometry, rain spray and luminous flight paths."""
from math import sin, cos, pi, sqrt, degrees, exp
from random import Random
from cmath import rect
from .cel import PALETTE, path, stroke, oval, group, glow, gradient, actor
from .choreography import ease, pulse, STRIKES


def use(key):
    return f'<use xlink:href="#{key}"/>'


def symbol(key, art):
    return f'<g id="{key}">{art}</g>'


DEFS = (PALETTE
        + gradient("sky", ["#090f31", "#252d75", "#5c61bc", "#e397aa", "#ffb671"])
        + gradient("cloud", ["#ffb3ce", "#936ab2", "#564896", "#343367"])
        + gradient("porcelain", ["#ffffff", "#fff3db", "#ffc791"])
        + gradient("ember", ["#fffdbc", "#ffb959", "#fc654c"])
        + gradient("far", ["#383162", "#644575", "#efa288"])
        + gradient("blue", ["#161939", "#363469", "#151c42"])
        + gradient("wet", ["#1e244b", "#59568b", "#343867", "#101731", "#2b2b55"])
        + gradient("halo", [("#fff6cc", .98), ("#ffbc56", .6), ("#ff8447", .24),
                           ("#ff5634", .08), ("#ff6145", 0)], True)
        + gradient("mist", [("#f3bdca", .65), ("#b798eb", .4), ("#9f89e6", 0)], True)
        + gradient("moonlight", [("#fdfcff", 1), ("#acdeff", .8), ("#93bdff", .26),
                                ("#567bff", .09), ("#6884ff", 0)], True)
        + gradient("shadow", [("#08091b", .97), ("#0a0b20", .69), ("#121029", 0)], True)
        + gradient("edge", [("#080928", 0), ("#080928", 0), ("#0d1038", .09),
                             ("#050621", .52)], True)
        + symbol("spark", path("M0 -8 Q.7 -1 5 0 Q.7 1 0 8 Q-.7 1 -5 0 Q-.7 -1 0 -8", "#fffcd3"))
        + symbol("moth", path("M0 0 C-26 -29 -32 4 -11 1 C-23 17 -2 19 0 0 "
                              "C2 19 23 17 11 1 C32 4 26 -29 0 0", "#faff78")))


def moon(rng):
    art = glow(0, 202, "moonlight") + oval(0, 0, 56, 56, "url(#porcelain)")
    for _ in range(52):
        r = rng.uniform(.9, 9)
        p = rect((55-r)*sqrt(rng.random()), rng.random()*6.28)
        art += oval(p.real, p.imag, r, r*.86, "#d398a9", rng.uniform(.06, .18))
    return art+oval(-3, -4, 50, 50, "#fff9e1", .28)


def cloud(rng):
    # Scalloped edges stay attached to each cloud as it drifts.
    trail = "M0 0"
    for i in range(8):
        h = rng.randint(9, 42)*sin((i+.2)*pi/8)
        trail += f" q16 {-h:.2f} 33 {rng.randint(-6, 3)}"
    return (path(trail+" Q127 19 0 0", "url(#cloud)")
            + stroke(trail, "#f2b8da", .9)
            + path("M31 17 Q113 7 177 16 L116 18Z M176 13 L291 6 L230 14Z", "#a287d6"))


def house(rng, depth):
    colors = ["url(#far)", "#353365", "url(#blue)"]
    shade = ["#51457a", "#211d4c", "#141533"][depth]
    pane = ["#f9c79d", "#ffb978", "#ffae58"][depth]
    wall = path("M0 1 H89 V340 H0Z", colors[depth])+path("M64 2 H89 V340 H64Z", shade)
    for j in range(5):
        y = j*23+9
        wall += path(f"M-3 {y-4} H91 v2 H-3Z", shade)
        for i in range(6):
            if rng.random() < .63:
                x = i*13+6
                wall += path(f"M{x} {y} h4 v10 h-4Z M{x+5} {y} h2 v10 h-2Z",
                             pane if rng.random() < .8 else "#ffedab")
                if depth and rng.random() < .46:
                    wall += glow(x+3+(y+5)*1j, 19, "halo", .7)
    eave = (path("M-14 1 Q8 -1 30 -25 H62 Q75 -9 102 0 L94 6 L-6 6Z", shade)
            + path("M-12 0 Q11 -3 30 -25 H61 Q37 -6 24 0Z", "#534d84")
            + stroke("M-16 -2 Q-6 4 44 1 Q98 3 104 -3 M24 -26 L64 -26", "#9784bd", 1.7)
            + stroke("M-3 5 H91", "#faba87", .9))
    if rng.random() < .24:
        for j in range(1, 4):
            wall += group(path("M0 0 H90 V22 H0Z", shade)
                          + path("M6 6 H58 V14 H6Z", pane)
                          + stroke("M10 5 V16 M23 5 V16 M37 5 V16 M52 5 V16", shade, 4)
                          + eave, j*5-j*20j, 0, 1-j*.1)
        wall += stroke("M46 -70 V-113 M42 -91 H50 M40 -86 H52", shade, 2)
    else:
        wall = (stroke("M23 -9 V-37 M16 -33 H31 M16 -30 H31", shade, 1.3)+wall)
    return wall+eave


def tile_row(rng, a, b, y, scale):
    art = path(f"M{a} {y} H{b} v{43*scale} H{a}Z", "url(#wet)")
    step = int(68*scale)
    for x in range(a+step, b, step):
        art += group(path("M-8 38 L-17 0 L-8 0 L4 38Z", "#161633")
                     + path("M-9 38 L-17 0 L-16 0 L-6 38Z", "#898bc7")
                     + stroke("M-7 38 H56 M4 2 H28", "#9397ce", 1.2),
                     x+1j*y, k=scale)
    for _ in range((b-a)//8):
        x, yy = rng.uniform(a, b), y+scale*rng.uniform(1, 36)
        art += oval(x, yy, rng.uniform(1, 20), rng.uniform(.2, 1.1),
                    rng.choice(["#ffc89a", "#ffd88d", "#b0c9ff", "#eeabf8"]), rng.uniform(.08, .58))
    return art


def roof(rng, a, b, key):
    art = path(f"M{a} -23 H{b} V430 H{a}Z", "#0f112a")
    for y, scale in [(-23, .82), (9, 1), (48, 1.23), (96, 1.52), (155, 1.8)]:
        art += tile_row(rng, a, b, y, scale)
    art += stroke(f"M{a} -24 H{b}", "#cec4ec", 2)
    return f'<clipPath id="{key}"><rect x="{a}" y="-25" width="{b-a}" height="470"/></clipPath>'+symbol(key+"Row", art)


def lamp():
    return (stroke("M0 -169 V0", "#0c0f22", 6)+glow(0, 123, "halo", .86)
            + path("M-18 -37 H18 Q45 2 19 38 H-19 Q-45 2 -18 -37Z", "url(#ember)", 3)
            + stroke("M-17 -37 H17 M-17 38 H17 M0 39 V72", "#221832", 6)
            + stroke("M-25 -25 H25 M-29 -11 H29 M-30 4 H30 M-27 19 H27", "#d86845", 1)
            + oval(0, -4, 17, 27, "#fff6bb", .55)+glow(-2j, 49, "halo", .77))


def butterfly(s):
    wing = (path("M0 0 C-5 -18 -18 -26 -23 -23 Q-28 -8 -14 -4 "
                 "C-28 15 -5 15 0 0Z", "#c9ff38", 1.7, "#27382f")
            + path("M-2 -2 Q-19 -7 -20 -19 Q-10 -14 -2 -2 M-3 0 Q-19 -3 -15 7 Q-8 7 -3 0",
                   "#faff9d")
            + oval(-21, -13, 1.2, 2, "#fff"))
    w = s["wing"]
    art = (glow(-5j, 74, alpha=.6) + group(wing, -5j, -16, w)
           + group(wing, -5j, 12, -w, 1) + stroke("M0 -2 Q2 -14 -5 -17 M0 -6 Q3 -16 6 -16",
                                                 "#25273a", 1)
           + oval(0, -5, 2.1, 5, "#30213b")+glow(-4j, 17, alpha=.48))
    return group(art, s["bug"], sin(s["t"]*.13)*14, .79, name="butterfly")


class Rooftop:
    def __init__(self, doc, poses):
        self.doc = doc
        self.states = poses
        rng = Random(doc["seed"])
        self.edges = (round(95*doc["stride"]+22), round(146*doc["stride"]-33))
        defs = DEFS+symbol("moon", moon(rng))+symbol("lamp", lamp())
        stars = ""
        for _ in range(290):
            x, y = rng.randrange(-100, 1140), rng.randrange(-130, 340)
            stars += oval(x, y, rng.uniform(.36, 1.25), .85, "#fffbd1", rng.uniform(.3, 1))
        defs += symbol("stars", stars)
        self.clouds = []
        for i in range(13):
            defs += symbol(f"cloud{i}", cloud(rng))
            self.clouds.append((rng.randrange(-570, 1250), rng.randrange(80, 288),
                                rng.uniform(.5, 1.9), rng.uniform(.6, 1)))
        for depth in range(3):
            row = ""
            for i in range(6):
                defs += symbol(f"tower{depth}_{i}", house(rng, depth))
            k = [.45, .69, 1.06][depth]
            for i in range(-6, int(2200/(83*k))+1):
                z = i*83*k+1j*(rng.randrange(-55, 56)+[295, 349, 422][depth])
                row += group(use(f"tower{depth}_{rng.randrange(6)}"), z, k=k)
            defs += symbol(f"plane{depth}", row)
        defs += roof(rng, -780, self.edges[0], "left")+roof(rng, self.edges[1], 2440, "right")
        self.defs = defs
        self.dust = [(rng.uniform(-400, 2050), rng.uniform(-470, 80), rng.uniform(.3, 2.1),
                      rng.uniform(.02, .1)) for _ in range(96)]
        self.drops = [(rng.uniform(-4, 4), rng.uniform(1, 5), rng.uniform(.5, 2)) for _ in range(23)]
        self.swarm = [(rng.random()*2*pi, rng.uniform(.4, 1), rng.uniform(.09, .44),
                       rng.random()*6) for _ in range(doc["swarm"])]

    def sky(self, s):
        t, cam, z = s["t"], s["camera"], s["zoom"]
        wind = self.doc["wind"]
        def plane(art, depth):
            scale = 1+(z-1)*depth
            center = 480+270j
            focus = center+(cam-110+155j)*depth
            return group(art, center-scale*focus, k=scale)
        art = path("M0 0H960V540H0Z", "url(#sky)")
        art += plane(use("stars")+group(use("moon"), 788+103j), .036)
        for i, (x, y, k, alpha) in enumerate(self.clouds):
            art += plane(group(use(f"cloud{i}"), x+t*.11*wind+1j*y, k=k, sy=.75*k,
                               alpha=.68*alpha), .075)
        for i, depth in enumerate((.12, .23, .39)):
            art += plane(use(f"plane{i}"), depth)
            art += oval(440, 355+65*i, 970, 149, "url(#mist)", .56-.17*i)
        for x, y in [(178, 63), (920, 54), (1675, 34)]:
            art += plane(group(use("lamp"), x+1j*y, 3*sin(.056*t+x), 1.12), .55)
        return art

    def rain(self, s):
        water = ""
        for tick in STRIKES[1:]:
            age = s["t"]-tick
            if not 0 < age < 32:
                continue
            foot = next(l["ankle"] for l in self.states[max(0, tick)]["legs"] if l["step"] == tick)
            for vx, vy, r in self.drops:
                if tick != 146:
                    vy *= .61
                y = .17*age**2-vy*age
                if y < 0:
                    water += oval(foot.real+age*vx, y, r*.72, r*1.42, "#d2e8ff", .8*(1-age/32))
        return water

    def wake(self, s):
        t = s["t"]
        tail = ""
        for age in range(1, min(t, 51), 2):
            i = t-age
            state = self.states[i]
            if state["contact"]:
                continue
            p = state["bug"]+complex(4*cos(i*3), 6*sin(5*i)+.009*age**2)
            tail += group(use("spark"), p, i*31, .33+.13*sin(i*7), alpha=(1-age/51)**2)
            tail += glow(p, 9, alpha=.5*(1-age/51))
        return tail

    def burst(self, t):
        if t < 526:
            return ""
        center = self.states[531]["bug"]
        age = t-526
        flash = pulse(age, 8, 6)
        art = glow(center, 280, alpha=flash*.85)
        if age < 21:
            art += group(use("spark"), center, 22, 25*flash, alpha=flash)
        for theta, r, size, lag in self.swarm:
            f = max(0, age-lag)
            length = (1-(1+f/6)*exp(-f/6))*(1+.32*cos(theta*2))*r
            drift = ease(age, 21, 75)
            p = center+rect(138*length, theta+.012*f)
            p += complex(2.1*f*cos(theta), 1.55*f*sin(theta)+.009*f*f)*drift
            alpha = ease(f, 0, 7)*(1-.76*drift)
            k = size*(.76+.24*sin(.54*t+lag))
            art += glow(p, k*58, alpha=alpha*.67)
            art += group(use("moth"), p, degrees(theta)+90, k, k*(.64+.33*sin(t*.4+lag)), alpha)
        return art

    def frame(self, tick):
        s = self.states[tick]
        cam, z = s["camera"], s["zoom"]
        bug = s["bug"]
        world = use("leftRow")+use("rightRow")
        for key in ("left", "right"):
            if ((key == "left" and s["hip"].real > self.edges[0]+256) or
                    (key == "right" and s["hip"].real < self.edges[1]-245)):
                continue
            world += f'<g clip-path="url(#{key})">'
            world += oval(s["hip"].real, 2, 129, 14, "url(#shadow)",
                          .87*(1-ease(-s["hip"].imag, 121, 257)))
            world += oval(bug.real, 18, 107, 32, "url(#lime)", .2+.38*pulse(tick, 536, 14))
            world += group(use("pip"), k=1, sy=-.53, alpha=.22)
            world += "</g>"
        for foot in s["legs"]:
            p = foot["ankle"]
            world += oval(p.real+7, 0, 40, 6, "url(#shadow)", 1-ease(-p.imag, 17, 55))
        for x, y, r, w in self.dust:
            px = x+.13*tick*self.doc["wind"]+7*sin(w*tick)
            py = y+14*sin(w*tick+x)
            if abs(px-cam.real)*z < 500:
                world += oval(px, py, r, r, "#ffdf85", .46+.34*sin(w*tick))
                world += glow(px+1j*py, 7*r, "halo", .34)
        world += use("pip")
        # Spill follows the same world points as the emitters.
        for x in (178, 920, 1675):
            lamp_x = 480+(1+.55*(z-1))*(x-480-.55*(cam.real-110))
            distance = abs(lamp_x-(480+(s["head"].real-cam.real)*z))
            if distance < 210:
                world += glow(s["head"]-38-69j, 121, "halo", .22*(1-distance/210))
        world += glow(s["head"]+57-41j, 170, alpha=.4*pulse(tick, 538, 12))
        world += self.rain(s)+self.wake(s)+self.burst(tick)+butterfly(s)
        world += glow(bug, 96, alpha=.23+.12*s["wing"])
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'width="{self.doc["width"]}" height="{self.doc["height"]}" viewBox="0 0 960 540" '
                f'stroke-linejoin="round" stroke-linecap="round"><defs>'+self.defs
                + symbol("pip", actor(s))+"</defs>"+self.sky(s)+group(world, 480+270j-z*cam, k=z)
                + oval(480, 270, 637, 392, "url(#edge)")+"</svg>\n").encode()
