# Architecture

The source of truth is the authored project. All timing uses integer frame indices. The renderer has no clock, network, secrets or model cache.

1. `project.py` parses a closed JSON format. It rejects unknown properties and accepts a restricted vocabulary of vector commands.
2. `timeline.py` uses binary search to sample independent transforms and reports the render plan.
3. `composition.py` serializes validated shapes once and samples each layer at the requested tick. Labels are escaped.
4. `pipeline.py` stages outputs next to the destination. It publishes the run by renaming the completed directory after encoding succeeds. Use one writer per destination.
5. `encoding.py` is the optional local video adapter. It sends fixed filenames to tools on PATH without a shell. Preview export needs the SVG decoder and an H.264 encoder.
6. `framing.py` calculates frame sizes, grayscale values and highlight limits. `keyframes.py` rasterizes selected ticks through local FFmpeg and stages PNGs together with any pair prompt.
7. `catalog.py` reads pinned source revisions and file IDs. Rendering and packaging run independently of the optional Git submodules.

## Extension boundary

Expose the requested capability, such as pose control, in a project. Keep vendor selection, paths and build settings in the local runtime. Do not accept command strings from content. Add a capability only with a runnable implementation, sample, failure test, provenance and licensing review. Record unavailable backends explicitly. Never silently replace a missing model with a simulated result.

## Proposed next step

Character profiles would define reference assets, drawing substitutions, anatomical landmarks and approved poses in a new versioned format. Preserve existing v1 timing and loading. Reference artwork, private datasets and credentials stay outside this distribution.
