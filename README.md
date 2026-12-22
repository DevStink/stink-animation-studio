# STINK Animation Studio

![Night Shift, an animated clapperboard above a city at night](docs/cover.svg)

**0.6.2** · Python 3.11+ · Offline CPU core · Optional CUDA inference

Animate a rig, time a sequence of drawings or direct a shot with a local video model. Mix sound on the picture clock and check the exported frames.

## Prepare a painted sequence

[Direct Rooftop Chase](docs/DIRECTION.md) with 20 key images and a 600-frame motion guide. Prepare the picture and sound on CPU, sample individual takes on CUDA, then check the joins and export. Artwork stays in a separate local kit.

```sh
python -m stink_studio.production check "$KIT"
```

## Animate Rooftop Chase on CPU

Pip jumps across a gap, sneezes and offers a butterfly his fingertip. One articulated drawing, a moving camera and a persistent skyline share a ten-second timeline at 60 fps.

```sh
python -m stink_studio hybrid examples/rooftop-chase.hybrid.json out/chase --mp4
python -m stink_studio check-hybrid examples/rooftop-chase.hybrid.json out/chase --compare
```

Play `out/chase/preview.mp4`. For SVG and WAV only, omit both flags. [Edit the chase and review the export](docs/HYBRID.md).

## Generate a shot

The experimental video engine takes a text prompt, a starting image or a pair of keyframes. Check the local runtime before using a separately installed model.

```sh
python -m stink_studio engines
python -m stink_studio generate examples/chase.generation.json out/run --weights "$TEXT_DIR" --offload
python -m stink_studio check-film examples/chase.generation.json out/run
```

[Set up inference or assemble a film from PNG sheets on CPU](docs/GENERATION.md) · [Edit the six-shot Rooftop Chase timeline](examples/rooftop-chase.film.json)

## Add sound to a shot

In *Moonrise*, wingbeats slow down as the butterfly lands. The sleeve follows the speed of the hand. The soundtrack combines these cues with rooftop ambience and an original electric piano score.

```sh
python -m stink_studio bake examples/rooftop-wave.json examples/visitor.motion.json out/acting.json --fps 60
python -m stink_studio stage out/acting.json examples/moonrise.environment.json out/nightfall.json
python -m stink_studio sound out/nightfall.json examples/moonrise.audio.json out/scored.json
python -m stink_studio render out/scored.json out/scored --mp4
python -m stink_studio verify out/scored.json out/scored
```

Play `out/scored/preview.mp4`. With no encoder installed, omit `--mp4` to get SVG frames, a stereo WAV and a cue sheet. [Sound design](docs/AUDIO.md) · [Edit the score](examples/moonrise.audio.json)

## Light a shot

In *Moonrise*, a glowing butterfly lights Pip’s hand against a moonlit skyline. The same performance drives the hand, light and shadows.

```sh
python -m stink_studio bake examples/rooftop-wave.json examples/visitor.motion.json out/performance.json --fps 60
python -m stink_studio stage out/performance.json examples/moonrise.environment.json out/moonrise.json
python -m stink_studio render out/moonrise.json out/moonrise --mp4
python -m stink_studio verify out/moonrise.json out/moonrise
```

Play `out/moonrise/preview.mp4`. [Adjust the light, shadows and smoke](docs/ENVIRONMENT.md) · [Open the preset](examples/moonrise.environment.json)

## Direct a shot

In *A Little Visitor*, a butterfly lands on Pip’s fingertip. Give the wrist a path, blend finger poses and let the hood cords and tail follow the character's motion. Bake the result at 60 fps and play `out/visitor/preview.mp4`.

```sh
python -m stink_studio bake examples/rooftop-wave.json examples/visitor.motion.json out/visitor.json --fps 60
python -m stink_studio render out/visitor.json out/visitor --mp4
python -m stink_studio verify out/visitor.json out/visitor
```

Video export uses FFmpeg with librsvg, libx264 and ffprobe. Omit `--mp4` for an offline SVG sequence. [Edit the motion](docs/MOTION.md) · [Open the example](examples/visitor.motion.json)

## Animate a character

[Rooftop Wave](examples/rooftop-wave.json) is a six-second loop. Pip raises a hand, waves and blinks. The shoulder drives the elbow, wrist and 14 finger segments.

```sh
python -m stink_studio rig examples/rooftop-wave.json
python -m stink_studio rig examples/rooftop-wave.json --at 75
python -m stink_studio render examples/rooftop-wave.json out/wave --mp4
python -m stink_studio verify examples/rooftop-wave.json out/wave
```

Play `out/wave/preview.mp4`. To make a second shot, copy the JSON and edit the keys or exposure times. Run `python -m stink_studio rig shot.json --master examples/rooftop-wave.json` to check the new shot against the original artwork and joint layout. See [Character Master and rigging](docs/CHARACTERS.md).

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

This produces 120 SVGs and a silent 960 × 540 H.264 preview at 30 fps. For MP4, install FFmpeg with librsvg and libx264 plus ffprobe. If any media check is false, omit `--mp4` to export SVGs only.

## Prepare keyframes

With FFmpeg and librsvg installed, export the open and closed clapper as two PNGs with a single motion prompt.

```sh
python -m stink_studio prepare examples/night-shift.json out/keys --profile pair --at 0 --end 28 --prompt "Snap the clapper shut"
```

Open `0000.png` and `0001.png` in `out/keys`. The pair uses a 512 × 320 canvas and includes `prompts.txt` for external processing.

For one frame, choose `source` (original size), `motion` (nearest motion canvas), `pose` (64-pixel grid) or `interpolation` (right and bottom padding to multiples of 32). Use `--gray` for monochrome or `--sharpen` to sharpen with highlight protection. On motion, pose and pair canvases, `--cover` crops the center instead of adding bars.

## Use the CLI

Optionally run `python -m pip install .` to register the `stink` command. Use `stink --help` to see all commands. Source execution also works without a package install. Commands emit JSON on success. Errors go to stderr with a nonzero exit code.

| Command | Purpose |
|---|---|
| `engines` | Check optional inference packages and device support |
| `hybrid FILE DIR [--mp4]` | Render a ten-second rooftop performance |
| `check-hybrid FILE DIR [--compare]` | Replay the performance and optionally compare decoded frames |
| `generate FILE DIR --weights PATH` | Sample a shot with optional first and last images |
| `expose FILE DIR --sheet PNG` | Read one sheet per shot in order |
| `check-film FILE DIR` | Check a film and optionally replay its sheets |
| `init FILE` | Create a starter without overwriting a project |
| `validate FILE` | Check the version, fields, bounds, shapes and timing |
| `plan FILE` | Read dimensions, duration, layer order and key count |
| `bake FILE MOTION OUTPUT [--fps N]` | Compile motion into a new character project |
| `sound FILE AUDIO OUTPUT` | Attach a sound design and score to a character shot |
| `stage FILE ENVIRONMENT OUTPUT` | Apply a lighting and atmosphere preset |
| `rig FILE [--at T] [--master FILE]` | Inspect a frame or check every joint and reference pose |
| `render FILE DIR [--mp4]` | Create a complete output directory |
| `verify FILE DIR` | Rebuild frame hashes, check all files and inspect any preview |
| `prepare FILE DIR` | Export PNG keyframes, with optional sizing and filters |
| `doctor` | Check the optional local media tools |
| `licenses` | Show source revisions, licenses and model notes |

## Reference

- [Project format and timing](docs/FORMAT.md)
- JSON schemas for [vector projects](stink_studio/project.schema.json) and [character projects](stink_studio/character.schema.json)
- [Architecture](docs/ARCHITECTURE.md)
- [Source map and credits](THIRD_PARTY_NOTICES.md)
- [Contributing and testing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Release history](CHANGELOG.md)

[Apache 2.0](LICENSE) · [Third-party licenses](THIRD_PARTY_NOTICES.md#license-texts)
