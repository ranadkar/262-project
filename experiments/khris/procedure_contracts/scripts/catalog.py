"""Tool catalogs (REQUEST §3.4).

native(d) : the task domain's own list as the release builds it (sopenv.release_tools).
pooled(d) : all seven domains' lists, domains alphabetically, each in release order; a name is
            listed once at its first occurrence; where the task domain has a tool of that name,
            the task domain's schema is used. Nothing is renamed.
"""
from __future__ import annotations

import functools

import sopenv as E


def native(domain: str) -> list[dict]:
    return E.release_tools(domain)


def pooled(task_domain: str) -> list[dict]:
    own = {t["name"]: t for t in E.release_tools(task_domain)}
    out, seen = [], set()
    for d in sorted(E.DOMAINS):
        for t in E.release_tools(d):
            n = t["name"]
            if n in seen:
                continue
            seen.add(n)
            out.append(own.get(n, t))
    return out


@functools.lru_cache(maxsize=None)
def _other(task_domain: str) -> frozenset:
    own = {t["name"] for t in E.release_tools(task_domain)}
    return frozenset(t["name"] for t in pooled(task_domain) if t["name"] not in own)


def other_domain_names(task_domain: str) -> set[str]:
    return set(_other(task_domain))


def tools_for(catalog: str, domain: str) -> list[dict]:
    if catalog == "native":
        return native(domain)
    if catalog == "pooled":
        return pooled(domain)
    raise ValueError(catalog)
