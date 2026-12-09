"""The checker variants under one interface (REQUEST.md §3). Every timed operation is one call
into the pinned upstream code; nothing here re-implements a checker.

  prepare(rules, workdir)   write the rule set in the checker's own language (untimed)
  setup(rules, workdir)     load / compile it                               -> comp   (timed: "setup")
  session(comp)             a fresh session with an empty trace              -> st     (timed: "session")
  commit(st, call)          make ``call`` part of the trace (it must be allowed)  (untimed)
  verify(st, call)          one proposed call at the current position        -> bool   (timed: "verify")
  admissible(st, tools)     allow/deny for every tool at the current position -> list  (timed: "admissible")
  build(comp, prefix)       session + commit of every call in ``prefix``     (untimed)

Variants
  AC      ACORN  acorn.Controller: verify = Controller.verify -> SymbolicController.validate;
                 admissible = Controller.mask -> SymbolicController.admissible_actions
                 (no probe cache); commit = Controller.commit(call, ToolResult(ok=True)).
  AC_LTL  ACORN with every rule as a CustomRule holding the ContrAgent formula (control: same
          formulas as CA, ACORN's engine; OBL then uses the X-form instead of facts).
  CA_G    ContrAgent core: verify = ContrAgent.guard_before (Supervisor.check_action, TraceVerifier
          backend "dfa"); commit = guard_before of an allowed call (it stays in the trace);
          admissible = guard_before per tool, each allowed probe undone with
          Supervisor.rollback_last_event (a blocked probe is rolled back by guard_before itself).
  CA_L    ContrAgent's SOPBench LiveEnforcer path, the one KV6 ran: LiveEnforcer._violations_on
          over (committed events + candidate), which evaluates every contract with
          eval_runner._eval_contract_on_trace (grounds the whole trace, stateless evaluator);
          admissible = that probe per tool (as KV6's recon_probe_cost.py).
"""
from __future__ import annotations

import warnings
from pathlib import Path

import common
import generator as G

common.use_rv1_vendor()


def _nodes(f) -> int:
    if isinstance(f, bool) or f is None:
        return 1
    n = 1
    for attr in ("child", "left", "right"):
        c = getattr(f, attr, None)
        if c is not None:
            n += _nodes(c)
    return n


class _Base:
    name = "?"

    def prepare(self, rules, workdir: Path) -> None:
        pass

    def build(self, comp, prefix):
        st = self.session(comp)
        for c in prefix:
            self.commit(st, c)
        return st

    def admissible(self, st, tools):
        raise NotImplementedError


class AC(_Base):
    name = "AC"

    def specs(self, rules):
        return G.acorn_specs(rules)

    def setup(self, rules, workdir=None):
        from acorn.contracts import compile_contracts

        return compile_contracts(self.specs(rules))

    def n_contracts(self, comp) -> int:
        return len(comp.contracts)

    def session(self, comp):
        from acorn.controller import Controller

        return Controller(comp, tools=None, control_mode="full", mask_granularity="step")

    def commit(self, st, call):
        from acorn.decisions import ProposedAction
        from acorn.tools import ToolResult

        a = ProposedAction(call, {})
        if not st.verify(a).allowed:
            raise AssertionError(f"commit of a call ACORN does not allow: {call}")
        st.commit(a, ToolResult(tool=call, args={}, ok=True))

    def verify(self, st, call) -> bool:
        from acorn.decisions import DecisionKind, ProposedAction

        return st.verify(ProposedAction(call, {})).kind is DecisionKind.ALLOW

    def admissible(self, st, tools):
        return st.mask(tools)

    def residual_nodes(self, st) -> int:
        return sum(_nodes(m.g.residual) for m in st.symbolic.backend._monitors)

    def n_facts(self, st) -> int:
        return len(st.symbolic.contracts.fact_predicates)


class AC_LTL(AC):
    name = "AC_LTL"

    def specs(self, rules):
        return G.acorn_ltl_specs(rules)


class AC_C(AC):
    """ACORN with its probe cache on (secondary, added 2026-12-07; a configuration switch only).
    One ResidualPolicyCache per point, shared by every session built at that point, so the
    warm-up reps fill it and the timed admissible-set calls are cache lookups (hits). Verify is
    never cached in ACORN (cache.py docstring), so only the admissible set is timed."""
    name = "AC_C"

    def setup(self, rules, workdir=None):
        from acorn.cache import ResidualPolicyCache

        self.cache = ResidualPolicyCache()
        return super().setup(rules, workdir)

    def session(self, comp):
        from acorn.controller import Controller

        return Controller(comp, tools=None, control_mode="full", mask_granularity="step", cache=self.cache)

    def cache_stats(self) -> dict:
        return self.cache.stats()


class _CA(_Base):
    def yaml_path(self, workdir: Path) -> Path:
        return Path(workdir) / "contragent.yaml"

    def prepare(self, rules, workdir: Path) -> None:
        Path(workdir).mkdir(parents=True, exist_ok=True)
        self.yaml_path(workdir).write_text(G.render_contragent_yaml(rules))


class CA_G(_CA):
    name = "CA_G"

    def setup(self, rules, workdir):
        from contragent.config import config_to_system, load_config

        p = self.yaml_path(workdir)
        if not p.exists():
            self.prepare(rules, workdir)
        return config_to_system(load_config(p))

    def n_contracts(self, comp) -> int:
        return len(comp.contracts)

    def session(self, comp):
        from contragent import ContrAgent

        return ContrAgent(agent_id="agent", system=comp, mode="gate")

    def commit(self, st, call):
        r = st.guard_before(call, {})
        if r.stop_original:
            raise AssertionError(f"commit of a call ContrAgent blocks: {call}")

    def verify(self, st, call) -> bool:
        return not st.guard_before(call, {}).stop_original

    def admissible(self, st, tools):
        out = []
        for t in tools:
            if not st.guard_before(t, {}).stop_original:
                out.append(t)
                st.supervisor.rollback_last_event()
        return out

    def make_cold(self, st, probe: str) -> None:
        """Untimed: probe once and undo, as the admissible-set loop does; the verifier is reset."""
        if not st.guard_before(probe, {}).stop_original:
            st.supervisor.rollback_last_event()

    def residual_nodes(self, st) -> int:
        v = st.supervisor.verifier
        return sum(_nodes(d.residual) for d in v._dfas.values())


class CA_L(_CA):
    name = "CA_L"

    def setup(self, rules, workdir):
        """What LiveEnforcer.__init__ does with a library file (enforce.py:54-82), without the
        SOPBench-specific overlay and compiled task tree."""
        from contragent.config import load_config
        from contragent.eval_runner import resolve_entry

        p = self.yaml_path(workdir)
        if not p.exists():
            self.prepare(rules, workdir)
        config = load_config(p)
        agent = config.agents.get("*") or next(iter(config.agents.values()))
        parsed = []
        for ce in agent.contracts:
            d = getattr(ce, "desc", None) or ""
            for part in (ce.assumption, ce.guarantee):
                if part is None:
                    continue
                for e in part if isinstance(part, list) else [part]:
                    nl, pr = resolve_entry(e)
                    if pr is not None:
                        parsed.append((d or nl, pr))
        return parsed

    def n_contracts(self, comp) -> int:
        return len(comp)

    def session(self, comp):
        from live.enforce import LiveEnforcer

        enf = LiveEnforcer.__new__(LiveEnforcer)  # skip the SOPBench task/env constructor
        enf.domain, enf.task, enf.env, enf.goal = "rv1", {}, None, None
        enf.parsed = comp
        enf.prior_logged_in = enf.prior_authenticated_admin = 0
        enf.events, enf.agent_name = [], "agent"
        enf.blocks, enf.debug, enf.latched = [], [], {}
        return enf

    def commit(self, st, call, check: bool = False):
        """LiveEnforcer.on_call appends the executed event after its own check (enforce.py:275-279).
        The check is skipped here by default: the trace is admissible by construction and G1
        compares the verdicts separately; checking every commit makes building the state at T
        cost O(T^2) full evaluations (10 s at K=16, T=256 in the recon probe)."""
        if check and not self.verify(st, call):
            raise AssertionError(f"commit of a call LiveEnforcer blocks: {call}")
        ev = st._ground_event(call, {}, succeeded=True)
        ev["content"] = ""
        st.events.append(ev)

    def verify(self, st, call) -> bool:
        return not st._violations_on(st.events + [st._ground_event(call, {}, succeeded=True)])

    def admissible(self, st, tools):
        return [t for t in tools
                if not st._violations_on(st.events + [st._ground_event(t, {}, succeeded=True)])]


VARIANTS = {"AC": AC, "AC_C": AC_C, "AC_LTL": AC_LTL, "CA_G": CA_G, "CA_L": CA_L}


def make(name: str):
    warnings.simplefilter("ignore")
    return VARIANTS[name]()
