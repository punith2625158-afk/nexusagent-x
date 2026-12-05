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

## Live planning: second development run

[Run 47540642220](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47540642220), Qwen2.5 3B with explicit parameter schemas: **3/5 correct**, two structural rejections (table inputs and projection), no incorrect verified answers on these five tasks. This is a joint model and prompt/schema change, not a controlled model comparison. All six regression jobs in [run 47540622431](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47540622431) passed.

The subsequent repair implementation allows at most one additional proposal using an allowlisted structural error category, never executes invalid plans, and retains human approval. Three new mocked regression cases cover successful repair, retry bounds, and network failure behavior. Its live accuracy and regression results are pending; see the latest workflow. Retrying structural errors cannot establish semantic correctness.

## Third development run and new-fixture protocol

[Run 47540857538](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47540857538) returned **4/5 correct** with Qwen2.5 3B and bounded structural repair. One grouping proposal was rejected. All four correct proposals succeeded on the first attempt, so improvement cannot be causally attributed to repair. [Run 47540857513](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47540857513) passed all six environments with 135 tests.

A separate frozen suite, `eval_generalization.py`, now evaluates ten previously unused synthetic read-only objectives and two unsupported objectives, measuring exact answers, incorrect verified answers, rejection and errors separately. Reference plans and expected answers are not sent to the model. The planner is unchanged for this evaluation; results are pending. This is new-fixture testing, not an external independent or statistically representative benchmark.

## Final portfolio validation

[Run 47541254689](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47541254689) passed 138 tests on each of six Linux/Windows and Python configurations (828 test executions), plus CLI smoke tests. [Run 47541254700](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47541254700) repeated the 4/5 development score and measured the following new-fixture outcomes with Qwen2.5 3B:

| Outcome | Count |
|---|---:|
| Correct supported objective | 8/10 |
| Rejected supported objective | 1/10 |
| Verified but semantically wrong supported objective | 1/10 |
| Unsupported objective rejected | 1/2 |
| Unsupported objective accepted (not executed) | 1/2 |

The wrongly verified objective was filtered grouping. The accepted unsupported objective requested a median. This demonstrates why operation-level verification does not establish intent correctness. The portfolio release preserves mandatory human review and makes no production autonomy claim. The repeat framework benchmark verified 60/60 per adapter: direct 1.200 ms, LangGraph 1.9375 ms and NexusAgent 4.4105 ms median. These are synthetic tests on hosted hardware; timings vary and feature parity is not established.

## Automated static security scan

[Bandit 1.8.6 run 47541947646](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47541947646) scanned tracked Python source including tests (2,463 lines of code). Report: 0 high-severity, 13 medium-severity and 39 low-severity findings; no scanner errors. The JSON report is retained as a workflow artifact for 30 days. Findings are automated flags, not confirmed vulnerabilities; medium/low findings have not been individually triaged. The scan uses report-only exit behavior and is not an independent penetration test or a production-security certification. Continue using the private local workbench with fictional data and human approval.
