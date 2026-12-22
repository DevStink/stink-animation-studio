"""Original stereo sound design. All oscillators, noise and delay lines run locally."""
from array import array
from io import BytesIO
from math import cos, exp, pi, sin, sqrt, tanh, tau
from random import Random
import sys
import wave

from .audio import DURATIONS, RATE


def band(rng, low, high):
    """Difference of two low passes with a running noise source."""
    slow = fast = 0.
    a, b = (1-exp(-tau*f/RATE) for f in (low, high))
    while True:
        x = 2*rng.random()-1
        slow += a*(x-slow)
        fast += b*(x-fast)
        yield (fast-slow)*sqrt(6/b)


def texture(rng, low, high, length, loop):
    source = band(rng, low, high)
    fade = min(length//2, RATE//8)
    data = array("f", (next(source) for _ in range(length)))
    if loop:
        # The continuation after the last sample crosses into the opening.
        for i in range(fade):
            angle = i*pi/(2*fade)
            data[i] = cos(angle)*next(source) + sin(angle)*data[i]
    return data


def room_tone(channel, cfg, cues, side):
    size = len(channel)
    rng = Random(cfg["seed"]+43*side)
    for name, lo, hi in (("city", 48, 260), ("wind", 320, 1230)):
        if not cfg.get(name):
            continue
        noise = texture(rng, lo, hi, size, cues["loop"])
        gain = cfg[name]
        for i, x in enumerate(noise):
            phase = tau*i/size
            if name == "city":
                # Distant road wash and a low, slowly passing engine.
                sweep = .5+.5*cos(phase-2.7-side*.42)
                hum = sin(round(86*size/RATE)*phase + 11*sin(phase-1.4))
                channel[i] += gain*((.24+.38*sweep**3)*x + .48*hum*sweep)
            else:
                gust = .52+.25*sin(phase*2+side*.32)+.13*cos(phase*5-1)
                channel[i] += gain*gust*x


def fabric(left, right, curve, seed, loop):
    length = len(left)
    rng = Random(seed)
    low = texture(rng, 260, 1070, length, loop)
    high = texture(rng, 1800, 5500, length, loop)
    for k, (start, gain, pan) in enumerate(curve):
        if k+1 < len(curve):
            end, g2, p2 = curve[k+1]
        else:
            end, g2, p2 = length, *(curve[0] if loop else curve[-1])[1:]
        for i in range(start, end):
            u = (i-start)/(end-start)
            p = pan+(p2-pan)*u
            rub = .77+.13*sin(tau*i/length*37)+.1*cos(tau*i/length*71)
            x = (gain+(g2-gain)*u)*rub*(.85*low[i]+.33*high[i])
            left[i] += sqrt(.5-.5*p)*x
            right[i] += sqrt(.5+.5*p)*x


def voice(event, rng):
    name = event["sound"]
    count = round(RATE*DURATIONS[name])
    frequency = 440*2**((event.get("pitch", 69)-69)/12)
    noise = band(rng, 1350, 4650)
    dark = band(rng, 300, 1270)
    air = band(rng, 5600, 12000)
    variant = rng.uniform(.77, 1.1)
    for i in range(count):
        t = i/RATE
        u = i/count
        phi = tau*t*frequency
        if name == "keys":
            # A soft electric piano with a short inharmonic tine attack.
            x = (sin(phi + .92*exp(-17*t)*sin(2*phi)) + .23*sin(phi*2.003)
                 + .12*exp(-7*t)*sin(phi*4.011))*exp(-3.1*t)*(1-exp(-220*t))
        elif name == "bass":
            x = (sin(phi)+.36*sin(2*phi)+.14*sin(3*phi))*exp(-3.8*t)*(1-exp(-190*t))
        elif name == "pluck":
            x = (sin(phi+.12*sin(31*t))+.29*sin(2.01*phi)+.15*sin(phi*3.998)
                 + .07*next(noise)*exp(-110*t))*exp(-6.7*t)*(1-exp(-590*t))
        elif name == "kick":
            x = sin(tau*(49*t+2.6*(1-exp(-49*t))))*exp(-16*t)*(1-exp(-1300*t))
        elif name == "brush":
            x = (next(dark)*.65+next(noise)*.44+next(air)*.14)*exp(-26*t)*(1-exp(-800*t))
        elif name == "hat":
            x = next(air)*exp(-70*t)*(1-exp(-2300*t))
        elif name == "step":
            # Damped sole strike followed by a wet scrape.
            thud = sin(tau*(86*variant*t + 1.38*(1-exp(-93*t))))
            x = ((thud+.75*next(dark))*exp(-33*t) + .35*next(noise)*exp(-19*t)
                 + .21*next(air)*exp(-((t-.056)/.034)**2))*(1-exp(-1700*t))
        elif name == "rush":
            x = sin(pi*u)**2*(next(dark)+.52*u*next(noise)+.16*u*u*next(air))
        elif name == "sneeze":
            q = tau*(450*t-395*t*t)
            x = (.5*sin(q+sin(2*q))*exp(-14*t) + .82*next(noise)*exp(-10*t)
                 + .44*next(dark)*exp(-8*t)+.29*next(air)*exp(-13*t))*(1-exp(-630*t))
        elif name == "burst":
            q = tau*(54*t + 2.6*(1-exp(-40*t)))
            x = (sin(q)*exp(-6*t)+.72*next(dark)*exp(-10*t)
                 + (.23*next(noise)+.15*next(air))*(.76+.24*sin(113*t))*exp(-4*t))
            x *= 1-exp(-450*t)
        elif name == "wing":
            # Two short, unequal air pulses at each folded wing drawing.
            env = exp(-((u-.18*variant)/.158)**2) + .57*exp(-((u-.57)/(.19*variant))**2)
            x = variant*env*(.57*next(noise)+.43*next(dark)+.16*next(air))*(1-exp(-900*t))
        elif name == "blink":
            x = (.7*next(noise)+.3*next(dark))*sin(pi*u)**3
        elif name == "touch":
            # Light contact, followed by a glass harmonic in the key of the score.
            q = tau*1174.659*t + .28*sin(34*t)
            x = (.8*next(dark)*exp(-125*t) + (.77*sin(q)+.34*sin(1.501*q)+.16*sin(2.03*q)
                 + .4*sin(.5*q)*exp(-3*t))
                 * exp(-7.6*t))*(1-exp(-570*t))
        elif name == "lift":
            q = tau*880*t
            x = (.67*next(noise)*exp(-15*t) + .54*sin(q)*exp(-9*t)
                 + .6*sin(1.5*q)*exp(-7*t)*(1-exp(-15*t)))*(1-exp(-230*t))
        else:
            raise ValueError("unknown voice")
        yield x*min(1, (count-1-i)/480)


def reflections(channel, other, amount, loop):
    output = array("f", channel)
    if amount:
        for ms, gain, src in ((23, .32, other), (41, .25, channel), (67, .2, other),
                              (109, .16, channel), (157, .117, other), (227, .08, channel),
                              (311, .06, other), (433, .035, channel)):
            delay = 48*ms
            for i in range(0 if loop else delay, len(channel)):
                output[i] += amount*gain*src[(i-delay) % len(channel)]
    return output


def mix(cfg, cues):
    length, loop = cues["samples"], cues["loop"]
    left, right = (array("f", [0.])*length for _ in range(2))
    for i, curve in enumerate(cues["motions"]):
        fabric(left, right, curve, cfg["seed"]+200+i, loop)
    for event in cues["events"]:
        if event["gain"] == 0:
            continue
        start, pan = event["sample"], event["pan"]
        rng = Random(cfg["seed"]+start)
        gl = event["gain"]*sqrt(.5-.5*pan)
        gr = event["gain"]*sqrt(.5+.5*pan)
        for i, x in enumerate(voice(event, rng), start):
            if i >= length and not loop:
                break
            left[i % length] += gl*x
            right[i % length] += gr*x
    left, right = (reflections(left, right, cfg["space"], loop),
                   reflections(right, left, cfg["space"], loop))
    for side, samples in enumerate((left, right)):
        room_tone(samples, cfg, cues, side)
    pcm = array("h")
    for i in range(length):
        fade = 1 if loop else min(1, i/120, (length-1-i)/240)
        for channel in (left, right):
            pcm.append(round(27600*tanh(channel[i]*cfg["level"]*fade)))
    if sys.byteorder != "little":
        pcm.byteswap()
    buf = BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((2, 2, RATE, length, "NONE", "PCM"))
        wav.writeframes(pcm.tobytes())
    return buf.getvalue()
