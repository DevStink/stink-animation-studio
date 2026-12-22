"""Offline motion primitives. Angles are clockwise degrees in canvas space."""
from bisect import bisect_right
from math import acos, atan2, ceil, cos, degrees, exp, floor, pi, sin, sqrt

from .project import require


def curve(times, values, frames, mode, loop):
    """Sample one channel. Flow uses shape-preserving cubic Hermite tangents."""
    require(mode in ("linear", "hold", "smooth", "flow"), "curve", "unknown interpolation")
    require(len(times) == len(values) and times[0] == 0 and times[-1] <= frames
            and all(a < b for a, b in zip(times, times[1:])), "curve", "invalid times")
    if loop:
        require(times[-1] == frames and values[-1] == values[0], "curve", "loop must close")
    widths = [b-a for a, b in zip(times, times[1:])]
    slopes = [(b-a)/h for a, b, h in zip(values, values[1:], widths)]
    tangents = [0.0] * len(values)
    for i in range(0 if loop else 1, len(slopes)):
        before, after = slopes[i-1], slopes[i]
        if before * after > 0:
            a = 2*widths[i] + widths[i-1]
            b = widths[i] + 2*widths[i-1]
            tangents[i] = (a+b) / (a/before + b/after)
    if loop:
        tangents[-1] = tangents[0]
    result = []
    for tick in range(frames):
        k = bisect_right(times, tick)-1
        if k == len(slopes) or mode == "hold":
            result.append(values[k])
            continue
        t = (tick-times[k]) / widths[k]
        u = t
        if mode == "smooth":
            u = t*t*t*(10+t*(6*t-15))
        elif mode == "flow":
            u = t*t*(3-2*t)
        value = values[k] + u*(values[k+1]-values[k])
        if mode == "flow":
            value += widths[k]*t*(1-t)*((1-t)*tangents[k]-t*tangents[k+1])
        result.append(value)
    return result


def spring(targets, fps, hz, damping, loop):
    """Exact underdamped step with a fixed target over each frame interval."""
    omega = 2*pi*hz
    decay = damping*omega
    frequency = sqrt(omega**2 - decay**2)
    dt = 1/fps
    ratio = sin(frequency*dt)/frequency
    c = cos(frequency*dt)
    scale = exp(-decay*dt)
    a, b = scale*(c+decay*ratio), scale*ratio
    g, h = -omega**2*b, scale*(c-decay*ratio)

    def run(x, v, inputs, record=None):
        for target in inputs:
            if record is not None:
                record.append(x)
            delta = x-target
            x, v = target+a*delta+b*v, g*delta+h*v
        return x, v

    x, v = targets[0], 0.0
    if loop:
        # One cycle maps state s to M*s + q. Solve (I-M)s=q for the seam.
        zeros = [0.0]*len(targets)
        m00, m10 = run(1, 0, zeros)
        m01, m11 = run(0, 1, zeros)
        q0, q1 = run(0, 0, targets)
        det = (1-m00)*(1-m11)-m01*m10
        require(abs(det) > 1e-14, "spring", "singular loop")
        x = ((1-m11)*q0 + m01*q1)/det
        v = (m10*q0 + (1-m00)*q1)/det
    result = []
    run(x, v, targets, result)
    return result


def equivalent(angle, previous, limits, loc):
    """Pick the nearest valid revolution, including rigs drawn along negative axes."""
    first = ceil((limits[0]-angle-1e-8)/360)
    last = floor((limits[1]-angle+1e-8)/360)
    require(first <= last, loc, f"angle {angle:.4f} outside {limits}")
    turns = min(last, max(first, round((previous-angle)/360)))
    value = angle + turns*360
    require(abs(value-previous) <= 180+1e-8, loc, "angle discontinuity")
    return value


def solve(first, second, target, sign, loc):
    """Local joint angles from two nonzero rest vectors and a relative goal."""
    a, b, radius = abs(first), abs(second), abs(target)
    require(min(a, b) > 1e-9, loc, "zero-length bone")
    require(radius > 1e-9, loc, "ambiguous target at pivot")
    require(abs(a-b)-1e-8 <= radius <= a+b+1e-8, loc, "unreachable target")
    cosine = (radius**2 - a*a - b*b)/(2*a*b)
    bend = sign*acos(min(1, max(-1, cosine)))
    bearing = atan2(target.imag, target.real) - atan2(b*sin(bend), a+b*cos(bend))
    axis = atan2(first.imag, first.real)
    return degrees(bearing-axis), degrees(bend+axis-atan2(second.imag, second.real))
