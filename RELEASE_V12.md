# NexusAgent X v1.2 — read-only audit workflow and public demonstration

This release extends v1.1 without requiring paid APIs. It is a local prototype, not an accounting system. All sample records are fictional. It reconciles invoice IDs with payment references and reports matched, unpaid, partial, overpaid and orphan payments. Currency amounts are nonnegative integer cents; it does not reconcile currencies, taxes, refunds or chargebacks. Reports always include whole-dataset totals, regardless of the selected view.

## Launch (Windows)

Extract to D:\NexusAgentX and open the inner directory in VS Code. Use PowerShell:

```powershell
py nexus.py serve
```

Open http://127.0.0.1:8765. Use the two CSV files in `samples/`, choose a report view, import, review the structured objective, and execute. Or use the CLI:

```powershell
py cash_audit.py samples/invoices.csv samples/payments.csv --db ':memory:'
py -m unittest -v
py benchmark_cash.py
```

There are two independent audit calculations: a Python indexed aggregation and an SQL join/group-by oracle. A simple scanning strategy is also registered as a fallback. The workflow runs through the persistent DAG kernel; its result is accepted only if it matches the SQL oracle. CSV headers are strict, duplicate IDs are rejected, each file is limited to 100 KB and 500 records. The UI shows audit events and ledger integrity.

## Optional actual local AI test

With Ollama installed and running, verify the exact model name with `ollama list`. If a compatible small model is not installed, `ollama pull qwen2.5:3b` is an example download (requires storage, network and sufficient RAM). Then:

```powershell
py audit_ai.py "Show invoices with payment discrepancies" --model qwen2.5:3b
```

Or enter that objective and the installed model name in the workbench. Review the proposed report view, then import and execute. The model receives the objective text and allowed views, not the CSV contents. Do not enter sensitive data in the prompt. The proposal is never automatically executed. Model integration has been mock-tested, not run against a live model in this environment.

## Comparison

`benchmark_cash.py --langgraph` runs the same seeded inputs and deterministic calculation/SQL verifier through a direct Python pipeline, NexusAgent and (if installed) a LangGraph StateGraph. To enable the external adapter on a machine with internet access, create a Python 3.12 venv, install `langgraph`, and record the installed version. The adapter follows the official graph API (https://reference.langchain.com/python/langgraph/graph/state/StateGraph). The local environment cannot install this dependency; it is explicitly skipped, not simulated. This is a task-specific orchestration comparison without LLM calls; it is not a general agent intelligence benchmark. Timing includes the cost of the in-memory kernel and ledger for NexusAgent. All inputs are seeded synthetic cases. The simple verified baseline is faster here.

Research methodology: evaluate verified completion, latency, resource cost, and fault recovery separately, use the same tools and inputs, report negative results; see Kapoor et al., *AI Agents That Matter*, https://arxiv.org/abs/2407.01502. No novelty claim is established.

## Publishing

A separate browser-only demonstration was deployed to Vercel and reported READY by the deployment API: https://nexusagent-x-demo.vercel.app. It computes a fixed fictional sample locally in the browser; it does not run the Python kernel, persistent database or Ollama. Anonymous access and browser rendering were not independently tested. Do not expose the loopback HTTP server to the public internet. The deployment is separate from this source archive and not linked to GitHub.

The authenticated GitHub account was accessible but no NexusAgent repository was found; the connector had no create-repository action. Create an empty repository named `nexusagent-x` on GitHub, then from the extracted source directory (after reviewing files):

```powershell
git init -b main
git add .
git commit -m "Release NexusAgent X v1.2"
git remote add origin https://github.com/punith2625158-afk/nexusagent-x.git
git push -u origin main
```

GitHub Actions runs the tests after push. The supplied workflow uses existing version tags, not pinned action commit SHAs; review CI before enabling secrets. Never commit .env, databases, API keys, worker credentials or customer CSV files. `samples/` contains only fictional CSVs.

## Cross-machine testing

Follow `RELEASE_V11.md` for two loopback worker processes. For a second machine, use a trusted private network and trusted TLS server certificate whose SAN matches the worker hostname. Set the shared worker token locally on both devices, start the worker with `py cluster.py --host <private-address> --port 8766 --cert <certificate-file> --key <private-key-file>`, allow traffic only from the controller on the private network, and configure the controller's TLS trust store for the certificate chain. On the controller run `py nexus.py run --example aggregate --worker https://<worker-hostname>:8766`. Check total 820, verified result, ledger integrity and worker event endpoint. Stop the worker and repeat with `--local-fallback` to test recovery. This has not been executed across two physical machines. Networked operations remain restricted to registered aggregation functions.

## Security scope

Read-only bounded data inputs; localhost server; origin/host/token validation; bounded JSON request body, read timeout, rejection of ambiguous transfer encoding and non-JSON content; no arbitrary shell commands from the model; workers require TLS for non-loopback connections. HTTP integration tests cover invalid tokens, origins, media types and successful import/execution. SQL queries use parameter binding. Local runs persist input and results in SQLite unless using an in-memory database; avoid sensitive data and review retention. Not a production sandbox, multi-tenant service, penetration test or comprehensive security audit. External user feedback, real-world datasets, cross-machine testing, live LLM experiments and independent research validation remain open.
