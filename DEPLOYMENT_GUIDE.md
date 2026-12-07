# Deployment guide (not yet deployable)

The local implementation targets a Linux NVIDIA host with CUDA, the pinned base model, a trained adapter, and a configured API key. The current workstation cannot serve the model, the base weights are incomplete, and there is no adapter. No public deployment has been performed.

1. Use an authorized Linux GPU machine with at least 16 GiB VRAM; 24 GiB is recommended.
2. Install the Python 3.11 environment using `environment_setup.md`; verify CUDA and BitsAndBytes.
3. Complete model download and verify both weight shards and revision metadata.
4. Expand/review the dataset and pass `python scripts/preflight.py`.
5. Run a one-step GPU smoke test, then train and evaluate. Keep base files immutable.
6. Set `GOALMIND_BASE`, `GOALMIND_ADAPTER`, and a secret `GOALMIND_API_KEY`; run `uvicorn backend.main:app --host 127.0.0.1 --port 8000` for local validation.
7. Before public deployment, use TLS and a production ASGI server, enforce authentication and request limits at the gateway, review logs/privacy, load-test, and verify the model/license attribution. Current in-process IP limiting is not suitable for multi-worker/public use.

No paid GPU, deployment service, or upload is authorized by this guide.
