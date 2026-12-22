# Changelog

## 0.6.2 · Painted keyframes and shot direction · 2026-12-22

- Added offline preparation of six scenes with paired artwork, body and camera timing, a stereo mix and cue samples.
- Added a resumable local sampling batch and a separate opt-in checkpoint download.
- Added checks for shot joins, changes in pacing, image drift, repeated frames and export quality.
- Retained verification for prior films and hybrid performances. GPU sampling awaits hardware validation.

## 0.6.1 · Hybrid animation · 2026-12-22

- Added a CPU chase template with a shared character rig, seeded city, parallax, lighting and a stereo score.
- Added checks for joint motion, roof contacts, butterfly perches and camera framing across 600 ticks.
- Added optional decoded preview comparisons and preserved verification of 0.6.0 films.

## 0.6.0 · Generative animation · 2026-12-22

- Added experimental local video diffusion with text, initial-image and endpoint conditioning.
- Added editable cel exposures, stereo timing, input fingerprints and source replay for film exports.
- Scored six shots of Rooftop Chase with 89 selected drawings, footsteps, air movement, a sneeze and a burst of light.
- Verified the sheet workflow on CPU. CUDA inference awaits a hardware run.

## 0.5.0 · Audio and sound effects · 2026-12-22

- Added drawing cues, contact transitions, motion-driven fabric noise and stereo ambience.
- Added original instruments and a two-bar score for Moonrise.
- Added 48 kHz WAV, cue sheets, optional AAC previews and verification of audio assets and stream timing.
- Kept earlier silent projects and manifests readable.

## 0.4.0 · Environment, lighting and visual effects · 2026-12-22

- Added `stage` and the editable Moonrise preset for character projects.
- Added layered scenery, a moving light, rim lighting, masked cast shadows, drifting smoke and particles.
- Added raster checks and a 600-frame comparison of character geometry and drawing exposures.
- Preserved verification of earlier runs for projects without an environment.

## 0.3.0 · Motion and animation · 2026-12-22

- Added two-bone inverse kinematics, staggered pose blending, four interpolation modes and damped follow-through.
- Added weighted prop attachment and contact checks. The new sample uses the Rooftop Wave character master.
- Added optional higher-rate baking with independent time and geometry checks.
- Kept v1 and v2 projects readable and retained verification of manifests from 0.1.0 and 0.2.0.

## 0.2.0 · Character Master and rigging · 2026-12-22

- Added anchored 2D joints, local pivots, drawing exposures and reference poses.
- Added whole-shot motion checks and design comparison against a master character.
- Included the Rooftop Wave scene with an articulated five-digit hand.
- Preserved v1 project rendering and verification of 0.1.0 manifests.
- Added PNG keyframe export, motion and guide sizes, frame padding, center crop, grayscale and highlight protection.
- Restored the CLI reference and source map with pinned revisions for all twenty optional sources.

## 0.1.0 · Foundation · 2026-12-22

- Added a versioned project format, a structural schema and strict CLI validation.
- Implemented keyframe sampling, vector composition and staged offline export.
- Added optional silent MP4 previews and project-based verification of every SVG.
- Included First Bounce and Night Shift, plus a read-only review of twenty candidate sources.
