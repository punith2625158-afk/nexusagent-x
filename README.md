# NexusAgent X

Verification-first autonomous workflow execution engine (v2.1).

**Bootstrap status:** the complete application source has not yet been imported.

## Import the verified cloud release

1. Upload the original `NexusAgent_X_v2.1_cloud_publish.zip` to the [repository root](https://github.com/punith2625158-afk/nexusagent-x/upload/main) and commit to main. Do not extract or rename the file.
2. The [Import verified NexusAgent release workflow](https://github.com/punith2625158-afk/nexusagent-x/actions/workflows/import-release.yml) verifies the pinned archive SHA-256 and per-file manifest, runs the regression suite and smoke tests, then commits the application files. It refuses to overwrite an existing source tree.
3. After successful import, manually run the Tests workflow on main to check the Linux/Windows matrix (a GitHub Actions bot push does not automatically trigger another workflow).
4. Open a private Codespace and run `python -m unittest -v` and `python cloud_serve.py`. Keep port 8765 private.

The import script was validated locally against the original 97-file release; 132 tests and both CLI smoke tests passed. Hosted execution is pending.

Public browser-only demonstration: https://nexusagent-x-demo.vercel.app

This is a research and portfolio prototype, not a production-grade service or a demonstrated replacement for commercial AI models.
