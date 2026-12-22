# Sources and credits

[Frame preparation](stink_studio/framing.py) runs locally. [PNG export](stink_studio/keyframes.py) uses the installed [FFmpeg](https://www.ffmpeg.org/legal.html). Video verification uses ffprobe. The optional video runtime is installed separately.

## Optional video models

[Local inference](stink_studio/generation.py) uses the public [Diffusers pipeline API](https://huggingface.co/docs/diffusers/api/pipelines/wan) with PyTorch, Transformers, Accelerate, safetensors, Pillow, SentencePiece and ftfy. The [video extra](pyproject.toml) lists the packages. The distribution contains the adapter and example requests. Operators supply their own local snapshots.

The following Wan-AI model cards identify the intended checkpoint families and list Apache-2.0 as of 2026-12-22.

- Text input · [2.1 T2V 1.3B](https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B-Diffusers)
- First frame · [2.1 I2V 14B 480P](https://huggingface.co/Wan-AI/Wan2.1-I2V-14B-480P-Diffusers)
- First and last frames · [2.1 FLF2V 14B 720P](https://huggingface.co/Wan-AI/Wan2.1-FLF2V-14B-720P-diffusers)

The optional [snapshot helper](scripts/stage_weights.py) uses [huggingface_hub](https://github.com/huggingface/huggingface_hub/blob/main/LICENSE) (Apache-2.0) to fetch [revision 17c3076](https://huggingface.co/Wan-AI/Wan2.1-FLF2V-14B-720P-diffusers/commit/17c30769b1e0b5dcaa1799b117bf20a9c31f59d7) into operator storage.

## Adapted functions

- **long motion** · [lllyasviel/FramePack](https://github.com/lllyasviel/FramePack/blob/97fe5dbe06ac1f337ece08935b1076a35eefeeb9/diffusers_helper/bucket_tools.py) · [Apache-2.0](https://github.com/lllyasviel/FramePack/blob/97fe5dbe06ac1f337ece08935b1076a35eefeeb9/LICENSE) — `motion_size` ports the 640 size table and tie handling to width-first coordinates.
- **pose control** · [lllyasviel/ControlNet](https://github.com/lllyasviel/ControlNet/blob/ed85cd1e25a5ed592f7d8178495b4483de0331bf/annotator/util.py) · [Apache-2.0](https://github.com/lllyasviel/ControlNet/blob/ed85cd1e25a5ed592f7d8178495b4483de0331bf/LICENSE) — `guide_size` extracts the short-edge and grid calculation from `resize_image`.
- **coloring** · [lllyasviel/style2paints](https://github.com/lllyasviel/style2paints/blob/a0d164d6a8a69fa4a87139bcd193291057f4ca39/V2/server/ai.py) · [Apache-2.0](https://github.com/lllyasviel/style2paints/blob/a0d164d6a8a69fa4a87139bcd193291057f4ca39/LICENSE) — `grayscale` converts the `ToGray` tensor weights to rounded 8-bit RGB arithmetic.
- **relighting** · [lllyasviel/IC-Light](https://github.com/lllyasviel/IC-Light/blob/bcf3f29ca85be8a4686215f477b546f5030be8b7/gradio_demo.py) · [Apache-2.0](https://github.com/lllyasviel/IC-Light/blob/bcf3f29ca85be8a4686215f477b546f5030be8b7/LICENSE) — `cover` computes the scale and center crop for FFmpeg using the geometry from `resize_and_center_crop`.
- **line enhancement** · [bloc97/Anime4K](https://github.com/bloc97/Anime4K/blob/7684e9586f8dcc738af08a1cdceb024cc184f426/glsl/Restore/Anime4K_Clamp_Highlights.glsl) · [MIT](https://github.com/bloc97/Anime4K/blob/7684e9586f8dcc738af08a1cdceb024cc184f426/LICENSE) — `clamp_highlights` converts the shader’s horizontal and vertical five-sample maxima and luma correction into CPU passes on RGB bytes.
- **interpolation** · [hzwer/ECCV2022-RIFE](https://github.com/hzwer/ECCV2022-RIFE/blob/5d8adbdd40e12c2c8f91930eff838aebe561c086/inference_video.py) · [MIT](https://github.com/hzwer/ECCV2022-RIFE/blob/5d8adbdd40e12c2c8f91930eff838aebe561c086/LICENSE) — `padded_size` adapts scale-one alignment for right and bottom padding in FFmpeg.
- **rigging** · [opentoonz/opentoonz](https://github.com/opentoonz/opentoonz/blob/c09fc4483c18d1ae985f31ac593c92a156e47e5d/toonz/sources/include/tgeometry.h) · [BSD-3-Clause](https://github.com/opentoonz/opentoonz/blob/c09fc4483c18d1ae985f31ac593c92a156e47e5d/LICENSE.txt) — [`compose`](stink_studio/rig.py) adapts the parent–child matrix product from the documented TAffine formulas to SVG coefficient order.
- **drawing** · [tahoma2d/tahoma2d](https://github.com/tahoma2d/tahoma2d/blob/0ca33cb8af95d8b1648889d336e50e23dd9cfb2b/toonz/sources/include/tgeometry.h) · [BSD-3-Clause](https://github.com/tahoma2d/tahoma2d/blob/0ca33cb8af95d8b1648889d336e50e23dd9cfb2b/LICENSE.txt) — [`project_point`](stink_studio/rig.py) adapts the point transform used to locate joints and landmarks from the documented TAffine formulas to SVG coefficient order.

## File exchange

- **inbetweening** · [Doubiiu/ToonCrafter](https://github.com/Doubiiu/ToonCrafter/blob/b0c47ff339c5e5ec45b84d0c6587850f242d41ef/scripts/evaluation/inference.py) · [Apache-2.0](https://github.com/Doubiiu/ToonCrafter/blob/b0c47ff339c5e5ec45b84d0c6587850f242d41ef/LICENSE) — `pair` writes ordered PNGs and one prompt for the interpolation input format of `load_data_prompts`.

## Additional source references

These 11 projects are linked for development. Their engines are inactive.

- **motion generation** · [guoyww/AnimateDiff](https://github.com/guoyww/AnimateDiff/blob/e92bd5671ba62c0d774a32951453e328018b7c5b/scripts/animate.py) · [Apache-2.0](https://github.com/guoyww/AnimateDiff/blob/e92bd5671ba62c0d774a32951453e328018b7c5b/LICENSE.txt)
- **workflow** · [Comfy-Org/ComfyUI](https://github.com/Comfy-Org/ComfyUI/blob/ded9fbf06d2d1225e03399edb772ca5f7beef75d/main.py) · [GPL-3.0](https://github.com/Comfy-Org/ComfyUI/blob/ded9fbf06d2d1225e03399edb772ca5f7beef75d/LICENSE)
- **storyboard** · [HVision-NKU/StoryDiffusion](https://github.com/HVision-NKU/StoryDiffusion/blob/8de45e424887766fdd84dc917436ff8605f00149/gradio_app_sdxl_specific_id_low_vram.py) · [Apache-2.0](https://github.com/HVision-NKU/StoryDiffusion/blob/8de45e424887766fdd84dc917436ff8605f00149/LICENSE)
- **expression** · [KlingAIResearch/LivePortrait](https://github.com/KlingAIResearch/LivePortrait/blob/9b294b3d0536135442ea73cb01e6cb3ca7029dd3/inference.py) · [MIT with model caveat](https://github.com/KlingAIResearch/LivePortrait/blob/9b294b3d0536135442ea73cb01e6cb3ca7029dd3/LICENSE)
- **lip sync** · [bytedance/LatentSync](https://github.com/bytedance/LatentSync/blob/a229c3948406bc2cf6eaf4873e662e70c6a04746/scripts/inference.py) · [Apache-2.0](https://github.com/bytedance/LatentSync/blob/a229c3948406bc2cf6eaf4873e662e70c6a04746/LICENSE)
- **avatar** · [pkhungurn/talking-head-anime-3-demo](https://github.com/pkhungurn/talking-head-anime-3-demo/blob/8946939ec7b417f443d7b0e3fcd97384313fcdb8/tha3/app/manual_poser.py) · [MIT](https://github.com/pkhungurn/talking-head-anime-3-demo/blob/8946939ec7b417f443d7b0e3fcd97384313fcdb8/LICENSE)
- **restoration** · [xinntao/Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN/blob/a4abfb2979a7bbff3f69f58f58ae324608821e27/inference_realesrgan_video.py) · [BSD-3-Clause](https://github.com/xinntao/Real-ESRGAN/blob/a4abfb2979a7bbff3f69f58f58ae324608821e27/LICENSE)
- **postprocessing** · [k4yt3x/video2x](https://github.com/k4yt3x/video2x/blob/7db9c18d6278bbad9c3eda0e4e4ae210f9a688eb/src/libvideo2x.cpp) · [AGPL-3.0](https://github.com/k4yt3x/video2x/blob/7db9c18d6278bbad9c3eda0e4e4ae210f9a688eb/LICENSE)
- **music** · [ACE-Music/ACE-Step](https://github.com/ACE-Music/ACE-Step/blob/2571b814cadfee592e10db0daa14a629148981e9/acestep/pipeline_ace_step.py) · [Apache-2.0](https://github.com/ACE-Music/ACE-Step/blob/2571b814cadfee592e10db0daa14a629148981e9/LICENSE)
- **sound effects** · [hkchengrex/MMAudio](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/demo.py) · [MIT](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/LICENSE)
- **speech** · [litagin02/Style-Bert-VITS2](https://github.com/litagin02/Style-Bert-VITS2/blob/66de777e06392c0f313600be03c43ef96658b244/style_bert_vits2/tts_model.py) · [AGPL-3.0](https://github.com/litagin02/Style-Bert-VITS2/blob/66de777e06392c0f313600be03c43ef96658b244/LICENSE)

## Inspect a source

Each link points to a specific file at the revision recorded in [sources.json](stink_studio/sources.json). The 20 optional Git submodules use the same revisions. To inspect one locally, run `git submodule update --init -- upstream/pose_control` from a Git checkout.

<details>
<summary>Component and model notes</summary>

The review states below refer to full engines and related assets. The eight adaptations above use utility code only.

- **inbetweening** (review) — The official model card also names Apache-2.0. Pin the exact checkpoint and check base models and assets before distribution. [Reference](https://huggingface.co/Doubiiu/ToonCrafter)
- **long_motion** (review) — Review the separate video model, encoders and their geographic and commercial terms. The repository license alone does not cover all downloads.
- **motion_generation** (hold) — README states academic use. Resolve the scope of that statement and rights to motion and base weights before any promotional use.
- **rigging** (review) — Check thirdparty and stuff/library/mypaint brushes individually. Preserve notices and do not imply endorsement.
- **drawing** (review) — Check thirdparty and brush licenses separately. Preserve the full contributor notice and non-endorsement terms.
- **workflow** (review) — Review combined-work and corresponding source obligations before distribution. Check custom nodes and weights separately.
- **pose_control** (review) — Review the base model, pose detectors, conditioning weights and annotator licenses independently.
- **coloring** (hold) — README reserves rights to pretrained models and binary releases. Exclude those artifacts without permission.
- **relighting** (hold) — The default BRIA RMBG 1.4 component has a noncommercial restriction. Replace it or obtain appropriate rights and check other weights.
- **storyboard** (review) — Verify each base model, identity encoder, adapter and input image. Code terms alone do not clear these assets.
- **expression** (hold) — The license calls out InsightFace detection models for noncommercial research only. Replace them or secure rights before commercial use.
- **lip_sync** (review) — Check face analysis, speech components and model files separately. Record performer permissions.
- **avatar** (review) — Model files are CC BY 4.0. Credit the creator, link the license and note modifications when applicable. Example images have separate terms.
- **line_enhancement** (review) — Keep copyright and permission notices with copies. Check shader packages for separate components.
- **interpolation** (review) — Retain the notice for code copies. Verify the exact separately downloaded model and runtime.
- **restoration** (review) — Preserve notices and disclaimer including binary documentation. Check the specific weights, face restoration and dependencies separately.
- **postprocessing** (review) — Assess distribution and network source obligations for modified versions. Review all bundled models, codecs and libraries.
- **music** (review) — The v1 3.5B model card lists Apache-2.0. Review the selected release and rights to prompts, recordings, lyrics and voices. [Reference](https://huggingface.co/ACE-Music/ACE-Step-v1-3.5B)
- **sound_effects** (hold) — Official checkpoints are CC BY-NC 4.0. Exclude them from promotional and commercial use without separate permission. [Reference](https://huggingface.co/hkchengrex/MMAudio)
- **speech** (review) — The text/user_dict module is LGPL v3. Review service, redistribution, voice model terms and speaker consent independently. [Reference](https://github.com/litagin02/Style-Bert-VITS2/blob/master/LGPL_LICENSE)

</details>

<details>
<summary>Independent implementation options</summary>

- **inbetweening** — Interpolate authored poses with curves and hand-drawn breakdowns.
- **long_motion** — Split a timeline into overlapping authored shots with explicit continuity checks.
- **motion_generation** — Implement authored motion curves and camera tracks.
- **rigging** — Use a parent transform tree with local pivots and replaceable pose drawings.
- **drawing** — Store editable strokes and timed drawing exposures.
- **workflow** — Compose typed operations into a local job graph with a queue.
- **pose_control** — Use artist-authored joint constraints and silhouette guides.
- **coloring** — Fill closed paths from an artist-selected palette.
- **relighting** — Use separate light masks and animated color layers over original art.
- **storyboard** — Reference reusable character sheets and per-shot palettes.
- **expression** — Drive eyes and mouth from keyed expression drawings.
- **lip_sync** — Place mouth drawings from manually timed phonemes.
- **avatar** — Pose a layered portrait with limited rotation and expression controls.
- **line_enhancement** — Implement edge-aware scaling from a documented filter design.
- **interpolation** — Sample the vector timeline at new times and preserve hard cuts.
- **restoration** — Re-render source vectors at target resolution.
- **postprocessing** — Compose independent local exporters and frame checks.
- **music** — Sequence original notes and synthesis parameters.
- **sound_effects** — Time original procedural noise, envelopes and licensed sound cues against events.
- **speech** — Use consented recordings and timed dialogue clips.

</details>

## License texts

The studio includes [Apache License 2.0](LICENSE) for the original code and the four Apache-licensed adaptations.

<details>
<summary>Highlight clamp · Anime4K</summary>

```text
MIT License

Copyright (c) 2019-2021 bloc97
All rights reserved.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

</details>

<details>
<summary>Frame padding · ECCV2022-RIFE</summary>

```text
MIT License

Copyright  (c)  Megvii  Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

</details>

<details>
<summary>Character geometry · opentoonz/opentoonz</summary>

```text
Some of code in this repository is derived from thirdparty libraries.
For files in the "thirdparty" directory: Please consult with the licenses in the appropriate READMEs or source codes.
For files in the "stuff/library/mypaint brushes" directory: Please see the licenses in stuff/library/mypaint brushes/Licenses.txt.
For portions adapted from Tahoma2D: Please see the notices in stuff/doc/Tahoma2D-LICENSE.txt.

- - - - - - - - - - - - - - - -

OpenToonz

All contributions by DWANGO:
Copyright (c) 2016 - 2026, DWANGO Co., Ltd.
All rights reserved.

All other contributions:
Copyright (c) 2016 - 2026, the respective contributors.
All rights reserved.

Each contributor holds copyright over their respective contributions.
The project versioning (Git) records all such contribution source information.


LICENSE

BSD 3-Clause "New" or "Revised" License

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

</details>

<details>
<summary>Character geometry · tahoma2d/tahoma2d</summary>

```text
Some of code in this repository is derived from thirdparty libraries.
For files in the "thirdparty" directory: Please consult with the licenses in the appropriate READMEs or source codes.
For files in the "stuff/library/mypaint brushes" directory: Please see the licenses in stuff/library/mypaint brushes/Licenses.txt.

- - - - - - - - - - - - - - - -

Tahoma2D

All contributions by John Dancel:
Copyright (c) 2016 - 2023, John Dancel
All rights reserved.

All contributions by Jeremy Bullock:
Copyright (c) 2016 - 2023, Jeremy Bullock
All rights reserved.

All contributions by DWANGO:
Copyright (c) 2016 - 2023, DWANGO Co., Ltd.
All rights reserved.

All other contributions:
Copyright (c) 2016 - 2023, the respective contributors.
All rights reserved.

Each contributor holds copyright over their respective contributions.
The project versioning (Git) records all such contribution source information.


LICENSE

BSD 3-Clause "New" or "Revised" License

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

</details>
