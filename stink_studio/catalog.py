"""Read the versioned source map without importing external code."""
from importlib.resources import files
import json
import re

from .project import IDENT, require


def inventory():
    records = json.loads(files(__package__).joinpath("sources.json").read_text("utf-8"))
    caps, repos = set(), set()
    for row in records:
        cap, repo = row["capability"], row["source"]
        require(IDENT.fullmatch(cap) and cap not in caps and repo not in repos,
                "inventory", "invalid or duplicate entry")
        caps.add(cap)
        repos.add(repo)
        require(all(re.fullmatch(r"[0-9a-f]{40}", row[key])
                    for key in ("revision", "code_sha", "license_sha")),
                cap, "invalid source identifier")
        require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
                and all(part not in {"", ".", ".."} for part in row["code_path"].split("/")),
                cap, "invalid source path")
        require(row["usage"] in {"adapted", "file_exchange", "reference"}
                and (row["usage"] == "adapted") == bool(row.get("function")),
                cap, "invalid source usage")
        require(row["state"] in {"review", "hold"} and row["code"] and row["review"]
                and row["license_url"].startswith(f"https://github.com/{repo}/blob/{row['revision']}/"),
                cap, "invalid license record")
    return records
