"""Timeline, stage, media and transaction checks for the hybrid chase."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from stink_studio import hybrid, encoding
from stink_studio.project import read_json

EXAMPLE = Path(__file__).resolve().parents[1]/"examples"/"rooftop-chase.hybrid.json"


class HybridTests(unittest.TestCase):
    def setUp(self):
        self.doc = read_json(EXAMPLE)

    def test_action_and_contact(self):
        stage, rows, _ = hybrid.build(self.doc)
        self.assertEqual([r["tick"] for r in rows], list(range(600)))
        self.assertTrue(rows[95]["planted"] and rows[146]["planted"])
        self.assertFalse(any(r["planted"] for r in rows[96:146]))
        self.assertEqual(sum(r["perch"] for r in rows), 118)
        for i, s in enumerate(stage.states):
            if 262 <= i <= 326:
                self.assertAlmostEqual(s["bug"], s["nose"])
            if 395 <= i <= 447:
                self.assertAlmostEqual(s["bug"], s["arms"][1]["tip"])
            self.assertLess(rows[i]["rotation"], 20)
            self.assertEqual(rows[i]["stretch"], 0)
            self.assertEqual(rows[i]["drift"], 0)

    def test_audio_clock(self):
        _, _, cues = hybrid.build(self.doc)
        self.assertEqual(cues["samples"], 480000)
        for e in cues["events"]:
            self.assertEqual(e["at"]*800, e["sample"])
        for voice, expected in [("step", [10, 25, 40, 55, 70, 85, 146, 161, 176, 191]),
                                ("touch", [262, 395]), ("sneeze", [326]),
                                ("lift", [447, 536, 551]), ("burst", [531])]:
            self.assertEqual([e["at"] for e in cues["events"] if e["sound"] == voice], expected)
        self.assertEqual([p[0] for p in cues["motions"][0]], list(range(0, 480000, 800)))

    def test_random_access(self):
        stage, _, _ = hybrid.build(self.doc)
        other, _, _ = hybrid.build(dict(self.doc, seed=3))
        repeat, _, _ = hybrid.build(self.doc)
        for i in (599, 145, 0, 326, 395, 534):
            data = stage.frame(i)
            self.assertEqual(ElementTree.fromstring(data).get("width"), "1920")
            self.assertEqual(data, repeat.frame(i))
            self.assertNotEqual(data, other.frame(i))

    def test_scene_controls(self):
        low, _, _ = hybrid.build(dict(self.doc, stride=6, jump=125, wind=0, swarm=24))
        high, _, _ = hybrid.build(dict(self.doc, stride=8.4, jump=167, wind=2, swarm=220))
        self.assertLess(low.edges[1], high.edges[1])
        self.assertGreater(low.states[120]["hip"].imag, high.states[120]["hip"].imag)

    def test_bad_input(self):
        for fields in ({"exec": "x"}, {"frames": 601}, {"fps": 24}, {"jump": True},
                       {"width": 1280}, {"camera": []}, {"look": [[0, 1], [0, 5]]},
                       {"seed": -1}, {"wind": 3}, {"swarm": 221}, {"audio": None}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                hybrid.build(dict(self.doc, **fields))
        self.doc["audio"]["events"][0]["at"] = 600
        with self.assertRaises(ValueError):
            hybrid.build(self.doc)

    def test_invalid_motion(self):
        for i, key, shift, reason in [(10, "t", 1, "clock"), (122, "camera", 44, "camera"),
                                      (263, "bug", .1j, "perch"), (437, "bug", -.1, "perch")]:
            stage, _, _ = hybrid.build(self.doc)
            stage.states[i][key] += shift
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, reason):
                hybrid.audit(stage.states, stage.edges)

    def test_sliding_foot_and_stretch(self):
        stage, _, _ = hybrid.build(self.doc)
        leg = next(l for l in stage.states[147]["legs"] if l["contact"])
        for k in ("root", "knee", "ankle"):
            leg[k] += .5
        with self.assertRaisesRegex(ValueError, "foot sliding"):
            hybrid.audit(stage.states, stage.edges)
        stage.states[140]["arms"][0]["wrist"] += 120
        with self.assertRaisesRegex(ValueError, "segment length"):
            hybrid.audit(stage.states, stage.edges)

    def test_stage_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/"take"
            with patch.object(hybrid.Rooftop, "frame", side_effect=[b"a", b"b", OSError()]):
                with self.assertRaises(OSError):
                    hybrid.render(self.doc, dest)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            dest.mkdir()
            with self.assertRaisesRegex(ValueError, "exists"):
                hybrid.render(self.doc, dest)

    def test_manifest_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
                hybrid.Rooftop, "frame", side_effect=lambda t: str(t).encode()
        ), patch.object(hybrid, "mix", return_value=b"fixture"):
            path = Path(tmp)/"take"
            result = hybrid.render(self.doc, path)
            self.assertEqual(result, hybrid.verify(self.doc, path))
            with self.assertRaisesRegex(ValueError, "expected preview"):
                hybrid.verify(self.doc, path, compare=True)
            for f in (hybrid.filename(599), "audio.wav", "motion.json", "cues.json", "manifest.json"):
                before = (path/f).read_bytes()
                (path/f).write_bytes(before+b"!")
                with self.subTest(f=f), self.assertRaises(ValueError):
                    hybrid.verify(self.doc, path)
                (path/f).write_bytes(before)
            (path/"unexpected").touch()
            with self.assertRaisesRegex(ValueError, "invalid output"):
                hybrid.verify(self.doc, path)

    def test_bad_decoded_video(self):
        doc = dict(frames=2, fps=60)
        good = "n:1 All:0.995\nn:2 All:0.991"
        for t, hashes, report, reason in [
                (.03, "a\nb", good, "presentation time"),
                (.016667, "a\na", good, "repeated"),
                (.016667, "a\nb", "n:1 All:0.75", "similarity"),
                (.016667, "a\nb", "n:1 All:0.999", "incomplete comparison")]:
            times = json.dumps(dict(frames=[dict(best_effort_timestamp_time=str(x)) for x in (0, t)]))
            with patch.object(encoding, "run", side_effect=[times, hashes, report]):
                with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                    encoding.compare_frames(Path("."), doc)
