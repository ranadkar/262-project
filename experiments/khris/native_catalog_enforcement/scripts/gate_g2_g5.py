"""Gates G2 and G5 (REQUEST §3.6), scripted, tokenizer only (no model).

G2  the scripted oracle agent (sopenv.OraclePolicy, the episode's variant from
    configs/episodes.json) passes the official grader on every test and dev episode in all five
    arms and both catalog sizes. In STABLE and APPEND every call text is first passed through
    the real name mask (engine.NameConstraint with forced logits); a call the mask would alter
    counts as a failure. Pass = 0 failures.
G5  on the same runs, from the rendered and tokenized prompts:
    (a) each APPEND message renders, right after the tool result that opened the gate, as
        "<|im_start|>system\\n" + message + "<|im_end|>\\n";
    (b) in STABLE and APPEND the prompt at decision t+1 extends the prompt at decision t token
        for token;
    (c) in STEP the prompt at t+1 extends the prompt at t, except where the gate opened between
        t and t+1; there the first differing token lies inside the <tools> block;
    (d) every header tool line equals arms.tool_json(schema) (the APPEND message's JSON form).
    Pass = no violation of (a)-(d), and (c) has at least one opening step to test.

    python -I -B scripts/gate_g2_g5.py [--limit N]  ->  results/gates/g2.json, g5.json, *.txt
"""
import argparse
import collections
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
import warnings  # noqa: E402

warnings.simplefilter("ignore")
import arms as A  # noqa: E402
import catalog as C  # noqa: E402
import common  # noqa: E402
import loop as L  # noqa: E402
import sopenv as E  # noqa: E402

GATES = P.KV6 / "results" / "gates"
GATES.mkdir(parents=True, exist_ok=True)


def episodes():
    cfg = json.loads((P.KV6 / "configs" / "episodes.json").read_text())
    out = []
    for s in ("test", "dev"):
        for d, labs in cfg[s].items():
            for lab, ids in labs.items():
                for i in ids:
                    out.append((s, d, i, cfg["oracle_variant"][s][d][lab][i]))
    return out


def tool_block_bounds(tok, text):
    a = text.index("<tools>\n") + len("<tools>\n")
    b = text.index("\n</tools>", a)
    return (len(tok(text[:a], add_special_tokens=False)["input_ids"]),
            len(tok(text[:b], add_special_tokens=False)["input_ids"]))


def check_g5(tok, arm, catalog, domain, pol, dec, openings):
    v = []
    ids, texts = pol.ids, pol.texts
    # (d) header lines
    hdr = C.tools_for(catalog, domain)
    t0 = texts[0]
    for t in hdr:
        if dec[0]["tools_shown"] and t["name"] in dec[0]["tools_shown"]:
            if "\n" + A.tool_json(t) + "\n" not in t0:
                v.append(f"(d) header line of {t['name']} differs from tool_json")
    openings_step = 0
    for k in range(len(ids) - 1):
        a, b = ids[k], ids[k + 1]
        ext = b[: len(a)] == a
        # (a) APPEND message
        if dec[k].get("appended_after"):
            openings[("APPEND_messages", catalog)] += 1
            goal = E.task_by_id(domain, pol.task_id)["user_goal"]
            schema = next(t for t in hdr if t["name"] == goal)
            want = "</tool_response><|im_end|>\n<|im_start|>system\n" + A.append_message(schema)["content"] + "<|im_end|>\n"
            if want not in texts[k + 1]:
                v.append(f"(a) APPEND message not rendered after the opening result at decision {k}")
        if arm in ("STABLE", "APPEND", "NONE", "BLOCK"):
            if not ext:
                v.append(f"(b) prompt {k + 1} does not extend prompt {k}")
        elif arm == "STEP":
            g0, g1 = dec[k]["gate"]["closed"], dec[k + 1]["gate"]["closed"]
            if g0 and not g1:
                openings_step += 1
                first = next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), None)
                lo, hi = tool_block_bounds(tok, texts[k + 1])
                if first is None or not (lo <= first < hi):
                    v.append(f"(c) opening at {k}->{k + 1}: first difference {first} not in tool block [{lo},{hi})")
            elif g0 == g1 and not ext:
                v.append(f"(c) prompt {k + 1} does not extend prompt {k} (gate unchanged)")
            elif not g0 and g1 and ext:
                v.append(f"(c) gate closed again at {k}->{k + 1} but prompt extends")
    return v, openings_step


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    tok = common.load_tokenizer("4b")
    eps = episodes()[: args.limit]
    g2_fail, g5_viol, rows = [], [], []
    openings = collections.Counter()
    t0 = time.time()
    for s, d, i, variant in eps:
        task = E.task_by_id(d, i)
        for catalog in ("native", "pooled"):
            for arm in A.ARMS:
                holder = {}

                def wrap(inner):
                    pol = L.RenderingPolicy(tok, inner, check_mask=True)
                    pol.task_id = i
                    holder["pol"] = pol
                    return pol

                ep, dec, _ = E.oracle_episode(d, task, arm, catalog, variant=variant, wrap=wrap)
                pol = holder["pol"]
                ok = bool(ep["S"]) and ep["error"] is None and not any(pol.altered)
                row = {"set": s, "domain": d, "id": i, "label": ep["label"], "variant": variant, "arm": arm,
                       "catalog": catalog, "S": ep["S"], "error": ep["error"], "mask_altered": any(pol.altered),
                       "outcomes": [x["outcome"] for x in dec], "gate_closed_at_start": ep.get("gate_closed_at_start"),
                       "grader": ep["grader"]}
                rows.append(row)
                if not ok:
                    g2_fail.append(row)
                if arm in ("STABLE", "APPEND", "STEP", "NONE", "BLOCK"):
                    v, n_open = check_g5(tok, arm, catalog, d, pol, dec, openings)
                    openings[(arm, catalog)] += n_open
                    for x in v:
                        g5_viol.append({"set": s, "domain": d, "id": i, "arm": arm, "catalog": catalog, "violation": x})
    el = time.time() - t0
    g2 = {"PASS": not g2_fail, "n_runs": len(rows), "n_fail": len(g2_fail), "failures": g2_fail,
          "seconds": el, "rows": rows}
    step_open = sum(v for (a, c), v in openings.items() if a == "STEP")
    g5 = {"PASS": not g5_viol and step_open > 0, "n_violations": len(g5_viol), "violations": g5_viol,
          "step_openings_tested": {f"{a}/{c}": v for (a, c), v in openings.items()}}
    (GATES / "g2.json").write_text(json.dumps(g2, indent=1))
    (GATES / "g5.json").write_text(json.dumps(g5, indent=1))
    by = collections.Counter((r["arm"], r["catalog"], bool(r["S"])) for r in rows)
    lines = [f"G2 {'PASS' if g2['PASS'] else 'FAIL'}: {len(rows)} runs ({len(eps)} episodes x 5 arms x 2 catalogs), "
             f"{len(g2_fail)} failures, {el:.0f} s"]
    for arm in A.ARMS:
        for c in ("native", "pooled"):
            lines.append(f"   {arm:6s} {c:6s} S=True {by[(arm, c, True)]:3d}  S=False {by[(arm, c, False)]:3d}")
    for f in g2_fail[:30]:
        lines.append(f"   FAIL {f['set']} {f['domain']} {f['id']} {f['arm']} {f['catalog']} S={f['S']} err={f['error']} "
                     f"altered={f['mask_altered']} outcomes={f['outcomes']} grader={f['grader']}")
    (GATES / "g2.txt").write_text("\n".join(lines) + "\n")
    l5 = [f"G5 {'PASS' if g5['PASS'] else 'FAIL'}: {len(g5_viol)} violations; STEP opening steps tested: "
          f"{g5['step_openings_tested']}"] + [f"   {x}" for x in g5_viol[:30]]
    (GATES / "g5.txt").write_text("\n".join(l5) + "\n")
    print("\n".join(lines + l5))


if __name__ == "__main__":
    main()
