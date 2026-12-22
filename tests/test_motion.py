import cmath
import io
import json
import math
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from stink_studio.cli import main
from stink_studio.composition import Composition
from stink_studio.kinematics import curve, equivalent, solve, spring
from stink_studio.motion import bake, compile_motion
from stink_studio.project import load, read_json, validate
from stink_studio.rig import Rig

ROOT = Path(__file__).resolve().parents[1]
PIP = ROOT / "examples" / "rooftop-wave.json"
SCORE = ROOT / "examples" / "visitor.motion.json"


class Primitives(unittest.TestCase):
    def test_flow(self):
        times = [0, 3, 16, 29, 40, 45]
        values = [0, 4, 7, 7, -4, 0]
        samples = curve(times, values, 45, "flow", True)
        for i, (a, b) in enumerate(zip(times, times[1:])):
            self.assertEqual(samples[a], values[i])
            low, high = sorted(values[i:i+2])
            self.assertTrue(all(low <= v <= high for v in samples[a:b]))
        self.assertGreater(samples[4], 4)
        self.assertEqual(samples[16:29], [7]*13)
        self.assertGreater(samples[0], samples[-1])

    def test_easing_and_holds(self):
        self.assertEqual(curve([0, 2], [0, 4], 4, "hold", False), [0, 0, 4, 4])
        self.assertEqual(curve([0, 2], [0, 4], 4, "linear", False), [0, 2, 4, 4])
        self.assertAlmostEqual(curve([0, 4], [0, 1], 4, "smooth", False)[1], .103515625)
        with self.assertRaisesRegex(ValueError, "close"):
            curve([0, 2], [0, 1], 2, "flow", True)

    def test_analytic_spring(self):
        # Evaluate the continuous-time unit step response at two sample rates.
        for fps in (30, 60):
            values = spring([0]+[1]*fps, fps, 2, .4, False)
            for i, actual in enumerate(values[1:]):
                t = i/fps
                w = 4*math.pi
                beta = math.sqrt(.84)
                expected = 1 - math.exp(-.4*w*t) * (
                    math.cos(beta*w*t) + .4/beta*math.sin(beta*w*t))
                self.assertAlmostEqual(actual, expected, places=11)
            self.assertGreater(max(values), 1.1)

    def test_periodic_solution(self):
        targets = [10, 0, -2, -4, 22, 6, -3]
        cycle = spring(targets, 60, 3, .23, True)
        settled = spring(targets*100, 60, 3, .23, False)[-len(targets):]
        for x, y in zip(cycle, settled):
            self.assertAlmostEqual(x, y, places=10)

    def test_two_branches_and_rotated_bones(self):
        rng = random.Random(73)
        for _ in range(1000):
            a, b = [cmath.rect(rng.uniform(.1, 150), rng.uniform(-3, 3)) for _ in range(2)]
            goal = cmath.rect(rng.uniform(abs(abs(a)-abs(b)), abs(a)+abs(b)), rng.uniform(-3, 3))
            for sign in (-1, 1):
                theta, phi = solve(a, b, goal, sign, "test")
                elbow = a*cmath.rect(1, math.radians(theta))
                wrist = elbow + b*cmath.rect(1, math.radians(theta+phi))
                self.assertLess(abs(wrist-goal), 1e-9)
                self.assertGreater(sign*(elbow.conjugate()*(wrist-elbow)).imag, 0)

    def test_failure_and_wraparound(self):
        for a, b, goal in [(0, 3, 1), (1, 2, 4), (1, 3, 1), (2, 2, 0)]:
            with self.assertRaises(ValueError):
                solve(a, b, goal, 1, "test")
        self.assertEqual(equivalent(-179, 179, (-360, 360), "test"), 181)
        with self.assertRaisesRegex(ValueError, "discontinuity"):
            equivalent(-179, 179, (-180, 180), "test")
        self.assertEqual(solve(4, 3, 7, 1, "test"), (0, 0))


class MotionTests(unittest.TestCase):
    def setUp(self):
        self.master = load(PIP)
        self.score = read_json(SCORE)

    def test_master_preserved_and_reproducible(self):
        original = deepcopy((self.master, self.score))
        doc, result = compile_motion(self.master, self.score)
        self.assertEqual(original, (self.master, self.score))
        self.assertEqual((doc, result), compile_motion(self.master, self.score))
        Rig(doc).compare(Rig(self.master))
        self.assertEqual((result["driven_angles"], result["joints"]), (22, 25))
        self.assertEqual(result["contact_frames"], {"butterfly": 58})
        self.assertLess(result["max_reach_error_px"], .00001)
        self.assertLess(result["max_contact_error_px"], .000001)
        self.assertEqual([l["shapes"] for l in doc["layers"][:len(self.master["layers"])]],
                         [l["shapes"] for l in self.master["layers"]])

    def test_rotating_scaled_parent_and_nonzero_pivots(self):
        def bone(name, mark, anchor, pivot, angle, scale, joint=None):
            layer = dict(id=name, pivot=pivot, landmarks={mark: anchor},
                         shapes=[dict(kind="ellipse", cx=0, cy=0, rx=1, ry=1, fill="#ABCDEF")],
                         keys=[dict(at=0, angle=angle, scale=scale)])
            if joint:
                layer["joint"] = dict(parent=joint[0], anchor=joint[1])
            return layer
        base = bone("base", "root", [4, 8], [4, 8], 45, 2)
        base["keys"][0].update(x=100, y=200)
        a = bone("a", "elbow", [8, 2], [3, 2], 0, 1.5, ("base", "root"))
        b = bone("b", "wrist", [2, 7], [2, 3], 0, .5, ("a", "elbow"))
        doc = dict(format="stink/2", name="Test", width=400, height=400, fps=30,
                   frames=8, background="#000000", layers=[b, a, base],
                   character=dict(id="test", root="base", poses=[
                       dict(id="start", at=0, angles={"base": 45})]))
        for bend in ("cw", "ccw"):
            reach = dict(upper="a", lower="b", bend=bend, end="wrist", curve="linear",
                         keys=[dict(at=0, xy=[110, 212]), dict(at=7, xy=[112, 210])])
            shot, _ = compile_motion(validate(doc), dict(format="stink/motion/1", name="t",
                                                          character="test", reaches=[reach]))
            rig = Rig(shot)
            for tick in range(8):
                xy = rig.sample(tick)["b"]["landmarks"]["wrist"]
                self.assertLess(math.dist(xy, [110+2*tick/7, 212-2*tick/7]), 1e-5)

    def test_stagger_and_fps(self):
        doc, report = compile_motion(self.master, self.score, 60)
        self.assertEqual((doc["frames"], report["fps"]), (360, 60))
        self.assertEqual(report["contact_frames"]["butterfly"], 115)
        rig = Rig(doc)
        self.assertEqual(rig.sample(32)["gaze"]["drawing"], "closed")
        self.assertEqual(rig.sample(92)["palm"]["angle"], -8)
        self.assertEqual(rig.sample(98)["index0"]["angle"], -19)
        self.assertNotEqual(rig.sample(98)["little2"]["angle"], 2)
        self.assertEqual(rig.sample(110)["little2"]["angle"], 2)
        self.assertNotEqual(rig.sample(99)["index0"]["angle"], -19)

    def test_serialized_contact_600(self):
        doc, report = compile_motion(self.master, self.score, 100)
        self.assertEqual(report["reach_checks"], 600)
        self.assertEqual(report["contact_frames"], {"butterfly": 191})
        scene = Composition(doc)
        # Check exported transforms independently of Rig.sample and its reporting.
        layers = {layer["id"]: layer for layer in self.master["layers"]}
        fingers = ["thumb1", "index2", "middle2", "ring2", "little2"]

        def world(part, xy):
            a, b, c, d, x, y = matrices[part]
            return complex(a*xy[0]+c*xy[1]+x, b*xy[0]+d*xy[1]+y)

        for tick in range(600):
            tree = ElementTree.fromstring(scene.frame(tick))
            matrices = {g.get("id"): list(map(float, g.get("transform")[7:-1].split()))
                        for g in tree[2:]}
            for name, layer in layers.items():
                if "joint" in layer:
                    joint = layer["joint"]
                    base = joint["parent"]
                    anchor = world(base, layers[base]["landmarks"][joint["anchor"]])
                    pivot = world(name, layer.get("pivot", (0, 0)))
                    self.assertLess(abs(pivot-anchor), 1e-6, (tick, name))
            tips = [world(n, layers[n]["landmarks"]["tip"]) for n in fingers]
            axis = world("palm", (1, 0))-world("palm", (0, 0))
            self.assertEqual(sorted(tips, key=lambda z: (z/axis).real), tips, tick)
            self.assertGreater(min(abs(x-y) for x, y in zip(tips, tips[1:])), 26)
            if 183 <= tick <= 373:
                goal = world("index2", (0, -26))
                self.assertLess(abs(goal-world("butterfly", (0, 0))), 1e-6, tick)

    def test_reject_malformed_controls(self):
        for spec, field, value in [
            ("gestures", "bank", {"a": {"palm": 60}}), ("gestures", "curve", "typo"),
            ("gestures", "delay", {"index0": False}), ("gestures", "delay", {"palm": 3}),
            ("gestures", "keys", [dict(at=0, pose="missing")]),
            ("reaches", "keys", [dict(at=0, xy=[1, 1]), dict(at=180, xy=[1, 1])]),
            ("reaches", "lower", "gaze"), ("reaches", "bend", "up"),
            ("reaches", "keys", [dict(at=1, xy=[0, 0])]),
            ("reaches", "end", "nose"), ("springs", "part", "torso"),
            ("springs", "hz", 100), ("springs", "damping", 1), ("springs", "part", "head"),
            ("pins", "part", "butterfly"), ("pins", "offset", [1, "file"]),
            ("pins", "keys", [dict(at=0, weight=0), dict(at=180, weight=0)]),
            ("props", "run", "ignored"), ("props", "id", "head")]:
            bad = deepcopy(self.score)
            bad[spec][0][field] = value
            with self.subTest(spec=spec, field=field), self.assertRaises(ValueError):
                compile_motion(self.master, bad)

    def test_invalid_rate_and_limits(self):
        for fps in (0, True, 29, 30.5, 121):
            with self.assertRaises(ValueError):
                compile_motion(self.master, self.score, fps)
        self.master["frames"] = 181
        with self.assertRaisesRegex(ValueError, "integral"):
            compile_motion(self.master, self.score, 50)

    def test_cli_no_overwrite_or_partial_shot(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/"output.json"
            args = ["bake", str(PIP), str(SCORE), str(target)]
            with redirect_stdout(io.StringIO()) as stream:
                self.assertEqual(main(args), 0)
            self.assertTrue(json.loads(stream.getvalue())["master_matched"])
            saved = load(target)
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(args), 1)
            self.assertEqual(load(target), saved)
            with patch("stink_studio.motion.os.link", side_effect=OSError("unavailable")):
                with self.assertRaises(OSError):
                    bake(self.master, SCORE, Path(tmp)/"other.json")
            self.assertEqual(list(Path(tmp).iterdir()), [target])

    def test_failed_reference_no_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            score = Path(tmp)/"invalid.json"
            self.score["poses"][0]["angles"]["thumb0"] = 1
            score.write_text(json.dumps(self.score))
            target = Path(tmp)/"output.json"
            with self.assertRaisesRegex(ValueError, "thumb0"):
                bake(self.master, score, target)
            self.assertFalse(target.exists())
