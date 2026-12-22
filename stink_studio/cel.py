"""Original side-view model. One coordinate system for attachments and ink."""
from math import degrees, sin, atan2
from cmath import phase
from .choreography import ease, pulse, axis

INK = "#100e21"


def group(body, at=0, angle=0, k=1, sy=None, alpha=1, name=""):
    ident = f' id="{name}"' if name else ""
    scale = f'{k:.5f} {k if sy is None else sy:.5f}'
    opacity = f' opacity="{alpha:.4f}"' if alpha != 1 else ""
    return (f'<g{ident}{opacity} transform="translate({at.real:.4f} {at.imag:.4f}) '
            f'rotate({angle:.4f}) scale({scale})">{body}</g>')


def path(d, c=INK, w=0, line=INK):
    ink = f' stroke="{line}" stroke-width="{w}"' if w else ""
    return f'<path d="{d}" fill="{c}"{ink}/>'


def stroke(d, c=INK, w=2):
    return path(d, "none", w, c)


def oval(x, y, rx, ry, c, a=1):
    return (f'<ellipse cx="{x:.4f}" cy="{y:.4f}" rx="{rx:.4f}" ry="{ry:.4f}" '
            f'fill="{c}" fill-opacity="{a:.4f}"/>')


def glow(z, r, color="lime", alpha=1):
    return oval(z.real, z.imag, r, r, f"url(#{color})", alpha)


def gradient(name, colors, radial=False):
    kind = "radialGradient" if radial else "linearGradient"
    orient = '' if radial else ' x1="0" x2="0" y1="0" y2="1"'
    values = []
    for i, c in enumerate(colors):
        color, alpha = c if isinstance(c, tuple) else (c, 1)
        values.append(f'<stop offset="{i/(len(colors)-1):.4f}" stop-color="{color}" stop-opacity="{alpha}"/>')
    return f'<{kind} id="{name}"{orient}>'+"".join(values)+f'</{kind}>'


PALETTE = (gradient("white", ["#fffefd", "#ffefe6", "#c2aaca"]) +
           gradient("dark", ["#484162", "#24213c", "#171528"]) +
           gradient("iris", ["#174743", "#79b918", "#eaff5c"]) +
           gradient("green", ["#f6ff7d", "#bcfd28", "#75bc24"]) +
           gradient("lime", [("#f9ff95", .98), ("#d6ff39", .49), ("#bfff31", .13),
                             ("#8fff17", 0)], True))
FUR, DARK, LIME = "url(#white)", "url(#dark)", "url(#green)"


def eye(s):
    t = s["t"]
    direction = (s["bug"]-s["head"])/axis(s["look"])-28
    gaze = atan2(direction.imag, max(18, direction.real))
    open_y = (1-s["blink"])*(.80+.2*ease(t, 153, 230))
    dx = 5.2-2.7*pulse(t, 271, 18)+.5*sin(t*.065)
    iris = (oval(0, 0, 9.5, 14, INK)+oval(0, 1, 8.7, 13, "url(#iris)")
            + oval(1, -2, 5.3, 10, "#14182d")+oval(-3, -7, 3, 3.7, "#ffffff")
            + oval(3, 6, 1.8, 1.6, "#fcffb3")+oval(5, 4, .7, .8, "#fff"))
    # Slide the two lids across a rigid iris. Preserve the pupil during a blink.
    top, bottom = -5-15*open_y, -5+21*open_y
    boundary = (f"M-20 2 Q-15 {top} -1 {top} Q14 {top} 18 2 "
                f"Q7 {bottom} -5 {bottom} Q-16 {bottom} -20 2Z")
    eye_art = ('<clipPath id="lids">'+path(boundary)+'</clipPath>'
               + '<g clip-path="url(#lids)">'+path(boundary, "#fff9e9")
               + path("M-20 -24 H20 V-2 Q0 -18 -20 1Z", "#c6b9cf")
               + group(iris, complex(dx, -1.7+gaze*3.3)) + '</g>'
               + stroke(boundary, INK, 2.7))
    lid = (path("M-24 -6 Q-20 -3 -18 -6 Q-5 -22 18 1 Q-4 -13 -20 1Z")
           + stroke("M-17 4 Q-12 7 -6 7", "#a393ad", .9)
           + stroke("M-18 0 Q1 -13 17 0", "#b9b0cf", 1.5))
    tilt = -11*(1-ease(t, 145, 230))+6*pulse(t, 314, 9)
    brow = group(path("M-19 2 Q-5 -8 13 0 Q-7 -2 -19 5Z", "#ebe2f2"),
                 -1-23j+6j*s["blink"], tilt+15*(1-ease(t, 140, 196)))
    shown = ease(open_y, .02, .18)
    return group(group(eye_art, 0, tilt, alpha=shown)
                 + group(lid, 1j, tilt, alpha=1-shown) + brow, 31-6j)


def head(s):
    t = s["t"]
    ear = (path("M-43 -9 Q-79 -45 -57 -60 C-39 -75 -21 -46 -18 -27Z", DARK, 3.2)
           + path("M-49 -21 Q-70 -45 -54 -53 Q-40 -59 -30 -34 Q-50 -43 -49 -21", "#e5989d")
           + path("M-57 -46 Q-51 -54 -42 -45 Q-51 -47 -54 -30Z", "#934e70")
           + stroke("M-63 -48 Q-60 -63 -46 -61", "#ffcfbe", 2))
    ear_turn = 13*pulse(t, 221, 5)-10*pulse(t, 230, 5) + 9*pulse(t, 331, 6)
    skull = (group(ear, 50-12j, 12, .83)
             + path("M-49 9 Q-61 -17 -38 -41 Q-15 -64 21 -48 Q51 -36 54 3 L67 10 "
                    "Q70 34 37 50 Q13 61 -12 47 L-40 36 L-58 39 L-50 28 L-69 24Z", DARK, 3.7)

             + path("M-47 -5 Q-28 -43 0 -39 Q26 -43 45 -26 Q18 -36 8 -6 L-9 6Z", "#19152c")
             + path("M-47 -10 Q-30 -37 -8 -31 Q-28 -30 -39 -5Z", "#524862")
             + path("M-23 -27 Q-9 -48 15 -46 Q32 -44 42 -29 C27 -39 22 -29 9 -23 "
                    "Q20 -37 24 -36 Q10 -42 -23 -27Z", FUR)
             + path("M-59 30 L-73 23 L-56 14 L-68 11 Q-48 -4 -27 0 Q-36 -5 -44 -4 "
                    "Q-17 -16 15 5 Q34 16 52 4 L68 10 Q67 38 39 49 Q11 61 -15 44 "
                    "L-34 37 L-56 39 L-47 31Z", FUR, 2.3)
             + path("M-60 13 Q-36 3 -14 14 L-25 6 Q-7 10 5 19 Q-22 7 -52 26 L-47 19 L-63 23 L-54 16Z",
                    "#cfb9d0")
             + path("M-32 29 Q-2 30 11 44 Q34 54 56 32 Q36 60 6 48Z", "#bba4c4"))
    tuft = (path("M-44 -32 Q-75 -41 -86 -18 Q-83 -49 -52 -55 Q-68 -58 -87 -43 "
                 "Q-72 -72 -36 -71 Q-48 -80 -62 -78 Q-29 -95 -4 -76 L-16 -89 "
                 "Q23 -80 35 -43 Q14 -61 2 -16 Q-4 -39 -23 -41 Q-35 -41 -46 -31Z", FUR, 3.3)
            + path("M-83 -28 Q-70 -54 -33 -51 Q-51 -58 -62 -54 Q-30 -68 -12 -50 "
                   "L-27 -65 Q-4 -60 2 -32 Q12 -53 23 -50 Q8 -44 2 -21 Q-9 -53 -45 -34 "
                   "Q-65 -45 -83 -28Z", "#b5a3c5")
            + path("M-73 -61 Q-47 -77 -22 -62 Q-41 -67 -73 -61 M-43 -81 Q-11 -89 5 -60 "
                   "Q-18 -82 -43 -81", "#ffffff"))
    # Rotate about the white brow, keeping the swept forelock anchored.
    crown = group(group(tuft, -12+42j), 12-42j, s["tuft"]*.44)
    opening = .3*pulse(t, 150, 11)+.49*pulse(t, 230, 22)+pulse(t, 320, 6)+.95*pulse(t, 331, 6)
    smile = 1-.9*pulse(t, 231, 25)-1.5*pulse(t, 321, 22)
    base = 33-10*smile
    mouth = (path(f"M12 {base} Q35 38 58 22 Q36 {38+opening*29+smile*8} 12 {base}Z",
                  "#531e41", 1.9)
             + path(f"M15 {base+1} Q35 38 55 24 Q36 {37+opening*8+smile*7} 15 {base+1}", "#fffef3")
             + stroke(f"M8 {base+3} q1 -5 7 -5", "#77556b", 1.4))
    nose = (path("M54 9 Q54 4 68 6 Q78 8 70 16 Q63 23 54 9", "#131325", 2.2)
            + oval(64, 9, 5, 1.7, "#847797") + oval(67, 8, 1.8, .9, "#ffffff"))
    return group(skull + eye(s) + mouth + nose + crown + group(ear, -6+1j, ear_turn, .91), s["head"], s["look"], name="head")


def tail(s):
    t = s["t"]
    curl = 14*sin(t*.095)+5*sin(t*.23)
    tip = -42+curl
    brush = (path(f"M2 -1 Q-31 34 -86 17 C-130 3 -156 {tip-3} -209 {tip} "
                  f"Q-198 {tip-14} -178 {tip-15} L-194 {tip-17} C-103 -151 -31 -100 2 -1Z", DARK, 4)
             + path(f"M-5 0 C-59 -78 -133 {tip-5} -205 {tip-2} Q-193 {tip-16} -171 {tip-15} "
                    f"L-189 {tip-17} C-97 -141 -51 -84 -5 0Z", FUR)
             + path(f"M-197 {tip-4} Q-149 {tip-39} -98 -62 C-139 -62 -160 {tip-17} -197 {tip-4}",
                    "#fff9eb")
             + path(f"M-13 2 Q-84 -63 -174 {tip+4} Q-106 {tip-25} -13 2", "#716585")
             + path("M-11 6 Q-47 25 -107 1 Q-59 32 -11 6", "#100f25")
             + stroke("M-31 -49 Q-79 -112 -128 -85", "#ffdecc", 2))
    return group(brush, s["hip"]-15-6j, s["tail"], name="tail")


def segment(a, b, art):
    return group(art, a, degrees(phase(b-a))-90)


def leg_art(l):
    x, y, z = l["root"], l["knee"], l["ankle"]
    boot = (path("M-16 -11 L7 -12 Q11 -1 26 0 Q35 2 33 12 L32 15 L-17 15Z", DARK, 3)
            + path("M-17 7 Q14 11 33 6 L33 14 Q32 16 29 16 L-17 16Z", LIME, 2)
            + path("M-13 -6 L-6 -9 L2 3 L15 0 L3 7 L-8 4Z", LIME)
            + stroke("M7 -6 L2 -2 M15 -1 L10 2", "#f6f3ce", 1.6)
            + stroke("M-13 11 L1 12 M19 11 L30 10", "#fff8c2", 1))
    shin = (path("M-14 -3 Q-17 26 -10 55 L9 55 Q17 12 14 -3Z", "#29273e", 3)
            + path("M-12 25 L13 25 L11 47 L-10 47Z", FUR, 2)
            + stroke("M-12 32 L12 32", "#6d6286", 3))
    shorts = (path("M-21 -8 Q-32 12 -22 35 L-25 42 L-20 57 Q0 64 19 57 L23 21 "
                   "Q25 -18 10 -19 L-11 -21Z", DARK, 3)
              + path("M-18 5 L-11 34 L8 40 L-10 40 L-14 53 L-18 32Z", "#19122d")
              + stroke("M-20 50 Q-1 56 19 51", "#837193", 1.4)
              + stroke("M11 25 L9 39", "#acde42", 2))
    return segment(y, z, shin)+group(boot, z, l["angle"])+segment(x, y, shorts)


def body(s):
    cloth = (path("M-26 -91 Q-54 -72 -36 -36 L-42 -23 L-29 5 Q2 17 34 3 L40 -23 "
                  "L31 -31 Q44 -59 20 -88Z", DARK, 3.6)
             + path("M-34 -76 L-18 -64 L-10 -29 L21 -18 L-25 -16 L-40 -23 L-34 -36Z", "#141227")
             + path("M1 -58 L22 -49 L27 -31 L30 -59 L19 -75Z", "#585170")
             + path("M-16 -30 L17 -31 L27 -17 L-10 -17Z", "#222039", 1.9)
             + stroke("M-32 -9 Q0 2 34 -10 M-32 -5 Q0 6 34 -6", INK, 2)
             + path("M-17 -75 C-77 -57 -67 -105 -43 -106 Q-20 -111 29 -87 L32 -72 "
                    "Q4 -61 -17 -75Z", DARK, 3.3)
             + stroke("M-57 -90 Q-44 -112 2 -91", "#c0b1cb", 2.2)
             + stroke("M-57 -83 Q-43 -101 -18 -92", "#ceff42", 2.6))
    for x in [12, 26]:
        cord = (stroke("M0 0 Q4 14 0 30", INK, 5) + stroke("M0 0 Q4 14 0 30", "#cbfa37", 3)
                + path("M-2 27 L2 27 L2 34 L-2 34Z", "#f1e3ae", 1))
        cloth += group(cord, x-73j, s["cord"]-s["lean"]+x*.48)
    return group(cloth, s["hip"], s["lean"], name="hoodie")


def hand(a):
    u = a["opening"]
    palm = path("M-3 -10 Q8 -16 18 -10 L21 10 Q13 18 -4 9Z", FUR, 2.4)
    fingers = ""
    for k in range(3):
        fingers += group(path("M0 -3 C11 -7 13 3 5 7 Q1 9 -4 6", FUR, 1.7),
                         complex(18-k*2, 1+k*5), 4+k*7)
    index = group(path("M-3 -4 C6 -6 24 -6 29 -4 C34 -2 33 5 27 5 L0 5",
                       FUR, 2), 16-2j, 48*(1-u), .28125+.71875*u, 1)
    thumb = path("M3 -6 C8 -12 23 -6 20 1 Q19 6 10 1 L8 6", FUR, 2)
    return group(palm+fingers+index+thumb, a["wrist"], a["angle"])


def arm_art(a):
    x, y, z = a["root"], a["elbow"], a["wrist"]
    sleeve = (path("M-19 1 Q-17 -20 3 -19 Q20 -17 20 3 L19 45 Q8 70 -18 51 L-22 34Z",
                   DARK, 3)
              + path("M-17 6 Q-12 -14 7 -15 Q-7 -9 -11 14Z", "#9083a6")
              + path("M-20 19 Q-5 13 18 17 L19 24 Q-7 20 -20 26Z M-21 30 Q-6 24 19 28 "
                     "L19 31 Q-7 28 -21 33Z", LIME))
    cuff = (path("M-18 -4 Q-15 -17 8 -15 Q18 -14 18 3 L21 22 L15 40 L14 49 "
                 "Q0 55 -14 49 L-14 41 L-21 28Z", DARK, 3)
            + path("M-18 9 L-6 22 L-14 17 L-9 36 L-17 31Z", "#5d5276")
            + stroke("M-15 38 Q-1 42 15 38", INK, 2)
            + stroke("M-14 44 Q0 48 14 44", "#bded37", 2.8))
    return segment(x, y, sleeve)+segment(y, z, cuff)+hand(a)


def actor(s):
    back, front = s["legs"]
    left, right = s["arms"]
    return (tail(s)+arm_art(left)+leg_art(back)+leg_art(front)
            +body(s)+arm_art(right)+head(s))
