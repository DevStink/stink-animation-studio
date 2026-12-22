"""World-space action on a 60 Hz clock. Coordinates use the roof as y = 0."""
from functools import lru_cache
from cmath import rect
from math import cos, sin, pi, radians, exp
from .kinematics import curve, solve, spring
from .project import fields, require, number, array

COUNT = 600
STRIKES = (-20, -5, 10, 25, 40, 55, 70, 85, 146, 161, 176, 191)
BEATS = {"jump": 95, "land": 146, "nose": 262, "sneeze": 326,
         "finger": 395, "release": 447, "burst": 531}


def axis(deg):
    return rect(1, radians(deg))


def pair(v):
    return [round(v.real, 5), round(v.imag, 5)]


def ease(t, a, b):
    u = min(1, max(0, (t-a)/(b-a)))
    return u*u*(3-2*u)


def pulse(t, center, width):
    return exp(-((t-center)/width)**2)


def spline(points, col=1):
    return curve([p[0] for p in points], [p[col] for p in points], COUNT, "flow", False)


def track(points):
    return [complex(a, b) for a, b in zip(spline(points), spline(points, 2))]


def blend(a, b, u):
    return a + (b-a)*u


def validate(doc):
    fields(doc, "chase", ["format", "width", "height", "frames", "fps", "seed", "stride",
                          "jump", "wind", "swarm", "camera", "look", "audio"])
    require(doc["format"] == "stink/chase/1", "format", "unknown template")
    for name, lo, hi in [("width", 320, 1920), ("height", 180, 1080), ("fps", 60, 60),
                         ("frames", COUNT, COUNT), ("seed", 0, 2**32-1), ("swarm", 24, 220)]:
        number(doc[name], name, lo, hi, True)
    require(doc["width"]*9 == doc["height"]*16, "canvas", "use 16:9")
    number(doc["stride"], "stride", 6, 8.4)
    number(doc["jump"], "jump", 125, 167)
    number(doc["wind"], "wind", 0, 2)
    for key, bounds in (("camera", [(-200, 400), (-440, -80), (.65, 3.4)]),
                        ("look", [(-35, 35)])):
        array(doc[key], key, 128)
        last = -1
        for point in doc[key]:
            require(isinstance(point, list) and len(point) == len(bounds)+1, key, "bad key")
            number(point[0], key, last+1, COUNT, True)
            last = point[0]
            for x, (a, b) in zip(point[1:], bounds):
                number(x, key, a, b)
        require(doc[key][0][0] == 0, key, "first key must be zero")
    return doc


def travel(t, speed):
    # Integrate a smooth braking curve, with continuous velocity and acceleration.
    u = min(1, max(0, (t-146)/55))
    return speed*(min(t, 146) + 55*(u-u**3+.5*u**4))


def elevation(t, height):
    if 95 <= t <= 146:
        u = (t-95)/51
        return 103 + 4*height*u*(1-u)
    if t < 95:
        return (101-7*cos(2*pi*t/15) - 17*pulse(t, 90, 3.4)
                + ease(t, 91, 95))
    return (103-38*pulse(t, 151, 3.3)+7*pulse(t, 159, 4)-13*pulse(t, 166, 4)
            - 10*pulse(t, 180, 4)+20*ease(t, 183, 206)
            + 2*sin((t-205)*.105)*ease(t, 191, 216)
            + 4*pulse(t, 315, 10) - 21*pulse(t, 332, 6))


def leg(t, hip, near, speed):
    strikes = STRIKES[int(near)::2]
    start = max(f for f in strikes if f <= t)
    end = start + 10
    last = start == strikes[-1]
    side = 1 if near else -1
    joint = hip + 6*side
    def plant(frame):
        if frame == strikes[-1]:
            return travel(201, speed) + side*25
        return travel(frame+5, speed) + 6*side

    angled = 0.
    planted = last or t <= end
    x = plant(start)-joint.real
    lift = 0.
    if not planted:
        nxt = strikes[strikes.index(start)+1]
        u = (t-end)/(nxt-end)
        dx = plant(start)-travel(end, speed)-6*side
        target = plant(nxt)-travel(nxt, speed)-6*side
        if start in (70, 85):
            # The leading shin unfolds across the gap. The trailing foot tucks under.
            landmarks = ([(80, dx, 0, 0), (91, -2, 42, 37), (104, 49, 52, 6),
                          (120, 82, 47, -18), (136, 76, 23, -14), (146, target, 0, 0)]
                         if not near else [(95, dx, 0, 0), (106, -84, 53, 52),
                           (122, -73, 78, 73), (140, -49, 47, 50),
                           (151, -31, 23, 29), (161, target, 0, 0)])
            x, lift, angled = [sample_jump(tuple(landmarks), k)[t] for k in (1, 2, 3)]
        else:
            amp = min(1, max(.32, (plant(nxt)-plant(start))/220))
            x = blend(dx, target, u)-35*sin(2*pi*u)*amp
            lift = amp*sin(pi*u)*(29+24*cos(pi*u))
            angled = amp*sin(pi*u)*(26+44*cos(pi*u))
    ankle = complex(x, -17-lift)-complex(0, joint.imag)
    if not planted and abs(ankle) > 115.8:
        ankle *= 115.8/abs(ankle)
    a, b = solve(58, 58, ankle, 1, "leg")
    knee = joint + 58*axis(a)
    foot = knee + 58*axis(a+b)
    return dict(root=joint, knee=knee, ankle=foot, angle=angled, contact=planted, step=start)


@lru_cache(maxsize=16)
def sample_jump(points, col):
    return spline(((0, *points[0][1:]), *points), col)


def arm(t, hip, lean, near, extension):
    side = 1 if near else -1
    root = hip + (complex(-9*side, -73))*axis(lean)
    cycle = sin(2*pi*(t-1)/30)*side
    swing = 1-ease(t, 149, 195)
    a = (-21+68*cycle)*swing + 5*(1-swing)
    b = a + 69*swing + 10
    # Elbow flexion and shoulder swing overlap the jump and recovery.
    launch = ease(t, 83, 100)*(1-ease(t, 142, 164))
    a = blend(a, (-82 if near else 81)+17*sin((t-96)*.105), launch)
    b = blend(b, (-52 if near else 127)-18*sin((t-100)*.105), launch)
    reach = ease(t, 332, 397)-ease(t, 454, 519)
    lift = pulse(t, 315, 14)
    a += 5*lift - 12*pulse(t, 332, 7)
    if near:
        a = blend(a, 67+3*sin(.1*(t-385)), reach)
        b = blend(b, 103+3*sin(.12*(t-395)), ease(t, 339, 387)-ease(t, 449, 517))
        a += 9*ease(t, 473, 530)
    else:
        a -= 23*reach + 22*ease(t, 480, 539)
        b -= 19*reach
    elbow = root + 48j*axis(-a)
    wrist = elbow + 48j*axis(-b)
    angle = blend(90-b, -14+4*sin(.097*(t-395)), reach if near else 0)
    opening = extension if near else 0.
    tip = wrist + (16 + (9+23*opening)*axis(48*(1-opening)) - 6j)*axis(angle)
    return dict(root=root, elbow=elbow, wrist=wrist, angle=angle, opening=opening, tip=tip)


def poses(doc):
    validate(doc)
    speed = doc["stride"]
    look = spline(doc["look"])
    camera = track(doc["camera"])
    zoom = spline(doc["camera"], 3)
    lean = spline([(0, 26), (76, 28), (90, 41), (103, 13), (119, 6), (142, 18),
                   (152, 48), (167, 25), (191, 8), (207, 2), (250, 6), (292, 4),
                   (318, -6), (333, 23), (351, 4), (396, 10), (449, 9), (512, -5), (599, -3)])
    chase = track([(0, 223, -217), (33, 251, -262), (69, 241, -228), (99, 252, -362),
                   (124, 231, -407), (147, 245, -312), (177, 269, -222), (203, 226, -261),
                   (224, 173, -202), (244, 122, -247), (270, 81, -218), (321, 83, -210),
                   (343, 197, -249), (360, 200, -167), (378, 163, -219), (406, 136, -186),
                   (441, 128, -185), (476, 238, -325), (494, 327, -250), (508, 308, -208),
                   (519, 204, -255), (531, 241, -326), (546, 256, -347), (599, 298, -399)])
    states = []
    for t in range(COUNT):
        hip = complex(travel(t, speed), -elevation(t, doc["jump"]))
        tilt = lean[t]+1.7*sin(t*.419)*(1-ease(t, 75, 92))
        head = hip+(6-121j)*axis(tilt)
        nose = head+(69+10j)*axis(look[t])
        opening = ease(t, 352, 389)-ease(t, 451, 494)
        arms = [arm(t, hip, tilt, near, opening) for near in (False, True)]
        legs = [leg(t, hip, near, speed) for near in (False, True)]
        bug = chase[t]+hip.real
        bug = blend(bug, nose, ease(t, 244, 262)-ease(t, 326, 344))
        tip = arms[1]["tip"]
        bug = blend(bug, tip, ease(t, 378, 395)-ease(t, 447, 475))
        fixed = 262 <= t <= 326 or 395 <= t <= 447
        wing = (1-cos(t*pi/4))*.43+.14
        wing = blend(wing, .65+.3*sin(.27*t), ease(t, 255, 265)-ease(t, 318, 327)
                     + ease(t, 388, 396)-ease(t, 443, 452))
        blink = max(pulse(t, c, w) for c, w in [(42, 3), (149, 4), (205, 3), (280, 4),
                                                (351, 3), (425, 4), (491, 3), (536, 3)])
        blink = max(blink, ease(t, 292, 303)-ease(t, 339, 353))
        states.append(dict(t=t, hip=hip, lean=tilt, head=head, look=look[t], nose=nose,
                           arms=arms, legs=legs, bug=bug, contact=fixed, wing=wing, blink=blink,
                           camera=hip.real+camera[t], zoom=zoom[t]))
    for key, target, hz in [
        ("tail", [12+15*sin(t*.21)*(1-ease(t, 83, 106)) + 20*pulse(t, 104, 14)
                  - 22*pulse(t, 144, 10)+24*pulse(t, 152, 6) - 15*ease(t, 165, 214)
                  + 8*sin(t*.078)+15*pulse(t, 330, 5) for t in range(COUNT)], 2.2),
        ("cord", [s["lean"]*.96 + 12*sin(s["t"]*.42)*(1-ease(s["t"], 99, 186))
                  + 8*sin(s["t"]*.09) for s in states], 3.5),
        ("tuft", [s["look"]*.38 - s["lean"]*.3+doc["wind"]*4*sin(s["t"]*.2)
                  for s in states], 3.1)]:
        for state, v in zip(states, spring(target, 60, hz, .53, False)):
            state[key] = v
    return states
