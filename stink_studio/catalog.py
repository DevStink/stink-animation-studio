"""Read-only candidate inventory. Entries cannot register executable code."""
from importlib.resources import files
import json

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
        require(row["state"] in {"review", "hold"} and row["code"] and row["review"]
                and row["license_url"].startswith(f"https://github.com/{repo}/blob/"),
                cap, "invalid license record")
    return records
