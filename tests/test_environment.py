import math
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

from stink_studio import encoding
from stink_studio.composition import Composition
from stink_studio.environment import stage
from stink_studio.lighting import local_point, resolve_light, shadow_shift
from stink_studio.motion import compile_motion
from stink_studio.pipeline import packed, render, verify
from stink_studio.project import load, read_json, validate
from stink_studio.rig import Rig, project_point

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
LOOK = EXAMPLES / "moonrise.environment.json"


class Environment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, _ = compile_motion(load(EXAMPLES / "rooftop-wave.json"),
                                     read_json(EXAMPLES / "visitor.motion.json"))
        cls.shot = validate(dict(cls.base, environment=read_json(LOOK)))

    def test_publish_and_preserve_all_character_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "a" / "output.json"
            original = packed(self.base)
            self.assertTrue(stage(self.base, LOOK, dst)["master_matched"])
            shot = load(dst)
            self.assertEqual(shot, self.shot)
            self.assertEqual(shot.pop("environment"), read_json(LOOK))
            self.assertEqual(packed(shot), original)
            self.assertEqual(packed(self.base), original)
            with self.assertRaisesRegex(ValueError, "exists"):
                stage(self.base, LOOK, dst)
            self.assertEqual(load(dst), self.shot)

    def test_invalid_input_never_publishes(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "output.json"
            for doc, path in [(load(EXAMPLES / "night-shift.json"), LOOK),
                              (self.base, EXAMPLES / "visitor.motion.json")]:
                with self.assertRaises(ValueError):
                    stage(doc, path, dst)
                self.assertFalse(dst.exists())

    def test_closed_schema_and_graph(self):
        for path, value in [
            ("format", "wrong"), ("seed", True), ("shader", "external"),
            ("sky.replace", "cloud1"), ("sky.stars", 513), ("planes.0.layer", "tail"),
            ("planes.0.drift", 241), ("planes.0.windows", "url(file)"),
            ("light.layer", ["torso"]), ("light.layer", "head"), ("light.layer", "cloud1"),
            ("light.offset", [1]), ("light.power", math.nan), ("light.radius", 0),
            ("light.cycles", 1.1), ("surfaces.0.layers", ["palm", "tail"]),
            ("surfaces.0.layers", ["roofs0"]), ("surfaces.0.width", -1),
            ("shadows.0.caster", "tail"), ("shadows.0.receiver", "roofs1"),
            ("shadows.0.opacity", 1.01), ("shadows.0.softness", -1),
            ("smoke.0.before", "missing"), ("smoke.0.count", 65), ("smoke.0.origin", None),
            ("particles.0.count", 161), ("particles.0.cycles", 0), ("vignette", -1)
        ]:
            env = deepcopy(self.shot["environment"])
            obj = env
            *parents, key = path.split(".")
            for field in parents:
                obj = obj[int(field) if field.isdigit() else field]
            obj[key] = value
            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                validate(dict(self.base, environment=env))

    def test_random_access_and_seed(self):
        scene = Composition(self.shot)
        expected = scene.frame(77)
        self.assertNotEqual(expected, scene.frame(12))
        self.assertEqual(expected, scene.frame(77))
        other = dict(self.shot, environment=dict(self.shot["environment"], seed=42))
        self.assertNotEqual(expected, Composition(other).frame(77))
        self.assertEqual(expected, Composition(self.shot).frame(77))

    def test_emitter_depth_and_period(self):
        scene = Composition(self.shot)
        data = scene.frame(109)
        for tag, plane in [(b'_smoke0"', b'id="rail"'), (b'_smoke1"', b'id="tail"'),
                           (b'_particles0"', b'id="tail"')]:
            self.assertLess(data.index(tag), data.index(plane))
        self.assertLess(data.index(b'id="butterfly"'), data.index(b'_smoke2"'))
        for before in scene.stage.emitters:
            self.assertEqual(scene.stage.emit(before, 0), scene.stage.emit(before, 1))
            self.assertNotEqual(scene.stage.emit(before, 0), scene.stage.emit(before, .25))

    def test_character_geometry_and_exposures_survive_all_600_frames(self):
        base, _ = compile_motion(load(EXAMPLES / "rooftop-wave.json"),
                                 read_json(EXAMPLES / "visitor.motion.json"), 100)
        plain = Composition(base)
        staged = Composition(validate(dict(base, environment=read_json(LOOK))))
        actor = {base["character"]["root"]} | {p["id"] for p in base["layers"] if "joint" in p}

        def geometry(data):
            for g in ET.fromstring(data).iter():
                if g.get("id") in actor:
                    yield g.attrib, [(s.tag, s.text, s.get("opacity", s.get("fill-opacity")),
                                      {k: v for k, v in s.attrib.items()
                                       if k not in ("fill", "opacity", "fill-opacity")}) for s in g]

        for tick in range(600):
            self.assertEqual(list(geometry(plain.frame(tick))),
                             list(geometry(staged.frame(tick))), tick)

    def test_light_tracks_local_offset_and_ink(self):
        scene = Composition(self.shot)
        for t in [0, 17, 55, 77, 94, 112, 155, 179]:
            state = scene.rig.sample(t)
            tree = ET.fromstring(scene.frame(t))
            light = project_point(state["butterfly"]["matrix"], [0, -22])
            for name in ["palm", "index2", "head", "torso"]:
                gradient = tree.find(f".//*[@id='_lit-{name}-0']")
                center = [float(gradient.get(key)) for key in ["cx", "cy"]]
                world = project_point(state[name]["matrix"], center)
                self.assertLess(math.dist(world, light), .0001)
            for name in ["head", "tuft", "torso", "cuff", "forearm"]:
                shape = tree.find(f".//*[@id='_shape-{name}']")
                layer = tree.find(f".//*[@id='{name}']")
                self.assertEqual(shape.get("transform"), layer.get("transform"))
                self.assertEqual(len(shape), len(layer))
                self.assertTrue(all("fill" not in s.attrib for s in shape))

    def test_rotated_and_scaled_emitter(self):
        matrix = (0, 2, -2, 0, 10, 20)
        self.assertEqual(local_point(matrix, (4, 24)), (2, 3))
        cfg = dict(self.shot["environment"]["light"], offset=[2, 3], power=2)
        light = resolve_light(cfg, {"butterfly": dict(matrix=matrix, opacity=.25)}, 0)
        self.assertEqual(light["center"], (4, 24))
        self.assertEqual(light["power"], .5)

    def test_shadow_direction_distance_and_zero_crossing(self):
        s = dict(offset=[0, 3], travel=12)
        light = dict(center=(0, 0), power=1, radius=200)
        self.assertEqual(shadow_shift(s, (0, 0), light), (0, 3))
        self.assertEqual(shadow_shift(s, (200, 0), light), (0, 3))
        dx, dy = shadow_shift(s, (30, 0), light)
        self.assertGreater(dx, 0)
        self.assertEqual(dy, 3)
        self.assertEqual(shadow_shift(s, (-30, 0), light), (-dx, dy))
        self.assertEqual(shadow_shift(s, (30, 0), dict(light, power=0)), (0, 3))

    def test_local_links_and_layer_order(self):
        for tick in (0, 16, 55, 91, 112, 179):
            tree = ET.fromstring(Composition(self.shot).frame(tick))
            ids = [g.get("id") for g in tree.iter() if "id" in g.attrib]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertEqual([i for i in ids if not i.startswith("_")],
                             [layer["id"] for layer in self.shot["layers"]])
            for node in tree.iter():
                for attr, v in node.attrib.items():
                    if attr.endswith("href"):
                        self.assertTrue(v.startswith("#") and v[1:] in ids)
                    if v.startswith("url("):
                        self.assertTrue(v.startswith("url(#") and v[5:-1] in ids)

    def test_rebuild_with_effects_and_detect_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "clip"
            doc = dict(self.base, environment=dict(format="stink/environment/1", seed=7,
                                                     vignette=.3))
            render(validate(doc), folder)
            self.assertEqual(verify(doc, folder)["verified"], doc["frames"])
            manifest = folder / "manifest.json"
            original = manifest.read_bytes()
            manifest.write_bytes(packed(dict(read_json(manifest), studio="0.3.0")) + b"\n")
            with self.assertRaisesRegex(ValueError, "manifest"):
                verify(doc, folder)
            manifest.write_bytes(original)
            doc["environment"]["vignette"] = .4
            with self.assertRaisesRegex(ValueError, "frame differs"):
                verify(doc, folder)

    def test_rendered_light_falloff_and_contact_shadow(self):
        if not encoding.doctor()["svg_decoder"]:
            self.skipTest("requires FFmpeg with librsvg")
        with tempfile.TemporaryDirectory() as tmp:
            def raster(env):
                path = Path(tmp) / "frame.svg"
                path.write_bytes(Composition(dict(self.base, environment=env)).frame(77))
                return subprocess.check_output(
                    ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-frames:v", "1",
                     "-threads", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], timeout=30)

            env = self.shot["environment"]
            lit = raster(env)
            dark = raster(dict(env, light=dict(env["light"], power=0)))
            clear = raster({k: v for k, v in env.items() if k != "shadows"})

            def green(image, x, y):
                return image[3*(y*self.shot["width"]+x)+1]

            x, y = map(round, Rig(self.shot).sample(77)["index2"]["landmarks"]["tip"])
            lift = green(lit, x, y) - green(dark, x, y)
            self.assertGreater(lift, 40)
            self.assertGreater(lift, green(lit, 720, 280)-green(dark, 720, 280))
            self.assertGreater(green(clear, 430, 350)-green(lit, 430, 350), 5)
            self.assertEqual(green(lit, 200, 150), green(dark, 200, 150))
            self.assertEqual(green(lit, x, y), green(clear, x, y))
