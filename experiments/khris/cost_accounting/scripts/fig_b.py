"""Figure B: cost of refused calls in KV6, KV7, KV8 (REQUEST §3)."""
from __future__ import annotations

import stats

PRIMARY = {"blocked", "refused_procedure"}
NAME_PREFIX = '<tool_call>\n{"name": "'
SCOPE = ("Counts only the refused decision itself; the later turns a refusal causes (re-planning, owed calls, "
         "extra decisions) are not attributed to it. See decisions per episode for extra turns.")


def classify(dec: dict, domain_tools: set) -> tuple[bool, bool]:
    """(primary, secondary) refusal flags for one decision."""
    o = dec["outcome"]
    if o in PRIMARY:
        return True, True
    if o == "refused_unlisted":
        real = dec.get("call_name") in domain_tools
        return real, True
    if o == "other_domain":
        return False, True
    return False, False


def mask_flags(dec: dict) -> tuple[bool, bool]:
    """(any override, name rewrite) from the decode-time mask's override log."""
    log = dec.get("mask_override_log") or []
    if not log:
        return False, False
    name = False
    for e in log:
        s = (e.get("seg") or "") + (e.get("top") or "")
        if s.startswith(NAME_PREFIX) and len(s) > len(NAME_PREFIX):
            name = True
    return True, name


def native_tools(full_list_episodes: list[dict]) -> dict:
    out = {}
    for e in full_list_episodes:
        for d in e["decisions"]:
            out.setdefault(e["key"][0], set()).update(d.get("tools_shown") or [])
    return out


def _per_episode(eps, tools, which):
    """Per-episode (refused numerators, totals) for gen time, output tokens, computed prompt."""
    rows = []
    for e in eps:
        t = tools.get(e["key"][0], set())
        num = [0.0, 0.0, 0.0]
        den = [0.0, 0.0, 0.0]
        for d in e["decisions"]:
            g = d["t_prefill"] + d["t_decode"]
            v = (g, float(d["n_out"]), float(d["prompt_computed"]))
            flag = classify(d, t)[which]
            for i in range(3):
                den[i] += v[i]
                if flag:
                    num[i] += v[i]
        rows.append((num, den))
    return rows


def arm_row(eps: list[dict], tools: dict, B=5000, seed=20261207) -> dict:
    eps = [e for e in eps if not e.get("error")]
    n_dec = sum(len(e["decisions"]) for e in eps)
    row = {"n_episodes": len(eps), "n_decisions": n_dec, "decisions_per_episode": n_dec / len(eps)}
    prim = sec = m_any = m_name = 0
    for e in eps:
        t = tools.get(e["key"][0], set())
        for d in e["decisions"]:
            p, s = classify(d, t)
            prim += p
            sec += s
            a, nm = mask_flags(d)
            m_any += a
            m_name += nm
    row.update(refused_primary=prim, refused_secondary=sec, mask_override_decisions=m_any,
               mask_name_rewrite_decisions=m_name)
    for which, suffix in ((0, ""), (1, "_secondary")):
        per = _per_episode(eps, tools, which)
        for i, nm in enumerate(("share_gen_time", "share_out_tokens", "share_computed_prompt")):
            est, lo, hi = stats.ratio_ci([r[0][i] for r in per], [r[1][i] for r in per], B=B, seed=seed)
            row[nm + suffix], row[nm + suffix + "_lo"], row[nm + suffix + "_hi"] = est, lo, hi
    return row


def contrast(eps_a: list[dict], eps_b: list[dict], tools: dict, B=5000, seed=20261207):
    """Paired (by task key) difference in primary share of generation time, A − B."""
    a = {e["key"]: e for e in eps_a if not e.get("error")}
    b = {e["key"]: e for e in eps_b if not e.get("error")}
    keys = sorted(set(a) & set(b))
    pa = _per_episode([a[k] for k in keys], tools, 0)
    pb = _per_episode([b[k] for k in keys], tools, 0)
    est, lo, hi = stats.paired_diff_ci([r[0][0] for r in pa], [r[1][0] for r in pa],
                                       [r[0][0] for r in pb], [r[1][0] for r in pb], B=B, seed=seed)
    return est, lo, hi, len(keys)
