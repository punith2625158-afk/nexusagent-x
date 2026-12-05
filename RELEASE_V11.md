# NexusAgent X v1.1: networked execution and typed AI planning

This release preserves the v1.0 kernel and research artifacts. It adds an optional authenticated HTTP transport for registered aggregation operations and a natural-language proposal adapter. It is a local/controlled-network research prototype, not a production sandbox or general-purpose agent.

## Start on Windows

Extract the ZIP into `D:\NexusAgentX` and open its inner project folder in VS Code. In PowerShell, `py nexus.py serve` launches the existing workbench at http://127.0.0.1:8765. No packages or API keys are required for deterministic workflows. `py -m unittest -v` runs the test suite.

### Two workers (optional)

Generate one random secret in PowerShell:

```powershell
py -c "import secrets; print(secrets.token_hex(32))"
```

In each of three terminals in the project folder, set `$env:NEXUS_WORKER_TOKEN` to the same generated value (do not commit it). In terminal 1 run `py cluster.py --port 8766`; in terminal 2 run `py cluster.py --port 8767`. In terminal 3 run:

```powershell
py nexus.py serve --worker http://127.0.0.1:8766 --worker http://127.0.0.1:8767
```

Choose Aggregate in the browser and execute. The workbench lists worker transport events. Or run:

```powershell
py nexus.py run --example aggregate --worker http://127.0.0.1:8766 --worker http://127.0.0.1:8767
```

The example sums 1 through 40 (820), triggers capacity failure, and repairs the DAG. Transport failures can fail over to other workers; `--local-fallback` permits local execution when no endpoint is available. A declared operation failure triggers the kernel's normal repair logic, not blind transport retries. Results are independently checked by the controller. Transport retries do not add declared kernel cost; timings are recorded separately. Worker events are per-invocation diagnostics, not part of the durable hash ledger.

Non-loopback workers require TLS certificates and keys (`--cert`, `--key`); clients require trusted HTTPS endpoints with certificate validation. Actual cross-machine TLS deployment has not been tested. Use only controlled, trusted networks. No public exposure, untrusted code or sensitive data. Shared bearer tokens are not per-user authorization; server slots and request sizes are bounded, not a comprehensive denial-of-service defense. Worker processes are not security sandboxes.

### Optional AI proposal

With Ollama running locally and a compatible model already installed, run:

```powershell
py goal_planner.py "Sum the numbers 10, 20 and 30" --model qwen2.5:3b
```

Review the returned `goal` object against the objective, copy it into `goal.json`, then run `py nexus.py run --goal goal.json`. The adapter requests structured output (see https://ollama.com/blog/structured-outputs), validates against the existing compiler, and never executes proposals automatically. The user must verify semantic accuracy. The model identifier is an example, not installed by this release. Real model execution was not tested; mock tests validate parsing and end-to-end deterministic execution. On an 8 GB system, deterministic workflows are the safest starting point.

## Evidence

76 automated tests pass locally on Linux (67 retained + 9 additions). `test_results_v11.txt` records the suite. `research/cluster_smoke.json` contains an actual CLI run against two independent loopback worker processes. All aggregation output was verified and the total was 820. No performance superiority claim is made. No external agent benchmark, production security review, Windows execution, live model execution, or GitHub deployment was performed.
