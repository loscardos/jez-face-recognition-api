# sz-face-recognition-api

Project: face-recognition
Repository: sz-face-recognition-api
Maintained: yes (active production supporting service; hosted as `jez-face-api` on UpCloud ATS `meet.zona-karya.id`)

## Responsibility

Owns private FastAPI endpoints for JEZ staff attendance face registration, identification, verification, quality checks, and in-memory embedding cache backed by InsightFace (`buffalo_m`) and ONNXRuntime. Actively consumed in production by `jez_sistem` (`FaceRecognitionService`).

Does **not** own Laravel attendance business workflows, HR records, or IAM authentication/authorization. Integrate strictly through explicit internal HTTP contracts.

## Code Layout

- `src/jez_face_api/app.py` — FastAPI app factory
- `src/jez_face_api/config.py` — environment settings (`INTERNAL_API_TOKEN`, thresholds, InsightFace config)
- `src/jez_face_api/security.py` — `X-Internal-Token` request guard
- `src/jez_face_api/routes/faces.py` — `/health`, `/status`, `/register`, `/identify`, `/verify`, cache reload
- `src/jez_face_api/recognition/` — InsightFace backend and cosine matching logic
- `src/jez_face_api/cache.py` — in-memory user embedding template cache
- `src/jez_face_api/integrations/laravel.py` — sync client to `jez_sistem`
- `tests/` — unit tests (`test_security.py`, `test_api_contract.py`, `test_matching.py`)

## Hard Invariants

- Protected face endpoints require `X-Internal-Token`; **never** ship or accept placeholder tokens (`change-this-in-production`) in production.
- DeepFace/TensorFlow has been removed; do not re-introduce DeepFace dependencies or weights.
- `.env` is local runtime state. Never commit real tokens, biometric photos, embeddings, logs, or model caches.
- Follow workspace root `../AGENTS.md` for effect lanes (L0–L3) and explicit approval before any production deployment or live biometric data change.

## Commands

```bash
python -m pytest
python -m ruff check .
scripts/setup.sh
scripts/start.sh
scripts/smoke_test.sh
curl http://127.0.0.1:8000/health
docker build -t jez-face-recognition-api:$(git rev-parse --short HEAD) .
```
