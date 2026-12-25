from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.models.approval  # noqa: F401
import app.models.audit  # noqa: F401
import app.models.auth  # noqa: F401
import app.models.enterprise  # noqa: F401
import app.models.provider  # noqa: F401
from app.agents.analytics.router import router as analytics_router
from app.agents.knowledge.router import router as knowledge_router
from app.agents.market.router import router as market_router
from app.api.health import router as health_router
from app.api.middleware import RequestContextMiddleware
from app.api.seed import router as seed_router
from app.approvals.router import router as approvals_router
from app.auth.router import router as auth_router
from app.chat.router import router as chat_router
from app.core.config import get_settings
from app.core.exceptions import CommerceOpsError, commerceops_exception_handler
from app.credentials.router import router as credentials_router
from app.db.session import create_database
from app.graphrag.router import router as graphrag_router
from app.guardrails.router import router as guardrails_router
from app.mcp.router import router as mcp_router
from app.observability.router import router as observability_router
from app.rag.router import router as rag_router
from app.routing.router import router as routing_router
from app.supervisor.router import router as supervisor_router
from app.worker.router import router as worker_router


@asynccontextmanager
async def lifespan(application: FastAPI):
    settings = get_settings()
    from app.observability.tracing import init_langsmith, init_phoenix
    init_phoenix(settings.phoenix_collector_endpoint)
    if settings.langsmith_api_key:
        init_langsmith(settings.langsmith_api_key, settings.langsmith_project)
    yield


settings = get_settings()
create_database()
app = FastAPI(
    title="CommerceOps AI API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
app.add_exception_handler(CommerceOpsError, commerceops_exception_handler)
app.include_router(market_router)
app.include_router(guardrails_router)
app.include_router(approvals_router)
app.include_router(observability_router)
app.include_router(health_router)
app.include_router(chat_router)
app.include_router(auth_router)
app.include_router(credentials_router)
app.include_router(seed_router)
app.include_router(rag_router)
app.include_router(graphrag_router)
app.include_router(routing_router)
app.include_router(analytics_router)
app.include_router(knowledge_router)
app.include_router(market_router)
app.include_router(supervisor_router)
app.include_router(worker_router)
app.include_router(mcp_router)
