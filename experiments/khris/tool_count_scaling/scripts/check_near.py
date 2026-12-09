"""Automatic checks on configs/distractors_near.json; prints a per-domain table and writes
configs/near_review.md for the user's manual review (gate G4)."""

from __future__ import annotations

import hashlib
import json
import re

from common import DOMAINS, ROOT

NEAR_FILE = ROOT / "configs" / "distractors_near.json"


def jaccard(a: str, b: str) -> float:
    wa, wb = set(re.findall(r"[a-z0-9]+", a.lower())), set(re.findall(r"[a-z0-9]+", b.lower()))
    return len(wa & wb) / len(wa | wb) if wa | wb else 0.0


def main():
    from distractors import registry_tools

    near = json.loads(NEAR_FILE.read_text())
    sha = hashlib.sha256(NEAR_FILE.read_bytes()).hexdigest()
    lines = [f"# Near distractors for review (gate G4)\n\nFile `configs/distractors_near.json`, sha256 `{sha}`.",
             "Rubric: `configs/near_rubric.md`. Each row: the distractor and the real tool it shadows.",
             "Mark any row that a model could reasonably use for the SOP task (a synonym), and any",
             "that looks off-domain. Max description overlap with any real tool is shown (must be < 0.6).\n"]
    for d in DOMAINS:
        real = {t["name"]: t for t in registry_tools(d)}
        lines.append(f"## {d} ({len(near[d])} distractors)\n\n| # | Distractor | Shadows | Description | max overlap |\n|---|---|---|---|---|")
        for i, t in enumerate(near[d], 1):
            ov = max(jaccard(t["description"], r["description"]) for r in real.values())
            lines.append(f"| {i} | `{t['name']}` | `{t['shadows']}` | {t['description']} | {ov:.2f} |")
        lines.append("")
        print(d, len(near[d]), "max overlap", round(max(max(jaccard(t["description"], r["description"]) for r in real.values()) for t in near[d]), 2))
    (ROOT / "configs" / "near_review.md").write_text("\n".join(lines))
    print("sha256", sha)


if __name__ == "__main__":
    main()
