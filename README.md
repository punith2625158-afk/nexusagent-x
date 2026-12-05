# NexusAgent X

**Verification-first autonomous workflow engine** · Python, SQLite, DAG execution, independent result verification, and optional local AI planning.

[![Tests](https://github.com/punith2625158-afk/nexusagent-x/actions/workflows/ci.yml/badge.svg)](https://github.com/punith2625158-afk/nexusagent-x/actions/workflows/ci.yml)

[Cloud setup](CLOUD_TESTING.md) · [Browser demo (sample data)](https://nexusagent-x-demo.vercel.app) · [Security hardening](RELEASE_V21.md) · [Workflow composition](RELEASE_V20.md)

## Quick start

```bash
python -m unittest -v
python nexus.py serve
```

Open `http://127.0.0.1:8765/studio`. In GitHub Codespaces, use `python cloud_serve.py` and keep the forwarded port private.

## What is implemented

- Persistent DAG scheduling, bounded cost routing, failure recovery, and hash-linked audit records.
- Registered and composable data operations, independent Python/SQL verification, and human review of proposed workflows.
- Optional Ollama planning, authenticated worker processes, and a private browser workbench.

## Evidence and limits

[Cloud evaluation report](research/CLOUD_EVALUATION.md) records all six passing regression configurations and the completed LangGraph comparison, including the measured latency disadvantage. Live model evaluation is tracked separately in the [AI and framework workflow](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47540345314).

The [release import](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47539296396) passed file integrity checks, regression tests, and CLI smoke tests. The [cross-platform CI matrix](https://github.com/punith2625158-afk/nexusagent-x/actions/workflows/ci.yml) tests Linux and Windows on Python 3.10, 3.12 and 3.14, requiring at least 132 discovered tests. See the current run rather than assuming all platforms pass.

`source-manifest.json` records the original imported cloud release, not the hashes of subsequent development commits. Historical benchmark and test artifacts are retained as evidence for their respective releases.

This is a research and portfolio prototype, not a production-grade multi-tenant service. The public demo is browser-only. Live-model accuracy, independent security auditing and real multi-machine deployment remain to be validated.

## Historical release notes

# v2.1 hardening update

See [RELEASE_V21.md](RELEASE_V21.md) for audited defects, patches, testing evidence and remaining limitations. Run `py -m unittest -v` and start the local studio with `py nexus.py serve`.

# NexusAgent X 2.0

**New: [Workflow Studio and verified composition release guide](RELEASE_V20.md).**

Run `py nexus.py serve` and open `http://127.0.0.1:8765/studio`. Or run `py composer.py demo`. Core is dependency-free; live model and optional integrations require local setup.

---

## Historical v1.2 documentation

# NexusAgent X v1.1

**New release:** See [RELEASE_V11.md](RELEASE_V11.md) for authenticated worker setup, natural-language goal proposals, testing, and limitations. The original v1.0 documentation follows for historical context.

# NexusAgent X v1.0

Verification-first local autonomous execution research workbench. Python 3.10+; standard library only for the core. Tested here with Python 3.13.5 on Linux. Windows CI is configured but has not been run remotely.

## Quick start (Windows PowerShell)

Extract this folder to D:\NexusAgentX (or another location), open it in VS Code, and run from the directory containing `nexus.py`:

```powershell
py -m unittest -v
py nexus.py serve
```

Open http://127.0.0.1:8765 in a browser. Choose a template, modify JSON if needed, and click Execute workflow. The page shows actual outputs, ledger integrity, cost reservations and execution events. To resume a paused/budget-limited run, retain the same goal and run ID and raise the budget. To start a new run, clear the run ID. Stop the server with Ctrl+C. Use one controller at a time per database.

CLI examples:

```powershell
py nexus.py run --example aggregate
py nexus.py run --example shortest_path
py nexus.py run --example allocate
py nexus.py run --example reconcile_invoices
py final_benchmark.py
```

Optional local model classification (Ollama installed separately, models already pulled):

```powershell
py nexus.py propose "Find the shortest path in my network" --models qwen2.5:3b
```

Multiple model names can be supplied. Only a supported goal label is accepted, and a strict majority is required. Classification is separate from execution: the user chooses and supplies the typed goal. The classifier is mock-tested, not tested against an actual installed model. No API key is needed for deterministic workflows. No model is downloaded automatically. On low-RAM computers, run the core without models.

## Architecture

`nexus.py` is the CLI and bounded goal compiler. `webapp.py` serves the local workbench on loopback. `engine.py` is the persistent concurrent DAG kernel, with fixed, global, contextual and discounted routing. It reserves declared cost before execution, checks dependencies and commits verified outputs and a hash-linked ledger. `repair_workflow.py` and `workers.py` implement registered subprocess aggregation with timeout, fault injection and graph repair. `symbolic.py` implements directed nonnegative shortest paths and bounded 0/1 knapsack. Shortest path checking verifies a witness path and edge inequalities (or closure of reachable labels for unreachability); knapsack checking compares a feasible witness with independent exhaustive enumeration, capped at 16 items. `workflows.py` implements invoice reconciliation. `vase.py` and `continual.py` retain prior experimental strategy synthesis and aggregation-specific bandit studies. The integrated discounted router in v1 uses a separate bounded, recency-weighted estimate over committed kernel attempts; it is not the same bandit as v0.5. `final_benchmark.py` runs the actual kernel across four generated domains.

## Research evidence

`test_results_v1.txt`: 67 passed. `research/benchmark_v1.json`: 16 seeded cases per policy, 48 total, all verified; declared costs 87 per policy; no demonstrated adaptive advantage in this sample. Real subprocess workers ran aggregation; inputs are synthetic. Median wall-clock timings are local only. A larger benchmark was attempted but did not finish within the execution limit. Previous research artifacts are retained under `research/` with the archived release notes `V02.md` through `V05.md`; their costs and workloads differ and should not be combined as if directly comparable. Historical claims about a policy are limited to the specified experiment. All declared cost units are manually assigned, not measured API bills or CPU cost.

## Boundaries

This is a finished portfolio MVP, not AGI, a production service, or evidence of superiority to commercial AI models. No external AI benchmarks, live model tests, distributed execution, untrusted-code sandbox, remote deployment, or research novelty validation were completed. Strategy synthesis is finite and domain-specific; runtime repair uses registered templates. Model voting only classifies intent, not general-purpose reasoning. The integrated learner is heuristic and may fail to generalize. Verification can be computationally expensive. The ledger is hash-linked for integrity checks, not immutable or externally anchored; a privileged attacker could rewrite it. Subprocess containment is not a security sandbox. All registered functions must be trusted and idempotent. The browser service is intended only for single-user loopback, has no production authentication, and must not be exposed publicly. Local database contains workflow inputs and results. Do not use sensitive real invoices without appropriate protections.

## Interview topics

DAG scheduling, concurrent task execution, SQLite checkpoint transactions, contextual learning, independent proof checking, fault injection, resource limits, reproducible benchmarking and the tradeoff between correctness and verification overhead. Understand the code before claiming authorship or research achievements. This paragraph describes the historical v1.0 release, before publication.

## v1.2 update

See [RELEASE_V12.md](RELEASE_V12.md) for the new invoice/payment CSV workflow, local AI report planning, benchmark adapter, security notes and public browser demo.
