"""Check vendored ACORN and ContrAgent copies against the upstream git commits.

For each copy, list the blobs tracked at the reference clone's HEAD (KV2's clones carry the
.git directories; read-only git commands only), hash the copy with `git hash-object`, and report
files that differ, files missing, and untracked extras. Adapted from KV6's verify_vendor.py.

Usage: python -I -B verify_vendor.py <out.json> <label>=<vendor_dir> [...]
Each vendor_dir must contain ACORN/ and/or ContrAgent/.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT.parent / "KV2_acorn_kv_reuse" / "vendor"
PINNED = {"ACORN": "416bf9918025e98470d99da3180fe91b3cd37ee3",
          "ContrAgent": "e517b35963bb405923fc627a8c3e49a8084011af"}


def tracked(ref: Path):
    out = subprocess.run(["git", "-C", str(ref), "ls-tree", "-r", "HEAD"],
                         capture_output=True, text=True, check=True).stdout
    rows = {}
    for line in out.splitlines():
        meta, rel = line.split("\t", 1)
        _mode, typ, sha = meta.split()
        if typ == "blob":
            rows[rel] = sha
    return rows


def check(mine: Path, name: str) -> dict:
    ref = REF / name
    head = subprocess.run(["git", "-C", str(ref), "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()
    want = tracked(ref)
    have = {str(p.relative_to(mine)) for p in mine.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts}
    present = sorted(set(want) & have)
    hashes = subprocess.run(["git", "hash-object", "--stdin-paths"],
                            input="\n".join(str(mine / r) for r in present),
                            capture_output=True, text=True, check=True).stdout.split()
    differ = [r for r, h in zip(present, hashes) if h != want[r]]
    missing = sorted(set(want) - have)
    tops: dict[str, int] = {}
    for r in missing:
        top = "/".join(r.split("/")[:2]) if "/" in r else r
        tops[top] = tops.get(top, 0) + 1
    # the code the experiment runs must be complete and identical
    core = {"ACORN": "acorn/", "ContrAgent": "contragent/"}[name]
    code_missing = [r for r in missing if r.startswith(core)]
    harness_missing = [r for r in missing if r.startswith("benchmarks/SOPBench/contragent_eval/")]
    return {"upstream_head": head, "pinned": PINNED[name], "head_is_pinned": head == PINNED[name],
            "tracked": len(want), "present": len(present), "identical": len(present) - len(differ),
            "differ": differ, "missing_by_dir": tops, "code_missing": code_missing,
            "sopbench_harness_missing": len(harness_missing) if name == "ContrAgent" else None,
            "extra_untracked": sorted(have - set(want)),
            "ok": head == PINNED[name] and not differ and not code_missing}


def main():
    out = Path(sys.argv[1])
    res = {}
    for spec in sys.argv[2:]:
        label, d = spec.split("=", 1)
        for name in ("ACORN", "ContrAgent"):
            p = Path(d) / name
            if p.is_dir():
                res[f"{label}/{name}"] = check(p, name)
    res["ALL_OK"] = all(v["ok"] for v in res.values())
    out.write_text(json.dumps(res, indent=1))
    for k, v in res.items():
        if k == "ALL_OK":
            continue
        print(f"{k:28s} ok={v['ok']} head={v['upstream_head'][:7]} identical={v['identical']}/{v['present']} "
              f"differ={len(v['differ'])} code_missing={len(v['code_missing'])} "
              f"missing_files={sum(v['missing_by_dir'].values())} sopbench_harness_missing={v['sopbench_harness_missing']} "
              f"extra={len(v['extra_untracked'])}")
    print("ALL_OK", res["ALL_OK"])


if __name__ == "__main__":
    main()
