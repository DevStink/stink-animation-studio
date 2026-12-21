"""Frame preparation for the offline exporter.

Adapted for STINK Animation Studio. See THIRD_PARTY_NOTICES.md for the
upstream files, exact revisions, modifications and license texts.
"""
from .project import require


# FramePack diffusers_helper/bucket_tools.py (Apache-2.0).
# Retain its height-first ordering and last-match rule, expose (width, height).
MOTION_SIZES = (
    (416, 960), (448, 864), (480, 832), (512, 768), (544, 704),
    (576, 672), (608, 640), (640, 608), (672, 576), (704, 544),
    (768, 512), (832, 480), (864, 448), (960, 416),
)


def motion_size(width, height):
    best = float("inf")
    for h, w in MOTION_SIZES:
        error = abs(height * w - width * h)
        if error <= best:
            best = error
            size = w, h
    return size


def guide_size(width, height, resolution=512):
    """ControlNet annotator/util.py, resize_image. Use only the grid calculation."""
    scale = float(resolution) / min(height, width)
    return (round(width * scale / 64) * 64, round(height * scale / 64) * 64)


def cover(width, height, target_width, target_height):
    """IC-Light gradio_demo.py, resize_and_center_crop. Return integer crop geometry."""
    factor = max(target_width / width, target_height / height)
    rw = round(width * factor)
    rh = round(height * factor)
    return rw, rh, round((rw - target_width) / 2), round((rh - target_height) / 2)


def padded_size(width, height):
    """ECCV2022-RIFE inference_video.py, align at scale 1 without loading a network."""
    return ((width + 31) // 32 * 32, (height + 31) // 32 * 32)


def layout(width, height, profile, crop=False):
    """Return output dimensions and an internally constructed RGB filter chain."""
    if profile == "motion":
        w, h = motion_size(width, height)
    elif profile == "pose":
        w, h = guide_size(width, height)
    elif profile == "interpolation":
        w, h = padded_size(width, height)
    elif profile == "pair":
        w, h = 512, 320
    else:
        require(profile == "source", "profile", "unknown frame profile")
        w, h = width, height
    require(max(w, h) <= 4096, "profile", "target exceeds 4096 pixels")
    require(not crop or profile in {"motion", "pair", "pose"}, "cover", "incompatible profile")
    filters = ["format=rgb24"]
    if profile == "interpolation":
        filters.append(f"pad={w}:{h}:0:0:color=black")
    elif crop:
        rw, rh, left, top = cover(width, height, w, h)
        require(max(rw, rh) <= 8192, "cover", "resized image too large")
        filters.extend([f"scale={rw}:{rh}:flags=lanczos", f"crop={w}:{h}:{left}:{top}"])
    elif (w, h) != (width, height):
        filters.extend([f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos",
                        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black"])
    filters.append("setsar=1")
    return w, h, ",".join(filters)


def grayscale(rgb):
    """Style2Paints V2/server/ai.py ToGray port to packed RGB, round to nearest byte."""
    require(len(rgb) % 3 == 0, "grayscale", "incomplete RGB pixel")
    pixels = iter(rgb)
    return bytes((30*r + 59*g + 11*b + 50) // 100 for r, g, b in zip(pixels, pixels, pixels))


def clamp_highlights(original, sharpened, w, h):
    """Anime4K Clamp Highlights MIT shader adapted to equal-size CPU buffers.

    Apply the two 5-tap max passes to the *original* luma. Only remove
    sharpening overshoot. Edge samples are clamped to the frame.
    """
    require(w > 0 and h > 0 and len(original) == len(sharpened) == w*h*3,
            "highlight clamp", "RGB buffer dimensions differ")
    pixels = iter(original)
    luma = [299*r + 587*g + 114*b for r, g, b in zip(pixels, pixels, pixels)]
    for i in range(0, w*h, w):
        line = luma[i:i+w]
        luma[i:i+w] = [max(line[max(0, x-2):x+3]) for x in range(w)]
    output = bytearray(sharpened)
    for i in range(0, w*h, w):
        rows = [luma[j:j+w] for j in range(max(0, i-2*w), min(w*h, i+3*w), w)]
        for x, samples in enumerate(zip(*rows)):
            at = 3*(i+x)
            r, g, b = sharpened[at:at+3]
            diff = 299*r + 587*g + 114*b - max(samples)
            if diff > 0:
                delta = (diff + 500) // 1000
                output[at] = max(0, r-delta)
                output[at+1] = max(0, g-delta)
                output[at+2] = max(0, b-delta)
    return bytes(output)
