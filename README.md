# STINK Animation Studio

![Night Shift, an animated clapperboard above a city at night](docs/cover.svg)

**Foundation 0.1.0** · Python 3.11+ · CPU · Apache-2.0

Make a vector animation from a small JSON project, render a frame sequence and check every frame against the source. The core runs offline with the Python standard library. No account, GPU or model downloads are required.

## Render a first scene

Run from the checkout in a terminal. Choose a fresh destination for each render.

```sh
python -m stink_studio init bounce.json
python -m stink_studio validate bounce.json
python -m stink_studio plan bounce.json
python -m stink_studio render bounce.json out/bounce
python -m stink_studio verify bounce.json out/bounce
```

Open `out/bounce/frame-000030.svg` in a browser to see the ball touch the ground. Move that key in `bounce.json`, render to a second directory, and compare. Each run also contains a machine-readable manifest.

## Render Night Shift

The included 4-second ident uses a rotating clapper, blinking eyes, drifting vapor and a layered skyline. It is original vector artwork. The project is editable.

```sh
python -m stink_studio doctor
python -m stink_studio render examples/night-shift.json out/night --mp4
python -m stink_studio verify examples/night-shift.json out/night
```

This produces 120 SVGs and a silent 960 × 540 H.264 preview at 30 fps. For MP4, install FFmpeg with librsvg and libx264 plus ffprobe. If any media check is false, omit `--mp4` to export SVGs only. The tool does not silently skip requested video output.

## Use the CLI

Optionally run `python -m pip install .` to register the `stink` command. Use `stink --help` to see all commands. Source execution also works without a package install. Commands emit JSON on success. Errors go to stderr with a nonzero exit code.

| Command | Purpose |
|---|---|
| `init FILE` | Create a starter without overwriting a project |
| `validate FILE` | Check the version, fields, bounds, shapes and timing |
| `plan FILE` | Read dimensions, duration, layer order and key count |
| `render FILE DIR [--mp4]` | Create a complete output directory |
| `verify FILE DIR` | Rebuild frame hashes, check all files and inspect any preview |
| `doctor` | Check the optional local media tools |
| `licenses` | Inspect the 20 upstream candidates and their review status |

## Scope

This release implements authoring by JSON, timing, a vector compositor, local export, validation and provenance tracking. It does not include a graphical editor, AI inference, a full-body rig, audio or anatomical scoring. The source inventory is a review queue. None of the 20 candidates is installed, bundled or enabled by it.

- [Project format and timing](docs/FORMAT.md)
- [JSON Schema](stink_studio/project.schema.json)
- [Architecture](docs/ARCHITECTURE.md)
- [Third-party audit and independent alternatives](THIRD_PARTY_NOTICES.md)
- [Contributing and testing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Release history](CHANGELOG.md)

Original code and included examples are available under [Apache License 2.0](LICENSE). The license does not grant trademark rights.
