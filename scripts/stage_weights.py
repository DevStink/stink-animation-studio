"""Opt-in CPU download. Fixed upstream revision, explicit allowlist, no project input."""
from argparse import ArgumentParser
import hashlib
from pathlib import Path
import shutil
from stink_studio.generation import checkpoint
from stink_studio.pipeline import file_digest
from stink_studio.project import require

REPO = "Wan-AI/Wan2.1-FLF2V-14B-720P-diffusers"
REV = "17c30769b1e0b5dcaa1799b117bf20a9c31f59d7"


def files():
    targets = {"model_index.json", "scheduler/scheduler_config.json", "image_encoder/config.json",
               "image_encoder/model.safetensors", "vae/config.json", "vae/diffusion_pytorch_model.safetensors"}
    for folder, group in (
        ("tokenizer", ["special_tokens_map.json", "spiece.model", "tokenizer.json", "tokenizer_config.json"]),
        ("image_processor", ["merges.txt", "preprocessor_config.json", "special_tokens_map.json",
                             "tokenizer.json", "tokenizer_config.json", "vocab.json"])):
        targets.update(f"{folder}/{n}" for n in group)
    for folder, base, total in [("text_encoder", "model", 5), ("transformer", "diffusion_pytorch_model", 14)]:
        targets.update([f"{folder}/config.json", f"{folder}/{base}.safetensors.index.json"])
        targets.update(f"{folder}/{base}-{i:05}-of-{total:05}.safetensors" for i in range(1, total+1))
    return targets


def check_blob(path, entry):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != entry.size:
        return False
    if entry.lfs:
        return file_digest(path) == entry.lfs.sha256
    require(entry.size < 50_000_000, "weights", "unexpected large git blob")
    git = hashlib.sha1(f"blob {entry.size}\0".encode()+path.read_bytes(), usedforsecurity=False)
    return git.hexdigest() == entry.blob_id


def stage(root):
    from huggingface_hub import model_info, hf_hub_download
    root.mkdir(parents=True, exist_ok=True)
    targets = files()
    require(not root.is_symlink() and all(not p.is_symlink() and
            (p.is_dir() or p.relative_to(root).parts[0] == ".cache" or
             p.relative_to(root).as_posix() in targets) for p in root.rglob("*")),
            "weights", "use a dedicated snapshot directory")
    info = model_info(REPO, revision=REV, files_metadata=True, token=False)
    entries = {e.rfilename: e for e in info.siblings}
    require(info.sha == REV and targets <= entries.keys(), "weights", "revision or file list mismatch")
    pending = [n for n in sorted(targets) if not check_blob(root/n, entries[n])]
    total = sum(entries[n].size for n in pending)
    print(f"{len(pending)} files to download, {total:,} bytes")
    require(shutil.disk_usage(root).free > total+2**30, "weights", "insufficient disk")
    for n in pending:
        hf_hub_download(REPO, filename=n, revision=REV, local_dir=root,
                        token=False, force_download=(root/n).exists())
        require(check_blob(root/n, entries[n]), n, "upstream digest mismatch")
    print(REV, checkpoint(root, "endpoints"))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    stage(parser.parse_args().directory)
