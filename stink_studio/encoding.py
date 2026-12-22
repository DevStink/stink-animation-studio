"""Optional process boundary for a locally installed encoder and stream inspector."""
import json
import shutil
import subprocess
from fractions import Fraction
from .audio import RATE, sample_at
from .project import require


def run(args, cwd=None):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                            stdin=subprocess.DEVNULL, timeout=600)
    require(result.returncode == 0, "media", result.stderr[-900:] or "external tool failed")
    return result.stdout


def doctor():
    encoder = shutil.which("ffmpeg")
    probe = shutil.which("ffprobe")
    codecs = run([encoder, "-encoders"]) if encoder else ""
    return {"vector_sequence": True, "ffmpeg": bool(encoder), "ffprobe": bool(probe),
            "svg_decoder": bool(encoder and "librsvg" in run([encoder, "-decoders"])),
            "h264_encoder": "libx264 " in codecs, "aac_encoder": " aac " in codecs}


def inspect(folder, doc):
    output = run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-count_frames",
                  "-show_entries", "stream=codec_name,width,height,avg_frame_rate,nb_read_frames,"
                  "channels,sample_rate,start_time,duration,time_base,duration_ts",
                  "-of", "json", "preview.mp4"], folder)
    streams = json.loads(output).get("streams", [])
    sound = "audio" in doc
    require(len(streams) == 1+int(sound), "preview", "unexpected stream count")
    if sound:
        track = streams[1]
        samples = sample_at(doc["frames"], doc["fps"])
        require(track.get("codec_name") == "aac" and track.get("channels") == 2
                and track.get("sample_rate") == str(RATE)
                and Fraction(track.get("start_time", "-1")) == 0
                and Fraction(streams[0].get("start_time", "-1")) == 0
                and Fraction(track.get("time_base", "0"))*track.get("duration_ts", 0)*RATE == samples,
                "preview", "audio format, clock or duration mismatch")
    stream = streams[0]
    require(stream.get("codec_name") == "h264"
            and stream.get("width") == doc["width"] and stream.get("height") == doc["height"]
            and stream.get("nb_read_frames") == str(doc["frames"])
            and Fraction(stream.get("avg_frame_rate", "0")) == doc["fps"],
            "preview", "decoded stream does not match the project")


def encode(folder, doc):
    audio = (["-i", "audio.wav", "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac",
              "-b:a", "384k", "-movie_timescale", str(RATE)] if "audio" in doc else ["-an"])
    run([shutil.which("ffmpeg") or "ffmpeg", "-nostdin", "-hide_banner", "-v", "error",
         "-xerror", "-n", "-f", "image2", "-framerate", str(doc["fps"]),
         "-start_number", "0", "-i", "frame-%06d.svg", *audio, "-c:v", "libx264",
         "-pix_fmt", "yuv420p", "-crf", "17", "-movflags", "+faststart", "preview.mp4"],
        folder)
    inspect(folder, doc)
