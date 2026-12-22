# Architecture

The source of truth is the authored project. All timing uses integer frame indices. The renderer has no clock, network, secrets or model cache.

1. `project.py` parses a closed JSON format. It rejects unknown properties and accepts a restricted vocabulary of vector commands.
2. `timeline.py` uses binary search to sample independent transforms and reports the render plan.
3. `composition.py` serializes validated shapes and samples each layer at the requested tick. Labels are escaped.
4. `pipeline.py` stages outputs next to the destination. It publishes the run by renaming the completed directory after encoding succeeds. Use one writer per destination.
5. `encoding.py` is the optional local video adapter. It sends fixed filenames to tools on PATH without a shell. Preview export needs the SVG decoder and an H.264 encoder.
6. `framing.py` calculates frame sizes, grayscale values and highlight limits. `keyframes.py` rasterizes selected ticks through local FFmpeg and stages PNGs together with any pair prompt.
7. `catalog.py` reads pinned source revisions and file IDs. Rendering and packaging run independently of the optional Git submodules.

## Motion compilation

`kinematics.py` implements interpolation, a damped oscillator and the two-bone solver. `motion.py` samples an authored score, checks the resulting shot against the master, and publishes a new project with an exclusive file link. The [baker](MOTION.md) accepts data only. Its output runs through the same renderer and verifier as a hand-keyed character.

## Extension boundary

Expose the requested capability, such as pose control, in a project. Keep vendor selection, paths and build settings in the local runtime. Do not accept command strings from content. Add a capability only with a runnable implementation, sample, failure test, provenance and licensing review. Record unavailable backends explicitly. Never silently replace a missing model with a simulated result.

## Character pipeline

`rig.py` evaluates the parent graph separately from paint order. A world transform places each local pivot exactly at its parent landmark. The same transform drives SVG rendering and landmark inspection. Tests check the serialized matrices against independently rotated points.

Character projects use [format v2](CHARACTERS.md). Validation checks the data structure and graph. A full rig audit runs before a render, PNG export or verification. Legacy vector projects retain their transform strings and support manifests written by 0.1.0.

## Stage rendering

`environment.py` validates the [preset](ENVIRONMENT.md) against the paint order and rig, then writes a checked copy. `lighting.py` transforms the moving source into each surface’s local coordinates so illumination stays aligned across joints. Shadow masks use the current vector drawings. `atmosphere.py` samples smoke, stars and particles from the seed and normalized shot time. Any tick can be rendered independently.

The stage uses original vector effects and the existing rig transforms. The optional local encoder uses the same SVG frames as the verifier.

## Sound

`audio.py` compiles the same rig states used for picture into sample offsets and continuous gain curves. `synthesis.py` generates the original score and effects in stereo using the standard library. [Sound projects](AUDIO.md) add two files to the atomic render. The optional encoder takes the rendered WAV and requires AAC support for these projects. Verification regenerates both files and checks the encoded stream clocks, sample rate, channel count and audio duration.

## Generative shots and exposure sheets

`generation.py` validates conditioning, identifies the snapshot and passes the seed, prompt and optional reference frames to a lazy-loaded video pipeline. Runtime paths come from CLI flags. The vector renderer stays independent of the optional packages.

`film.py` handles [film timing](GENERATION.md) for sampled images and for drawings supplied as sheets. Both publish PNGs, a manifest and an encoded preview from a temporary directory. The optional stereo score uses the absolute frame clock. Verification checks the recorded assets and can replay the original sheets without a GPU.

## Hybrid chase

`choreography.py` evaluates paths, joint constraints and damped motion at 60 Hz. Each state contains world positions for contact, gaze, camera, wing and limb controls. `cel.py` draws the rig. `rooftop.py` builds a seeded stage once and composes each state by index. `hybrid.py` checks all states before writing output, maps performance events to samples and stages the sequence with its soundtrack and manifest. The [chase recipe](HYBRID.md) uses the existing audio mixer and optional media adapter.
