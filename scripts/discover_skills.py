#!/usr/bin/env python3
"""Build the full local registry: one record per catalogued skill."""
import json, re, sys
import lib

STAGES = {1: ["animation", "editing"], 2: ["animation"], 3: ["animation", "assets"], 4: ["animation", "motion"],
          5: ["animation", "storyboard"], 6: ["hook", "script"], 7: ["research"], 8: ["script"], 9: ["storyboard"],
          10: ["direction"], 11: ["voiceover"], 12: ["voiceover", "captions"], 13: ["editing"], 14: ["sound"],
          15: ["editing", "motion"], 16: ["editing"], 17: ["render", "qc"], 18: ["assets"]}
IO = {"research": ("topic", "research.md, sources.json"), "hook": ("research.md", "hook options"),
      "script": ("research.md, hook", "script.md"), "direction": ("script.md", "creative-brief.md"),
      "voiceover": ("script.md", "voiceover.wav, word-timestamps.json"),
      "storyboard": ("script.md, word-timestamps.json", "storyboard.json"), "assets": ("storyboard.json", "asset-manifest.json"),
      "animation": ("storyboard.json, assets", "scene renders"), "motion": ("storyboard.json", "animation-timeline.json"),
      "editing": ("scene renders, voiceover.wav", "edit-decision-list.json"), "sound": ("animation-timeline.json", "sound-cues.json"),
      "captions": ("word-timestamps.json", "captions.srt"), "render": ("edit-decision-list.json", "final.mp4"),
      "qc": ("final.mp4", "quality-report.json")}
NOTE = re.compile(r"ELEVENLABS_API_KEY|FAL_KEY|HEYGEN_API_KEY|GEMINI_API_KEY|OPENAI_API_KEY|MESHY_API_KEY")


def read(name):
    d = lib.SKILLS / name
    text = ""
    if (d / "SKILL.md").exists():
        text = (d / "SKILL.md").read_text(errors="ignore")
    return text


def repos():
    out, inv = {}, lib.ROOT / "local" / "inventory.md"
    if inv.exists():
        for line in inv.read_text().splitlines():
            m = re.match(r"^([\w.-]+/[\w.-]+): (.*)$", line)
            if m:
                for n in re.findall(r"/([\w:.-]+)", m[2]):
                    out.setdefault(n, "https://github.com/" + m[1])
    return out


def main():
    env, cat, source = lib.environment(), lib.catalog(), repos()
    records = []
    for name, c in cat.items():
        text = read(name)
        m = re.search(r"^description:\s*(.+)$", text, re.M)
        desc = m[1].strip().strip("\"'>|") if m else ""
        state, why = lib.status(name, c, env)
        stages = STAGES.get(c, ["assets"])
        need = lib.requirement(name, c)
        records.append({
            "name": name, "repository": source.get(name, "not recorded"), "category": c,
            "purpose": desc[:300] or "see SKILL.md", "secondary": stages[1:], "stages": stages,
            "inputs": IO[stages[0]][0], "outputs": IO[stages[0]][1],
            "dependencies": [t for t in ("ffmpeg", "node", "python") if t in text.lower()],
            "software": need if need and not need.endswith("KEY") else "",
            "services": sorted(set(NOTE.findall(text))),
            "execution": "cloud" if need and need.endswith("KEY") else "local",
            "status": state, "status_reason": why,
            "compatibility": "writes only the outputs of its stage (see production-contracts)",
            "overlaps": "other skills in category %d" % c,
            "select_when": "the current stage is %s and the request matches its purpose" % stages[0],
            "avoid_when": why or "another skill already owns this stage",
            "fallbacks": [n for n, k in cat.items() if k == c and n != name
                          and lib.status(n, k, env)[0] == "AVAILABLE"][:3],
        })
    out = lib.ROOT / "local"
    out.mkdir(exist_ok=True)
    (out / "registry.json").write_text(json.dumps(records, indent=1))
    md = ["# Skill registry (generated; fields are derived from each skill's own files)"]
    for r in records:
        md.append("- /{name} | cat {category} | {status} {status_reason} | {repository}\n  {purpose}".format(**r))
    (out / "registry.md").write_text("\n".join(md) + "\n")
    count = {}
    for r in records:
        count[r["status"]] = count.get(r["status"], 0) + 1
    print(len(records), "skills catalogued", count)


if __name__ == "__main__":
    main()
