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


def rasterize(folder, fps, width, height):
    """Decode one second per process. Preserve exact sample order across boundaries."""
    from concurrent.futures import ThreadPoolExecutor
    import os

    def decode(i):
        name = f"strip-{i:02d}.yuv"
        run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", "-threads", "1",
             "-framerate", str(fps), "-start_number", str(i*fps), "-i", "frame-%06d.svg",
             "-frames:v", str(fps), "-threads", "1", "-pix_fmt", "yuv420p", "-f",
             "rawvideo", name], folder)
        require((folder/name).stat().st_size == width*height*fps*3//2,
                "raster", "incomplete second")
        return name
    with ThreadPoolExecutor(max_workers=min(os.cpu_count() or 1, 7)) as pool:
        return list(pool.map(decode, range(10)))


def hybrid_preview(folder, doc):
    strips = rasterize(folder, doc["fps"], doc["width"], doc["height"])
    run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", "-f", "rawvideo",
         "-video_size", f'{doc["width"]}x{doc["height"]}', "-framerate", str(doc["fps"]),
         "-pixel_format", "yuv420p", "-i", "concat:"+"|".join(strips),
         "-i", "audio.wav", "-map", "0:v", "-map", "1:a", "-c:a", "aac",
         "-b:a", "384k", "-movie_timescale", str(RATE), "-c:v", "libx264",
         "-pix_fmt", "yuv420p", "-crf", "15", "-movflags", "+faststart", "preview.mp4"],
        folder)
    inspect(folder, doc)
    for name in strips:
        (folder/name).unlink()


def compare_frames(folder, doc, *, png=False):
    """Compare the local preview with the verified source sequence in presentation order."""
    prefix = ["ffmpeg", "-v", "error", "-nostdin", "-xerror"]
    stamps = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                             "-show_entries", "frame=best_effort_timestamp_time", "-of", "json",
                             "preview.mp4"], folder)).get("frames", [])
    require(len(stamps) == doc["frames"], "preview", "incomplete presentation timeline")
    for i, item in enumerate(stamps):
        time = Fraction(item.get("best_effort_timestamp_time", "-1"))
        require(abs(time-Fraction(i, doc["fps"])) <= Fraction(1, 1000000),
                f"frame {i}", "incorrect presentation time")
    raw = run(prefix+["-i", "preview.mp4", "-an", "-f", "framehash", "-"], folder)
    frames = [line.split(",")[-1].strip() for line in raw.splitlines() if not line.startswith("#")]
    require(len(frames) == len(set(frames)) == doc["frames"], "preview", "missing or repeated frame")
    report = run(prefix+["-framerate", str(doc["fps"]), "-i",
                         "frame-%06d.png" if png else "frame-%06d.svg",
                         "-i", "preview.mp4", "-lavfi",
                         "[0:v]format=yuv420p[ref];[ref][1:v]ssim=stats_file=-:shortest=1",
                         "-an", "-f", "null", "-"], folder)
    values = []
    for line in report.splitlines():
        fields = dict(p.split(":", 1) for p in line.split() if ":" in p)
        require(fields.get("n") == str(len(values)+1), "preview", "bad comparison order")
        value = float(fields.get("All", "nan"))
        require(.95 <= value <= 1, f"frame {len(values)}", "low export similarity")
        values.append(value)
    require(len(values) == doc["frames"], "preview", "incomplete comparison")
    return dict(decoded_distinct=len(frames), min_ssim=min(values),
                lowest_frame=values.index(min(values)), mean_ssim=round(sum(values)/len(values), 7))
