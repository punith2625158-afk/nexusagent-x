# NexusAgent X 2.1 — targeted hardening release

## Scope
Manual source review of the v2.0 execution engine, relational composer, model adapters, HTTP workbench and worker transport. This is not an independent security certification or a complete repository audit. Changes are local and require no new Python dependencies.

## Findings and remediation

| ID | Severity (estimated) | Original defect | Fix and regression evidence |
|---|---|---|---|
| NX-01 | High | Two independent controllers could reserve work on the same database/run; the second could abandon the first controller's active attempts. | Separate SQLite controller-lock database with an OS-backed write transaction; concurrent controllers are rejected. Lock is released on normal exit or process death. Concurrent-controller and existing forced-crash tests pass. |
| NX-02 | High | A valid ledger hash chain did not establish that the stored attempt costs, terminal states or outputs matched it. A truncated suffix could pass the chain-only check. | Reconcile manifest, attempt reservations, terminal states, output hashes and new routing metadata with committed database state. Regression tests alter costs, states, context, outputs and remove a terminal event. |
| NX-03 | Medium | Legal input integers could sum beyond the original 10^12 intermediate-cell limit, causing valid aggregation to fail. | Keep external input bound at 10^12; allow intermediate integers up to 10^15 (500 such values remain within SQLite's signed integer range). Regression checks verified sum of 2 × 10^12. |
| NX-04 | High | Older local-model adapters used default HTTP redirect/proxy handling; model responses were not uniformly size checked. | Shared loopback-only Ollama transport, no environment proxy or redirects, bounded response read. Tests verify handler configuration, rejection and response size. |
| NX-05 | Medium | JSON parser silently accepted duplicate object members and nonstandard NaN/Infinity constants. | Strict parser on HTTP requests and model responses/proposals; regression tests cover duplicate keys, NaN and duplicate goal fields. |
| NX-06 | Medium | Worker HTTP handler did not check content type, conflicting framing or incomplete body before parsing. | Require JSON Content-Type, one Content-Length, no Transfer-Encoding, bounded complete body. Regression rejects non-JSON and duplicate-key requests. |
| NX-07 | High | TLS handshake occurred during socket accept, before timeout/thread-slot enforcement; one stalled client could block service to other clients. | Wrap accepted sockets with deferred handshake and timeout; worker threads perform handshake under bounded concurrency. Regression opens an idle raw connection and successfully calls worker over verified TLS on another connection. |
| NX-08 | Low | Non-ASCII workbench authentication header could cause string compare_digest to raise TypeError. | Compare encoded bytes; invalid tokens fail closed. Existing HTTP authorization tests still pass (no dedicated non-ASCII HTTP integration test). |

## Verification
`python -m unittest -v` ran 130 tests, including 14 new targeted regression tests, in the Linux execution environment. See `test_results_v21.txt` and `hardening_results.txt`. Existing forced process-death recovery, graph repair and local HTTP/worker integration tests remain passing. Windows and separate physical machines have not been tested during this release.

## Compatibility and operation
- Unzip to a fresh directory. Back up existing SQLite databases before reuse.
- Composer plan version is now `composer-2.1.0`; re-review plans and use a fresh composer run ID rather than trying to resume a v2.0 composer run. Old general engine records are checked with the metadata available in their historical ledger; context/version cross-checks apply to newly recorded reservations.
- The persistent controller lock uses `<database>.controller-lock` on a local SQLite-compatible filesystem. Do not delete it while any controller is running. Concurrent controllers on the same database fail fast; use separate database files for independent concurrent controllers. Intra-run task parallelism remains available. This is not a distributed lock or a solution for shared network filesystems.
- `py -m unittest -v` runs the test suite on Windows. The TLS regression skips if the OpenSSL command-line tool is absent.
- `py nexus.py serve` starts the local workbench; open `http://127.0.0.1:8765/studio`.

## Remaining risks / not claimed fixed
- Hash chaining is not a signature: an adversary who rewrites the entire database and ledger can fabricate a consistent history. Use external trusted audit anchoring, filesystem permissions and backups for production. Historic routing metadata and other runs used as learning inputs are not independently authenticated.
- Tool/verification agreement proves the specified computation, not the user's intended semantics; the approval digest is a checksum, not identity authentication or a signed authorization token.
- The worker process boundary is not a hostile-code sandbox. Network worker service still needs production-level rate limits and total request deadlines; all bounded slots can be occupied by stalled clients. Do not expose it directly to the public internet.
- The single-controller lock intentionally trades cross-run concurrency for local consistency. No new performance benchmark was run.
- Live Ollama, external MCP, LangGraph comparisons, actual cross-machine TLS, production deployment, external user testing and independent penetration testing remain unverified. The Daybreak native scan launcher was unavailable in this runtime, so the security review was manual with targeted tests. No claims of model superiority or research novelty are made.
- The older public browser demo was not changed or redeployed.
