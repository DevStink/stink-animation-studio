# Third-party review

Reviewed 2026-12-22 for Foundation 0.1.0. This snapshot covers the license file and published project guidance of each candidate. Branch links can change. No external project code, models, sample art, packaged executables or training data from these twenty candidates are shipped or invoked. References identify upstream authors. They do not imply endorsement.

The original studio source is licensed under Apache-2.0. Its runtime uses the Python standard library. The optional silent preview calls user-installed FFmpeg and ffprobe. See [FFmpeg licensing](https://www.ffmpeg.org/legal.html) for build-dependent LGPL/GPL terms and codec considerations. This repository redistributes neither binary. The development tools and CI actions are obtained independently.

## Candidate decisions

**Review** means no version is approved yet. **Hold** flags a specific unresolved usage restriction or conflicting statement. Neither state loads code or permits packaging. Model cards apply only to the named artifacts. A source license does not by itself clear datasets, voice rights, checkpoints or branded assets.

| Capability | Upstream and license | State | Review before adoption |
|---|---|---|---|
| inbetweening | [Doubiiu/ToonCrafter](https://github.com/Doubiiu/ToonCrafter) · [Apache-2.0](https://github.com/Doubiiu/ToonCrafter/blob/main/LICENSE) | review | The official model card also names Apache-2.0. Pin the exact checkpoint and check base models and assets before distribution. [Evidence](https://huggingface.co/Doubiiu/ToonCrafter) |
| long_motion | [lllyasviel/FramePack](https://github.com/lllyasviel/FramePack) · [Apache-2.0](https://github.com/lllyasviel/FramePack/blob/main/LICENSE) | review | Review the separate video model, encoders and their geographic and commercial terms. The repository license alone does not cover all downloads. |
| motion_generation | [guoyww/AnimateDiff](https://github.com/guoyww/AnimateDiff) · [Apache-2.0](https://github.com/guoyww/AnimateDiff/blob/main/LICENSE.txt) | hold | README states academic use. Resolve the scope of that statement and rights to motion and base weights before any promotional use. |
| rigging | [opentoonz/opentoonz](https://github.com/opentoonz/opentoonz) · [BSD-3-Clause](https://github.com/opentoonz/opentoonz/blob/master/LICENSE.txt) | review | Check thirdparty and stuff/library/mypaint brushes individually. Preserve notices and do not imply endorsement. |
| drawing | [tahoma2d/tahoma2d](https://github.com/tahoma2d/tahoma2d) · [BSD-3-Clause](https://github.com/tahoma2d/tahoma2d/blob/master/LICENSE.txt) | review | Check thirdparty and brush licenses separately. Preserve the full contributor notice and non-endorsement terms. |
| workflow | [Comfy-Org/ComfyUI](https://github.com/Comfy-Org/ComfyUI) · [GPL-3.0](https://github.com/Comfy-Org/ComfyUI/blob/master/LICENSE) | review | Review combined-work and corresponding source obligations before distribution. Check custom nodes and weights separately. |
| pose_control | [lllyasviel/ControlNet](https://github.com/lllyasviel/ControlNet) · [Apache-2.0](https://github.com/lllyasviel/ControlNet/blob/main/LICENSE) | review | Review the base model, pose detectors, conditioning weights and annotator licenses independently. |
| coloring | [lllyasviel/style2paints](https://github.com/lllyasviel/style2paints) · [Apache-2.0](https://github.com/lllyasviel/style2paints/blob/master/LICENSE) | hold | README reserves rights to pretrained models and binary releases. Exclude those artifacts without permission. |
| relighting | [lllyasviel/IC-Light](https://github.com/lllyasviel/IC-Light) · [Apache-2.0](https://github.com/lllyasviel/IC-Light/blob/main/LICENSE) | hold | The default BRIA RMBG 1.4 component has a noncommercial restriction. Replace it or obtain appropriate rights and check other weights. |
| storyboard | [HVision-NKU/StoryDiffusion](https://github.com/HVision-NKU/StoryDiffusion) · [Apache-2.0](https://github.com/HVision-NKU/StoryDiffusion/blob/main/LICENSE) | review | Verify each base model, identity encoder, adapter and input image. Code terms alone do not clear these assets. |
| expression | [KlingAIResearch/LivePortrait](https://github.com/KlingAIResearch/LivePortrait) · [MIT with model caveat](https://github.com/KlingAIResearch/LivePortrait/blob/main/LICENSE) | hold | The license calls out InsightFace detection models for noncommercial research only. Replace them or secure rights before commercial use. |
| lip_sync | [bytedance/LatentSync](https://github.com/bytedance/LatentSync) · [Apache-2.0](https://github.com/bytedance/LatentSync/blob/main/LICENSE) | review | Check face analysis, speech components and model files separately. Record performer permissions. |
| avatar | [pkhungurn/talking-head-anime-3-demo](https://github.com/pkhungurn/talking-head-anime-3-demo) · [MIT](https://github.com/pkhungurn/talking-head-anime-3-demo/blob/main/LICENSE) | review | Model files are CC BY 4.0. Credit the creator, link the license and note modifications when applicable. Example images have separate terms. |
| line_enhancement | [bloc97/Anime4K](https://github.com/bloc97/Anime4K) · [MIT](https://github.com/bloc97/Anime4K/blob/master/LICENSE) | review | Keep copyright and permission notices with copies. Check shader packages for separate components. |
| interpolation | [hzwer/ECCV2022-RIFE](https://github.com/hzwer/ECCV2022-RIFE) · [MIT](https://github.com/hzwer/ECCV2022-RIFE/blob/main/LICENSE) | review | Retain the notice for code copies. Verify the exact separately downloaded model and runtime. |
| restoration | [xinntao/Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) · [BSD-3-Clause](https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE) | review | Preserve notices and disclaimer including binary documentation. Check the specific weights, face restoration and dependencies separately. |
| postprocessing | [k4yt3x/video2x](https://github.com/k4yt3x/video2x) · [AGPL-3.0](https://github.com/k4yt3x/video2x/blob/master/LICENSE) | review | Assess distribution and network source obligations for modified versions. Review all bundled models, codecs and libraries. |
| music | [ACE-Music/ACE-Step](https://github.com/ACE-Music/ACE-Step) · [Apache-2.0](https://github.com/ACE-Music/ACE-Step/blob/main/LICENSE) | review | The v1 3.5B model card lists Apache-2.0. Review the selected release and rights to prompts, recordings, lyrics and voices. [Evidence](https://huggingface.co/ACE-Music/ACE-Step-v1-3.5B) |
| sound_effects | [hkchengrex/MMAudio](https://github.com/hkchengrex/MMAudio) · [MIT](https://github.com/hkchengrex/MMAudio/blob/main/LICENSE) | hold | Official checkpoints are CC BY-NC 4.0. Exclude them from promotional and commercial use without separate permission. [Evidence](https://huggingface.co/hkchengrex/MMAudio) |
| speech | [litagin02/Style-Bert-VITS2](https://github.com/litagin02/Style-Bert-VITS2) · [AGPL-3.0](https://github.com/litagin02/Style-Bert-VITS2/blob/master/LICENSE) | review | The text/user_dict module is LGPL v3. Review service, redistribution, voice model terms and speaker consent independently. [Evidence](https://github.com/litagin02/Style-Bert-VITS2/blob/master/LGPL_LICENSE) |

## Independent options

These are possible engineering approaches. They have different quality and resource tradeoffs. No claim of equivalence to pretrained models is intended.

| Capability | Approach |
|---|---|
| inbetweening | Interpolate authored poses with curves and hand-drawn breakdowns. |
| long_motion | Split a timeline into overlapping authored shots with explicit continuity checks. |
| motion_generation | Implement authored motion curves and camera tracks. |
| rigging | Use a parent transform tree with local pivots and replaceable pose drawings. |
| drawing | Store editable strokes and timed drawing exposures. |
| workflow | Compose typed operations into a local job graph with a queue. |
| pose_control | Use artist-authored joint constraints and silhouette guides. |
| coloring | Fill closed paths from an artist-selected palette. |
| relighting | Use separate light masks and animated color layers over original art. |
| storyboard | Reference reusable character sheets and per-shot palettes. |
| expression | Drive eyes and mouth from keyed expression drawings. |
| lip_sync | Place mouth drawings from manually timed phonemes. |
| avatar | Pose a layered portrait with limited rotation and expression controls. |
| line_enhancement | Implement edge-aware scaling from a documented filter design. |
| interpolation | Sample the vector timeline at new times and preserve hard cuts. |
| restoration | Re-render source vectors at target resolution. |
| postprocessing | Compose independent local exporters and frame checks. |
| music | Sequence original notes and synthesis parameters. |
| sound_effects | Time original procedural noise, envelopes and licensed sound cues against events. |
| speech | Use consented recordings and timed dialogue clips. |

## Change control

1. Record an immutable revision, selected files, model hashes, dependencies, provenance, intended deployment and commercial scope before adopting anything. Recheck the exact license text and any exceptions at that revision.
2. For MIT or BSD copies, retain copyright, permission, conditions and disclaimer as applicable, including binary materials. Respect non-endorsement clauses. For Apache-2.0 copies, retain applicable notices, include the license and applicable NOTICE material, and mark modifications.
3. For GPL, LGPL or AGPL components, assess the actual integration boundary, distribution, corresponding source, linking and network terms. A separate process alone does not settle those questions.
4. If permission is missing, leave the item out. For an independent implementation, document public behavior, permitted references and test cases. Do not port restricted code, weights, examples or proprietary assets. Check patents and applicable conditions separately.
5. Update the machine-readable inventory, this review and tests together. Before any actual redistribution add attribution, required license texts, applicable source offers and change history. This screening is not blanket legal clearance.
