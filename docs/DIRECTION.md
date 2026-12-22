# Preparing Rooftop Chase

The [edit](../examples/rooftop-chase.direction.json) connects six painted scenes to the [60 Hz performance](HYBRID.md). The production module handles this sequence. The general [single-shot engine](GENERATION.md) remains available separately.

## Offline checks

With a prepared private kit, set KIT to the directory containing art and plan. Run from the checkout with Python 3.11+.

```sh
python -m stink_studio.production check "$KIT"
python -m stink_studio doctor
```

The first command rebuilds the performance and WAV, verifies the 42 image digests and compares all planned data with the lock. It needs neither a GPU nor network access. The media stages use FFmpeg with libx264, AAC and ffprobe.

To author a kit, render the [original six sheets](GENERATION.md#assemble-rooftop-chase) into out/original. For every pair [tick, source] in the edit, supply a wide painted art/key-TTT.png (at least 1280 × 720) and a byte copy of the corresponding original frame-SSSSSS.png as art/ref-TTT.png. Use three digits for the tick and six for the source index. Include art/turnaround.png and art/roof.png as design references. The latter two images stay on the review desk. Only the key pairs condition the model. Build in a fresh kit directory.

```sh
python -m stink_studio.production pack "$KIT" --original out/original
python -m stink_studio.production check "$KIT"
```

The packer checks the original film, decodes the images, records image statistics and writes plan atomically. Keep the plan with its art. A lock detects changes relative to that build. Distribute the kit through a trusted channel.

## Timing

The 600 output ticks cover [0, 10) seconds with 800 stereo samples per tick. The sampler requests 615 images across 15 takes. Its temporal grid requires lengths of 4n + 1. At a cut, excess lead-in samples are dropped. At a continuous join, the preceding take owns the shared pose. See motion.json for every source index, including cuts and joins.

Controls carry positions, joint angles, contact states, the camera and secondary motion. Screen travel across the relevant joints supplies easing and a timing comparison. Footfall, blink and perch timing inform the prompts. The model receives the two painted endpoints and text. It has no per-joint constraint. The pose guide and WAV use the same clock, but contact in sampled footage can drift. The final wide shot follows the seated painted composition.

## Stage weights separately

Use a machine with sufficient disk and an installed CUDA-compatible PyTorch build for the later render. From the checkout install the studio and its optional dependencies. The download command can run on CPU. It contacts the [pinned model host](../THIRD_PARTY_NOTICES.md#optional-video-models), checks space and verifies each of 39 files. Supply a dedicated, persistent directory. The first download transfers tens of GB.

```sh
python -m pip install '.[video]'
python scripts/stage_weights.py "$PAIR_DIR"
```

## GPU pilot and assembly

On the GPU host mount the kit and snapshot locally. Run the pilot on a BF16-capable GPU with enough memory for the 14B transformer, activations and VAE. Component offload also needs host RAM. The runtime check reports capabilities, not peak memory.

```sh
python -m stink_studio engines
python -m stink_studio.production sample "$KIT" --take 2 --weights "$PAIR_DIR" --offload
```

Inspect takes/02/preview.mp4 and its PNGs for the upward arc, spread fingers, shoes, tail, outline stability and moon. Check take 10 for fingertip contact. Compare real speed at 60 fps. Playback rate alone cannot guarantee smooth motion. Keep only approved takes. Move rejected directories aside before retrying. A change of direction or seed needs a rebuilt plan.

```sh
python -m stink_studio.production sample "$KIT" --all --weights "$PAIR_DIR" --offload
python -m stink_studio.production finish "$KIT" out/assembled
python -m stink_studio.production verify "$KIT" out/assembled
```

The batch retains one pipeline, verifies saved takes before reuse and rejects changed anchors and mixed snapshots. Interrupted takes have no published directory. Assembly copies the retained PNGs in order and muxes a 1280 × 720 H.264 review movie with stereo AAC. Preserve originals, takes and the kit to repeat verification.

Review all 600 frames, especially the ten joins and the moments around 95, 146, 262, 326, 395, 447 and 531. The verifier checks timestamps, decoded uniqueness and export SSIM against each source PNG. Review flags use 128 × 72 RGB measurements of endpoint difference, palette, edge loss, motion spikes, flashes and pace. Pace compares accumulated pixel change with normalized guide travel within a take. Lighting, camera motion and different staging can all cause false positives. Inspect anatomy, reflections, contact, sound sync and continuity by eye and ear even with zero flags.

CPU testing covers planning, resume logic, encoding and verification. Sampling quality, memory use and actual render time await a GPU pilot.
