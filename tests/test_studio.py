import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from stink_studio import encoding, pipeline
from stink_studio.catalog import inventory
from stink_studio.cli import main
from stink_studio.composition import Composition
from stink_studio.project import load, validate, MAX_BYTES
from stink_studio.timeline import plan, pose

ROOT = Path(__file__).resolve().parents[1]
START = ROOT / "stink_studio" / "starter.json"


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.doc = load(START)

    def test_plan(self):
        self.assertEqual(plan(self.doc)["seconds"], 2)
        self.assertEqual(plan(self.doc)["layers"], ["ground", "shadow", "ball"])

    def test_ranges_and_types(self):
        for field, value in (("fps", True), ("fps", 0), ("frames", 1.5), ("frames", 18001),
                             ("width", 4097), ("height", 33), ("format", "future"),
                             ("layers", []), ("background", "url(file:///tmp/test)"),
                             ("name", "line\nbreak"), ("run", "no")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate({**self.doc, field: value})

    def test_layers_unique(self):
        self.doc["layers"].append(self.doc["layers"][0])
        with self.assertRaisesRegex(ValueError, "unique"):
            validate(self.doc)

    def test_timing(self):
        for keys in ([1], [0, 41, 40], [0, 0], [0, 61], [-1], [0, 2.5]):
            self.doc["layers"][0]["keys"] = [{"at": n} for n in keys]
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                validate(self.doc)

    def test_invalid_channels(self):
        for name, value in (("x", float("nan")), ("angle", float("inf")), ("ease", "auto"),
                            ("scale", 0), ("opacity", 2), ("script", "x")):
            self.doc["layers"][0]["keys"] = [{"at": 0, name: value}]
            with self.subTest(channel=name), self.assertRaises(ValueError):
                validate(self.doc)

    def test_vector_grammar(self):
        for d in ("M 2 3 L 4", 'M 0 1" onload="bad', "M 1 1 Z ", "m 1 2", "M 1 1 H 2"):
            self.doc["layers"][0]["shapes"][0]["d"] = d
            with self.subTest(d=d), self.assertRaises(ValueError):
                validate(self.doc)

    def test_escaping(self):
        self.doc["name"] = "<title/> &"
        self.doc["layers"][0]["shapes"].append(dict(
            kind="label", x=0, y=0, text="<script>&", size=13, fill="#FFFFFF"))
        frame = Composition(validate(self.doc)).frame(0)
        ElementTree.fromstring(frame)
        self.assertNotIn(b"<script>", frame)
        self.assertIn(b"&lt;script&gt;", frame)

    def test_sample_curve(self):
        for curve, x in (("linear", 2), ("smooth", 1.25), ("hold", 0)):
            keys = [{"at": 0, "ease": curve}, {"at": 4, "x": 8}]
            self.assertEqual(pose(keys, 1)["x"], x)
            self.assertEqual(pose(keys, 4)["x"], 8)
            self.assertEqual(pose(keys, 12)["x"], 8)

    def test_frame_bounds(self):
        for index in (-1, 60):
            with self.assertRaises(ValueError):
                Composition(self.doc).frame(index)

    def test_example(self):
        doc = load(ROOT / "examples" / "night-shift.json")
        scene = Composition(doc)
        self.assertEqual(plan(doc)["seconds"], 4)
        self.assertEqual(len({scene.frame(i) for i in range(120)}), 120)

    def test_inventory(self):
        rows = inventory()
        self.assertEqual(len(rows), 20)
        self.assertEqual({r["capability"] for r in rows if r["state"] == "hold"},
                         {"coloring", "expression", "motion_generation", "relighting", "sound_effects"})
        notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text("utf-8")
        for row in rows:
            self.assertIn(row["license_url"], notices)
            self.assertIn(f"https://github.com/{row['source']}/blob/{row['revision']}/{row['code_path']}", notices)
            self.assertRegex(row["license_url"], r"/blob/[^/]+/LICENSE(?:\.txt)?$")
        self.assertEqual(len({row["license_url"] for row in rows}), len(rows))


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.target = self.root / "result"
        self.doc = load(START)

    def cli(self, *args, code=0):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(a) for a in args]), code)
        if code == 0:
            return json.loads(stream.getvalue())

    def test_end_to_end(self):
        p = self.root / "new project.json"
        self.cli("init", p)
        self.assertTrue(self.cli("validate", p)["valid"])
        self.assertEqual(self.cli("plan", p)["frames"], 60)
        self.cli("render", p, self.target)
        self.assertEqual(self.cli("verify", p, self.target)["verified"], 60)
        self.assertEqual(len(self.cli("licenses")), 20)
        self.assertTrue(self.cli("doctor")["vector_sequence"])

    def test_duplicate_key_and_size(self):
        p = self.root / "bad.json"
        p.write_text('{"fps":24,"fps":30}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            load(p)
        p.write_bytes(b" " * (MAX_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "2 MB"):
            load(p)

    def test_no_overwrite(self):
        p = self.root / "existing"
        p.write_bytes(b"previous")
        self.cli("init", p, code=1)
        self.cli("render", START, p, code=1)
        self.assertEqual(p.read_bytes(), b"previous")

    def test_failed_encoding_cleanup(self):
        with patch.object(encoding, "doctor", return_value={"engine": True}), \
                patch.object(encoding, "encode", side_effect=OSError("failed")):
            self.cli("render", START, self.target, "--mp4", code=1)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_missing_external_tools(self):
        with patch.object(encoding.shutil, "which", return_value=None):
            self.assertFalse(encoding.doctor()["ffmpeg"])
            self.cli("render", START, self.target, "--mp4", code=1)
            self.cli("render", START, self.target)
            self.cli("verify", START, self.target)

    def test_frame_corruption(self):
        pipeline.render(self.doc, self.target)
        p = self.target / pipeline.filename(25)
        p.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "000025"):
            pipeline.verify(self.doc, self.target)
        p.unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            pipeline.verify(self.doc, self.target)

    def test_manifest_and_extra_files(self):
        pipeline.render(self.doc, self.target)
        p = self.target / "extra"
        p.touch()
        with self.assertRaisesRegex(ValueError, "unexpected"):
            pipeline.verify(self.doc, self.target)
        p.unlink()
        (self.target / "manifest.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "manifest"):
            pipeline.verify(self.doc, self.target)

    def test_symlink(self):
        pipeline.render(self.doc, self.target)
        p = self.target / pipeline.filename(3)
        p.unlink()
        try:
            p.symlink_to(START)
        except OSError:
            self.skipTest("system does not allow symlinks")
        with self.assertRaisesRegex(ValueError, "type"):
            pipeline.verify(self.doc, self.target)

    def test_deterministic(self):
        pipeline.render(self.doc, self.target)
        alt = self.root / "another"
        pipeline.render(self.doc, alt)
        self.assertEqual((self.target / "manifest.json").read_bytes(),
                         (alt / "manifest.json").read_bytes())

    def test_mp4(self):
        if not all(encoding.doctor().values()):
            self.skipTest("optional video tools unavailable")
        pipeline.render(self.doc, self.target, True)
        self.assertTrue(pipeline.verify(self.doc, self.target)["preview_checked"])
        video = self.target / "preview.mp4"
        video.write_bytes(video.read_bytes()[:-20])
        with self.assertRaisesRegex(ValueError, "manifest"):
            pipeline.verify(self.doc, self.target)
