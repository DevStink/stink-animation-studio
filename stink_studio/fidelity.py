"""CPU review aids. Compare decoded pictures and track transitions separately from export SSIM."""
import subprocess
from statistics import median
from .direction import key, reference
from .project import require

W, H = 128, 72
STRIDE = W*H*3


def decode(folder, png=None, count=1):
    args = ["ffmpeg", "-v", "error", "-nostdin", "-xerror"]
    if png is None:
        args += ["-i", "preview.mp4"]
    else:
        args += ["-f", "image2pipe", "-c:v", "png", "-i", "pipe:0"]
    args += ["-an", "-vf", f"scale={W}:{H}:flags=area,format=rgb24", "-vsync", "0",
             "-frames:v", str(count+1), "-threads", "1", "-f", "rawvideo", "-"]
    result = subprocess.run(args, input=png or b"", capture_output=True, cwd=folder, timeout=180)
    require(result.returncode == 0 and len(result.stdout) == count*STRIDE,
            "review", "invalid image or incomplete sequence")
    return [result.stdout[i:i+STRIDE] for i in range(0, count*STRIDE, STRIDE)]


def difference(a, b):
    return round(sum(abs(x-y) for x, y in zip(a, b))/len(a), 3)


def measure(rgb):
    require(len(rgb) == STRIDE, "review", "invalid raster")
    r, g, b = rgb[::3], rgb[1::3], rgb[2::3]
    y = bytes((54*x + 183*z + 19*v) >> 8 for x, z, v in zip(r, g, b))
    rows = [y[i:i+W] for i in range(0, len(y), W)]
    edge = (difference(y[W:], y[:-W])+difference(b"".join(a[1:] for a in rows),
                                                 b"".join(a[:-1] for a in rows)))/2
    avg = lambda a: round(sum(a)/len(a), 3)
    return dict(rgb=list(map(avg, (r, g, b))), light=avg(y), edge=round(edge, 3))


def review_art(plan, art):
    profiles = {}
    for name in ("roof.png", "turnaround.png", *(
            f(a["tick"]) for a in plan["anchors"] for f in (key, reference))):
        profiles[name] = measure(decode(art, (art/name).read_bytes())[0])
        require(profiles[name]["edge"] > .5, name, "flat picture")
    return profiles


def investigate(frames, plan, masters):
    """Flag anomalies for review, including stitched joins but excluding editorial cuts."""
    require(len(frames) == len(plan["motion"]), "review", "missing frames")
    rows = []
    previous = None
    for tick, (rgb, state) in enumerate(zip(frames, plan["motion"])):
        take = plan["takes"][state["take"]]
        a, b = take["first"], take["last"]
        nearest = a if tick-a <= b-tick else b
        model = masters[nearest]
        target = measure(model)
        info = measure(rgb)
        delta = None if state["cut"] or previous is None else difference(rgb, previous)
        flags = []
        if delta == 0:
            flags.append("still")
        if info["edge"] < .55*target["edge"]:
            flags.append("soft")
        if difference(info["rgb"], target["rgb"]) > 25:
            flags.append("palette")
        anchor = difference(rgb, model) if tick == nearest else None
        if anchor is not None and anchor > 28:
            flags.append("endpoint")
        rows.append(dict(tick=tick, take=state["take"], key=nearest, delta=delta,
                         endpoint_error=anchor, flags=flags, **info))
        previous = rgb
    for i, row in enumerate(rows):
        d = row["delta"]
        if d is None:
            continue
        window = [a["delta"] for a in rows[max(0, i-5):i+6]
                  if a["delta"] is not None and a["take"] == row["take"]]
        if d > max(10, 3.5*median(window)):
            row["flags"].append("jump")
        if i+1 < len(rows) and rows[i+1]["delta"] is not None:
            offset = row["light"]-(rows[i-1]["light"]+rows[i+1]["light"])/2
            if abs(offset) > 8:
                row["flags"].append("flash")
    # Screen distance and pixel change have different units. Compare only
    # the fraction of each take's total travel, and flag large offsets.
    for t in plan["takes"]:
        a, b = t["first"], t["last"]
        section = rows[a+1:b+1]
        total = sum(r["delta"] for r in section)
        running = 0
        for r in section:
            running += r["delta"]
            expected = plan["motion"][r["tick"]]["progress"]
            r["pace_error"] = round(running/total - expected, 4) if total else None
            if total and abs(r["pace_error"]) > .30:
                r["flags"].append("pace")
    return dict(frames=rows, inspect=[r["tick"] for r in rows if r["flags"]],
                joins=[t["start"] for t in plan["takes"] if not t["cut"]])


def review_movie(folder, plan, art):
    masters = {a["tick"]: decode(art, (art/key(a["tick"])).read_bytes())[0]
               for a in plan["anchors"]}
    return investigate(decode(folder, count=len(plan["motion"])), plan, masters)
