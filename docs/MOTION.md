# Motion and animation

A [motion file](../stink_studio/motion.schema.json) describes how to move an existing character. The baker writes an editable `stink/2` shot with ordinary keys. The original project stays intact.

## A Little Visitor

From a checkout, use a new output path for each run.

```sh
python -m stink_studio bake examples/rooftop-wave.json examples/visitor.motion.json out/visitor.json --fps 60
python -m stink_studio rig out/visitor.json --master examples/rooftop-wave.json
python -m stink_studio render out/visitor.json out/visitor --mp4
python -m stink_studio verify out/visitor.json out/visitor
```

The [example](../examples/visitor.motion.json) uses the original 30 fps clock. Pip brings his left hand up and a butterfly settles on the index finger from tick 55 through 112. At 60 fps the contact spans ticks 110 through 224, inclusive. The halo, wing drawings and sparkles are separate vector artwork.

To try an edit, move the wrist target at tick 90 from `[742, 339]` to `[742, 329]` and bake to another file. The shoulder and elbow adjust together. The butterfly should stay on the finger as the hand rises.

### Full HD export

To rasterize the same vector frames at 1920 × 1080, use the 60 fps run above and a local FFmpeg build with the librsvg decoder.

```sh
ffmpeg -n -framerate 60 -width 1920 -height 1080 -i out/visitor/frame-%06d.svg -c:v libx264 -pix_fmt yuv420p -crf 16 -movflags +faststart out/visitor-hd.mp4
```

## Controls

Start with `format` set to `stink/motion/1`, a shot `name` and the master’s `character` ID. Include at least one operation. The optional `poses` list supplies [shot-specific reference poses](CHARACTERS.md). Omitting it retains the master’s reference checks.

Operations run in the order below. Each angle has a single writer. A later operation cannot drive an ancestor of a solved arm or replace a spring input.

### 1. Blend poses

Each item in `gestures` has a `bank` of named local angle maps, a `curve`, and a list of `keys`. All poses within one bank specify the same layers. Split the wrist and digits into different banks to give them independent timing. This example uses a two-frame delay on the last joint.

```json
{
  "bank": {
    "ease": {"index1": 0, "index2": 0},
    "bend": {"index1": -4, "index2": -5}
  },
  "keys": [
    {"at": 0, "pose": "ease"},
    {"at": 70, "pose": "bend"},
    {"at": 180, "pose": "ease"}
  ],
  "curve": "smooth",
  "delay": {"index2": 2}
}
```

Delayed controls wrap in loops and hold their first value before the start of a non-looping shot.

### 2. Reach a target

Each item in `reaches` identifies two adjacent attached parts, `upper` and `lower`. The end landmark on the lower part is `end`. Use `keys` with `at` and canvas-space `xy` coordinates. Choose `bend` as `cw` or `ccw` for the signed turn from first bone to second on the canvas.

The solver uses the actual pivots, scales, parent rotation and rest directions. It rejects unreachable or ambiguous targets and discontinuous solutions. A target that violates joint limits fails the bake. Every solved endpoint must agree with its target within 0.001 canvas pixels.

### 3. Add follow-through

Each item in `springs` drives a local `part` angle toward `bias + gain × driver angle`. Use local degrees, a natural frequency `hz` from 0.05 through half the output frame rate and a damping ratio `damping` from 0.05 through 0.9999. Springs run in list order. The exact damped response uses a constant target over each frame interval. For a loop, the initial position and velocity are solved for a periodic response. A single shot starts at rest.

### 4. Place a prop

Add ordinary unparented drawing layers in `props`. They paint in front of the original scene. A `pins` entry names the new `prop`, an existing `part`, a `landmark` on that part and an `offset` in the part's local coordinates. The offset accounts for the distance between a joint marker and the edge of its artwork.

Use `keys` with `at` and `weight`. Zero keeps the original flight path. One places the prop pivot on the moving attachment point. A pin needs at least one fully attached frame. The optional `path_curve` resamples the free x and y coordinates using the prop's key times. Rotation, scale and drawing exposures remain independently authored.

## Timing and verification

Tracks start at tick zero and advance strictly. Looping motion curves must end at the exclusive frame count with their initial value. The final frame holds the last key in a non-looping shot if the track ends early.

| Curve | Behavior |
|---|---|
| `flow` | Shape-preserving cubic interpolation, continuous velocity through compatible keys |
| `smooth` | Quintic easing with zero velocity and acceleration at both ends |
| `linear` | Constant rate within a segment |
| `hold` | Change at the next key |

Use `--fps` to sample at or above the project rate, up to 120 fps. The duration must map to a whole number of frames. Key times, pose checks, exposures and delays round to the nearest output tick with ties rounded up. Landmark step limits scale with frame duration. The output must fit the project limits of 4096 baked frames and 2 MB.

The command reports maximum reach and contact errors in canvas pixels. The [rig audit](CHARACTERS.md) also checks landmarks, angle limits, hand clearances, poses and master artwork. Use the original motion file to reproduce the target checks after editing. The baked JSON stores the resulting keys.
