"""Check KV6's vendored ACORN and ContrAgent against the upstream git commits.

For each repo, list the blobs tracked at the reference clone's HEAD (KV2's clones carry
the .git directories), hash KV6's copy with `git hash-object`, and report files that
differ, files missing from KV6, and files in KV6 that upstream does not track.

Usage: python -I verify_vendor.py <kv6_vendor_dir> <reference_clone_parent_dir>
"""
import subprocess
import sys
from pathlib import Path


def tracked(ref: Path):
    out = subprocess.run(["git", "-C", str(ref), "ls-tree", "-r", "HEAD"],
                         capture_output=True, text=True, check=True).stdout
    rows = {}
    for line in out.splitlines():
        meta, rel = line.split("\t", 1)
        mode, typ, sha = meta.split()
        if typ == "blob":
            rows[rel] = sha
    return rows


def main():
    vendor, refparent = Path(sys.argv[1]), Path(sys.argv[2])
    for name in ("ACORN", "ContrAgent"):
        ref = refparent / name
        head = subprocess.run(["git", "-C", str(ref), "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
        want = tracked(ref)
        mine = vendor / name
        have = {str(p.relative_to(mine)) for p in mine.rglob("*") if p.is_file()}
        missing = sorted(set(want) - have)
        extra = sorted(have - set(want))
        present = sorted(set(want) & have)
        hashes = subprocess.run(["git", "hash-object", "--stdin-paths"],
                                input="\n".join(str(mine / r) for r in present),
                                capture_output=True, text=True, check=True).stdout.split()
        differ = [r for r, h in zip(present, hashes) if h != want[r]]
        print(f"== {name} upstream HEAD {head}")
        print(f"tracked={len(want)} present={len(present)} identical={len(present) - len(differ)} "
              f"differ={len(differ)} missing={len(missing)} extra_untracked={len(extra)}")
        for r in differ:
            print("  DIFF", r)
        tops = {}
        for r in missing:
            top = "/".join(r.split("/")[:2]) if "/" in r else r
            tops[top] = tops.get(top, 0) + 1
        for t, n in sorted(tops.items()):
            print(f"  MISSING {n:4d} files under {t}")
        for r in extra:
            print("  EXTRA", r)


if __name__ == "__main__":
    main()
