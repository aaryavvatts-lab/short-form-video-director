#!/usr/bin/env python3
"""Merge the catalog (data/skills.json) with what is installed into local/registry.json.

Skills installed after the catalog was written are picked up automatically when their
description is about video work, so the router never needs editing for a new skill.
"""
import json, re
from pathlib import Path
import lib
from classify import classify
from stages import STAGES

VIDEO = r"video|animat|storyboard|voice[- ]?over|captions?|subtitle|motion graphic|shorts\b|reels?\b|sound effect"


def catalog():
    return json.loads((lib.ROOT / "data" / "skills.json").read_text())


def inventory_sources():
    out, f = {}, lib.ROOT / "local" / "inventory.md"
    if f.exists():
        for line in f.read_text().splitlines():
            m = re.match(r"^([\w.-]+/[\w.-]+): (.*)$", line)
            if m:
                for n in re.findall(r"/([\w:.-]+)", m[2]):
                    out.setdefault(n, "https://github.com/" + m[1])
    return out


def inventory_names():
    f = lib.ROOT / "local" / "inventory.md"
    if not f.exists():
        return {}
    out, cat = {}, 0
    for line in f.read_text().splitlines():
        m = re.match(r"## (\d+)\.", line)
        if m:
            cat = int(m[1])
        elif cat:
            for n in re.findall(r"(?:^|\s)/([\w:.-]+)", line):
                out.setdefault(n, cat)
    return out


def build(env=None):
    env = env or lib.environment()
    installed, sources = lib.installed_skills(), inventory_sources()
    records = {r["name"]: dict(r, origin="catalog") for r in catalog()}
    for name, category in inventory_names().items():
        records.setdefault(name, {"name": name, "category_id": category, "origin": "inventory"})
    for name, info in installed.items():
        if name not in records and name != lib.ROOT.name and re.search(VIDEO, info["description"], re.I):
            records[name] = {"name": name, "category_id": 0, "origin": "discovered"}
    for name, r in records.items():
        info = installed.get(name)
        if info:  # the skill's own text is better evidence than the catalog snapshot
            r.update(classify(name, r.get("category_id", 0), info["description"]))
            r.update(path=info["path"], purpose=info["description"][:400], duplicates=info["duplicates"])
        else:
            for k, v in classify(name, r.get("category_id", 0), "").items():
                r.setdefault(k, v)
        if name in sources:
            r["source"] = sources[name]
        r["status"], r["status_reason"] = lib.status(r, installed, env)
        outputs = [o for s in STAGES.values() if s[3] in r["stages"][:1] for o in s[2]]
        r["outputs"] = outputs
    return list(records.values())


def main():
    records = build()
    by_stage = {}
    for r in records:
        if r["status"] in lib.USABLE and r["stages"]:
            by_stage.setdefault(r["stages"][0], []).append(r["name"])
    for r in records:
        r["alternatives"] = [n for n in by_stage.get((r["stages"] or [None])[0], []) if n != r["name"]][:3]
    out = lib.ROOT / "local"
    out.mkdir(exist_ok=True)
    (out / "registry.json").write_text(json.dumps(records, indent=1))
    count = {}
    for r in records:
        count[r["status"]] = count.get(r["status"], 0) + 1
    print(len(records), "skills in the local registry", count,
          "| discovered beyond catalog:", sum(r["origin"] == "discovered" for r in records))


if __name__ == "__main__":
    main()
