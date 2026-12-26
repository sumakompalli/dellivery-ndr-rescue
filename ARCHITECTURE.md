# Architecture — Delhivery NDR Rescue Agent

## Overview
FastAPI-based conversational rescue agent and operations console for handling Non-Delivery Report (NDR) exceptions across five scenarios:
- Customer not reachable
- Wrong address
- Order refused
- Deliver later
- Cash not ready

Supports English, Hinglish, Hindi, and Tamil with deterministic state validation, confirmation locking, and evaluation hooks (`ENABLE_EVAL=1`).

## Components
- `main.py`: FastAPI entry point, API/UI routes, reminder/takeover actions, and `/ops` serving.
- `agent.py`: Core state machine, intent/scenario routing, `bookingState` merge/summary formatting, guards (6-digit pincode, 3-day window, Sunday blocking, PII masking, no-promise/discount guards, off-topic redirect), and localized response templates.
- `tms_client.py`: Transport/order state client integration boundary.
- `demo.py`: Local demo/runner helpers.
- `chat.html`: Customer-facing chat UI with progress stepper, scenario/language selectors, confirmation flow, and summary cards.
- `ops.html`: Operations console for reviewing conversations, triggering reminders, and toggling human takeover.
- `docs/discovery.md`: Discovery notes and requirements context.

## Verification & Evaluation
- `test_agent.py` & `test_tms_client.py`: Unit/integration tests via `pytest`.
- `eval_samples.py`: Batch evaluation harness for JSONL conversation samples.

## Deployment Notes
- Set `ENABLE_EVAL=1` and required runtime secrets in the hosting platform environment variables.
- Keep `.env` and local virtual environments out of version control.
