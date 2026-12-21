import cmath
import io
import json
import math
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree

from stink_studio import pipeline
from stink_studio.cli import main
from stink_studio.composition import Composition
from stink_studio.project import load, validate
from stink_studio.rig import Rig, compose, project_point
from stink_studio.timeline import pose

ROOT = Path(__file__).resolve().parents[1]
WAVE = ROOT / "examples" / "rooftop-wave.json"
V1 = ROOT / "stink_studio" / "starter.json"


def example():
    dot = dict(kind="ellipse", cx=0, cy=0, rx=1, ry=1, fill="#FACCCC")
    return dict(format="stink/2", name="joint", width=80, height=80, fps=24, frames=4,
                background="#191128", character=dict(id="a", root="arm", poses=[
                    dict(id="start", at=0, angles={"hand": -90}, drawings={"hand": "base"})]),
                layers=[
                    dict(id="hand", joint=dict(parent="arm", anchor="end"), pivot=[1, 2],
                         keys=[dict(at=0, angle=-90, opacity=.5)], landmarks={"tip": [4, 2]},
                         shapes=[dot], drawings={"grip": [{**dot, "fill": "#EE0033"}]},
                         exposures=[dict(at=0, drawing="base"), dict(at=2, drawing="grip")]),
                    dict(id="arm", shapes=[dot], pivot=[2, 3], landmarks={"end": [7, 3]},
                         keys=[dict(at=0, x=15, y=20, angle=90, scale=2, opacity=.4)])])


class CharacterTests(unittest.TestCase):
    def test_compose(self):
        rng = random.Random(7)
        for _ in range(500):
            p, q = [[rng.uniform(-4, 4) for _ in range(6)] for _ in range(2)]
            xy = [rng.uniform(-20, 20), rng.uniform(-20, 20)]
            expected = project_point(p, project_point(q, xy))
            self.assertLess(math.dist(project_point(compose(p, q), xy), expected), 1e-10)

    def test_pivot_and_drawing_order(self):
        doc = validate(example())
        part = Rig(doc).sample(0)["hand"]
        self.assertAlmostEqual(part["opacity"], .2)
        self.assertLess(math.dist(part["landmarks"]["tip"], [21, 30]), 1e-10)
        scene = Composition(doc)
        for tick in [0, 1, 2, 3]:
            root = ElementTree.fromstring(scene.frame(tick))
            hand, arm = root[-2:]
            self.assertEqual((hand.get("id"), arm.get("id")), ("hand", "arm"))
            self.assertEqual(hand[0].get("fill"), "#FACCCC" if tick < 2 else "#EE0033")
            matrix = list(map(float, hand.get("transform")[7:-1].split()))
            self.assertLess(math.dist(project_point(matrix, [1, 2]), [15, 30]), 1e-10)

    def test_invalid_skeleton(self):
        for change in [
            dict(joint={"parent": "missing", "anchor": "tip"}),
            dict(joint={"parent": "hand", "anchor": "tip"}),
            dict(joint={"parent": "arm", "anchor": "missing"}),
            dict(keys=[{"at": 0, "x": 0}]), dict(pivot=[True, 1]), dict(pivot=[0]),
            dict(landmarks={"t": [float("nan"), 0]}), dict(limits=[0, 30]),
            dict(limits=[30, -30]), dict(max_step=-1),
            dict(exposures=[{"at": 0, "drawing": "abc"}]),
            dict(exposures=[{"at": 1, "drawing": "grip"}]),
            dict(exposures=[{"at": 0, "drawing": "grip"}]*2),
            dict(drawings={"base": []}), dict(drawings={"grip": [{"kind": "href"}]}),
        ]:
            doc = example()
            doc["layers"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(doc)

    def test_unknown_profile_references(self):
        for field, value in [
            ("root", "hand"), ("root", []), ("loop", 1),
            ("poses", [dict(at=1, id="x")]),
            ("poses", [dict(at=1, id="x", angles={"foot": 20})]),
            ("poses", [dict(at=1, id="x", drawings={"hand": "other"})]),
            ("clearances", [dict(a="arm.foo", b="hand.tip", min=3)]),
            ("clearances", [dict(a="hand.tip", b="hand.tip", min=0)]),
        ]:
            doc = example()
            doc["character"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(doc)

    def test_disconnected_chain_and_cycle(self):
        doc = example()
        child = deepcopy(doc["layers"][0])
        child["id"] = "finger"
        doc["layers"].append(child)
        doc["layers"][0]["joint"] = dict(parent="finger", anchor="tip")
        child["joint"] = dict(parent="hand", anchor="tip")
        with self.assertRaisesRegex(ValueError, "cyclic"):
            validate(doc)
        del child["joint"]
        with self.assertRaisesRegex(ValueError, "outside character"):
            validate(doc)

    def test_clearance_and_motion_over_loop(self):
        doc = example()
        doc["character"]["clearances"] = [dict(a="arm.end", b="hand.tip", min=6.1)]
        with self.assertRaisesRegex(ValueError, "clearance"):
            Rig(validate(doc)).audit()
        doc["character"]["clearances"][0]["min"] = 6
        arm = doc["layers"][1]
        arm["keys"].append({**arm["keys"][0], "at": 3, "x": 18})
        arm["max_step"] = 1
        Rig(validate(doc)).audit()
        doc["character"]["loop"] = True
        with self.assertRaisesRegex(ValueError, "arm at 0"):
            Rig(validate(doc)).audit()

    def test_reference_failure_before_publish(self):
        for field, value in [("angles", 20), ("drawings", "grip")]:
            doc = example()
            doc["character"]["poses"][0][field]["hand"] = value
            with tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp) / "bad"
                with self.assertRaisesRegex(ValueError, "start at 0"):
                    pipeline.render(validate(doc), dest)
                self.assertFalse(dest.exists())

    def test_master(self):
        doc = example()
        master = Rig(validate(deepcopy(doc)))
        doc["layers"][1]["keys"][0]["angle"] = 42
        doc["layers"][0]["exposures"][-1]["at"] = 3
        Rig(validate(doc)).compare(master)
        for field, value in [("pivot", [4, 5]), ("landmarks", {"tip": [2, 3]}),
                             ("limits", [-100, 10])]:
            altered = deepcopy(doc)
            altered["layers"][0][field] = value
            with self.assertRaisesRegex(ValueError, "master"):
                Rig(validate(altered)).compare(master)
        doc["layers"][0]["drawings"]["grip"][0]["fill"] = "#ABCDEF"
        with self.assertRaisesRegex(ValueError, "hand.drawings"):
            Rig(validate(doc)).compare(master)

    def test_v1_legacy_manifest(self):
        doc = load(V1)
        with self.assertRaises(ValueError):
            Rig(doc)
        with self.assertRaises(ValueError):
            validate({**doc, "character": example()["character"]})
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "run"
            pipeline.render(doc, dest)
            manifest = dest / "manifest.json"
            data = json.loads(manifest.read_bytes())
            data["studio"] = "0.1.0"
            manifest.write_bytes(pipeline.packed(data) + b"\n")
            self.assertEqual(pipeline.verify(doc, dest)["verified"], 60)
            data["studio"] = "unknown"
            manifest.write_bytes(pipeline.packed(data) + b"\n")
            with self.assertRaisesRegex(ValueError, "manifest"):
                pipeline.verify(doc, dest)

    def test_wave_across_every_frame(self):
        doc = load(WAVE)
        rig = Rig(doc)
        result = rig.audit()
        self.assertEqual((result["frames"], result["joints"], result["poses"]), (180, 25, 5))
        self.assertLess(result["max_gap"], 1e-6)
        self.assertGreater(result["closest"]["head.cheek / thumb1.tip"]["pixels"], 39)
        tips = ["thumb1", "index2", "middle2", "ring2", "little2"]
        for tick in range(doc["frames"]):
            world = rig.sample(tick)
            for finger in tips:
                x, y = world[finger]["landmarks"]["tip"]
                self.assertTrue(16 < x < doc["width"]-16 and 16 < y < doc["height"]-16)
            palm = world["palm"]["matrix"]
            def lateral(name):
                x, y = world[name]["landmarks"]["tip"]
                return x*palm[0] + y*palm[1]
            self.assertEqual(sorted(tips, key=lateral), tips, tick)

    def test_retimed_master_600(self):
        doc = load(WAVE)
        master = Rig(deepcopy(doc))
        old_length = doc["frames"]
        doc["frames"] = 600
        tracks = [doc["character"]["poses"]]
        for layer in doc["layers"]:
            tracks.extend([layer["keys"], layer.get("exposures", [])])
        for track in tracks:
            for key in track:
                key["at"] = round(key["at"] * 600 / old_length)
        shot = Rig(validate(doc))
        shot.compare(master)
        report = shot.audit()
        self.assertEqual(report["frames"], 600)
        self.assertLess(report["max_gap"], 1e-6)
        self.assertGreater(report["closest"]["head.cheek / thumb1.tip"]["pixels"], 39)

    def test_rendered_landmarks(self):
        # Rebuild each local transform as a complex rotation, independently of
        # the rig matrices. Use the timeline's six-decimal interpolation rule.
        doc = load(WAVE)
        scene = Composition(doc)
        layers = {layer["id"]: layer for layer in doc["layers"]}

        def world(name, point):
            part = layers[name]
            key = pose(part["keys"], tick)
            point -= complex(*part.get("pivot", (0, 0)))
            point *= cmath.rect(key["scale"], math.radians(key["angle"]))
            if "joint" in part:
                j = part["joint"]
                anchor = layers[j["parent"]]["landmarks"][j["anchor"]]
                return world(j["parent"], point + complex(*anchor))
            return point + complex(key["x"], key["y"])

        for tick in range(doc["frames"]):
            svg = ElementTree.fromstring(scene.frame(tick))
            self.assertEqual([node.get("id") for node in svg[2:]], list(layers))
            for node in svg[2:]:
                name = node.get("id")
                layer = layers[name]
                if "joint" not in layer:
                    continue
                a, b, c, d, tx, ty = map(float, node.get("transform")[7:-1].split())
                for x, y in [layer.get("pivot", (0, 0)), *layer.get("landmarks", {}).values()]:
                    point = complex(a*x+c*y+tx, b*x+d*y+ty)
                    self.assertLess(abs(point - world(name, complex(x, y))), 1e-6, (name, tick))

    def test_cli_and_export(self):
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(["rig", str(WAVE), "--at", "16"]), 0)
        self.assertEqual(json.loads(stream.getvalue())["gaze"]["drawing"], "closed")
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "run"
            doc = validate(example())
            pipeline.render(doc, dest)
            self.assertEqual(pipeline.verify(doc, dest)["verified"], 4)
            doc["layers"][0]["drawings"]["grip"][0]["fill"] = "#00FF00"
            with self.assertRaisesRegex(ValueError, "000002"):
                pipeline.verify(doc, dest)
