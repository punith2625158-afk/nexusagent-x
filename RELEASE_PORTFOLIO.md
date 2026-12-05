# NexusAgent X — finalized portfolio release

Date: December 5, 2026. This document records the portfolio milestone, not a production security certification.

## Changes since the original 2.1 cloud archive

- Python 3.10-compatible SQLite controller lock handling.
- Tool-specific structured planning schemas and bounded validator-feedback retry.
- Expanded regression tests and a separate synthetic generalization evaluation.
- Automated cross-platform testing, live Ollama and LangGraph benchmarks, and Bandit static scanning.

## Verified evidence

| Experiment | Result |
|---|---|
| [Regression matrix](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47541254689) | 138 tests x 6 environments = 828 passing executions |
| [Live evaluation](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47541254700) | Qwen2.5 3B: 4/5 development tasks and 8/10 new supported tasks correct |
| Unsupported requests | 1/2 rejected; the accepted request was not executed by the evaluator |
| Framework comparison | 60/60 verified outputs each; NexusAgent 4.4105 ms vs LangGraph 1.9375 ms median |
| [Static scan](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47541947646) | 0 high, 13 medium and 39 low automated flags; not individually triaged |

See [full evaluation report](research/CLOUD_EVALUATION.md) for scope, source commits, and methodology. Benchmark inputs are fictional. Successful verification does not establish intent correctness. The public demo is browser-only, and the private workbench must not be exposed publicly. Independent review, production deployment, and real-world usage validation remain outside this release. No license has been selected.

## Reproduce

Run `python -m unittest -v` and `python nexus.py serve` from the repository root. See [cloud setup](CLOUD_TESTING.md) for private Codespaces and optional local Ollama. The original source manifest records the imported archive and does not describe later commits.
