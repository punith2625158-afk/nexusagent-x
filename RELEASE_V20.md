# NexusAgent X 2.0 — verified workflow composition

## Scope
This release extends the v1.2 local engine, rather than replacing it. It adds a composable, typed, read-only data workflow language and a local Studio. The language supports eight registered operations: filter, project, group_sum, group_count, sort, join, count, report. Up to 16 nodes, 4 tables, 500 rows per table, 12 columns per table, integer or text cells. Inputs and outputs are bounded to 250 KB (canonical JSON); integer cells and derived integer values have magnitude <= 10^12. Joins require unique right-hand keys and nonoverlapping non-key columns. Intermediate results that exceed limits fail closed. This is **not** arbitrary programming or general-purpose agent autonomy.

## Windows quick start (Python 3.10+)
Extract into D:\NexusAgentX. Open the directory containing nexus.py in VS Code.

```powershell
py -m unittest -v
py nexus.py serve
```

Open http://127.0.0.1:8765/studio. Load example, inspect the plan and data, click **Validate & review exact plan**, then **Approve & execute**. Editing plan, input or budget invalidates the review. The example returns South=1400 and North=400 after filtering sales to at least two units, plus category counts. The classic workbench remains at `/`.

```powershell
py composer.py demo
py benchmark_composer.py
```

CLI review / execute:

```powershell
py composer.py review --data samples/studio_data.json --plan samples/studio_plan.json
# Review the plan and input file before copying the printed digest:
py composer.py run --data samples/studio_data.json --plan samples/studio_plan.json --approve YOUR_REVIEWED_DIGEST
```

The digest binds the plan, dataset contents, budget and composer version. It is not a secret, signature, access-control mechanism or cryptographic evidence of human consent. The UI requires a separate review click. The database persists input and intermediate data; use nonsensitive fixtures or protect/delete the local database yourself. Do not publish it.

## Optional integrations (not required for core)
- Ollama: run `ollama list`, choose an installed model, enter its name in Studio, request a plan. The adapter uses fixed loopback `/api/chat` with JSON schema, no proxies or redirects. Dataset rows are not sent, but column names and the objective are; avoid sensitive metadata and use a trusted local model rather than a remote/cloud-backed model. Review semantic correctness. Model transport was mock-tested; live Ollama was unavailable in the build environment.
- Live evaluation: `py eval_planner.py --model qwen2.5:3b` (replace model with installed name). Five fixed fictional known-answer tasks. Reports incorrect results as failures. Never runs arbitrary user data automatically.
- LangGraph: in a virtual environment install LangGraph, then `py benchmark_composer.py --langgraph`. The adapter uses StateGraph and the same Python/SQL tools, with sequential scheduling as a baseline; it is not a maximal optimized LangGraph implementation. Dependency was unavailable in the build environment.
- MCP: optional review-only stdio adapter `mcp_review.py` using the official SDK 1.x API (`mcp.server.fastmcp.FastMCP`). Use a separately reviewed compatible SDK (`mcp<2`) in a virtual environment, launch `py mcp_review.py` from a compatible MCP client. It exports a tool catalog and plan validation; **no execution, data access or arbitrary tool calls**. Tool functions tested directly; actual MCP transport untested. Review dependencies before installing.

References: https://ollama.com/blog/structured-outputs ; https://reference.langchain.com/python/langgraph/graph/state/StateGraph ; https://github.com/modelcontextprotocol/python-sdk .

## Evidence and limitations
See `test_results_v20.txt`, `research/benchmark_composer.json`, and `research/browser_smoke.txt`. New tests cover wrong tool names, cycles, missing dependencies, unused nodes, type violations, injection-shaped literal data, SQL identifier injection, changed approvals, budget exhaustion, resume, duplicate join keys, independent computation disagreement, randomized sums, and authenticated loopback HTTP flow. The direct reference pipeline and NexusAgent both verify 90/90 synthetic cases; direct pipeline is faster. The reference shares the same algorithms, not an independent external gold dataset. Fixed example and randomized tests include known expectations. No claims of scientific novelty or superiority over GPT. Browser interaction and responsive layout not verified because Chromium navigation was blocked by the environment; HTTP flow and JS syntax were checked. Earlier tests and research logs remain historical evidence, not new v2.0 results. No cross-machine hardware or real model available. No independent security audit or production certification. Existing worker capabilities remain limited to registered aggregation tasks; composed data DAGs run on local threads. 

## Threat model
Model output and user-provided plans are untrusted. The only execution targets are registered read-only functions; identifiers are restricted and SQL values parameterized. Independent Python/SQL implementations must agree on computed results. Agreement is not a proof of correct interpretation of natural language or of source-data truth. The local HTTP service remains loopback-only and checks Host, Origin and token for POST. It is not a multi-user authentication or authorization system. The engine's hash chain detects accidental inconsistencies but cannot resist a privileged attacker rewriting the entire database. No OS-level sandbox for untrusted code; arbitrary code is prohibited. User-supplied objectives, inputs and local SQLite files may contain secrets, so do not expose them publicly. The earlier Vercel browser-only demo is unchanged; the backend is deliberately not internet-facing. No public GitHub repository was created in this release.

## Future validation gates
Real Ollama known-answer tests; actual LangGraph comparison with matched policies; independent security review; multi-machine worker run; browser accessibility/visual validation; external user trials. Only after these gates consider public full-stack deployment. No paid subscription needed for the core.
