# Cloud testing: NexusAgent X v2.1

## GitHub Codespaces
1. Open https://github.com/punith2625158-afk/nexusagent-x after the source is uploaded.
2. Select Code > Codespaces > Create codespace on main. Choose the smallest suitable machine.
3. Run `python -m unittest -v`. The cloud-compatible source passed 132 tests on the local Linux build machine; the hosted matrix must be checked separately.
4. Run `python cloud_serve.py`. Under Ports, ensure 8765 is **Private**. Open its forwarded address and append `/studio`.
5. Stop the process with Ctrl+C and stop the Codespace when finished. Cloud credits/storage are account-dependent.

The new mode accepts only the exact HTTPS Codespaces origin and approved host names; the server remains loopback-only. Do not mark the port public or import sensitive data. This is not production authentication. Simulated forwarding tests passed; an actual Codespaces proxy has not been exercised.

## GitHub Actions
The CI workflow runs Python 3.10, 3.12 and 3.14 on Ubuntu and Windows; inspect the Actions tab for actual outcomes. No live model or networked cloud worker tests are included. To test live Ollama, install it separately, start its loopback service and use an installed model with `python eval_planner.py --model qwen2.5:3b`.

## Upload from Windows
Extract the release archive, open PowerShell in its inner folder, and run `powershell -NoProfile -ExecutionPolicy Bypass -File .\Publish-NexusAgent.ps1`. This uses existing Git authentication (sign in through Git Credential Manager if prompted), clones the public repository into a fresh temporary folder, verifies the archive manifest, commits the source, pushes without force and compares the remote branch SHA. It does not handle or store your GitHub password or token. If Git asks for an author identity, configure your own name and email first. The script has not been executed on Windows in this environment.
