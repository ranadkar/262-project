"""Explicit-cache Qwen3 forward for compositional KV reuse.

The cache is one buffer per run: slot i holds token i of the assembled prompt at
position i, for every layer. Any subset of slots can be (re)computed with full causal
attention over the slots before it, which covers full prefill, decode, EPIC's
chunk-start recompute and CacheBlend's selective recompute with one primitive.
Reused keys are re-rotated to their new position with ``rotate``.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import torch
import torch.nn.functional as F


def rotate_half(x):
    x1, x2 = x[..., : x.shape[-1] // 2], x[..., x.shape[-1] // 2 :]
    return torch.cat((-x2, x1), dim=-1)


@dataclass
class KV:
    K: torch.Tensor  # [L, kvh, cap, d]
    V: torch.Tensor
    n: int = 0  # number of filled slots (prompt + generated)

    def clone_prefix(self, n: int, cap: int) -> "KV":
        L, h, _, d = self.K.shape
        K = self.K.new_empty((L, h, cap, d))
        V = self.V.new_empty((L, h, cap, d))
        K[:, :, :n] = self.K[:, :, :n]
        V[:, :, :n] = self.V[:, :, :n]
        return KV(K, V, n)


@dataclass
class Stats:
    token_layers: int = 0  # sum over layers of tokens computed (prefill only)
    t_prefill: float = 0.0
    t_decode: float = 0.0
    extra: dict = field(default_factory=dict)


class Engine:
    def __init__(self, model, tok, q_chunk: int = 1024):
        self.m = model
        self.tok = tok
        cfg = model.config
        self.L = cfg.num_hidden_layers
        self.H = cfg.num_attention_heads
        self.kvh = cfg.num_key_value_heads
        self.d = getattr(cfg, "head_dim", cfg.hidden_size // cfg.num_attention_heads)
        self.groups = self.H // self.kvh
        self.scale = self.d**-0.5
        self.dev = next(model.parameters()).device
        self.dtype = next(model.parameters()).dtype
        self.layers = model.model.layers
        self.q_chunk = q_chunk
        self.im_end = tok.convert_tokens_to_ids("<|im_end|>")
        self.eos = {self.im_end, tok.eos_token_id}

    # -- primitives ---------------------------------------------------------

    def new_kv(self, cap: int) -> KV:
        shape = (self.L, self.kvh, cap, self.d)
        return KV(
            torch.empty(shape, device=self.dev, dtype=self.dtype),
            torch.empty(shape, device=self.dev, dtype=self.dtype),
            0,
        )

    def cos_sin(self, pos: torch.Tensor):
        x = torch.empty(1, device=self.dev, dtype=self.dtype)
        cos, sin = self.m.model.rotary_emb(x, pos[None].to(self.dev))
        return cos[0], sin[0]  # [n, d]

    def rotate(self, k: torch.Tensor, delta: int) -> torch.Tensor:
        """Re-rotate post-RoPE keys [..., n, d] by a constant position delta."""
        if delta == 0:
            return k
        cos, sin = self.cos_sin(torch.tensor([delta], device=self.dev))
        return k * cos[0] + rotate_half(k) * sin[0]

    @torch.no_grad()
    def compute(self, kv: KV, idx: torch.Tensor, ids: torch.Tensor, select=None, stats=None):
        """(Re)compute slots ``idx`` (ascending) holding tokens ``ids``.

        Each computed token attends to every slot j <= its own index. Slots below
        max(idx) that are not in ``idx`` must already be filled. ``select``, if given,
        is called after layer 0 as select(old_k0, old_v0, new_k0, new_v0) -> row mask;
        later layers then compute only the selected rows (CacheBlend).
        Returns the final hidden state of the last computed row (pre-norm).
        """
        idx = idx.to(self.dev)
        h = self.m.model.embed_tokens(ids.to(self.dev)[None])[0]  # [n, D]
        cos, sin = self.cos_sin(idx)
        hi = int(idx.max()) + 1
        for li, layer in enumerate(self.layers):
            n = h.shape[0]
            attn = layer.self_attn
            x = layer.input_layernorm(h)
            q = attn.q_norm(attn.q_proj(x).view(n, self.H, self.d))
            k = attn.k_norm(attn.k_proj(x).view(n, self.kvh, self.d))
            v = attn.v_proj(x).view(n, self.kvh, self.d)
            c, s = cos[:, None, :], sin[:, None, :]
            q = q * c + rotate_half(q) * s
            k = k * c + rotate_half(k) * s
            k, v = k.transpose(0, 1), v.transpose(0, 1)  # [kvh, n, d]
            if select is not None and li == 0:
                old_k = kv.K[0][:, idx].clone()
                old_v = kv.V[0][:, idx].clone()
            kv.K[li][:, idx] = k
            kv.V[li][:, idx] = v
            Kf = kv.K[li][:, :hi].repeat_interleave(self.groups, 0)  # [H, hi, d]
            Vf = kv.V[li][:, :hi].repeat_interleave(self.groups, 0)
            qh = q.transpose(0, 1)  # [H, n, d]
            outs = []
            cols = torch.arange(hi, device=self.dev)
            for a in range(0, n, self.q_chunk):
                b = min(n, a + self.q_chunk)
                mask = cols[None, :] <= idx[a:b, None]
                outs.append(
                    F.scaled_dot_product_attention(
                        qh[:, a:b], Kf, Vf, attn_mask=mask[None], scale=self.scale
                    )
                )
            o = torch.cat(outs, dim=1).transpose(0, 1).reshape(n, self.H * self.d)
            h = h + attn.o_proj(o)
            h = h + layer.mlp(layer.post_attention_layernorm(h))
            if stats is not None:
                stats.token_layers += n
            if select is not None and li == 0:
                keep = select(old_k, old_v, k, v)
                h, idx, cos, sin = h[keep], idx[keep], cos[keep], sin[keep]
                if h.shape[0] == 0:
                    return None
        return h[-1]

    @torch.no_grad()
    def logits(self, hlast: torch.Tensor) -> torch.Tensor:
        return self.m.lm_head(self.m.model.norm(hlast[None]))[0].float()

    # -- prefill + decode -----------------------------------------------------

    @torch.no_grad()
    def prefill_full(self, ids: list[int], max_new: int = 256, stats=None) -> tuple[KV, torch.Tensor]:
        kv = self.new_kv(len(ids) + max_new + 1)
        t = time.perf_counter()
        hl = self.compute(kv, torch.arange(len(ids)), torch.tensor(ids), stats=stats)
        kv.n = len(ids)
        if stats is not None:
            stats.t_prefill += self._sync(t)
        return kv, self.logits(hl)

    @torch.no_grad()
    def prefill_reuse(self, prev: KV | None, prev_ids: list[int], ids: list[int], max_new: int = 256,
                      stats=None) -> tuple[KV, torch.Tensor, int]:
        """Prefill ``ids`` reusing ``prev``'s KV for the longest common prefix with
        ``prev_ids`` (every filled slot of ``prev``: prompt + generated). Exact: a prefix
        token's K/V does not depend on later tokens. The last prompt token is always
        recomputed for its logits. Returns (kv, logits, lcp); ``prev`` is not modified."""
        if prev is None:
            kv, lg = self.prefill_full(ids, max_new, stats=stats)
            return kv, lg, 0
        m, n = min(len(prev_ids), len(ids), prev.n), 0
        while n < m and prev_ids[n] == ids[n]:
            n += 1
        lcp = min(n, len(ids) - 1)
        kv = prev.clone_prefix(lcp, len(ids) + max_new + 1)
        t = time.perf_counter()
        hl = self.compute(kv, torch.arange(lcp, len(ids)), torch.tensor(ids[lcp:]), stats=stats)
        kv.n = len(ids)
        if stats is not None:
            stats.t_prefill += self._sync(t)
        return kv, self.logits(hl), lcp

    @torch.no_grad()
    def decode(self, kv: KV, logits, max_new=256, constrain=None, stats=None):
        """Greedy decode from ``logits`` (of the last prompt slot). Returns token ids."""
        out = []
        t = time.perf_counter()
        for _ in range(max_new):
            if constrain is not None:
                nxt = constrain(out, logits)
            else:
                nxt = int(torch.argmax(logits))
            out.append(nxt)
            if nxt in self.eos:
                break
            hl = self.compute(kv, torch.tensor([kv.n]), torch.tensor([nxt]))
            kv.n += 1
            logits = self.logits(hl)
        if stats is not None:
            stats.t_decode += self._sync(t)
        return out

    def _sync(self, t0):
        if self.dev.type == "mps":
            torch.mps.synchronize()
        elif self.dev.type == "cuda":
            torch.cuda.synchronize()
        return time.perf_counter() - t0

    def text(self, out_ids):
        ids = [i for i in out_ids if i not in self.eos]
        return self.tok.decode(ids, skip_special_tokens=False)


def cacheblend_selector(ratio: float):
    """Top-``ratio`` rows by layer-0 K+V squared deviation (CacheBlend, single-shot)."""

    def sel(old_k, old_v, new_k, new_v):
        dev = ((new_k - old_k) ** 2).sum(dim=(0, 2)) + ((new_v - old_v) ** 2).sum(dim=(0, 2))
        n = dev.shape[0]
        m = max(1, int(round(ratio * n)))
        keep = torch.zeros(n, dtype=torch.bool, device=dev.device)
        keep[torch.topk(dev, m).indices] = True
        return keep

    return sel


class NameConstraint:
    """Greedy decode restricted so every <tool_call> names an allowed tool."""

    PREFIX = '<tool_call>\n{"name": "'

    def __init__(self, tok, allowed: list[str]):
        self.tok = tok
        self.targets = [self.PREFIX + n + '"' for n in allowed]
        self.masked_steps = 0  # steps where the unconstrained argmax was invalid

    def _ok(self, seg: str) -> bool:
        return any(t.startswith(seg) or seg.startswith(t) for t in self.targets)

    def __call__(self, out_ids, logits):
        text = self.tok.decode(out_ids, skip_special_tokens=False)
        order = torch.argsort(logits, descending=True)
        for rank, cand in enumerate(order.tolist()):
            full = text + self.tok.decode([cand], skip_special_tokens=False)
            i = full.rfind("<tool_call>")
            if i < 0 or self._ok(full[i:]):
                if rank:
                    self.masked_steps += 1
                return cand
        return int(order[0])
