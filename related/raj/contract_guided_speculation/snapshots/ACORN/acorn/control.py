"""The Symbolic Controller — ACORN's central abstraction.

Owns the symbolic control state (LTLf residuals + facts + obligations +
grounding accumulators) and answers four questions:

* ``admissible_actions``  — which tools may be exposed to the model now?
  (cheap, tool-level, argument-dependent contracts excluded)
* ``validate``            — is this concrete (tool, args) executable now?
  (the hard pre-execution boundary; all contracts, real arguments)
* ``next_decision``       — who controls the next step: symbolic
  execution, neural choice over a narrowed toolset, or dead end?
* ``update``              — commit an executed action into both the
  trace monitors and the fact store (via result extractors).

Filtering and validation are deliberately separate APIs even though v0
shares most logic between them: future versions keep filtering cheap
while validate() grows richer checks (argument constraints, evidence,
external predicates).

Pipeline (the DFA never inspects application data directly):

    environment / agent state
        → PredicateEvaluator → fact propositions
        → grounding(event)   → trace propositions
        → contract progression (LTLfBackend)
        → control state → admissible actions
"""

from __future__ import annotations

import copy
from typing import Any, Callable

try:
    from contragent.formulas import pred_key
except ImportError:  # kernels without the package-level re-export
    from contragent.formulas._pred_key import pred_key
from contragent.models.trace import Event
from contragent.tracer.grounding import GroundingState, ground_event

from acorn.backend import LTLfBackend
from acorn.contracts import CompiledContracts, Contract, compile_contracts
from acorn.decisions import Decision, DecisionKind, ProposedAction, ReturnVerdict, StepDecision
from acorn.facts import FactStore, LocalPredicateEvaluator, PredicateContext, PredicateEvaluator
from acorn.obligations import ObligationEngine
from acorn.tools import ToolRegistry, ToolResult
from acorn.tracing import Tracer


class SymbolicController:
    def __init__(
        self,
        contracts: CompiledContracts | list,
        *,
        registry: ToolRegistry | None = None,
        predicate_evaluator: PredicateEvaluator | None = None,
        agent_id: str = "agent",
        tracer: Tracer | None = None,
        control_mode: str = "full",
        probe_cache=None,
        mask_granularity: str = "step",
        completion_check: bool = False,
        enforcing: bool = True,
        context_deriver: Callable[[ProposedAction, FactStore], dict] | None = None,
    ) -> None:
        # enforcing=False is observe mode: the controller records what a run did
        # and never intervenes. An auditor runs this way, so that replaying ANY
        # condition's trace — including one whose environment broke an
        # assumption — yields a faithful record rather than a record of what
        # enforcement would have prevented. Suppression is an enforcement
        # action, so it belongs only to the enforcing side.
        self.enforcing = enforcing
        # Off by default: the one-step mask hides a tool whose call violates a
        # contract now. With completion_check=True each surviving tool also pays a
        # joint satisfiability query, which additionally hides a call that
        # leaves the library jointly unsatisfiable (a dead end). Libraries
        # that pass contragent.analysis.dead_ends.check_dead_ends cannot block,
        # so the query is pure overhead for them.
        self.completion_check = completion_check
        self._coacc_cache: dict = {}
        # "step": expose only the per-step admissible set (max masking, but
        # schema churn breaks provider prompt caches). "phase": expose the
        # flow's stable candidate set; contract admissibility still drives
        # jump detection internally and validate() enforces per call —
        # trading some invalid-proposal risk for prefix-cache stability.
        if mask_granularity not in ("step", "phase", "hint"):
            raise ValueError(f"unknown mask_granularity {mask_granularity!r}")
        self.mask_granularity = mask_granularity
        self.probe_cache = probe_cache
        # control_mode — the ablation ladder:
        #   "passive": validate-only (block + reprompt); no masking, no jump.
        #   "mask":    dynamic tool exposure, but no symbolic execution
        #              (a singleton/obligation still goes to the LLM).
        #   "full":    mask + symbolic jump-forward (ACORN).
        if control_mode not in ("full", "mask", "passive"):
            raise ValueError(f"unknown control_mode {control_mode!r}")
        self.control_mode = control_mode
        cc = contracts if isinstance(contracts, CompiledContracts) else compile_contracts(contracts)
        self.contracts = cc
        self.backend = LTLfBackend(cc.contracts)
        self.facts = FactStore()
        self.obligations = ObligationEngine(cc.obligations)
        self.registry = registry
        self.agent_id = agent_id
        self.tracer = tracer or Tracer()
        self._pe = predicate_evaluator or LocalPredicateEvaluator()
        self._grounding = GroundingState()
        self.events: list[Event] = []
        # Action-relative context (the ``target_*`` convention): facts about
        # the entity a proposed action names, computed from the base facts
        # at the moment that action is judged, and present in the grounding
        # only while it is probed or stepped. This is the η seam for rules
        # like "cancel only an eligible reservation", whose truth depends on
        # which reservation the call names — a binding LTLf cannot express.
        self._context_deriver = context_deriver

    def _derived_ctx(self, action: ProposedAction) -> dict[str, str]:
        if self._context_deriver is None:
            return {}
        derived = self._context_deriver(action, self.facts) or {}
        return {str(k): str(v) for k, v in derived.items()}

    # ------------------------------------------------------------------
    # Facts (all writes flow through here so obligations + tracing fire)
    # ------------------------------------------------------------------

    def assert_fact(
        self,
        predicate: str,
        value: Any = True,
        *,
        agent_state: Any = None,
        checked: bool = False,
        **metadata: Any,
    ) -> bool:
        """Write one fact. Returns False if the write was suppressed.

        ``checked=True`` skips the per-write assumption probe: the caller has
        already verified the whole return event this write belongs to
        (:meth:`verify_return`), so the write cannot break an assumption once
        its siblings land, even if it would on its own.

        This is the single funnel for every environment-side write into the
        control state, so it is also where ACORN maintains the assumption
        side of its contracts. A fact reaches ``κ`` from a declared result
        extractor or from the initial task facts — the environment, never
        the agent — so a write that would falsify some contract's
        assumption is the environment event ContrAgent suppresses. ACORN
        suppresses it here: the fact is not recorded, the control state does
        not advance on it, and the contract stays ACTIVE instead of falling
        IDLE and silently discharging its guarantee.

        Only an enforcing controller suppresses. In observe mode the write
        lands and the break is traced, so an audit reports what the run
        actually did (see ``enforcing`` in :meth:`__init__`)."""
        breakers = [] if checked else self._assumption_breakers(predicate, value, agent_state)
        if breakers and self.enforcing:
            self.tracer.record(
                "fact/suppressed",
                predicate=predicate,
                value=value,
                contracts=[c.name for c in breakers],
            )
            return False
        if breakers:
            # Observe mode: the environment did break its side, and an auditor's
            # job is to say so, not to rewrite history.
            self.tracer.record(
                "fact/broke_assumption",
                predicate=predicate,
                value=value,
                contracts=[c.name for c in breakers],
            )
        fact = self.facts.assert_fact(predicate, value, **metadata)
        self.tracer.record(
            "fact/asserted", predicate=predicate, value=value, metadata=fact.metadata
        )
        if fact.truthy:
            for ob in self.obligations.on_fact_asserted(predicate, step=len(self.events)):
                self.tracer.record("obligation/created", obligation=ob.desc, tool=ob.tool)
        return True

    def _assumption_breakers(self, predicate: str, value: Any, agent_state: Any) -> list[Contract]:
        """Contracts whose assumption this fact write would falsify.

        Costs nothing when no loaded contract carries an assumption, which
        is every library shipped with ACORN today."""
        if not self.contracts.has_assumptions:
            return []
        probe = self.facts.checkpoint()
        try:
            self.facts.assert_fact(predicate, value)
            valuation = self._fact_valuation(agent_state)
        finally:
            self.facts.restore(probe)
        return self.backend.assumption_breakers(valuation)

    def invalidate_fact(self, predicate: str) -> None:
        retracted = self.facts.invalidate_fact(predicate)
        if retracted is not None:
            self.tracer.record("fact/invalidated", predicate=predicate)

    # ------------------------------------------------------------------
    # Valuation construction
    # ------------------------------------------------------------------

    def _fact_valuation(self, agent_state: Any = None) -> dict[str, object]:
        """Resolve every contract-referenced fact predicate to a proposition."""
        ctx = PredicateContext(self.facts, agent_state)
        out: dict[str, object] = {}
        for p in sorted(self.contracts.fact_predicates):
            val = self._pe.evaluate(p, ctx)
            out[pred_key("fact", p)] = bool(val)
            if val is not None and not isinstance(val, bool) and isinstance(val, (int, float)):
                out[pred_key("fact_value", p)] = val
        return out

    def _valuation_for(
        self,
        tool: str,
        args: dict | None,
        agent_state: Any,
        grounding: GroundingState,
    ) -> dict[str, object]:
        event = Event(
            ts=len(self.events),
            agent=self.agent_id,
            event_type="tool_call",
            tool=tool,
            args=dict(args or {}),
        )
        valuation = ground_event(event, len(self.events), grounding, self.contracts.content_atoms)
        valuation.update(self._fact_valuation(agent_state))
        return valuation

    # ------------------------------------------------------------------
    # Action-space compilation (cheap, tool-level)
    # ------------------------------------------------------------------

    def _cache_key_base(self, agent_state: Any):
        """Structural part of the residual-policy cache key (no session
        values — only contract-referenced predicate valuations)."""
        g = self._grounding
        facts_fp = tuple(sorted(self._fact_valuation(agent_state).items()))
        return (
            self.backend.state_signature(),
            tuple(sorted(g.call_counts.items())),
            tuple(sorted(g.consecutive_counts.items())),
            g.last_tool,
            facts_fp,
        )

    def admissible_actions(
        self, candidate_actions: list[str], agent_state: Any = None
    ) -> list[str]:
        admissible = []
        key_base = self._cache_key_base(agent_state) if self.probe_cache is not None else None
        for tool in candidate_actions:
            violated_names = None
            if key_base is not None:
                violated_names = self.probe_cache.lookup((key_base, tool))
            if violated_names is None:
                grounding = copy.deepcopy(self._grounding)
                valuation = self._valuation_for(tool, {}, agent_state, grounding)
                violated = self.backend.probe(
                    valuation, include_args_dependent=False, masking_only=True
                )
                violated_names = tuple(r.name for r in violated)
                if key_base is not None:
                    self.probe_cache.store((key_base, tool), violated_names)
            if violated_names:
                self.tracer.record("action/masked", tool=tool, contracts=list(violated_names))
                continue
            if self.completion_check and not self._completable_after(tool, agent_state, key_base):
                self.tracer.record("action/masked", tool=tool, contracts=["<dead-end>"])
                continue
            admissible.append(tool)
        return admissible

    def _completable_after(self, tool: str, agent_state: Any, key_base) -> bool:
        """Would calling ``tool`` leave the library jointly satisfiable?

        The one-step mask asks each contract on its own, so a sequence of
        individually legal calls can still reach a state no continuation
        completes. This asks the joint question on the residuals the call
        would leave behind. An inconclusive query counts as admissible: the
        mask may not hide a tool that has a legal call.
        """
        if key_base is not None:
            cached = self._coacc_cache.get((key_base, tool))
            if cached is not None:
                return cached
        from contragent.analysis.completion import completable

        grounding = copy.deepcopy(self._grounding)
        valuation = self._valuation_for(tool, {}, agent_state, grounding)
        residuals = self.backend.residuals_after(valuation)
        counters = dict(grounding.call_counts)
        verdict = completable(residuals, counters=counters)
        ok = verdict is not False
        if key_base is not None:
            self._coacc_cache[(key_base, tool)] = ok
        return ok

    def _completable(self, valuation: dict, grounding) -> bool:
        """The mask's joint question, asked with the arguments in hand.

        Same query as :meth:`_completable_after`, at full precision: the
        arguments are known, so every contract of the library takes part,
        not only the tool-level ones. One query per step rather than one
        per candidate. An inconclusive query counts as completable.
        """
        from contragent.analysis.completion import completable

        residuals = self.backend.residuals_after(
            valuation, include_args_dependent=True, masking_only=False
        )
        verdict = completable(residuals, counters=dict(grounding.call_counts))
        return verdict is not False

    # ------------------------------------------------------------------
    # Hard pre-execution validation (all contracts, concrete arguments)
    # ------------------------------------------------------------------

    def validate(self, action: ProposedAction, agent_state: Any = None) -> Decision:
        grounding = copy.deepcopy(self._grounding)
        grounding.current_ctx.update(self._derived_ctx(action))
        valuation = self._valuation_for(action.tool, action.args, agent_state, grounding)
        violated = self.backend.probe(valuation, include_args_dependent=True)
        if not violated:
            if self.completion_check and not self._completable(valuation, grounding):
                return Decision(DecisionKind.BLOCK, reasons=["<dead-end>"])
            return Decision(DecisionKind.ALLOW)
        if all(contract.recoverable for contract in violated):
            return self._require_decision(violated, agent_state)
        hard = [r for r in violated if not r.recoverable]
        return Decision(DecisionKind.BLOCK, reasons=[r.name for r in hard])

    def validate_batch(
        self, actions: list[ProposedAction], agent_state: Any = None
    ) -> list[Decision]:
        """Validate calls the model emitted together in ONE message.

        The formal model is one action per step and the environment runs a
        batch in order, so call k is admissible iff it is admissible in the
        state reached after the admitted calls 1..k-1 — not, as a per-call
        :meth:`validate` against the pre-batch state says, iff each call is
        admissible on its own. Per-call validation let one message carrying
        seven ``cancel_reservation`` calls pass an "at most 2" bound (tau2
        airline, 2026-09-19): every sibling saw a count of zero.

        Nothing is committed. The admitted prefix is stepped through the
        monitors and counters speculatively — as a successful call with no
        result, so no facts, obligations or trace records — and the state is
        restored on exit. A single call is exactly :meth:`validate`.
        """
        if len(actions) <= 1:
            return [self.validate(a, agent_state) for a in actions]
        saved_backend = self.backend.snapshot()
        saved_grounding = copy.deepcopy(self._grounding)
        n_events = len(self.events)
        try:
            decisions: list[Decision] = []
            for action in actions:
                decision = self.validate(action, agent_state)
                decisions.append(decision)
                if decision.allowed:
                    self._speculative_step(action, agent_state)
            return decisions
        finally:
            self.backend.restore(saved_backend)
            self._grounding = saved_grounding
            del self.events[n_events:]

    def _speculative_step(self, action: ProposedAction, agent_state: Any = None) -> None:
        """Advance monitors and counters as if ``action`` had just succeeded.

        The first half of :meth:`update` only: with no result there is nothing
        to extract, and the caller restores everything afterwards."""
        args = dict(action.args)
        args["succeeded"] = 1
        event = Event(
            ts=len(self.events),
            agent=self.agent_id,
            event_type="tool_call",
            tool=action.tool,
            args=args,
        )
        derived = self._derived_ctx(action)
        self._grounding.current_ctx.update(derived)
        try:
            valuation = ground_event(
                event, len(self.events), self._grounding, self.contracts.content_atoms
            )
            valuation.update(self._fact_valuation(agent_state))
            self.backend.step(valuation)
        finally:
            for k in derived:
                self._grounding.current_ctx.pop(k, None)
        self.events.append(event)

    def _require_decision(self, violated: list[Contract], agent_state: Any = None) -> Decision:
        reasons, requirements, hints = [], [], []
        ctx = PredicateContext(self.facts, agent_state)
        for contract in violated:
            reasons.append(contract.name)
            for predicate in contract.requirements:
                # Same resolution the backend sees (derived predicates go
                # through the evaluator, not the raw store).
                if bool(self._pe.evaluate(predicate, ctx)):
                    continue
                requirements.append(predicate)
                hints.extend(self._hints_for(predicate, ctx))
            for tool in contract.prerequisites:
                requirements.append(f"called({tool})")
                hints.append(f"call `{tool}`")
        seen: set[str] = set()
        hints = [h for h in hints if not (h in seen or seen.add(h))]
        return Decision(
            DecisionKind.REQUIRE, reasons=reasons, requirements=requirements, hints=hints
        )

    def _hints_for(self, predicate: str, ctx: PredicateContext) -> list[str]:
        """Recovery hints for one unmet predicate.

        A directly asserted predicate names the tool that asserts it. A
        derived predicate (computed by the evaluator, asserted by no tool)
        is expanded through ``evaluator.missing`` to the base facts it
        still lacks, each naming its tool. When nothing resolves to a tool
        the hint says so outright: a predicate name left bare in the
        feedback gets proposed as a tool call (traced 2026-09: Sonnet
        called ``report_ready`` 56 times in one aircraft run).
        """
        tools = self.contracts.asserted_by.get(predicate, [])
        if tools:
            return [f"call `{tool}` to establish {predicate}" for tool in tools]
        missing_fn = getattr(self._pe, "missing", None)
        base = missing_fn(predicate, ctx) if callable(missing_fn) else None
        hints = [
            f"call `{tool}` to establish {b} (needed for {predicate})"
            for b in (base or [])
            for tool in self.contracts.asserted_by.get(b, [])
        ]
        if hints:
            return hints
        return [
            f"establish {predicate} by completing the remaining required steps "
            f"({predicate} is a condition, not a tool: never call it)"
        ]

    # ------------------------------------------------------------------
    # Control handoff
    # ------------------------------------------------------------------

    def state_signature(self) -> int:
        """Control-state signature for residual-policy-cache research:
        (residuals, facts, call counters) — see LTLfBackend.state_signature."""
        facts_sig = tuple(sorted((k, str(f.value)) for k, f in self.facts._facts.items()))
        counters = tuple(sorted(self._grounding.call_counts.items()))
        try:
            return hash((self.backend.state_signature(), facts_sig, counters))
        except TypeError:  # unhashable residual leaf — degrade to repr
            return hash((repr(self.backend.state_signature()), facts_sig, counters))

    def next_decision(self, candidate_actions: list[str], agent_state: Any = None) -> StepDecision:
        self.tracer.record("controller/state_sig", sig=self.state_signature())
        # Passive verifier: no action-space shaping at all — the hard
        # validate() boundary is the only control (block + reprompt).
        if self.control_mode == "passive":
            return StepDecision.neural(
                list(candidate_actions), obligations=self.obligations.pending()
            )

        # Case C — an obligation is due: symbolic execution preempts choice.
        due = self.obligations.due()
        if due and self.control_mode == "mask":
            # Mask-only: the obligation narrows the toolset but the LLM
            # still makes (and argues) the call itself.
            return StepDecision.neural(
                [due[0].tool], reason=f"obligation (mask-only): {due[0].desc}", obligations=due
            )
        if due:
            ob = due[0]
            ctx = PredicateContext(self.facts, agent_state)
            args = self.obligations.resolve_args(ob, ctx)
            if args is None:
                args = self._bind_trivial_args(ob.tool)
            if args is not None:
                return StepDecision.symbolic(
                    ProposedAction(ob.tool, args), reason=f"obligation: {ob.desc}"
                )
            # Arguments need interpretation → the LLM decides, but only
            # over the obligated action (singleton action space).
            return StepDecision.neural(
                [ob.tool], reason=f"obligation requires arguments: {ob.desc}", obligations=due
            )

        admissible = self.admissible_actions(candidate_actions, agent_state)
        if not admissible:
            return StepDecision.dead_end("no admissible actions remain")

        # Case B — exactly one admissible action whose arguments are
        # procedurally determined: jump-forward, no model call.
        if len(admissible) == 1 and self.control_mode == "full":
            args = self._bind_args(admissible[0], agent_state)
            if args is not None:
                return StepDecision.symbolic(
                    ProposedAction(admissible[0], args),
                    reason="single admissible action with determined arguments",
                )

        # Case A — genuine freedom: the model chooses among admissible actions.
        self.last_admissible = list(admissible)
        exposed = (
            list(candidate_actions) if self.mask_granularity in ("phase", "hint") else admissible
        )
        return StepDecision.neural(exposed, obligations=self.obligations.pending())

    def _bind_args(self, tool_name: str, agent_state: Any = None) -> dict | None:
        """Deterministic argument binding; None = LLM must decide."""
        if self.registry is None or tool_name not in self.registry:
            return None
        tool = self.registry.get(tool_name)
        if tool.args_binder is not None:
            return tool.args_binder(PredicateContext(self.facts, agent_state))
        if not tool.required_params:
            return {}
        return None

    def _bind_trivial_args(self, tool_name: str) -> dict | None:
        if self.registry is not None and tool_name in self.registry:
            if not self.registry.get(tool_name).required_params:
                return {}
        return None

    # ------------------------------------------------------------------
    # Commit
    # ------------------------------------------------------------------

    def _return_writes(
        self, action: ProposedAction, result: ToolResult
    ) -> tuple[list[tuple[str, Any, dict]], list[str]]:
        """The fact writes and invalidations the return event of ``action``
        would make: what the declared extractors read off ``result``."""
        if not result.ok:
            return [], []
        writes: list[tuple[str, Any, dict]] = []
        for spec in self.contracts.extractors.get(action.tool, []):
            if spec.when is not None and not spec.when(result):
                continue
            value = spec.value(result) if callable(spec.value) else spec.value
            metadata = spec.metadata(result) if callable(spec.metadata) else (spec.metadata or {})
            name = spec.predicate(result) if callable(spec.predicate) else spec.predicate
            writes.append((name, value, dict(metadata)))
        return writes, list(self.contracts.invalidations.get(action.tool, []))

    def verify_return(
        self, action: ProposedAction, result: ToolResult, agent_state: Any = None
    ) -> ReturnVerdict:
        """The enforcement map on the return event $(T, result)$.

        The call has executed, so the event cannot be blocked; what ACORN
        decides is whether the agent's control state may advance on it.
        All facts the result would write are applied on a checkpoint and
        the joint valuation is checked against every assumption, so the
        verdict is on the return event as a whole, not per fact. An
        enforcing controller suppresses a breaking return (:meth:`update`
        then writes nothing from it and the caller withholds the result
        from the model); an auditor only reports the breakers.
        """
        if not self.contracts.has_assumptions:
            return ReturnVerdict()
        writes, invalidations = self._return_writes(action, result)
        if not writes and not invalidations:
            return ReturnVerdict()
        probe = self.facts.checkpoint()
        try:
            for name, value, _ in writes:
                self.facts.assert_fact(name, value)
            for predicate in invalidations:
                self.facts.invalidate_fact(predicate)
            valuation = self._fact_valuation(agent_state)
        finally:
            self.facts.restore(probe)
        breakers = [c.name for c in self.backend.assumption_breakers(valuation)]
        return ReturnVerdict(breakers=breakers, suppressed=bool(breakers) and self.enforcing)

    def update(
        self,
        action: ProposedAction,
        result: ToolResult,
        agent_state: Any = None,
        *,
        return_verdict: ReturnVerdict | None = None,
    ) -> None:
        """Commit an executed action into both worlds: trace monitors first,
        then fact extraction from the structured ToolResult.

        The call event always commits (it happened). The return event
        commits only if :meth:`verify_return` passes it: a suppressed
        return writes no facts and retracts nothing, so the control state
        does not advance on a result the model never receives. Pass the
        verdict in when the caller already computed it to decide what to
        show the model; otherwise it is computed here."""
        if return_verdict is None:
            return_verdict = self.verify_return(action, result, agent_state)
        args = dict(action.args)
        args["succeeded"] = 1 if result.ok else 0
        event = Event(
            ts=len(self.events),
            agent=self.agent_id,
            event_type="tool_call",
            tool=action.tool,
            args=args,
        )
        derived = self._derived_ctx(action)
        self._grounding.current_ctx.update(derived)
        try:
            valuation = ground_event(
                event, len(self.events), self._grounding, self.contracts.content_atoms
            )
            valuation.update(self._fact_valuation(agent_state))
            violated = self.backend.step(valuation)
        finally:
            for k in derived:
                self._grounding.current_ctx.pop(k, None)
        self.events.append(event)
        if violated:
            # Only reachable in observe-style flows (enforce blocks first).
            self.tracer.record(
                "contract/violation", tool=action.tool, contracts=[r.name for r in violated]
            )

        if return_verdict.suppressed:
            self.tracer.record(
                "return/suppressed", tool=action.tool, contracts=list(return_verdict.breakers)
            )
        elif result.ok:
            writes, invalidations = self._return_writes(action, result)
            # A verdict with no breakers has cleared the joint write, so the
            # per-write probe is skipped; an auditor's verdict with breakers
            # falls through to it, which records the break without suppressing.
            checked = not return_verdict.breakers
            for name, value, metadata in writes:
                self.assert_fact(
                    name,
                    value,
                    agent_state=agent_state,
                    checked=checked,
                    source=action.tool,
                    **metadata,
                )
            for predicate in invalidations:
                self.invalidate_fact(predicate)

        for ob in self.obligations.on_action_executed(action.tool, result.ok):
            self.tracer.record("obligation/satisfied", obligation=ob.desc, tool=ob.tool)

    # ------------------------------------------------------------------
    # Session end
    # ------------------------------------------------------------------

    def finalize(self) -> dict:
        """End-of-session report. Pending obligations are violations here —
        ACORN's active semantics, not the weak finite-trace collapse."""
        ltlf = [r.name for r in self.backend.finalize()]
        pending = [ob.desc for ob in self.obligations.pending()]
        for desc in pending:
            self.tracer.record("obligation/pending", obligation=desc)
        for name in ltlf:
            self.tracer.record("contract/final", contract=name)
        out = {"ltlf_violations": ltlf, "pending_obligations": pending}
        statuses = self.backend.assumption_statuses()
        broken = [n for n, st in statuses.items() if st == "broken"]
        if broken:
            # The environment, not the agent: a contract whose assumption
            # was falsified is IDLE, so its guarantee no longer binds. Under
            # enforcement this list is empty — assert_fact suppresses the
            # write that would break an assumption — so a non-empty list
            # means the environment reached the control state another way.
            out["idle_contracts"] = broken
            for name in broken:
                self.tracer.record("contract/assumption_broken", contract=name)
        return out
