"""Local video diffusion. Runtime locations and devices come only from the CLI."""
from hashlib import sha256
from pathlib import Path
from importlib.metadata import PackageNotFoundError, version

from .pipeline import file_digest
from .project import fields, number, read_json, require


def check_request(doc):
    fields(doc, "shot", ["format", "mode", "prompt", "seed", "width", "height", "fps",
                         "frames", "steps", "guidance"], ["negative", "soundtrack"])
    require(doc["format"] == "stink/generation/1", "generation", "unsupported format")
    require(doc["mode"] in ("text", "image", "endpoints"), "mode", "unknown conditioning")
    for name in ("prompt", "negative"):
        if name in doc:
            s = doc[name]
            require(isinstance(s, str) and 0 < len(s.strip()) <= 2000 and s.isprintable(),
                    name, "expected a single line of text")
    for name in ("width", "height"):
        number(doc[name], name, 128, 1280, True)
        require(doc[name] % 16 == 0, name, "expected a multiple of 16")
    number(doc["seed"], "seed", 0, 2**32-1, True)
    number(doc["guidance"], "guidance", 1, 20)
    number(doc["steps"], "steps", 1, 100, True)
    number(doc["fps"], "fps", 1, 60, True)
    number(doc["frames"], "frames", 5, 161, True)
    require(doc["frames"] % 4 == 1, "frames", "expected four times an integer plus one")


def runtime():
    packages = {}
    for name in ("torch", "diffusers", "transformers", "safetensors", "accelerate",
                 "ftfy", "sentencepiece", "Pillow"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    cuda = bf16 = False
    if packages["torch"]:
        import torch
        cuda = torch.cuda.is_available()
        bf16 = cuda and torch.cuda.is_bf16_supported()
    return {"packages": packages, "cuda": cuda, "bfloat16": bf16}


def checkpoint(path, mode):
    """Identify a trusted local snapshot by file content, independent of its location."""
    require(path is not None and Path(path).is_dir(), "weights", "expected local model directory")
    root = Path(path)
    index = read_json(root / "model_index.json")
    expected = "WanPipeline" if mode == "text" else "WanImageToVideoPipeline"
    require(isinstance(index, dict) and index.get("_class_name") == expected,
            "weights", f"expected {expected}")
    config = read_json(root / "transformer" / "config.json")
    require(isinstance(config, dict) and config.get("in_channels") == (16 if mode == "text" else 36),
            "weights", "expected a compatible 2.1 transformer")
    require(config.get("pos_embed_seq_len") == (514 if mode == "endpoints" else None),
            "weights", "first/last conditioning mismatch")
    parts = ["vae", "text_encoder", "transformer"]
    if mode != "text":
        parts.append("image_encoder")
    for name in parts:
        require(any(p.is_file() and p.stat().st_size > 8
                    for p in (root/name).glob("*.safetensors")), name, "missing safetensors")
    fingerprint = sha256()
    for file in sorted(root.rglob("*")):
        if file.is_file() and not any(p.startswith(".") for p in file.relative_to(root).parts):
            require(file.suffix.lower() not in (".py", ".bin", ".pt", ".pth", ".pkl", ".ckpt"),
                    "weights", "use a data-only safetensors snapshot")
            fingerprint.update(file.relative_to(root).as_posix().encode()+b"\0")
            fingerprint.update(bytes.fromhex(file_digest(file)))
    return {"pipeline": expected, "snapshot_sha256": fingerprint.hexdigest()}


def inputs(mode, first, last):
    require((first is not None, last is not None) ==
            {"text": (False, False), "image": (True, False), "endpoints": (True, True)}[mode],
            "conditioning", "supply exactly the requested keyframes")
    result = {}
    for name, path in (("image", first), ("last_image", last)):
        if path is not None:
            require(path.is_file() and path.stat().st_size <= 32_000_000,
                    name, "expected a local image under 32 MB")
            result[name] = path.read_bytes()
    return result


class Session:
    """Retain one local model across a batch. Metadata is copied for each pair."""
    def __init__(self, weights, mode, offload=False):
        self.config = (Path(weights).resolve(), mode, offload)
        self.pipe, self.info = load(*self.config)


def load(weights, mode, offload):
    info = runtime()
    missing = [name for name, installed in info["packages"].items() if not installed]
    require(not missing, "generation", f"missing optional packages {missing}")
    require(info["bfloat16"], "generation", "requires a BF16-capable CUDA device")
    info.update(checkpoint(weights, mode))
    import torch
    from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanPipeline

    path = str(Path(weights).resolve())
    local = dict(local_files_only=True, use_safetensors=True)
    components = dict(vae=AutoencoderKLWan.from_pretrained(
        path, subfolder="vae", torch_dtype=torch.float32, **local))
    cls = WanPipeline
    if mode != "text":
        from transformers import CLIPVisionModel
        components["image_encoder"] = CLIPVisionModel.from_pretrained(
            path, subfolder="image_encoder", torch_dtype=torch.float32, **local)
        cls = WanImageToVideoPipeline
    pipe = cls.from_pretrained(path, torch_dtype=torch.bfloat16, **components, **local)
    if offload:
        pipe.enable_model_cpu_offload()
    else:
        pipe.to("cuda")
    info["offload"] = offload
    return pipe, info


def infer(doc, weights, first=None, last=None, offload=False, session=None):
    from io import BytesIO
    check_request(doc)
    images = inputs(doc["mode"], first, last)
    require(weights is not None, "generation", "missing weights")
    session = session or Session(weights, doc["mode"], offload)
    require(session.config == (Path(weights).resolve(), doc["mode"], offload),
            "generation", "different model or memory mode")
    pipe, info = session.pipe, session.info.copy()
    import torch
    from PIL import Image, ImageOps

    args = {}
    for key, data in images.items():
        with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as img:
            require(img.width*img.height <= 16777216, key, "image too large")
            args[key] = ImageOps.fit(ImageOps.exif_transpose(img).convert("RGB"),
                                     (doc["width"], doc["height"]), Image.Resampling.LANCZOS)
        info[key+"_sha256"] = sha256(data).hexdigest()
    with torch.inference_mode():
        frames = pipe(prompt=doc["prompt"], negative_prompt=doc.get("negative", ""),
                      width=doc["width"], height=doc["height"], num_frames=doc["frames"],
                      guidance_scale=doc["guidance"], num_inference_steps=doc["steps"],
                      generator=torch.Generator(device="cpu").manual_seed(doc["seed"]),
                      output_type="pil", **args).frames[0]
    require(len(frames) == doc["frames"] and
            all(f.size == (doc["width"], doc["height"]) for f in frames),
            "generation", "unexpected output shape")
    return frames, info
