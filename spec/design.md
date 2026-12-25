# CommerceOps AI — Technical Design

## 1. Design Goals

The system is designed around a central LangGraph supervisor that controls routing, data access, safety, approval, and finalization. Specialized agents perform narrow tasks rather than receiving unrestricted system access.

Key design decisions:

- React replaces Streamlit for the employee UI.
- Groq is the default provider, with a provider abstraction for additional providers.
- Users log in and select their own provider, model, and API key.
- Personal API keys are encrypted per user and never exposed to React or logs.
- FastAPI handles HTTP requests without synchronously running all agent work.
- Redis and a worker handle asynchronous execution.
- LangGraph checkpointing preserves workflow state.
- RAG and GraphRAG ground answers in enterprise data.
- MCP and least-privilege policies restrict operational tool access.
- Safety and observability are workflow stages, not optional add-ons.

## 2. High-Level Architecture

```mermaid
flowchart LR
    U[Employee] --> AUTH[Login and Signup]
    AUTH --> R[React UI]
    R --> SETTINGS[Personal Provider and Model Settings]
    SETTINGS --> VAULT[Encrypted Per-User Credential Vault]
    R --> API[FastAPI API]
    API --> REDIS[Redis Queue]
    REDIS --> WORKER[Background Worker]

    WORKER --> SUP[LangGraph Supervisor]
    SUP --> SAFE[Input Safety and PII Redaction]
    SAFE --> ROUTE[Intent Router]

    ROUTE --> SUPPORT[Support Agent - CrewAI]
    ROUTE --> KNOWLEDGE[Knowledge Agent]
    ROUTE --> ANALYTICS[Analytics Agent]
    ROUTE --> MARKET[Market Intelligence Agent]

    SUPPORT --> MCP[MCP Order, Catalog, and Ticket Tools]
    KNOWLEDGE --> CHROMA[Chroma RAG]
    KNOWLEDGE --> GRAPH[NetworkX GraphRAG]
    ANALYTICS --> SQL[(Enterprise SQL Data)]

    SUP --> HITL[Human Approval]
    SUP --> VALIDATE[Output Validation]
    VALIDATE --> API

    SUP --> METRICS[Prometheus and Grafana]
    SUP --> TRACES[Phoenix and LangSmith]
```

## 3. Repository Layout

```text
commerceops-ai/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── db/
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
│   │   ├── observability/
│   │   └── worker/
│   ├── scripts/
│   ├── tests/
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── hooks/
│   │   └── styles/
│   ├── public/
│   ├── package.json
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
├── .github/workflows/
├── compose.yaml
├── Requirements.md
└── design.md
```

## 4. React Frontend Design

The React application should be implemented with TypeScript and a component-based structure.

### Proposed pages

| Route | Purpose |
|---|---|
| `/chat` | Submit requests and view agent responses |
| `/approvals` | Review and decide on pending high-risk actions |
| `/analytics` | Ask merchandising and SQL-backed questions |
| `/market-intelligence` | Create and review market research workflows |
| `/observability` | Link or display system status information |
| `/login` | Sign in to an existing account |
| `/signup` | Create an account |
| `/settings/providers` | Configure personal provider credentials and default model |

### State and API interaction

A shared API client manages:

- Authentication headers
- Base URL configuration
- Request submission
- Workflow status polling
- Approval submission
- Retry behavior
- API error mapping

Recommended frontend state areas:

- Chat history
- Active workflow status
- Approval queue
- Analytics response
- Market-intelligence result
- User role and session context

## 5. Backend API Design

### Core endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Report API health |
| `POST` | `/api/v1/requests` | Submit an employee request |
| `GET` | `/api/v1/requests/{request_id}` | Read workflow status and result |
| `GET` | `/api/v1/approvals` | List approval items |
| `POST` | `/api/v1/approvals/{approval_id}/decision` | Approve or reject an action |
| `GET` | `/api/v1/metrics` | Expose Prometheus metrics |
| `POST` | `/api/v1/auth/signup` | Create a user account |
| `POST` | `/api/v1/auth/login` | Establish an authenticated session |
| `POST` | `/api/v1/auth/logout` | Revoke the current session |
| `GET` | `/api/v1/providers` | List configured providers and available models |
| `PUT` | `/api/v1/providers/{provider}/credential` | Save or replace an encrypted user API key |
| `POST` | `/api/v1/providers/{provider}/credential/validate` | Validate a provider key |
| `DELETE` | `/api/v1/providers/{provider}/credential` | Remove a personal API key |

Additional analytics and market endpoints may wrap specialist workflows, but the chat endpoint should remain a primary entry point.

### Request submission flow

```mermaid
sequenceDiagram
    participant UI as React UI
    participant API as FastAPI
    participant Redis
    participant Worker
    participant Graph as LangGraph Supervisor

    UI->>API: POST request
    API->>API: Validate and record request
    API->>Redis: Queue workflow job
    API-->>UI: request_id and queued status
    UI->>API: Poll workflow status
    Redis->>Worker: Deliver job
    Worker->>Graph: Invoke checkpointed workflow
    Graph-->>Worker: Status, result, or approval required
    Worker-->>Redis: Update workflow state
    UI->>API: GET workflow status
```

## 6. LLM Provider Integration

Groq is the default provider, but all specialist agents call a provider-neutral LLM interface.

```text
LLMClient
├── generate()
├── generate_structured()
├── validate_credentials()
└── list_models()
```

### Provider registry

A provider registry identifies supported adapters and their configuration.

| Provider | Initial Status | Required Credential |
|---|---|---|
| Groq | Default supported adapter | Groq API key |
| OpenAI | Optional future adapter | OpenAI API key |
| Anthropic | Optional future adapter | Anthropic API key |
| OpenRouter | Optional future adapter | OpenRouter API key |
| Azure OpenAI | Optional future adapter | Azure endpoint and key |
| AWS Bedrock | Optional enterprise adapter | AWS role/identity and region |

### Per-user provider configuration

Each authenticated user can store:

- Provider name
- Model name
- Encrypted API key
- Label
- Validation status
- Default provider/model selection

No API key should appear in React state, browser storage, Redux state, application logs, Redis job payloads, or trace attributes.

### Credential storage and execution

1. React sends the key only to an authenticated HTTPS credential endpoint.
2. FastAPI validates input and encrypts the key using an envelope encryption design.
3. The encrypted value, key identifier, provider, model, and validation state are stored by the user record.
4. AWS KMS or an equivalent service protects the data-key or master key.
5. The worker obtains a short-lived, server-side credential reference.
6. A secure backend adapter decrypts the key only for the provider request.
7. API key values are removed from memory as soon as possible and never written to traces.

### Provider-neutral model interface

```python
class LLMClient:
    async def generate(...): ...
    async def generate_structured(...): ...

class LLMProviderAdapter:
    async def validate_credentials(self, credential: str) -> bool: ...
    async def list_models(self, credential: str) -> list[str]: ...
```

The supervisor resolves the user's selected provider and model before invoking specialist agents. Groq-specific SDK code belongs only in the Groq adapter.

### System fallback

A platform administrator may optionally configure a server-managed fallback provider for development or approved employee use. This must be separate from personal keys and clearly identified in the UI. Normal user requests must default to the authenticated user's own configuration.

## 7. LangGraph Supervisor Design

The Supervisor should maintain a typed workflow state containing:

```text
request_id
raw_text
redacted_text
employee_role
intent
retrieved_context
tool_calls
approval_required
approval_decision
response
guardrail_events
trace_id
status
checkpoints
errors
```

### Supervisor nodes

```mermaid
flowchart TD
    IN[Receive Request] --> GUARD[Input Guardrails]
    GUARD --> PII[PII Redaction]
    PII --> ROUTE[Intent Routing]

    ROUTE --> SUPPORT[Support Agent]
    ROUTE --> KNOWLEDGE[Knowledge Agent]
    ROUTE --> ANALYTICS[Analytics Agent]
    ROUTE --> MARKET[Market Intelligence Agent]

    SUPPORT --> APPROVAL{Approval Required?}
    KNOWLEDGE --> APPROVAL
    ANALYTICS --> APPROVAL
    MARKET --> APPROVAL

    APPROVAL -->|Yes| WAIT[Pause for Human Approval]
    APPROVAL -->|No| VALIDATE[Output Validation]
    WAIT --> APPROVAL_DECISION{Approved?}
    APPROVAL_DECISION -->|Yes| VALIDATE
    APPROVAL_DECISION -->|No| REJECT[Reject and Record Decision]
    VALIDATE --> FINAL[Finalization and Tracing]
```

### Checkpointing

The graph must persist state before and after:

- Guardrail evaluation
- Intent routing
- Agent invocation
- Tool execution
- Approval pause
- Approval decision
- Output validation
- Final response generation

## 8. Specialist Agent Design

### Support agent

- Uses CrewAI for narrow support task orchestration.
- Uses persistent MCP client sessions.
- MCP exposes only order, catalog, and ticket operations.
- Write operations require explicit authorization and approval where applicable.
- Internal SKU cost and unrelated database fields must remain unavailable.

### Knowledge agent

#### Chroma RAG

- Approved policy documents are chunked and embedded.
- Retrieval accepts the redacted request and policy scope.
- Retrieved chunks are filtered, ranked, and passed to the Groq model.
- Responses identify supporting document sections or document identifiers.

#### NetworkX GraphRAG

A local graph represents relationships such as:

```text
Customer -- placed --> Order
Order -- contains --> Product
Order -- has --> Return
Customer -- owns --> Ticket
Product -- covered_by --> Policy
```

The graph agent should retrieve relevant connected entities before generating a relationship-aware answer.

### Analytics agent

- Converts approved analytical questions into read-oriented SQL operations.
- Uses only approved tables and fields.
- Never exposes raw credentials or unrestricted query results.
- Validates generated SQL before execution.
- Returns structured figures, trends, and supporting metadata.

### Market Intelligence agent

The workflow consists of:

1. Plan: define market question and research stages
2. Research: collect approved source findings
3. Reflect: validate claims, gaps, and contradictions
4. Respond: return structured findings and sources

## 9. Safety Design

### Input processing

The input stage performs:

- Prompt-injection detection
- Request classification
- PII detection and redaction
- Secret-pattern detection
- Authorization checks

### PII handling

Presidio or an equivalent detector identifies PII categories. PII is redacted before:

- Agent prompts
- Worker logs
- Trace storage
- Grounding queries

The original PII is retained only if a role-authorized, audited operational workflow requires it.

### Output processing

The output validator checks:

- Required response structure
- Grounding
- Sensitive fields
- Forbidden internal cost or credential data
- Approved entity and tool scope
- Safe human-readable content

Unsafe output is replaced with a blocked or transparent fallback response and recorded as a guardrail event.

## 10. Human Approval Design

### Approval states

```text
not_required
pending_approval
approved
rejected
expired
failed
```

### Approval rules

- Refund actions require approval.
- The approver role must be authorized for the action type.
- The requester cannot approve their own action unless a policy explicitly permits it.
- Approval decisions are stored permanently with timestamps and identity.
- Rejected or expired actions must not execute.

## 11. Redis and Worker Design

Recommended queue approach:

- Redis streams or Redis-backed task queues
- Unique workflow identifier
- Serialized job payload
- Retry count
- Visibility timeout or lease
- Dead-letter handling
- Status and result keys

The API should only validate, persist, enqueue, and respond.

The worker should:

- Claim a job
- Restore or create checkpointed state
- Execute the LangGraph graph
- Update status incrementally
- Persist final response or error
- Publish metrics and traces

## 12. Data and Retrieval Design

### Seed data

Seeded assets include:

- Policies
- Customers
- Products
- Orders
- Returns
- Tickets
- Sales and inventory records
- Market and competitor samples

Seed data should use deterministic identifiers so demonstrations and tests are reproducible.

### Preflight checks

Before model execution, the system verifies:

- Authenticated user session validity
- Personal provider credential validity and encryption access
- Selected provider/model availability
- LangSmith credentials
- Database availability
- Chroma index existence
- Graph assets exist
- Intent routing assets exist
- Redis availability
- Required MCP services exist

## 13. Observability Design

### Prometheus metrics

Examples:

```text
commerceops_requests_total
commerceops_request_duration_seconds
commerceops_queue_depth
commerceops_worker_jobs_total
commerceops_guardrail_events_total
commerceops_approval_wait_seconds
commerceops_mcp_calls_total
commerceops_retrieval_duration_seconds
commerceops_llm_calls_total
commerceops_provider_errors_total
commerceops_credential_validation_total
```

### Grafana

Dashboards cover API health, queue depth, worker activity, request duration, guardrail events, approval waits, and errors.

### Phoenix

Stores local/self-hosted spans for model calls, agent nodes, MCP tools, retrieval, validation, and workflow execution.

### LangSmith

Stores hosted LangChain/LangGraph traces and supports debugging and trace filtering.

## 14. Container Design

### Local services

Docker Compose defines:

- React development or production container
- FastAPI container
- Worker container
- Redis container
- Prometheus container
- Grafana container
- Phoenix container
- Optional MCP services

The React service uses a public API base URL and must not embed secrets.

### React configuration

```text
VITE_API_BASE_URL=<FastAPI HTTPS or local URL>
```

This variable is injected at build or runtime configuration and is environment-specific.

## 15. CI/CD Design

A GitHub Actions pipeline should:

1. Install Python dependencies
2. Install React dependencies
3. Run Python tests
4. Run React tests and build
5. Validate Docker configurations
6. Build backend, worker, and frontend images
7. Push images to Amazon ECR
8. Update ECS task definitions or managed IaC
9. Deploy to ECS/Fargate
10. Write runtime secrets or references to AWS SSM
11. Verify health endpoints

## 16. Deployment Design

### React frontend

The React application is built as static assets or deployed as a container according to the selected hosting platform. Environment configuration must point to the deployed FastAPI URL.

### FastAPI backend

FastAPI and the worker can run as ECS/Fargate services with Redis and supporting services. AWS SSM supplies secret references and configuration values.

### Local demonstration

Cloudflare Quick Tunnel can expose the local FastAPI service over HTTPS. The React application receives the tunnel URL through environment configuration.

## 17. Testing Strategy

### Unit tests

- Password hashing and login session behavior
- Role authorization
- Provider registry and Groq adapter
- Credential encryption and decryption
- Credential validation and deletion
- Guardrail and PII behavior
- Output validation
- Graph and RAG retrieval
- Intent routing
- Approval authorization
- API schemas
- React authentication and provider-settings components

### Integration tests

- Signup and login through React and FastAPI
- Save, validate, replace, and delete a personal API key
- Per-user provider isolation
- FastAPI to Redis to worker flow
- Supervisor routing with a user's selected provider/model
- MCP tool calls
- RAG and GraphRAG grounding
- Human approval pause and resume
- State checkpoint recovery
- Prometheus metrics and traces

### End-to-end tests

- Signup or login from React
- Configure Groq and a model in provider settings
- Chat request from React to FastAPI
- Support request execution
- Policy question with RAG grounding
- Refund approval workflow
- Analytics query
- Market-intelligence workflow
- Guardrail block scenario
- PII redaction scenario
- Docker Compose startup
- CI/CD validation
- Public frontend and backend connectivity

## 18. Demonstration Evidence

A completed project should demonstrate:

- Login and signup in React
- Personal provider/model selection and key validation
- Credential masking and secure deletion
- React UI submitting and polling requests
- FastAPI asynchronous queue behavior
- Supervisor routing
- Specialist responses
- RAG and GraphRAG evidence
- Narrow MCP operations
- Groq model calls
- PII and injection protection
- Human approval decisions
- Metrics and dashboards
- Phoenix and LangSmith traces
- Docker Compose startup
- GitHub Actions success
- Backend and frontend deployment connectivity
