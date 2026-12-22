import copy
import hashlib
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts.stage_weights import files, check_blob
from stink_studio import production as prod, direction, fidelity
from stink_studio.project import read_json


class Direction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = [read_json(Path(__file__).parents[1]/"examples"/f"rooftop-chase.{n}.json")
                    for n in prod.NAMES]
        cls.plan = direction.compile_edit(*cls.docs)

    def test_clock(self):
        p = self.plan
        self.assertEqual(prod.summary(p), dict(keys=20, takes=15, generated_budget=615,
                                             timeline=600, events=292, samples=480000))
        self.assertEqual(len(p["controls"]), 600)
        self.assertEqual([r["tick"] for r in p["motion"] if r["cut"]], [0, 96, 147, 371, 468])
        for i, row in enumerate(p["motion"]):
            t = p["takes"][row["take"]]
            self.assertEqual((row["tick"], row["sample"]), (i, 800*i))
            self.assertTrue(t["trim"] <= row["local"] < t["job"]["frames"])
            self.assertEqual(row["local"], i-t["start"]+t["trim"])
        self.assertEqual(len({t["job"]["seed"] for t in p["takes"]}), 15)
        self.assertEqual(len(set(direction.art_list(p))), 42)

    def test_cadence(self):
        for t in self.plan["takes"]:
            progress = [r["progress"] for r in self.plan["motion"] if r["take"] == t["id"]]
            self.assertEqual(sorted(progress), progress)
            self.assertEqual(progress[-1], 1.)
            self.assertTrue(all(0 <= x <= 1 for x in progress))

    def test_cues_follow_performance(self):
        p = self.plan
        self.assertTrue(all(c["sample"] == c["at"]*800 for c in p["cues"]["events"]))
        self.assertIn("same nose", p["takes"][6]["job"]["prompt"])
        self.assertIn("same fingertip", p["takes"][10]["job"]["prompt"])
        self.assertEqual(p["controls"][395]["arms"][1]["tip"], p["controls"][395]["bug"])

    def test_bad_edits(self):
        for shot, index, pair in [(1, 0, [97, 27]), (1, 1, [118, 0]), (1, 1, [117, 35]),
                                  (3, 0, [262, 73]), (5, -1, [595, 191]), (5, 2, [527, 171])]:
            docs = copy.deepcopy(self.docs)
            docs[0]["shots"][shot]["keys"][index] = pair
            with self.subTest(shot=shot, pair=pair), self.assertRaises(ValueError):
                direction.compile_edit(*docs)

    def test_reject_project_runtime_options(self):
        doc = dict(self.docs[0], weights="somewhere")
        with self.assertRaises(ValueError):
            direction.compile_edit(doc, *self.docs[1:])

    def test_reject_missing_and_links(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            with self.assertRaises(ValueError):
                direction.validate_art(self.plan, path)
            for n in direction.art_list(self.plan):
                (path/n).symlink_to("missing")
            with self.assertRaisesRegex(ValueError, "linked"):
                direction.validate_art(self.plan, path)

    def test_stale_pair_or_snapshot(self):
        t = self.plan["takes"][0]
        source = dict(snapshot_sha256="s", image_sha256="a", last_image_sha256="b")
        art = {direction.key(0): "a", direction.key(47): "b"}
        prod.check_pair(t, source, art, "s")
        for k in source:
            with self.assertRaises(ValueError):
                prod.check_pair(t, {**source, k:"other"}, art, "s")

    def test_invalid_take_before_load(self):
        with patch.object(prod.generation, "Session") as load, self.assertRaises(ValueError):
            prod.sample(Path("."), self.plan, {}, Path("."), False, -1)
        load.assert_not_called()

    def test_reuse_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            completed = {0: dict(source=dict(snapshot_sha256="ok"))}
            with patch.object(prod, "records", return_value=completed), \
                    patch.object(prod.generation, "checkpoint", return_value=dict(snapshot_sha256="ok")), \
                    patch.object(prod.generation, "Session") as load:
                self.assertEqual(prod.sample(root, self.plan, {}, root, False, 0)["reused"], 1)
                load.assert_not_called()
                load.return_value.info = dict(snapshot_sha256="different")
                with self.assertRaisesRegex(ValueError, "checkpoint"):
                    prod.sample(root, self.plan, {}, root, False, 1)

    def test_incomplete_batch_no_movie(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                prod.assembly(root, self.plan, {}, root/"film")
            self.assertFalse((root/"film").exists())

    def test_review_cut_and_jump(self):
        flat = bytes(fidelity.STRIDE)
        flash = bytes([255])*fidelity.STRIDE
        p = dict(takes=[dict(first=0, last=7), dict(first=8, last=10, start=8, cut=True)], motion=[dict(take=int(i>=8), progress=i/10, cut=i in (0, 8))
                                                        for i in range(11)])
        p["takes"][0].update(start=0, cut=True)
        data = [flat]*4+[flash]+[flat]*3+[flash]*3
        result = fidelity.investigate(data, p, {0: flat, 7: flat, 8: flat, 10: flat})["frames"]
        self.assertIn("still", result[2]["flags"])
        self.assertIn("jump", result[4]["flags"])
        self.assertIn("flash", result[4]["flags"])
        self.assertIsNone(result[8]["delta"])
        self.assertIn("endpoint", result[10]["flags"])
        with self.assertRaises(ValueError):
            fidelity.investigate(data[:-1], p, {})

    def test_download_inventory(self):
        self.assertEqual(len(files()), 39)
        self.assertEqual(sum(n.endswith(".safetensors") for n in files()), 21)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"part"
            p.write_bytes(b"data")
            e = SimpleNamespace(size=4, lfs=SimpleNamespace(sha256=hashlib.sha256(b"data").hexdigest()))
            self.assertTrue(check_blob(p, e))
            p.write_bytes(b"swap")
            self.assertFalse(check_blob(p, e))
