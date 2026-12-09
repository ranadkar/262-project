# <img src="assets/acorn_icon.png" alt="" width="40" align="top"> ACORN

**Contract-based symbolic control of LLM agents.**

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![CI](https://github.com/yfxiao16/ACORN/actions/workflows/ci.yml/badge.svg)](https://github.com/yfxiao16/ACORN/actions/workflows/ci.yml)

![The ACORN framework: a contract library compiles to DFA monitors whose control state drives three stages before every tool call: mask the tool set, route to the model or fast-forward past it, and verify every call before it reaches the environment](https://github.com/yfxiao16/ACORN/blob/416bf9918025e98470d99da3180fe91b3cd37ee3/assets/acorn_fig1.png)

Declare a procedure once, as contracts over the agent's tool calls.
ACORN hides the tools the contracts rule out, executes the steps they
determine without asking the model, and checks every call before it
runs.

ACORN (Agentic COntract-based Runtime coNtrol) is a neuro-symbolic agent
framework. A contract library, assume-guarantee contracts in
ALTL<sub>f</sub> over the tool-call trace, compiles to deterministic
automata whose joint state the framework walks as a residual policy
graph: each node carries the tools the contracts still admit and, when
only one remains, the call itself. Three mechanisms read that graph
before every step. **Masking** exposes only the admissible tools.
**Fast-forward** executes a step the contracts determine, or an
obligation that has fallen due, with no model call. **Verification**
checks every call before it executes, whether the model proposed it or
the framework scheduled it, and every result before the model sees it.
ACORN drives the agent loop itself, so the guarantee holds by
construction: every executed action crosses the same boundary. On all
ten domains of Amazon SOP-Bench it raises macro-average task success
from 71.4% to 94.5% with no committed procedure violation, at lower cost
than the unguarded baseline, with libraries that transfer unchanged
across five models.

ACORN is the control sibling of
[ContrAgent](https://github.com/yfxiao16/ContrAgent), which supervises
an agent's calls from outside; ACORN turns the same contracts into the
action space.

## Installation

ACORN builds on ContrAgent, the contract kernel (formulas, monitors,
event grounding), which is not on PyPI yet:

```bash
git clone https://github.com/yfxiao16/ContrAgent ../ContrAgent
pip install -e ../ContrAgent
pip install -e ".[dev]"          # Python 3.10+; add .[benchmarks] for the benchmark adapters
```

## Quick start

An agent is a model, its tools, and a contract library. Tools say what
the agent *can* do; contracts say what is *allowed and required*; ACORN
drives the loop.

```python
import acorn

agent = acorn.Agent(model=acorn.models.resolve("openai:gpt-5-mini"),
                    instructions="You are a bank service agent.")

@agent.tool
def verify_identity(user_id: str) -> dict:
    "Verify the customer's identity."
    return {"verified": True}

@agent.tool
def issue_refund(order_id: str, amount: float) -> dict:
    "Issue a refund for an order."
    return {"refunded": True}

agent.attach(acorn.ContractLibrary("refund-desk-v1", [
    acorn.action("issue_refund").requires("identity_verified").at_most(1),
    acorn.after("verify_identity").asserts("identity_verified",
                                           when=lambda r: r.output["verified"]),
]))

agent.run("Refund order #123 for customer u1", verbose=True)
```

Until the identity is verified the model does not see `issue_refund`; a
premature refund is refused with the recovery step named; a second
refund is refused outright. A contract is a rule about the trace, a
fact is what a tool result established, and an obligation
(`acorn.when(fact).obligates(tool)`) is a duty a fact creates, which
ACORN discharges itself when its arguments are determined. `verbose=True`
prints every decision as it happens.

The model key is read from the environment (`OPENAI_API_KEY`,
`ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, or the AWS pair), then from a
`.env` in the working directory. [`examples/`](https://github.com/yfxiao16/ACORN/tree/416bf9918025e98470d99da3180fe91b3cd37ee3/examples/) runs the same
programs with a scripted model and no credentials:
[`quickstart.py`](https://github.com/yfxiao16/ACORN/blob/416bf9918025e98470d99da3180fe91b3cd37ee3/examples/quickstart.py) is the program above,
[`bank_demo.py`](https://github.com/yfxiao16/ACORN/blob/416bf9918025e98470d99da3180fe91b3cd37ee3/examples/bank_demo.py) shows an obligation being
fast-forwarded and a forbidden call refused, and
[`embed_controller.py`](https://github.com/yfxiao16/ACORN/blob/416bf9918025e98470d99da3180fe91b3cd37ee3/examples/embed_controller.py) drives ACORN from
a loop of its own.

## Using ACORN from your own loop

`acorn.Agent` is a reference loop over `acorn.Controller`, one session of
control any loop can drive. `route()` masks the tools and says who acts
next; `verify(call)` is the boundary every call crosses; `commit(call,
result)` verifies the result and advances the state; `execute(call)`
chains the three when ACORN runs the tools.

```python
controller = acorn.Controller(library, tools=registry)
while True:
    decision = controller.route()
    if decision.kind is acorn.StepKind.SYMBOLIC_EXECUTE:
        controller.execute(decision.action)            # no model call
        continue
    turn = my_model(messages, tools=registry.schemas(decision.actions))
    for call in turn.tool_calls:
        outcome = controller.execute(call)             # verify → run → commit
        messages.append(tool_message(outcome.feedback()))
```

## Documentation

- [SDK reference](https://github.com/yfxiao16/ACORN/blob/416bf9918025e98470d99da3180fe91b3cd37ee3/docs/SDK.md): the public surface in three tiers, the
  contract DSL, where a contract library lives, flows, model adapters,
  and the extension points.
- [Design](https://github.com/yfxiao16/ACORN/blob/416bf9918025e98470d99da3180fe91b3cd37ee3/docs/DESIGN.md): the architecture and what is reused from
  ContrAgent.
- [Results ledger](https://github.com/yfxiao16/ACORN/blob/416bf9918025e98470d99da3180fe91b3cd37ee3/docs/RESULTS.md): every reported number, with the
  script and result file behind it.

## Results

Compliance is audited under every condition by the same contract
library in observe mode, so the accounting does not depend on which
controller ran. Full per-cell numbers, including the ones that run
against the system, are in [docs/RESULTS.md](https://github.com/yfxiao16/ACORN/blob/416bf9918025e98470d99da3180fe91b3cd37ee3/docs/RESULTS.md).

| Benchmark | Result |
|---|---|
| Amazon SOP-Bench, 10 domains, gpt-5-mini | task success 71.4% → **94.5%** (macro), no committed violation, lower cost than the unguarded baseline |
| Same libraries, four more models | Claude 4.5 Haiku and Sonnet, gpt-oss-120B, Llama-3.3-70B: the weaker the base model the larger the uplift, and the ceiling is shared (Llama 0% → 95% on dangerous goods) |
| τ²-bench retail (gpt-4.1-mini) | pass^1 63.4 vs 63.6 for the official agent, pass^4 **39.5** vs 31.6, no committed violation |
| τ²-bench airline | pass^1 **62.0** vs 40.5, pass^4 **42.0** vs 20.0, violations 55% → 0 |

**Reproducing.** Every row makes real model calls and needs a key.
Amazon SOP-Bench packs are not redistributed: obtain them from the
official release and place each under
`benchmarks/amazon_sopbench/data/<domain>_sop/`, then

```bash
python3 -m benchmarks.amazon_sopbench.run_pack \
    --pack benchmarks/amazon_sopbench/data/dangerous_goods_sop \
    --model openai:gpt-5-mini --condition acorn --mask-granularity step \
    --out results/mini_dangerous_goods_acorn.json
```

with `--condition` one of `baseline | passive | mask | acorn` and
`--mask-granularity` one of `step | phase | hint`. The τ²-bench adapter
(`benchmarks/tau2_acorn/run_batch.py`) needs the `tau2` package and
`TAU2_DATA_DIR`; the library the reported runs enforced is
`benchmarks/tau2_acorn/tau2_bench_acorn.yaml`. `scripts/` renders the
tables from the JSON cells under `results/`.

## Citation

See [CITATION.cff](https://github.com/yfxiao16/ACORN/blob/416bf9918025e98470d99da3180fe91b3cd37ee3/CITATION.cff); the preprint reference will appear
here when it is available.

## License

Apache-2.0, see [`LICENSE`](LICENSE). The per-task results under
`results/` were produced on Amazon SOP-Bench (CC BY-NC 4.0); its labels
are not included, and [results/README.md](https://github.com/yfxiao16/ACORN/blob/416bf9918025e98470d99da3180fe91b3cd37ee3/results/README.md) records
what the files contain. [CONTRIBUTING.md](https://github.com/yfxiao16/ACORN/blob/416bf9918025e98470d99da3180fe91b3cd37ee3/CONTRIBUTING.md) has the
development workflow.
