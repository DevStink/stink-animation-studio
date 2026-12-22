# Environment, lighting and visual effects

In *Moonrise*, the glow travels with the butterfly. Watch Pip's index finger brighten on approach and the shadows under the fringe and chin follow the head turn.

## Render the shot

Run these commands from the checkout with fresh output paths.

```sh
python -m stink_studio bake examples/rooftop-wave.json examples/visitor.motion.json out/performance.json --fps 60
python -m stink_studio stage out/performance.json examples/moonrise.environment.json out/moonrise.json
python -m stink_studio rig out/moonrise.json --master examples/rooftop-wave.json
python -m stink_studio render out/moonrise.json out/moonrise --mp4
python -m stink_studio verify out/moonrise.json out/moonrise
```

Play `out/moonrise/preview.mp4`. For a silent Full HD copy, rasterize the vectors directly at the larger size.

```sh
ffmpeg -n -framerate 60 -width 1920 -height 1080 -i out/moonrise/frame-%06d.svg -an -c:v libx264 -pix_fmt yuv420p -crf 16 -movflags +faststart out/moonrise-hd.mp4
```

## Design another look

Copy [the preset](../examples/moonrise.environment.json). Run `stage` again with the same performance and a fresh destination. It embeds the new environment in a self-contained `stink/2` project. Original paths, drawings, poses and keys stay editable. To restore the unlit version, remove the top-level `environment` field.

Start with `format` set to `stink/environment/1` and an unsigned 32-bit integer `seed`. Each section below is optional. Use canvas pixels, six-digit hex RGB colors, and values from 0 to 1 for opacity, amount, mist, bloom, pulse and vignette. See the [schema](../stink_studio/environment.schema.json) for structural limits. The CLI also checks layer names, depth order and canvas bounds.

### Set the depth

- `sky.replace` selects the backmost scenery layer. Set `top`, `horizon` and `base` for the gradient. Position the moon with `moon` and tune its `radius` and `color`. Set `stars` to zero for a bare sky.
- `planes` gives each scenery layer a horizontal `drift` amplitude of up to one quarter of the frame width. Nearer buildings usually travel farther. Use `tint`, `amount` and `mist` for aerial perspective. Optional `windows` matches an exact fill and varies the brightness of the window lights.
- Scenery moves independently of the rig. The character root and attached parts cannot serve as sky or drifting planes.

### Light the character

Group layers once each in `surfaces`. Mix an `ambient` color into the art with `amount`. Set the upper-left edge color with `rim` and its thickness with `width`. A width of zero keeps the original contour. Lower `response` on dark cloth and raise it on reflective surfaces.

Attach one moving `light` to a layer with a local `offset`. Its world-space `radius` stays constant as the layer scales. `power` drives the reflected color, `pulse` modulates it over whole `cycles`, and `bloom` controls the soft glow around the source. Source opacity scales the light. For an existing prop with baked glow, `replace_halo` suppresses only translucent ellipses of the matching fill on that prop during rendering.

For each shadow choose a foreground `caster` and an underlying `receiver`, both listed in surfaces. Set the resting `offset`, `color`, `opacity` and `softness`. Increase `travel` to push the shadow away from a nearby light. The cast follows the exposed drawing and is masked to the receiving silhouette. These are directed 2D shadow pairs.

### Direct smoke and particles

Use `before` to place an emitter just behind a layer. Omit it for the foreground. Each emitter uses `count`, `size`, `color`, `opacity`, horizontal `wind`, upward `rise` and integer `cycles` per shot. Smoke adds an `origin` and sideways `spread`. For clear silhouettes, keep foreground sources near the lower corners. Finish with `vignette` for edge shading.

## Review

At 60 fps compare ticks 0, 110, 154, 224, 255 and 359. Try setting `light.power` to zero and compare the fingertip at 154. Remove the shadows section to check the collar. For a 600-frame regression, bake at 100 fps. Contact then spans ticks 183 through 373 inclusive. The project duration stays six seconds.
