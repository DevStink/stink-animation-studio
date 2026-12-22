# Sound design

Follow [Add sound to a shot](../README.md#add-sound-to-a-shot) to render *Moonrise*. Open `audio.wav` in a timeline at time zero or play the MP4. The mix and its cue sheet are generated locally from the [audio preset](../examples/moonrise.audio.json) and the character rig.

## Editing the mix

Copy the preset. For an effects-only pass, remove `score` and set `level` to 5.7. Use the new preset in `sound` with a fresh output path. To return to silent rendering, remove the top-level `audio` field from the shot. All imagery and keys stay intact.

| Control | Use |
|---|---|
| `seed` | Repeatable noise and wing variations |
| `level` | Linear gain before soft peak limiting |
| `space` | Stereo reflections for effects and music |
| `wind`, `city` | Independent outdoor ambience levels |
| `motions` | Local point, layer, gain and speed in pixels per second for fabric movement |
| `triggers` | Sounds attached to a drawing change or contact transition |
| `score` | Timed notes with a separate gain and integer ticks per second |

The schema is [stink/audio/1](../stink_studio/audio.schema.json). Sound shots use `stink/2`, up to 120 seconds and 32 million synthesized event samples before overlap. The renderer produces 16-bit stereo PCM at 48 kHz. Video export uses FFmpeg with librsvg, libx264, AAC and ffprobe.

## Action cues

A drawing cue fires when a layer enters a specific drawing. Repeated exposures of the same drawing count once. Optional `speed` sets the velocity at which the cue reaches full gain. For a contact cue, match the pin's part, landmark and local offset. The engine compares the prop's local origin in world space with that point each frame. A distance at or below the specified pixel threshold means contact. Use `enter` on the first attached frame and `leave` on the first free frame. Use `wing`, `blink`, `touch` or `lift` for either cue type.

Moonrise uses a subtle chime to mark the butterfly’s glow. At 60 fps the landing starts on tick 110 at sample 88000. The final attached frame is 224. Release starts on tick 225 at sample 180000. At 100 fps those two events move to ticks 183 and 374. Inspect `cues.json` for exact positions, gains, stereo placement and motion curves.

## Music

The original 80 bpm score uses a 1000 Hz clock. Each `at` value in this preset is in milliseconds. Use MIDI note numbers for `keys`, `bass` and `pluck`. The fixed percussion voices `kick`, `brush` and `hat` ignore pitch. Pan ranges from −1 on the left to 1 on the right. The music clock stays independent of the render frame rate.

Looping shots wrap note tails and reflections. The final frame acts as the previous state for tick zero. Single plays fade at the edges. All event times use absolute sample indices, rounded once. The end tick is exclusive.

## Full HD

To make a 1920 × 1080 master from the 60 fps output, render the vector frames directly at that size and use the same mix.

```sh
ffmpeg -n -framerate 60 -width 1920 -height 1080 -i out/scored/frame-%06d.svg -i out/scored/audio.wav -map 0:v:0 -map 1:a:0 -c:v libx264 -pix_fmt yuv420p -crf 16 -c:a aac -b:a 384k -movie_timescale 48000 -movflags +faststart out/moonrise-sound.mp4
```
