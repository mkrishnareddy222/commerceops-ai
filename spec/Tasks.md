# CommerceOps AI — Implementation Tasks

## Task 1: Project Setup and Repository Structure

Create the following workspace structure:

```text
commerceops-ai/
├── spec/
│   ├── Requirements.md
│   ├── design.md
│   └── Tasks.md
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── auth/
│   │   ├── credentials/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── agents/
│   │   │   ├── support/
│   │   │   ├── knowledge/
│   │   │   ├── analytics/
│   │   │   └── market/
│   │   ├── supervisor/
│   │   ├── guardrails/
│   │   ├── rag/
│   │   ├── graphrag/
│   │   ├── mcp/
│   │   ├── llm/
│   │   ├── observability/
│   │   └── worker/
│   ├── scripts/
│   ├── tests/
│   ├── requirements.txt
│   ├── pyproject.toml
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── hooks/
│   │   ├── context/
│   │   ├── types/
│   │   └── styles/
│   ├── public/
│   ├── package.json
│   ├── tsconfig.json
│   └── Dockerfile
├── data/
│   ├── policies/
│   ├── seed/
│   └── retriever/
├── monitoring/
│   ├── prometheus/
│   └── grafana/
├── deploy/
│   ├── aws/
│   └── cloudflare/
├── .github/
│   └── workflows/
├── compose.yaml
├── .env.example
├── .gitignore
└── README.md
```

### Setup actions

- Install Python 3.12.
- Install Node.js and npm or pnpm.
- Create and activate a Python virtual environment in `backend/.venv`.
- Create a React TypeScript project in `frontend`.
- Initialize Git and create a GitHub repository.
- Install Docker Desktop with WSL 2.
- Configure VS Code workspace settings.

### Environment file

Create `\.env.example` with safe placeholder values. Do not create a real key in the repository.

```dotenv
# Application
APP_ENV=development
APP_NAME=CommerceOpsAI
APP_SECRET=<generate-a-random-secret>
API_BASE_URL=http://localhost:8000
CORS_ORIGINS=http://localhost:5173

# Database
DATABASE_URL=sqlite:///./commerceops.db

# Redis
REDIS_URL=redis://localhost:6379/0

# Groq system fallback - optional; normal users should enter personal keys in the UI
GROQ_API_KEY=
GROQ_MODEL=llama-3.3-70b-versatile
GROQ_TIMEOUT_SECONDS=60
GROQ_MAX_RETRIES=2

# Authentication
AUTH_ACCESS_TOKEN_TTL_MINUTES=30
AUTH_REFRESH_TOKEN_TTL_DAYS=7
JWT_SECRET=<generate-a-random-secret>

# Credential encryption
CREDENTIAL_MASTER_KEY_ID=<managed-kms-key-id-or-local-development-id>
CREDENTIAL_DATA_KEY_CACHE_TTL_SECONDS=300

# LangSmith
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=commerceops-ai

# Phoenix
PHOENIX_COLLECTOR_ENDPOINT=http://localhost:6006

# AWS deployment
AWS_REGION=us-east-1
ECR_REPOSITORY=commerceops-ai
ECS_CLUSTER=commerceops-cluster

# React build configuration
VITE_API_BASE_URL=http://localhost:8000
```

Copy `.env.example` to `.env` for local development and keep `.env` untracked.

### `.gitignore`

Create a root `.gitignore` containing at least:

```gitignore
.env
.env.*
!.env.example
backend/.venv/
backend/__pycache__/
backend/.pytest_cache/
backend/*.db
frontend/node_modules/
frontend/dist/
frontend/.vite/
coverage/
*.py[cod]
*.log
.DS_Store
.vscode/
.idea/
```

## Task 2: Shared Backend Foundation

- Configure Pydantic Settings and environment loading.
- Implement structured application configuration.
- Define database engine and session management.
- Create SQLAlchemy or equivalent data models.
- Create request, response, approval, and provider configuration schemas.
- Add centralized exception handling and structured logging.
- Implement an Groq/provider-neutral LLM abstraction.
- Create FastAPI application startup and shutdown handlers.
- Add request IDs and trace IDs to API requests.

## Task 3: Authentication and Roles

- Implement signup and login endpoints.
- Implement password hashing using Argon2 or bcrypt.
- Implement short-lived access tokens and revocable refresh sessions.
- Add logout and session-revocation behavior.
- Implement employee and approver roles.
- Protect API routes with authenticated-user dependencies.
- Prevent cross-user access to credentials, requests, and approvals.
- Create React login and signup pages.
- Implement route guards and session-expiry handling.

## Task 4: Provider and API-Key Management

- Create provider registry entries for Groq and future providers.
- Implement a Groq LLM adapter.
- Implement provider-neutral `LLMClient` interfaces.
- Add provider and model listing endpoints.
- Create the React provider settings page.
- Accept personal API keys only through a password-style input over HTTPS.
- Validate credentials using a harmless provider request before saving.
- Encrypt provider keys server-side using envelope encryption.
- Use AWS KMS or an equivalent key-management service in deployment.
- Store provider, model, encrypted key reference, validation status, and timestamps.
- Implement replace, delete, and default-provider operations.
- Ensure API-key values never enter browser storage, logs, Redis payloads, or traces.
- Implement optional platform-managed fallback configuration.

## Task 5: Deterministic Seed Data

Create deterministic local seed data for:

- Employees and approver roles
- Customers
- Products and internal catalog fields
- Orders
- Returns
- Support tickets
- Policies
- Sales records
- Inventory records
- Margin records
- Market and competitor samples

Add seed scripts and preflight checks for database availability and generated assets.

## Task 6: Chroma RAG Pipeline

- Create approved-policy document ingestion.
- Chunk and embed policy documents.
- Store documents in Chroma.
- Implement metadata filtering and retrieval limits.
- Return source document identifiers with relevant answers.
- Exclude hidden or confidential fields from retrieval.
- Add RAG freshness, rebuild, and health checks.

## Task 7: NetworkX GraphRAG

Create relationships for:

- Customer to order
- Order to product
- Order to return
- Customer to ticket
- Product to policy
- Optional product or category relationships

Implement graph retrieval and combine related entities with RAG context.

## Task 8: Intent Routing

- Define support, knowledge, analytics, and market-intelligence intents.
- Generate or provide labeled training examples.
- Train or configure the intent classifier.
- Persist routing assets reproducibly.
- Implement unknown and blocked intent handling.
- Add routing tests and confidence thresholds.
5
## Task 9: Redis and Asynchronous Worker

- Add Redis configuration and health checks.
- Implement queue submission and workflow status storage.
- Implement a background worker.
- Return request IDs quickly from FastAPI.
- Add queued, running, approval-pending, completed, failed, and cancelled states.
- Implement retry counts and dead-letter handling.
- Add worker startup, shutdown, and concurrency settings.
- Never place personal API keys or PII in queue payloads.

## Task 10: LangGraph Supervisor

Create typed workflow state containing:

- Request ID
- Authenticated user ID
- Redacted prompt
- Employee role
- Provider configuration reference
- Intent
- Retrieved context
- Tool calls
- Approval status
- Approval decision
- Guardrail events
- Final response
- Trace ID
- Errors

Implement supervisor nodes for:

1. Request receipt
2. Input guardrail evaluation
3. PII redaction
4. Intent routing
5. Specialist execution
6. Approval determination
7. Human approval pause
8. Approval decision
9. Output validation
10. Finalization

Enable LangGraph checkpointing before and after sensitive workflow stages.

## Task 11: MCP Support Tools

Create MCP servers or tools for narrow access to:

- Order lookup
- Catalog lookup
- Ticket lookup
- Approved ticket updates

Implement CrewAI support-agent orchestration.

Apply:

- Least-privilege tool permissions
- Read or write authorization
- Internal SKU-cost filtering
- Tool-call audit events
- Approval for sensitive operations

## Task 12: Knowledge Agent

- Search Chroma for approved policy information.
- Search NetworkX for relevant relationships.
- Combine RAG and GraphRAG context.
- Return grounded, source-aware responses.
- Reject unsupported or confidential conclusions.

## Task 13: Analytics Agent

- Add approved SQL database access.
- Restrict access to sales, inventory, and margin tables.
- Validate generated SQL before execution.
- Support natural-language sales, inventory, and margin questions.
- Return structured values and supporting context.

## Task 14: Market-Intelligence Agent

Implement a plan → research → reflect → respond workflow.

The result must include:

- Research plan
- Findings
- Sources
- Uncertainties
- Reflections or limitations
- Structured summary

## Task 15: Safety and Human Approval

- Integrate NeMo Guardrails.
- Integrate Presidio PII detection.
- Integrate Guardrails AI output validation.
- Block prompt injection and restricted extraction requests.
- Redact PII before prompts, logs, and traces.
- Filter internal cost and credential data.
- Create approval queue endpoints.
- Restrict approver actions by role.
- Prevent requester self-approval unless explicitly permitted.
- Record approval decision, approver, timestamp, and reason.

## Task 16: React Frontend

Create React TypeScript routes for:

- `/login`
- `/signup`
- `/chat`
- `/approvals`
- `/analytics`
- `/market-intelligence`
- `/settings/providers`

Implement:

- Shared API client
- Access-token handling
- Session refresh and logout
- Provider/model key management
- Masked credential input
- Loading, empty, error, retry, and permission states
- Request status polling
- Approval controls
- Responsive accessible UI
- Keyboard navigation and visible focus states

## Task 17: Evaluation and Reporting

- Create RAGAS evaluation datasets.
- Evaluate retrieval relevance and answer groundedness.
- Generate an operational report.
- Report route accuracy, latency, guardrail events, and approval counts.
- Add regression tests for unsafe and PII-containing requests.

## Task 18: Observability

- Expose Prometheus metrics.
- Create Grafana dashboards.
- Integrate Phoenix traces.
- Integrate LangSmith traces.
- Record provider names and model names, never keys or secrets.
- Create operational metrics for queue depth, worker duration, guardrails, approvals, provider errors, and retrieval.

## Task 19: Docker Compose

Create containers for:

- React
- FastAPI
- Worker
- Redis
- Prometheus
- Grafana
- Phoenix
- Optional MCP services

Verify startup, health checks, service networking, and data volume persistence.

## Task 20: Testing

### Unit tests

- Authentication and password storage
- Session and role authorization
- Credential encryption and key deletion
- Provider registry and adapters
- Guardrails and PII redaction
- Output validation
- RAG and GraphRAG retrieval
- Intent routing
- Approval logic
- React components

### Integration tests

- Signup and login
- Personal API-key save, validate, replace, and delete
- Per-user provider isolation
- API to Redis to worker flow
- LangGraph routing and checkpoint recovery
- MCP tool restrictions
- Human approval pause and resume
- Metrics and tracing

### End-to-end tests

- Create an account
- Configure Groq through the React UI
- Submit a chat request
- Route to each specialist
- Execute grounded RAG/GraphRAG responses
- Block injection and PII scenarios
- Pause and approve a refund workflow
- Review Grafana dashboards and traces
- Start the complete Docker Compose stack

## Task 21: CI/CD

- Create GitHub Actions workflow.
- Run Python tests and lint checks.
- Run React tests and a production build.
- Validate Docker and Compose configuration.
- Build backend, worker, and React images.
- Push images to Amazon ECR.
- Deploy ECS task definitions or IaC to AWS Fargate.
- Retrieve deployment configuration from AWS SSM.
- Verify deployment health endpoints.

## Task 22: Hybrid Deployment

- Deploy React to a supported static/container hosting platform.
- Configure `VITE_API_BASE_URL` without embedding secrets.
- Deploy FastAPI and worker services.
- Configure Redis and supporting services.
- Expose a local backend through HTTPS using Cloudflare if used for demonstration.
- Verify frontend, backend, worker, and approval flows across environments.

## Task 23: Final Demonstration

Demonstrate:

- Reproducible setup and preflight checks
- Signup and login
- Personal Groq provider/model/API-key configuration
- Asynchronous request submission
- LangGraph routing
- RAG and GraphRAG grounding
- Narrow MCP operations
- Prompt-injection protection
- PII redaction
- Output validation
- Refund approval
- Prometheus, Grafana, Phoenix, and LangSmith evidence
- Docker Compose startup
- GitHub Actions result
- React frontend and FastAPI backend deployment connectivity
