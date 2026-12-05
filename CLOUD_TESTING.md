# Cloud testing

The project is already published. No source upload is needed.

## Automated tests

[Latest completed regression matrix](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47541254689): 138 tests on six combinations of Ubuntu/Windows and Python 3.10/3.12/3.14. [Live AI and framework evaluation](https://github.com/punith2625158-afk/nexusagent-x/actions/runs/47541254700): completed on GitHub-hosted runners. See [measured evidence](research/CLOUD_EVALUATION.md).

## Private interactive Codespaces

Open [Create codespace](https://github.com/codespaces/new?repo=punith2625158-afk/nexusagent-x), select the smallest suitable machine, then execute:

```bash
python -m unittest -v
python cloud_serve.py
```

Keep forwarded port 8765 **Private** and append /studio to the forwarded URL. Stop the process and the Codespace when finished. Cloud credits and storage depend on your account. No production authentication is provided. Actual Codespaces browser forwarding remains unverified; simulated forwarding tests passed. Do not use sensitive data.

## Local and cloud AI

The deterministic core requires no API keys. Install Ollama separately to run local model evaluations with qwen2.5:3b. The existing GitHub Actions workflow reproduces the live evaluation on synthetic datasets. No paid inference API is used.
