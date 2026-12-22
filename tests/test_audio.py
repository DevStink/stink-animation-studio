import json
import math
import tempfile
import unittest
import wave
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from stink_studio import encoding, pipeline
from stink_studio.audio import compile_cues, sample_at
from stink_studio.environment import stage
from stink_studio.motion import compile_motion
from stink_studio.project import read_json, load, validate
from stink_studio.synthesis import mix

EX = Path(__file__).resolve().parents[1] / "examples"
AUDIO = EX / "moonrise.audio.json"


def clip():
    return validate(dict(format="stink/2", name="Cue test", fps=30, frames=9,
                         width=64, height=64, background="#080913",
                         character=dict(id="model", root="actor", poses=[
                             dict(at=0, id="start", angles=dict(actor=0))]),
                         layers=[dict(id="actor", keys=[dict(at=0, x=44), dict(at=8, x=60)],
                                      shapes=[dict(kind="ellipse", cx=0, cy=20, rx=3,
                                                   ry=6, fill="#FFFFFF")])],
                         audio=dict(format="stink/audio/1", seed=3, space=.1, level=1,
                                    score=dict(clock=30, gain=.6, notes=[
                                        dict(at=2, voice="pluck", pitch=70, gain=.8, pan=1)]))))


class Sound(unittest.TestCase):
    def test_absolute_sample_clock(self):
        for rate in (23, 29, 30, 59, 60, 97, 100, 119):
            for tick in range(18001):
                self.assertLessEqual(abs(sample_at(tick, rate)*rate-48000*tick)*2, rate)
        self.assertEqual(sample_at(110, 60), 88000)

    def test_real_contacts_and_drawing_changes_across_rates(self):
        notes = None
        for fps, enter, leave in ((30, 55, 113), (60, 110, 225), (100, 183, 374)):
            base, _ = compile_motion(load(EX / "rooftop-wave.json"),
                                     read_json(EX / "visitor.motion.json"), fps)
            doc = validate(dict(base, audio=read_json(AUDIO)))
            cues = compile_cues(doc)
            self.assertEqual(cues["samples"], 288000)
            self.assertEqual(len(cues["motions"][0]), fps*6)
            layers = {p["id"]: p for p in doc["layers"]}
            for name, layer, drawing in (("wing", "butterfly", "shut"), ("blink", "gaze", "closed")):
                expected = [e["at"] for e in layers[layer]["exposures"] if e["drawing"] == drawing]
                actual = [e for e in cues["events"] if e["sound"] == name]
                self.assertEqual([e["frame"] for e in actual], expected)
                self.assertEqual([e["sample"] for e in actual], [t*48000//fps for t in expected])
            contacts = [e for e in cues["events"] if e["sound"] in ("touch", "lift")]
            self.assertEqual([(e["sound"], e["frame"]) for e in contacts],
                             [("touch", enter), ("lift", leave)])
            self.assertTrue(all(e["pan"] > 0 for e in contacts))
            score = [e for e in cues["events"] if "pitch" in e]
            if notes is not None:
                self.assertEqual(notes, score)
            notes = score
            # A moved pin must invalidate both contact cues, even at the old tick.
            for t in doc["audio"]["triggers"][-2:]:
                t["offset"] = [1000, 1000]
            self.assertFalse(any(e["sound"] in ("touch", "lift")
                                 for e in compile_cues(doc)["events"]))

    def test_motion_gain_and_pan(self):
        d = clip()
        d["audio"]["motions"] = [dict(layer="actor", offset=[0, 0], speed=60, gain=.2)]
        curve = compile_cues(validate(d))["motions"][0]
        self.assertEqual(curve[0][1], 0)
        self.assertAlmostEqual(curve[1][1], .2)
        self.assertGreater(curve[-1][2], curve[1][2])

    def test_loop_edges_are_transitions(self):
        d = clip()
        d["character"]["loop"] = True
        layer = d["layers"][0]
        layer["drawings"] = {"closed": layer["shapes"]}
        layer["exposures"] = [dict(at=t, drawing=v) for t, v in
                              [(0, "closed"), (2, "base"), (5, "closed"), (6, "closed")]]
        d["audio"]["triggers"] = [dict(layer="actor", drawing="closed", sound="blink", gain=.2)]
        self.assertEqual([e["frame"] for e in compile_cues(validate(d))["events"]
                          if e["sound"] == "blink"], [5])

    def test_wave_onset_pan_rate_tail_and_headroom(self):
        d = clip()
        a = d["audio"]
        a.update(space=0, level=8)
        cues = compile_cues(d)
        data = mix(a, cues)
        with wave.open(BytesIO(data)) as f:
            self.assertEqual(f.getparams()[:4], (2, 2, 48000, 14400))
            pcm = memoryview(f.readframes(14400)).cast("h")
            self.assertFalse(any(pcm[:6400]))
            self.assertTrue(any(pcm[6400:6420]))
            self.assertFalse(any(pcm[0::2]))
            self.assertLessEqual(max(map(abs, pcm)), 27600)
        d["character"]["loop"] = True
        self.assertNotEqual(mix(a, compile_cues(d))[44:444], bytes(400))

    def test_repeatability_and_seed(self):
        a = dict(format="stink/audio/1", wind=.2, city=.1, seed=7, space=.1, level=2)
        d = validate(dict(clip(), audio=a))
        cues = compile_cues(d)
        wave1 = mix(a, cues)
        self.assertEqual(wave1, mix(a, cues))
        self.assertNotEqual(wave1, mix(dict(a, seed=8), cues))

    def test_invalid_config(self):
        for key, value in [("seed", True), ("space", math.nan), ("wind", 2),
                           ("score.notes.0.voice", "plugin"), ("score.notes.0.at", 9),
                           ("score.notes.0.pan", -2), ("score.clock", 0),
                           ("score.notes.0.pitch", 101), ("level", -1), ("path", "x.wav")]:
            d = clip()
            *parents, field = key.split(".")
            node = d["audio"]
            for p in parents:
                node = node[int(p) if p.isdecimal() else p]
            node[field] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(d)
        for t in read_json(AUDIO)["triggers"]:
            d = clip()
            d["audio"]["triggers"] = [dict(t, layer="actor")]
            with self.assertRaises(ValueError):
                validate(d)

    def test_atomic_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sound.json"
            a = Path(tmp) / "a.json"
            d = clip()
            cfg = d.pop("audio")
            a.write_text(json.dumps(cfg))
            original = deepcopy(d)
            stage(d, a, path, section="audio")
            self.assertEqual(original, d)
            self.assertEqual(load(path), clip())
            with self.assertRaises(ValueError):
                stage(d, a, path, section="audio")
            with self.assertRaises(ValueError):
                stage(d, AUDIO, Path(tmp)/"invalid", section="audio")
            self.assertFalse((Path(tmp)/"invalid").exists())

    def test_changed_audio_and_missing_cues(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "run"
            d = clip()
            pipeline.render(d, dst)
            self.assertTrue(pipeline.verify(d, dst)["audio_verified"])
            for name in ("audio.wav", "cues.json"):
                path = dst / name
                data = path.read_bytes()
                path.write_bytes(data[:-1])
                with self.assertRaisesRegex(ValueError, "audio differs"):
                    pipeline.verify(d, dst)
                path.unlink()
                with self.assertRaisesRegex(ValueError, "missing"):
                    pipeline.verify(d, dst)
                path.write_bytes(data)

    def test_failed_mix_leaves_no_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(pipeline, "mix", side_effect=ValueError("mix error")):
                with self.assertRaisesRegex(ValueError, "mix error"):
                    pipeline.render(clip(), Path(tmp) / "run")
            self.assertFalse(list(Path(tmp).iterdir()))

    def test_audio_stream_and_fractional_frame_duration(self):
        if not all(encoding.doctor().values()):
            self.skipTest("requires local media tools")
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "run"
            d = validate(dict(clip(), fps=29))
            pipeline.render(d, dst, True)
            self.assertTrue(pipeline.verify(d, dst)["preview_checked"])
            del d["audio"]
            with self.assertRaisesRegex(ValueError, "stream count"):
                encoding.inspect(dst, d)
