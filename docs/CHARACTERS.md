# Character Master and rigging

A `stink/2` project holds one character, its artwork and a timeline. The [Rooftop Wave project](../examples/rooftop-wave.json) doubles as an editable character master. The [v1 format](FORMAT.md) still defines canvas size, frame timing, drawing primitives and key interpolation. See the [v2 schema](../stink_studio/character.schema.json) for structural limits.

## Start a shot

Copy the example to `shot.json`. To delay the first blink, move the first three nonzero exposure times of `gaze` together and update the tick of the `blink` reference pose. Leave the drawing paths unchanged.

```sh
python -m stink_studio validate shot.json
python -m stink_studio rig shot.json --master examples/rooftop-wave.json
python -m stink_studio prepare shot.json out/pose --at 75
```

Master comparison checks character identity, root, part order, shapes, alternate drawings, pivot placement, landmarks, joint links and angle limits. It allows new scene layers, timing, poses and motion thresholds. Use the full audit for delivery. Adding `--at` inspects one frame only.

## Connect layers

Choose the character root in the top-level `character` object. Every attached part must reach this root. Other unparented layers are scenery. Layer order controls what appears in front, even when a parent is drawn later.

A parent declares named coordinates in `landmarks`. This finger segment attaches its base to the palm and gives the next segment an anchor.

```json
{
  "id": "index0",
  "joint": {"parent": "palm", "anchor": "index"},
  "pivot": [0, 0],
  "landmarks": {"tip": [0, -30]},
  "limits": [-25, 15],
  "max_step": 20,
  "keys": [{"at": 0, "angle": -8}, {"at": 30, "angle": -16}],
  "shapes": [
    {"kind": "ellipse", "cx": 0, "cy": -15, "rx": 9, "ry": 19, "fill": "#FFF6E8"}
  ]
}
```

The local pivot defaults to the origin. A root key places its pivot at `x, y`. An attached part omits both translation fields and places its pivot at the chosen landmark. Scale, clockwise rotation and opacity propagate through the chain. Combined scales must stay between 0.000001 and 4096, with world translation bounded by 100 million pixels per axis.

## Switch drawings

The layer's original shapes form its `base` drawing. Add a `drawings` map of names to shape lists and an `exposures` track. For example, a list of `{"at": 0, "drawing": "base"}`, `{"at": 16, "drawing": "closed"}` and `{"at": 19, "drawing": "base"}` keeps the eyes shut for three frames. Exposures start at zero, advance strictly and hold until replaced. Every drawing uses the same anchors.

## Check motion

The `character` object contains an `id`, a `root` layer ID and a nonempty `poses` list. Each pose has a unique `id`, an `at` frame and one or both of `angles` and `drawings`. These maps specify the local angle or drawing expected for each named layer at that frame. Angles match the timeline at six decimal places.

- `limits` sets an inclusive local angle range in degrees.
- `max_step` caps each landmark's travel in canvas pixels per frame. Set `character.loop` to true to include the last-to-first step.
- `character.clearances` holds pairs such as `{"a": "head.cheek", "b": "thumb1.tip", "min": 35}`. The minimum applies to the two points in every frame.

The rig report includes the largest pivot gap, peak travel and the frame of closest approach for each pair. These measurements cover the selected points. Inspect the rendered outlines for contact, foreshortening and expression.
