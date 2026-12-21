"""Optional process boundary for a locally installed encoder and stream inspector."""
import json
import shutil
import subprocess
from fractions import Fraction
from .project import require


def run(args, cwd=None):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                            stdin=subprocess.DEVNULL, timeout=600)
    require(result.returncode == 0, "media", result.stderr[-900:] or "external tool failed")
    return result.stdout


def doctor():
    encoder = shutil.which("ffmpeg")
    probe = shutil.which("ffprobe")
    return {"vector_sequence": True, "ffmpeg": bool(encoder), "ffprobe": bool(probe),
            "svg_decoder": bool(encoder and "librsvg" in run([encoder, "-decoders"])),
            "h264_encoder": bool(encoder and "libx264 " in run([encoder, "-encoders"]))}


def inspect(folder, doc):
    output = run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-count_frames",
                  "-show_entries", "stream=codec_name,width,height,avg_frame_rate,nb_read_frames",
                  "-of", "json", "preview.mp4"], folder)
    streams = json.loads(output).get("streams", [])
    require(len(streams) == 1, "preview", "expected one silent video stream")
    stream = streams[0]
    require(stream.get("codec_name") == "h264"
            and stream.get("width") == doc["width"] and stream.get("height") == doc["height"]
            and stream.get("nb_read_frames") == str(doc["frames"])
            and Fraction(stream.get("avg_frame_rate", "0")) == doc["fps"],
            "preview", "decoded stream does not match the project")


def encode(folder, doc):
    run([shutil.which("ffmpeg") or "ffmpeg", "-nostdin", "-hide_banner", "-v", "error",
         "-xerror", "-n", "-f", "image2", "-framerate", str(doc["fps"]),
         "-start_number", "0", "-i", "frame-%06d.svg", "-an", "-c:v", "libx264",
         "-pix_fmt", "yuv420p", "-crf", "17", "-movflags", "+faststart", "preview.mp4"],
        folder)
    inspect(folder, doc)
