#!/bin/sh
# entrypoint.sh – run once-on-startup tasks then hand off to the main command.
set -e

echo "[entrypoint] Working directory: $(pwd)"
echo "[entrypoint] DATABASE_URL: $DATABASE_URL"

# --- Seed database if it has not been seeded yet ---------------------------
# We check for the presence of at least 3 products as the signal.
python - <<'PY'
import sys
try:
    from app.db.session import SessionLocal, create_database
    from app.models.enterprise import Product
    create_database()
    with SessionLocal() as db:
        count = db.query(Product).count()
    if count < 3:
        print("[entrypoint] Seeding database …")
        from scripts.seed_data import seed_database
        result = seed_database()
        print(f"[entrypoint] Seed complete: {result}")
    else:
        print(f"[entrypoint] Database already seeded ({count} products found).")
except Exception as exc:
    print(f"[entrypoint] WARNING: seed check failed ({exc}). Continuing …")
PY

# --- Build RAG index if Chroma collection is empty -------------------------
python - <<'PY'
import sys
try:
    from app.rag.service import PolicyRAGService
    svc = PolicyRAGService()
    if svc.status()["chunk_count"] == 0:
        print("[entrypoint] Building Chroma RAG index …")
        result = svc.rebuild()
        print(f"[entrypoint] RAG build complete: {result}")
    else:
        print(f"[entrypoint] RAG index already built ({svc.status()['chunk_count']} chunks).")
except Exception as exc:
    print(f"[entrypoint] WARNING: RAG build failed ({exc}). Continuing …")
PY

# --- Build NetworkX graph if file missing or empty -------------------------
python - <<'PY'
import sys
from pathlib import Path
try:
    from app.graphrag.service import GraphRAGService
    svc = GraphRAGService()
    status = svc.status()
    if status["node_count"] == 0 or not status["persisted"]:
        print("[entrypoint] Building NetworkX graph …")
        result = svc.rebuild()
        print(f"[entrypoint] Graph build complete: {result}")
    else:
        print(f"[entrypoint] Graph already built ({status['node_count']} nodes).")
except Exception as exc:
    print(f"[entrypoint] WARNING: graph build failed ({exc}). Continuing …")
PY

echo "[entrypoint] Starting application: $*"
exec "$@"
