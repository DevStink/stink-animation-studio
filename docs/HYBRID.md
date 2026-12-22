# Rooftop Chase

The [chase project](../examples/rooftop-chase.hybrid.json) combines authored timing, a side-view vector rig, dynamic follow-through and procedural scenery. The template has one fixed sequence of actions. It runs offline with Python 3.11+ on CPU. No model files are required.

## Render and review

Choose a new output directory. The optional MP4 needs FFmpeg with librsvg, libx264 and AAC, plus ffprobe. Reserve about 3 GB of free space for a 1080p run. Temporary raw video strips are removed after export.

```sh
python -m stink_studio doctor
python -m stink_studio hybrid examples/rooftop-chase.hybrid.json out/take --mp4
python -m stink_studio check-hybrid examples/rooftop-chase.hybrid.json out/take --compare
```

For a vector-only run with stereo sound, omit both flags. Open the SVG frames from 000000 to 000599. The project uses a 60 Hz clock with 800 stereo sample pairs per tick. The ten-second endpoint is exclusive.

## Edit a take

Keep `format` at `stink/chase/1`, `fps` at 60 and `frames` at 600. Try setting `jump` to 135 and `wind` to 1.5. Render to a fresh directory and compare the flight arc and hair motion.

| Control | Meaning |
| --- | --- |
| width, height | 16:9 canvas from 320 × 180 through 1920 × 1080. Use even dimensions for MP4. |
| stride, jump | Forward speed of 6–8.4 scene units per tick and jump height control of 125–167. The gap follows the stride. |
| seed, wind, swarm | Unsigned 32-bit scene seed, wind strength 0–2, particle count 24–220. |
| camera | Keys of [tick, horizontal lead, vertical center, zoom] in a 960 × 540 view. Roof level is zero and negative y points up. |
| look | Keys of [tick, head angle in degrees], from −35 to 35. |
| audio | Stereo ambience, mix level, sound seed and musical events. Motion adds footsteps, flutters, contact sounds and fabric. |

Start both key tracks at zero. Use increasing ticks. Keep the head and butterfly centers inside the framing margins. Watch the feet leave the roof at tick 95 and land at 146, the nose contact at 262–326, the fingertip at 395–447 and the burst at 531. Review these transitions at playback speed and in adjacent stills.

## Read the checks

`motion.json` records segment errors, step anchors, joint changes, contact errors and framing per tick. `cues.json` lists the sample positions used for `audio.wav`. Verification regenerates the frames, motion and sound and checks them against the files and manifest. A preview also gets stream, count and duration checks.

`--compare` needs the FFmpeg SSIM filter. It checks each presentation timestamp, rejects duplicate decoded pictures and compares each decoded frame against the rasterized SVG. The minimum accepted combined SSIM is 0.95. This measures export fidelity. Evaluate acting, silhouettes, overlaps and perceived timing visually.
