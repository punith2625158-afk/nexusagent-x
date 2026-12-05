# NexusAgent X | Portfolio release 2.1

**Verification-first AI workflow execution engine** built with Python, SQLite, typed DAGs, independent Python/SQL result checks and optional local AI planning.

[![Tests](https://github.com/punith2625158-afk/nexusagent-x/actions/workflows/ci.yml/badge.svg)](https://github.com/punith2625158-afk/nexusagent-x/actions/workflows/ci.yml)
[![Evaluation](https://github.com/punith2625158-afk/nexusagent-x/actions/workflows/evaluation.yml/badge.svg)](https://github.com/punith2625158-afk/nexusagent-x/actions/workflows/evaluation.yml)

[Public browser demo (sample data)](https://nexusagent-x-demo.vercel.app) · [Cloud setup](CLOUD_TESTING.md) · [Measured evidence](research/CLOUD_EVALUATION.md) · [Security hardening](RELEASE_V21.md)

## What it does

Natural-language objectives become proposed read-only workflows. The planner emits structured tool calls, not arbitrary executable code. A bounded validator-guided retry can repair malformed proposals. A human reviews the exact plan and inputs before execution. The engine schedules dependencies, reserves declared cost, cross-checks outputs and records a hash-linked audit trail.

```mermaid
flowchart LR
 A[Objective] --> B[Local model planner]
 B --> C[Typed validation]
 C -->|One bounded retry| B
 C -->|Valid| D[Human review]
 C -->|Invalid after retry| E[Reject]
 D --> F[DAG engine]
 F --> G[Python and SQL checks]
 G --> H[SQLite ledger and results]
```

## Run it

Python 3.10 or newer; the core uses the standard library.

```bash
python -m unittest -v
python nexus.py serve
```

Open http://127.0.0.1:8765/studio. In GitHub Codespaces, run `python cloud_serve.py` and keep port 8765 private. The public demo is browser-only, not a hosted copy of the Python engine.

Optional local AI: install Ollama, start its loopback service and pull `qwen2.5:3b`. Then run `python eval_planner.py --model qwen2.5:3b` or `python eval_generalization.py --model qwen2.5:3b`. The evaluation scripts automatically execute only fixed fictional fixtures; the normal workbench requires human approval.

## Measured results

| Experiment | Observed result |
|---|---|
| [Cross-platform CI](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47541254689) | 138 tests on each of 6 environments; 828 test executions |
| [Framework benchmark](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47541254700) | 60/60 verified outputs per adapter; NexusAgent 4.4105 ms median vs LangGraph 1.9375 ms |
| Live planner development tasks | 4/5 correct |
| New synthetic supported tasks | 8/10 correct |
| Unsupported tasks | 1/2 rejected |
| [Bandit static scan](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47541947646) | 0 high, 13 medium, 39 low automated findings (untriaged) |

Full methodology, historical results and limitations: [Cloud evaluation report](research/CLOUD_EVALUATION.md). The model and prompt changed between early development runs, so the improvement from 1/5 to 4/5 is not a controlled ablation. The 10 new tasks are not an external benchmark. Timing comparisons are not feature-equivalent.

## Code map

| File | Role |
|---|---|
| engine.py | Persistent concurrent DAG, budget reservations and ledger |
| composer.py | Typed relational workflows, validation, approval digest and result checks |
| local_model.py | Bounded loopback-only Ollama transport |
| repair_workflow.py | Registered workflow repair |
| symbolic.py | Shortest-path and bounded allocation solvers |
| webapp.py / studio.html | Private local workbench |
| eval_planner.py / eval_generalization.py | Reproducible AI accuracy evaluations |
| benchmark_cash.py | Matched synthetic framework benchmark |

## Release status

**Portfolio release finalized December 5, 2026.** All six regression jobs and both evaluation jobs completed. The latest source and benchmark results are recorded in [release notes](RELEASE_PORTFOLIO.md). The security scan is report-only, not a security certification.

## Boundaries

This is a portfolio research prototype, not AGI, a production service or a proven replacement for other frameworks. One new-fixture result was operationally verified but semantically incorrect; another unsupported request was accepted by the planner (not executed by the evaluator). Human review remains necessary. Hash-linked audit records are not externally anchored or immutable. Subprocess containment is not an untrusted-code sandbox. Do not expose the backend publicly or supply sensitive data. Real Codespaces browser forwarding, independent security review and real customer validation remain unverified. No explicit open-source license has been selected.

`source-manifest.json` is the original release import manifest, not a checksum of subsequent commits. Historical experiments: [v2.1](RELEASE_V21.md), [v2.0](RELEASE_V20.md), [v1.2](RELEASE_V12.md), [v1.1](RELEASE_V11.md), [earlier research](V05.md).
