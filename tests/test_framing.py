import configparser
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zlib

from stink_studio import encoding, framing, rig
from stink_studio.catalog import inventory
from stink_studio.cli import main
from stink_studio.keyframes import prepare
from stink_studio.project import load

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "examples" / "night-shift.json"


class SourceTests(unittest.TestCase):
    def test_source_pins(self):
        modules = configparser.ConfigParser()
        modules.read(ROOT / ".gitmodules")
        pins = {}
        for row in inventory():
            cap = row["capability"]
            path = f"upstream/{cap}"
            section = modules[f'submodule "{cap}"']
            self.assertEqual(section["path"], path)
            self.assertEqual(section["url"], f"https://github.com/{row['source']}.git")
            pins[path] = row["revision"]
            if (ROOT / path / ".git").exists():
                for key, source_file in [("code_sha", row["code_path"]),
                                         ("license_sha", row["license_url"].split("/")[-1])]:
                    obj = subprocess.check_output(
                        ["git", "rev-parse", "HEAD:" + source_file], cwd=ROOT / path, text=True)
                    self.assertEqual(obj.strip(), row[key])
        self.assertEqual(len(modules.sections()), len(pins))
        if (ROOT / ".git").exists():
            index = subprocess.check_output(["git", "ls-files", "--stage", "--", "upstream/"],
                                            cwd=ROOT, text=True)
            self.assertEqual(sorted(index.splitlines()),
                             sorted(f"160000 {rev} 0\t{path}" for path, rev in pins.items()))

    def test_source_usage(self):
        rows = inventory()
        self.assertEqual({r["capability"] for r in rows if r["usage"] == "file_exchange"},
                         {"inbetweening"})
        self.assertEqual({r["function"] for r in rows if r["usage"] == "adapted"},
                         {"motion_size", "guide_size", "grayscale", "cover",
                          "clamp_highlights", "padded_size", "compose", "project_point"})
        for row in rows:
            if row["usage"] == "adapted":
                module = rig if row["capability"] in {"rigging", "drawing"} else framing
                self.assertTrue(callable(getattr(module, row["function"])))

    def test_notices(self):
        notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text("utf-8")
        for credit in ("Copyright (c) 2019-2021 bloc97", "Copyright  (c)  Megvii  Inc."):
            self.assertIn(credit, notices)
        self.assertEqual(notices.count('BSD 3-Clause "New" or "Revised" License'), 2)
        self.assertIn("John Dancel", notices)
        self.assertIn("Jeremy Bullock", notices)
        self.assertIn("DWANGO Co., Ltd.", notices)
        self.assertEqual(notices.count("Permission is hereby granted"), 2)
        self.assertEqual(notices.count("THE SOFTWARE IS PROVIDED"), 2)


class FrameTests(unittest.TestCase):
    def test_aspect_and_ties(self):
        self.assertEqual(framing.motion_size(960, 540), (832, 480))
        self.assertEqual(framing.motion_size(540, 960), (480, 832))
        self.assertEqual(framing.motion_size(640, 640), (608, 640))
        for h, w in framing.MOTION_SIZES:
            self.assertEqual(framing.motion_size(w, h), (w, h))

    def test_grid_and_cover(self):
        self.assertEqual(framing.guide_size(540, 960), (512, 896))
        self.assertEqual(framing.cover(960, 540, 512, 320), (569, 320, 28, 0))
        self.assertEqual(framing.cover(540, 960, 320, 512), (320, 569, 0, 28))
        self.assertEqual(framing.padded_size(960, 540), (960, 544))
        self.assertEqual(framing.padded_size(32, 33), (32, 64))
        for args in [(4096, 16, "pose"), (16, 4096, "pair", True),
                     (64, 64, "interpolation", True), (64, 64, "unknown")]:
            with self.assertRaises(ValueError):
                framing.layout(*args)

    def test_gray_channels(self):
        self.assertEqual(framing.grayscale(bytes.fromhex("ff0000 00ff00 0000ff ffffff 000000")),
                         bytes([77, 150, 28, 255, 0]))

        with self.assertRaises(ValueError):
            framing.grayscale(b"ab")

    def test_clamp_extent(self):
        rgb = bytearray([40] * 7 * 7 * 3)
        rgb[72:75] = b"\xff" * 3
        actual = framing.clamp_highlights(rgb, bytes([100] * len(rgb)), 7, 7)
        for i in range(49):
            y, x = divmod(i, 7)
            expected = 100 if max(abs(x-3), abs(y-3)) <= 2 else 40
            self.assertEqual(actual[3*i:3*i+3], bytes([expected]*3))
        self.assertEqual(framing.clamp_highlights(rgb, rgb, 7, 7), rgb)
        with self.assertRaises(ValueError):
            framing.clamp_highlights(rgb, b"", 7, 7)


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.doc = load(SCENE)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.dest = self.folder / "pair"

    def test_pair_validation(self):
        for args in ({"prompt": "one\ntwo"}, {"prompt": "   "}, {"prompt": "x", "end": 0},
                     {"prompt": "x", "at": -1}, {"prompt": "x", "end": 120}, {}):
            with self.assertRaises(ValueError):
                prepare(self.doc, self.dest, profile="pair", **args)
        with self.assertRaises(ValueError):
            prepare(self.doc, self.dest, prompt="pair only")
        self.assertFalse(self.dest.exists())

    def test_atomic_pair(self):
        with patch("stink_studio.keyframes._raster",
                   side_effect=[bytes(512*320*3), OSError("second frame")]):
            with self.assertRaisesRegex(OSError, "second frame"):
                prepare(self.doc, self.dest, profile="pair", prompt="move")
        self.assertEqual(list(self.folder.iterdir()), [])
        self.dest.write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "destination exists"):
            prepare(self.doc, self.dest)
        self.assertEqual(self.dest.read_bytes(), b"keep")

    def read_png(self, name, width, height, gray=False):
        data = (self.dest / name).read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">IIBB", data[16:26]), (width, height, 8, 0 if gray else 2))
        self.assertEqual(data[37:41], b"IDAT")
        size, = struct.unpack(">I", data[33:37])
        rows = zlib.decompress(data[41:41+size])
        stride = width * (1 if gray else 3) + 1
        self.assertEqual(len(rows), height * stride)
        self.assertEqual(rows[::stride], bytes(height))
        return rows

    def test_pair_cli(self):
        if not encoding.doctor()["svg_decoder"]:
            self.skipTest("local SVG decoder unavailable")
        with redirect_stdout(StringIO()) as output:
            code = main(["prepare", str(SCENE), str(self.dest), "--profile", "pair",
                         "--end", "28", "--prompt", "Snap shut"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())["ticks"], [0, 28])
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()),
                         ["0000.png", "0001.png", "prompts.txt"])
        self.assertEqual((self.dest / "prompts.txt").read_bytes(), b"Snap shut\n")
        self.assertNotEqual(self.read_png("0000.png", 512, 320),
                            self.read_png("0001.png", 512, 320))

    def test_filters_and_alignment(self):
        if not encoding.doctor()["svg_decoder"]:
            self.skipTest("local SVG decoder unavailable")
        prepare(self.doc, self.dest, profile="interpolation", gray=True)
        pixels = self.read_png("0000.png", 960, 544, True)
        self.assertTrue(any(pixels[:961]))
        self.assertFalse(any(pixels[-961*4:]))
        self.dest = self.folder / "sharp"
        prepare(self.doc, self.dest, profile="motion", sharpen=True, crop=True)
        self.assertTrue(any(self.read_png("0000.png", 832, 480)))
