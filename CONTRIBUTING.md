# Contributing

Work on a branch and explain the user-visible change in a pull request. Include a reproducible example for render changes and the audit record for dependencies. Submit only material you have the right to contribute under Apache-2.0.

From a clean checkout with Python 3.11 or newer, run the offline suite and smoke test.

```sh
python -m unittest discover -s tests -v
python -m stink_studio validate examples/night-shift.json
python -m stink_studio render examples/night-shift.json out/smoke
python -m stink_studio verify examples/night-shift.json out/smoke
```

For motion changes, run the [visitor example](docs/MOTION.md). Check the transition on and off the fingertip, hand silhouette, and loop seam. The offline suite includes a 600-frame bake with checks on exported SVG coordinates.

The optional video test skips if local encoding support is incomplete. For export changes run the MP4 example from the README and verify the output with all doctor checks passing. Use a new output path if you repeat a test.

If the example changes, use the first rendered SVG as docs/cover.svg. Review the visual diff at the open slate, closed slate, blink and loop boundary. Check a full 600-frame timeline for a production-length regression.
