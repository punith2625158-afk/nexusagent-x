# Cloud evaluation: NexusAgent X

## Cross-platform regression validation

[GitHub Actions run 47540001049](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47540001049) passed all six environments: Ubuntu and Windows with Python 3.10, 3.12 and 3.14. The workflow requires discovery of at least 132 tests and executes two CLI smoke tests. The Python 3.10 controller-lock bug discovered by the initial matrix was fixed in commit c108e807bf234745f520b792d18b4046e497a67b.

## Matched-framework experiment

[GitHub Actions run 47540345314](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47540345314), framework job 145736980825. Source commit 5f1809b789c873e31d18d67f404807af7a4d5f4b. Python 3.12, Ubuntu hosted runner, LangGraph 1.0.10. Sixty synthetic invoice/payment workloads, seed 90210. Same calculation and independent SQL oracle across methods. Execution order rotates by case.

| Method | Correct / total | Median latency (ms) |
|---|---:|---:|
| Direct verified Python | 60/60 | 1.5635 |
| LangGraph | 60/60 | 2.5405 |
| NexusAgent X | 60/60 | 5.521 |

NexusAgent is 2.17x slower than LangGraph on this workload. NexusAgent includes in-memory engine and audit setup, while the baseline graph is compiled once. The comparison is end-to-end for these adapters, not a matched comparison of equivalent persistence or recovery features. No model inference is included. Raw per-case timings and dependency versions are available in the workflow's framework-evidence artifact (30-day retention). No statistical or general superiority claim is warranted.

## Live planning: initial baseline

[GitHub Actions run 47540345314](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47540345314), live-planner job 145736980623, Qwen2.5 1.5B via Ollama. Five known-answer fictional tasks yielded **1/5 exact correct answers**: three structurally invalid proposals rejected, one verified execution with incorrect semantic output, and one correct output. Successful workflow execution does not imply accurate planning.

The follow-up changes the planner's parameter schemas and instructions and uses Qwen2.5 3B. It retests the same development fixtures, so it is not independent held-out evidence or an isolated causal comparison. See the latest evaluation workflow for the subsequent results. No paid inference API is used.
