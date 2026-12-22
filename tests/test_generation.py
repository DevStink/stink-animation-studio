import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zlib

from stink_studio import encoding, film, generation
from stink_studio.project import read_json

EX = Path(__file__).resolve().parents[1] / "examples"


def clip():
    return dict(format="stink/film/1", width=48, height=48, fps=24, shots=[
        dict(rows=1, columns=2, inset=1, exposures=[[0, 2], [1, 3], [0, 1]])])


def sheet(reverse=False):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data)))
    line = b"\x00\x00\xff"*48 + b"\x00\xff\x00"*48
    if reverse:
        line = line[144:] + line[:144]
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 96, 48, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress((b"\0"+line)*48)) + chunk(b"IEND", b""))


class Generation(unittest.TestCase):
    def setUp(self):
        self.job = read_json(EX / "chase.generation.json")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)

    def test_contract(self):
        for path in EX.glob("*.generation.json"):
            request = read_json(path)
            self.assertEqual(len(film.program(request)), request["frames"])
        for mode in ("text", "image", "endpoints"):
            self.assertEqual(film.program(dict(self.job, mode=mode)), [(0, i) for i in range(81)])
        for fields in (dict(frames=80), dict(steps=0), dict(width=833), dict(seed=True),
                       dict(prompt=" "), dict(prompt="a\nb"), dict(mode="auto"),
                       dict(weights="remote"), dict(offload=True), dict(guidance=float("nan"))):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                film.program(dict(self.job, **fields))

    def test_keyframe_order_and_count(self):
        a, b = self.path/"a", self.path/"b"
        a.write_bytes(sheet())
        b.write_bytes(sheet(True))
        for mode, expected in (("text", (None, None)), ("image", (a, None)), ("endpoints", (a, b))):
            for pair in [(None, None), (a, None), (None, b), (a, b)]:
                if pair == expected:
                    data = generation.inputs(mode, *pair)
                    self.assertEqual(list(data.values()), [x.read_bytes() for x in pair if x])
                else:
                    with self.assertRaises(ValueError):
                        generation.inputs(mode, *pair)

    def test_snapshot_validation(self):
        # File layout fixtures only. Never passed to a model loader.
        for part in ("vae", "transformer", "image_encoder", "text_encoder"):
            (self.path/part).mkdir()
            (self.path/part/"a.safetensors").write_bytes(b"layout fixture")
        index = self.path/"model_index.json"
        index.write_text(json.dumps(dict(_class_name="WanImageToVideoPipeline")))
        config = self.path/"transformer"/"config.json"
        config.write_text(json.dumps(dict(in_channels=36, pos_embed_seq_len=514)))
        first = generation.checkpoint(self.path, "endpoints")
        for wrong in ("image", "text"):
            with self.assertRaises(ValueError):
                generation.checkpoint(self.path, wrong)
        (self.path/"vae"/"a.safetensors").write_bytes(b"changed weights")
        self.assertNotEqual(first, generation.checkpoint(self.path, "endpoints"))
        config.write_text(json.dumps(dict(in_channels=36)))
        generation.checkpoint(self.path, "image")
        with self.assertRaises(ValueError):
            generation.checkpoint(self.path, "endpoints")
        index.write_text(json.dumps(dict(_class_name="WanPipeline")))
        config.write_text(json.dumps(dict(in_channels=16)))
        generation.checkpoint(self.path, "text")
        (self.path/"module.py").touch()
        with self.assertRaises(ValueError):
            generation.checkpoint(self.path, "text")

    def test_no_device_no_substitute(self):
        with patch.object(generation, "runtime", return_value=dict(packages={}, bfloat16=False)):
            with self.assertRaisesRegex(ValueError, "CUDA"):
                generation.infer(self.job, self.path)

    def test_example_timing(self):
        doc = read_json(EX/"rooftop-chase.film.json")
        timeline = film.program(doc)
        self.assertEqual((len(timeline), len(set(timeline))), (192, 89))
        cuts = [timeline.index(next(k for k in timeline if k[0] == i)) for i in range(6)]
        self.assertEqual(cuts, [0, 27, 51, 88, 121, 153])
        score = film.score(doc, len(timeline))
        self.assertEqual(score["samples"], 384000)
        self.assertEqual([(timeline[c["at"]], c["sample"]) for c in score["events"]
                          if c["sound"] == "touch"], [((2, 9), 142000), ((4, 5), 260000), ((5, 11), 350000)])

    def test_sheet_and_timing_limits(self):
        doc = clip()
        shot = doc["shots"][0]
        self.assertEqual(film.cell_rect((97, 48), shot, 1), (47, 46, 49, 1))
        for changes in (dict(columns=0), dict(exposures=[[0, 0]]), dict(exposures=[[1, 1]]),
                        dict(exposures=[[0, 1], [2, 2]]), dict(exposures=[[0, 1], [1, 73]]),
                        dict(path="file"), dict(exposures=[[True, 1], [0, 1]])):
            with self.assertRaises(ValueError):
                film.program(dict(doc, shots=[dict(shot, **changes)]))
        p = self.path/"fake.png"
        for data in (b"junk", sheet()[:16]+struct.pack(">I", 999999)+sheet()[20:]):
            p.write_bytes(data)
            with self.assertRaises(ValueError):
                film.decode_sheet(p)

    def test_cue_must_fit(self):
        for change in (dict(at=6), dict(sound="file"), dict(pan=2), dict(path="a")):
            cue = dict(at=5, sound="step", gain=.1, pan=0)
            cue.update(change)
            with self.assertRaises(ValueError):
                film.score(dict(soundtrack=dict(seed=1, level=1, space=.1, events=[cue])), 6)

    def test_rollback(self):
        with patch("shutil.which", return_value="ffmpeg"), \
                patch.object(generation, "infer", side_effect=RuntimeError("interrupted")):
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                film.render(self.job, self.path/"broken", weights=self.path)
            self.assertFalse(list(self.path.iterdir()))
            with self.assertRaises(ValueError):
                film.render(clip(), self.path/"broken", weights=self.path)
            with self.assertRaises(ValueError):
                film.render(self.job, self.path/"broken", sheets=[self.path])

    def test_real_exposure_and_replay(self):
        env = encoding.doctor()
        if not all(env[k] for k in ("ffmpeg", "ffprobe", "aac_encoder", "h264_encoder")):
            self.skipTest("requires local media tools")
        p = self.path/"sheet.png"
        p.write_bytes(sheet())
        doc = clip()
        doc["soundtrack"] = dict(seed=3, level=2, space=.25, events=[
            dict(at=i, sound=name, pan=0, gain=.04)
            for i, name in enumerate(("step", "rush", "sneeze", "burst"))])
        dest = self.path/"film"
        self.assertEqual(film.render(doc, dest, sheets=[p])["distinct"], 2)
        self.assertEqual(film.verify(doc, dest, [p])["verified"], 6)
        with self.assertRaises(ValueError):
            film.render(doc, dest, sheets=[p])
        p.write_bytes(sheet(True))
        with self.assertRaisesRegex(ValueError, "sheet changed"):
            film.verify(doc, dest, [p])
        manifest = dest/"manifest.json"
        original = read_json(manifest)
        manifest.write_text(json.dumps(dict(original, source={})))
        with self.assertRaises(ValueError):
            film.verify(doc, dest)
        manifest.write_text(json.dumps(original))
        for name in ("preview.mp4", "audio.wav", "frame-000002.png"):
            path = dest/name
            data = path.read_bytes()
            path.write_bytes(data+b"changed")
            with self.assertRaises(ValueError):
                film.verify(doc, dest)
            path.write_bytes(data)
