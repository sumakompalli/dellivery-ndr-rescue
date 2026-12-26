# Dellivery NDR Rescue
Run tests: `pytest -q`
Run evals: `python eval_samples.py <samples.jsonl>`
Start server: `ENABLE_EVAL=1 uvicorn main:app --reload`
Demo chat: `http://127.0.0.1:8000/` | Ops console: `http://127.0.0.1:8000/ops`