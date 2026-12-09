"""Prompt layout for one decision and the compositional cache builders.

Layout of prompt t:  S | T_t (one line per admissible tool) | H | D_t
where H is everything of prompt t-1 from ``</tools>`` to its end, and D_t is new.
"""

from __future__ import annotations

from dataclasses import dataclass

import torch

from common import render, segments, sha, tokenize_with_bounds
from engine import KV, Engine, Stats, cacheblend_selector


@dataclass
class Layout:
    ids: list[int]
    s_end: int  # token index where tool lines start
    tool_spans: list[tuple[int, int]]  # token spans per tool line
    r_start: int  # token index of "</tools>"

    @property
    def n(self):
        return len(self.ids)


def layout(tok, system, messages, tools) -> Layout:
    text = render(tok, system, messages, tools)
    seg = segments(text, tools)
    bounds = [seg["S"][1]] + [b for _, b in seg["T"]] + [seg["R"][0]]
    ids, tb = tokenize_with_bounds(tok, text, bounds)
    s_end = tb[0]
    spans, cur = [], s_end
    for b in tb[1 : 1 + len(tools)]:
        spans.append((cur, b))
        cur = b
    return Layout(ids, s_end, spans, tb[-1])


@dataclass
class Pair:
    prev: Layout
    cur: Layout
    h_len: int  # tokens of H
    h_cur: int  # start of H in cur

    @property
    def d_start(self):
        return self.h_cur + self.h_len


def align(prev: Layout, cur: Layout) -> Pair:
    """Check the reuse preconditions (gate G4); raise ValueError if they fail."""
    if prev.ids[: prev.s_end] != cur.ids[: cur.s_end]:
        raise ValueError("S differs")
    h = prev.ids[prev.r_start :]
    h_cur = cur.r_start
    if cur.ids[h_cur : h_cur + len(h)] != h:
        raise ValueError("H not a token-exact continuation")
    if h_cur + len(h) >= cur.n:
        raise ValueError("empty D")
    return Pair(prev, cur, len(h), h_cur)


def lcp(a, b):
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    return i


class ModuleCache:
    """Per-tool KV modules: each tool line computed right after S, nothing else."""

    def __init__(self, E: Engine):
        self.E = E
        self.store = {}
        self.token_layers = 0

    def get(self, stale: KV, s_end: int, s_sha: str, line_ids: list[int]):
        key = (s_sha, tuple(line_ids))
        if key not in self.store:
            kv = stale.clone_prefix(s_end, s_end + len(line_ids))
            st = Stats()
            self.E.compute(kv, torch.arange(s_end, s_end + len(line_ids)), torch.tensor(line_ids), stats=st)
            self.token_layers += st.token_layers
            self.store[key] = (
                kv.K[:, :, s_end:].clone(),
                kv.V[:, :, s_end:].clone(),
            )
        return self.store[key]


@torch.no_grad()
def compose(E: Engine, stale: KV, pair: Pair, scope: str, repair: str, modules: ModuleCache,
            max_new: int = 256, track: list | None = None):
    """Build the cache for prompt t from the stale FULL cache of prompt t-1.

    scope: "H" (tools recomputed, history reused) or "TH" (tool modules + history reused).
    repair: "none" | "epic:<k>" | "cb:<ratio>" | "cb_all" (exact check) .
    Returns (kv, logits, stats, n_reused).
    ``track`` (KV3), if a list, receives the slot indices a repair recomputed at all
    layers (EPIC's chunk starts, CacheBlend's selected rows). It does not change the math.
    """
    prev, cur = pair.prev, pair.cur
    st = Stats()
    kv = E.new_kv(cur.n + max_new + 1)
    s = cur.s_end
    import time

    t0 = time.perf_counter()
    kv.K[:, :, :s] = stale.K[:, :, :s]
    kv.V[:, :, :s] = stale.V[:, :, :s]
    chunks = []  # reused chunks as (start, end) in cur
    if scope == "H":
        E.compute(kv, torch.arange(s, cur.r_start), torch.tensor(cur.ids[s : cur.r_start]), stats=st)
    elif scope == "TH":
        s_sha = sha(cur.ids[:s])
        for a, b in cur.tool_spans:
            mk, mv = modules.get(stale, s, s_sha, cur.ids[a:b])
            kv.K[:, :, a:b] = E.rotate(mk, a - s)
            kv.V[:, :, a:b] = mv
            chunks.append((a, b))
        # "</tools>" belongs to H in both layouts; nothing between the last line and H.
    else:
        raise ValueError(scope)
    h0, h1 = pair.h_cur, pair.d_start
    kv.K[:, :, h0:h1] = E.rotate(stale.K[:, :, prev.r_start : prev.n], h0 - prev.r_start)
    kv.V[:, :, h0:h1] = stale.V[:, :, prev.r_start : prev.n]
    chunks.append((h0, h1))
    n_reused = sum(b - a for a, b in chunks)

    if repair.startswith("epic:"):
        k = int(repair.split(":")[1])
        idx = torch.cat([torch.arange(a, min(b, a + k)) for a, b in chunks])
        E.compute(kv, idx, torch.tensor([cur.ids[i] for i in idx.tolist()]), stats=st)
        if track is not None:
            track.extend(idx.tolist())
    elif repair.startswith("cb:") or repair == "cb_all":
        ratio = 1.0 if repair == "cb_all" else float(repair.split(":")[1])
        idx = torch.cat([torch.arange(a, b) for a, b in chunks])
        sel = (lambda *a: torch.ones(idx.numel(), dtype=torch.bool, device=E.dev)) if repair == "cb_all" \
            else cacheblend_selector(ratio)
        if track is not None:
            inner = sel

            def sel(*a):
                keep = inner(*a)
                track.extend(idx[keep.to(idx.device)].tolist())
                return keep
        E.compute(kv, idx, torch.tensor([cur.ids[i] for i in idx.tolist()]), select=sel, stats=st)
    elif repair != "none":
        raise ValueError(repair)

    hl = E.compute(kv, torch.arange(h1, cur.n), torch.tensor(cur.ids[h1:]), stats=st)
    kv.n = cur.n
    st.t_prefill = E._sync(t0)
    return kv, E.logits(hl), st, n_reused
