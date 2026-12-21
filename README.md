# STINK Animation Studio

![Night Shift](docs/cover.svg)

Create 2D animations offline with Python 3.11+. Animate vector layers with keyframes, then export individual SVG frames or an MP4 preview.

## Quick start

From the repository root, render the four-second *Night Shift* example.

```sh
python -m stink_studio render examples/night-shift.json out/night
```

Open `out/night/frame-000000.svg` in your browser. Each render needs a new output directory.

For MP4, install FFmpeg with librsvg, libx264 and ffprobe.

```sh
python -m stink_studio render examples/night-shift.json out/movie --mp4
```

Play `out/movie/preview.mp4`.

## Make your own

```sh
python -m stink_studio init bounce.json
```

Edit the keyframes in `bounce.json`, then render and check your animation.

```sh
python -m stink_studio render bounce.json out/bounce
python -m stink_studio verify bounce.json out/bounce
```

[Project format](docs/FORMAT.md) · [Contributing](CONTRIBUTING.md) · [Apache 2.0](LICENSE)
