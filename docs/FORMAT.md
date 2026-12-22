# Project format v1

For projects with an articulated character, see [format v2](CHARACTERS.md).

A project is one UTF-8 JSON object up to 2,000,000 bytes. Save it under any filename. See [the minimal project](../stink_studio/starter.json) and [the structural schema](../stink_studio/project.schema.json). The CLI additionally checks duplicate fields, integer tokens, text, identifiers, vector grammar, cross-field invariants and resource limits.

| Field | Meaning |
|---|---|
| `format` | Literal `stink/1` |
| `name` | 1–100 printable characters |
| `width`, `height` | Even integer pixel dimensions from 16 through 4096 |
| `fps`, `frames` | Integer rate 1–120 and length 1–18,000. Duration is frames divided by fps |
| `background` | Opaque six-digit RGB hex prefixed with # |
| `layers` | 1–128 objects drawn from back to front |

Each layer contains a unique `id` matching `[a-z][a-z0-9_-]{0,47}`, 1–512 `shapes` and 1–4096 `keys`. Positions use pixels with origin at the top left and positive Y down. Layer coordinates are local. Scale around the local origin, rotate clockwise in degrees, then translate. Put geometry around its intended pivot.

Each shape has a `kind`, hex `fill` and optional `opacity` in [0, 1]. Draw order follows the list.

| Kind | Required data |
|---|---|
| `ellipse` | Center `cx`, `cy` and radii `rx`, `ry` |
| `label` | Centered printable `text`, baseline `x`, `y`, font `size`. Local sans-serif glyphs can vary across hosts |
| `path` | `d` with absolute M, L, Q, C and Z commands. Begin with M. Use single spaces between commands and arguments |

Shape positions range from −20,000 to 20,000. Radii and font sizes range from 0.001 to 20,000. Path data is capped at 8192 characters. Each coordinate has an optional minus, one to five digits without leading zeroes, and an optional decimal point followed by one to four digits. Example: `M 0 0 L 90 0 Q 90 60 0 60 Z`.

## Timing

Keys start at `at: 0` and increase strictly. The last key may equal the frame count, which defines a loop boundary without encoding a duplicate final frame. A 600-frame shot at 30 fps uses ticks 0 through 599. The last pose holds if the final key is earlier.

Each key supplies a complete pose. Omitted x, y and angle default to zero. Scale and opacity default to one. Missing fields never inherit the previous key. Translation is bounded by ±20,000, angle by ±3600, scale by 0.001–32 and opacity by 0–1. The outgoing `ease` is linear by default. Use `smooth` for cubic smoothstep or `hold` for an immediate cut at the next key. Angles interpolate numerically to permit multiple turns.

## Render contract

Render to a new local directory. Output includes zero-based, six-digit SVG frames and a canonical manifest with SHA-256 hashes of normalized project JSON, individual SVGs and an optional MP4. Character shots with [audio](AUDIO.md) also include a WAV and a cue sheet, both hashed in the manifest. Estimated SVG output is limited to 512 MB per run. Verify from the same project and studio version. Do not add unrelated files to the run. Use a fresh output path per job.

Verification rebuilds SVG, audio and cue files, checks the manifest, and inspects video dimensions, codec, rate and decoded frame count when present. A changed video alone fails its digest. The manifest is unsigned. It does not prove authorship, compare decoded pixels against the vectors or evaluate artistic quality.
