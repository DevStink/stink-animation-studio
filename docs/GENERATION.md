# Generating and timing a shot

## Run a local video model

The experimental `generate` command takes a single shot. Use Python 3.11, a CUDA GPU with BF16 support, a compatible PyTorch build and a trusted local Diffusers snapshot. Install the optional packages with `python -m pip install '.[video]'`. Run `python -m stink_studio engines` to check package versions, CUDA and BF16. This check does not measure free GPU memory. See the [checkpoint list and credits](../THIRD_PARTY_NOTICES.md#optional-video-models).

Keep one data-only snapshot per directory, including the pipeline index, tokenizer, scheduler, configs and safetensors components. Supply all paths at the command line. The loader uses local files only. The snapshot digest identifies the files used. It cannot establish who published them.

Set `TEXT_DIR`, `IMAGE_DIR` and `PAIR_DIR` to the corresponding local snapshot directories. The first example samples a new shot from text.

```sh
python -m stink_studio generate examples/chase.generation.json out/run --weights "$TEXT_DIR" --offload
python -m stink_studio check-film examples/chase.generation.json out/run
```

For visual conditioning, start with the existing character rig. Export the approach and the first resting pose at 60 fps.

```sh
python -m stink_studio bake examples/rooftop-wave.json examples/visitor.motion.json out/approach.json --fps 60
python -m stink_studio stage out/approach.json examples/moonrise.environment.json out/keys6.json
python -m stink_studio prepare out/keys6.json out/early --profile source --at 0
python -m stink_studio prepare out/keys6.json out/landed --profile source --at 112
```

Generate a takeoff from the resting pose, or a landing guided by both poses.

```sh
python -m stink_studio generate examples/takeoff.generation.json out/takeoff --weights "$IMAGE_DIR" --first out/landed/0000.png --offload
python -m stink_studio check-film examples/takeoff.generation.json out/takeoff
python -m stink_studio generate examples/landing.generation.json out/landing --weights "$PAIR_DIR" --first out/early/0000.png --last out/landed/0000.png --offload
python -m stink_studio check-film examples/landing.generation.json out/landing
```

`--offload` moves components between host and device. Without it the full pipeline runs on the GPU. Missing models or unsupported hardware stop the run. Model execution on CUDA remains unverified for this release.

In `stink/generation/1`, choose `text`, `image` or `endpoints` for `mode`. Set a single-line `prompt`, optional `negative`, integer `seed`, denoising `steps` (1–100), `guidance` (1–20), `width` and `height` (multiples of 16 from 128 to 1280). Use 5–161 frames in steps of four starting at five. The playback clock is `fps` (1–60). Input JPEGs and PNGs are EXIF-oriented and center-cropped to fill the canvas. Conditions guide sampling. Review hand anatomy, gaze, contact and the last pose on each take. Seeds support comparisons on the same setup. Software, precision and hardware can change the result.

## Assemble Rooftop Chase

The [edit](../examples/rooftop-chase.film.json) uses six externally generated 4 × 4 PNG sheets. Its prompt fields record the art direction. The artist selects individual drawings and sets the length of each pose. The CPU command reads those drawings from disk. Keep the six input sheets in a separate directory named `cels`.

```sh
set -- --sheet cels/1.png --sheet cels/2.png --sheet cels/3.png --sheet cels/4.png --sheet cels/5.png --sheet cels/6.png
python -m stink_studio expose examples/rooftop-chase.film.json out/chase "$@"
python -m stink_studio check-film examples/rooftop-chase.film.json out/chase "$@"
```

To try the workflow with the two rig poses above, save this as `poses.json` and run `python -m stink_studio expose poses.json out/poses --sheet out/early/0000.png --sheet out/landed/0000.png`.

```json
{
  "format": "stink/film/1", "fps": 24, "width": 960, "height": 540,
  "shots": [
    {"rows": 1, "columns": 1, "inset": 0, "exposures": [[0, 12]]},
    {"rows": 1, "columns": 1, "inset": 0, "exposures": [[0, 12]]}
  ]
}
```

Number cels from zero in reading order. Each exposure is a pair of cel number and positive frame count. Each shot consumes one sheet in order. The inset removes border pixels on all sides before a centered scale to fill. The timeline ends after the last exposure. The eight-second example holds 89 distinct drawings over 192 frames. The original cells measure 384 × 256 before trimming and scaling to 1152 × 768.

## Sound and playback

Both formats accept the optional `soundtrack` block in the edit. Set `seed`, `level`, `space` and optional `wind` and `city` gains. Each event sets `at` in output frames, `sound`, `gain`, `pan` and optional MIDI `pitch`. Effects include step, rush, sneeze, burst, wing, blink, lift and touch. Instruments include keys, pluck, bass, kick, brush and hat. The film mix uses a 48 kHz stereo clock. Review and retime cues after changing the edit or sampling a new performance.

Both commands need FFmpeg with PNG and libx264, ffprobe, and AAC for sound. Use a new output directory on a filesystem supporting hard links. The directory contains numbered PNGs, a manifest, an optional WAV and `preview.mp4`. Edit source sheets and rerender to change a pose. Repeated exposures may share a file.

`check-film` validates project identity, asset hashes, repeated drawings, image dimensions, stream clocks and regenerated sound against the manifest. Supply the original sheets to also rebuild and compare every selected cel on the same encoder build. Inference runs are checked against the recorded frames without reloading the model. Keep a trusted copy of the manifest for independent comparisons.
