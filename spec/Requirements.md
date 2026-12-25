# CommerceOps AI — Requirements

## 1. Project Overview

CommerceOps AI is a governed employee operations platform for NorthPeak Retail. It uses an orchestrated LangGraph multi-agent system to route employee requests to support, knowledge, merchandising analytics, or market-intelligence capabilities while protecting sensitive data and preserving workflow state.

The implementation replaces the brief's original frontend technology with **React** and uses a provider abstraction with **Groq as the default supported provider**.

## 2. Goals

- Route each employee request through a controlled specialist workflow.
- Ground answers in approved enterprise documents and data.
- Protect PII and block prompt injection and unsafe requests.
- Require role-aware human approval for sensitive actions such as refunds.
- Process long-running work asynchronously.
- Preserve workflow checkpoints, approval decisions, traces, and metrics.
- Package and deploy the system reproducibly using containers and CI/CD.

## 3. Functional Requirements

### FR-1: Request Submission

The React application must allow users to submit natural-language operations requests and receive a request identifier and initial status.

### FR-2: Supervisor Routing

The backend must use LangGraph `StateGraph` to classify and route requests to one or more approved specialist paths:

- Support
- Knowledge
- Analytics
- Market intelligence

### FR-3: Support Operations

The Support agent must use CrewAI and MCP tools for narrow access to:

- Order lookup
- Catalog lookup
- Support-ticket lookup or update operations

The implementation must prohibit unrestricted database access and internal-cost disclosure.

### FR-4: Knowledge Retrieval

The Knowledge agent must use:

- Chroma for policy and document RAG
- NetworkX GraphRAG for customer, product, order, return, and relationship data

Answers must cite or identify retrieved supporting evidence where possible.

### FR-5: Merchandising Analytics

The Analytics agent must answer sales, inventory, margin, and product-performance questions. Database access must follow the approved `SQLDatabaseToolkit` pattern and least-privilege principles.

### FR-6: Market Intelligence

The Market Intelligence agent must execute a plan → research → reflect workflow and return a structured result containing findings and sources.

### FR-7: Human Approval

The system must pause high-risk actions, especially refunds, for role-aware human approval.

The approval record must include:

- Workflow/request identifier
- Requested action
- Requesting employee
- Approver role
- Approver identity
- Decision
- Timestamp
- Result or reason

### FR-8: Authentication and Account Management

The platform must provide React login and signup flows.

- Users must create an account using an email and password or an approved identity provider.
- Passwords must never be stored in plaintext.
- Authentication must use short-lived access tokens and revocable refresh sessions.
- The backend must enforce authentication and authorization on protected APIs.
- The UI must support logout and session expiry.
- User roles must distinguish employee and approver permissions.

### FR-9: User API-Provider Configuration

Every user must be able to select an LLM provider and model through the React UI.

The initial implementation must support:

- Groq
- An extensible provider registry for providers such as OpenAI, Anthropic, OpenRouter, Azure OpenAI, or AWS Bedrock

For each provider, a user must be able to:

- Enter a personal API key
- Select a model available for that provider
- Validate the key by making a harmless provider call
- Save the key for future requests
- Replace or remove the key
- Choose a default provider and model
- Optionally create separate configurations for chat and individual specialist agents

The UI must not display saved API keys and must not send API keys to browser storage or application logs. API keys must remain backend secrets.

### FR-10: API-Key Security and Lifecycle

Personal API keys must be isolated per authenticated user and handled through a secure credential vault.

Recommended lifecycle:

1. The user enters a key in the React settings page over HTTPS.
2. The API encrypts the key server-side using envelope encryption.
3. The backend stores only the encrypted key, provider, key label, validation state, and timestamp.
4. The user's key is decrypted only inside the backend's secure request-execution process.
5. The worker receives a temporary credential reference, not the plaintext key.
6. Trace and metric data must exclude credential values.
7. The user can revoke or delete a key at any time.

Where available, AWS KMS or an equivalent managed key service must protect the envelope key. A database field containing plaintext or reversible application-level key strings is not permitted.

### FR-11: API and Asynchronous Execution

FastAPI must accept requests and queue long-running workflows through Redis.

A background worker must execute agent workflows and expose status updates without blocking API request handling.

### FR-12: Safety

The system must include:

- Input prompt-injection protection
- PII detection and redaction
- Output validation
- Internal sensitive-data filtering
- Controlled tool authorization
- Audit events for blocked or validated requests

### FR-13: Checkpointed State

LangGraph workflow state must be checkpointed so work can pause and resume across approvals, worker restarts, and partial failures.

### FR-14: Evaluation

The system must run RAGAS evaluations against retrieval and response quality and generate an operational report.

### FR-15: Observability

The system must collect:

- Prometheus system metrics
- Grafana operational dashboards
- Phoenix LLM and agent traces
- LangSmith LangGraph traces

### FR-16: Containerization

Docker Compose must run the complete local stack:

- React frontend
- FastAPI backend
- Redis
- Worker
- Prometheus
- Grafana
- Phoenix
- Supporting data services

### FR-17: CI/CD

GitHub Actions must:

- Validate source and configuration
- Run tests
- Build backend, worker, and React containers
- Push images to Amazon ECR
- Deploy the application to Amazon ECS/Fargate
- Retrieve runtime configuration from AWS SSM

### FR-18: Hybrid Deployment

The implementation must support a hybrid deployment consisting of:

- Locally or hosted containerized backend services
- React frontend deployed to an approved static or container hosting platform
- FastAPI backend exposed through HTTPS, such as a Cloudflare tunnel for local demonstrations

The selected React hosting platform must be configurable without source-code changes.

## 4. Non-Functional Requirements

### NFR-1: Security

- Secrets must remain outside source control.
- API keys must use environment variables or secret stores.
- PII must be redacted from prompts, logs, and persisted traces where required.
- Tool calls must use least-privilege credentials.
- High-risk actions must not execute before approval.

### NFR-2: Performance

- API request submission must return promptly rather than wait for complete agent execution.
- Long-running work must execute asynchronously.
- Retrieval and status polling must have reasonable timeout and retry behavior.

### NFR-3: Reliability

- Redis jobs must have status and retry handling.
- LangGraph state must resume after interruption.
- External service failures must return useful errors and remain observable.

### NFR-4: Maintainability

- Each specialist capability must remain modular and independently testable.
- Prompts and policies must be configuration or data assets rather than hidden constants.
- API schemas must be strongly typed.

### NFR-5: Reproducibility

- Seed data, retrieval assets, GraphRAG assets, and routing assets must be generated reproducibly.
- Docker Compose and project scripts must run in a documented environment.
- Preflight checks must verify dependencies before live execution.

### NFR-6: Accessibility

The React UI must support keyboard navigation and appropriate semantic HTML, labels, status messages, and visible focus states.

## 5. Technology Requirements

| Layer | Required Technology |
|---|---|
| Frontend | React and TypeScript |
| API | FastAPI |
| Queue | Redis |
| Worker | Python background worker |
| Supervisor | LangGraph StateGraph |
| Support orchestration | CrewAI |
| Narrow tool access | MCP |
| Document RAG | Chroma |
| Relationship RAG | NetworkX |
| Analytics | SQL database toolkit pattern |
| LLM providers | Provider abstraction with Groq as default; per-user API keys and model selection |
| Input/output safety | NeMo Guardrails, Microsoft Presidio, Guardrails AI |
| System observability | Prometheus and Grafana |
| LLM observability | Phoenix and LangSmith |
| Containers | Docker and Docker Compose |
| CI/CD | GitHub Actions |
| Container registry | Amazon ECR |
| Cloud runtime | Amazon ECS on AWS Fargate |
| Runtime configuration | AWS Systems Manager |

## 6. LLM Provider Configuration

Groq is the default supported provider. The platform must use a provider-neutral integration interface so additional providers can be added without changing the LangGraph supervisor or specialist-agent APIs.

At account level, each user owns their provider configuration:

- Provider name
- Provider API key
- Selected model
- Optional label
- Validation status
- Validation timestamp
- Whether it is the default configuration

The backend must support:

- Dynamic provider/model registration
- Model discovery or a supported model catalog
- API-key validation before saving
- Timeout and retry configuration
- Structured model responses where required
- Per-user credential isolation
- LangSmith tracing without credential values

Groq environment variables may remain for system-level fallback or development, but normal user requests must prefer the authenticated user's selected configuration.

The application must not contain API keys in source code or commit configuration files.

## 7. Prerequisites

- Windows 10/11
- Python 3.12
- Node.js and npm or pnpm
- React development tooling
- VS Code
- Git
- Docker Desktop with WSL 2
- LangSmith API key for hosted tracing
- A Groq or other supported-provider API key entered by the authenticated user
- Cloudflare for local HTTPS exposure
- GitHub repository
- AWS account and credentials for deployment

## 8. Implementation Phases

1. Create the Python backend foundation and React project.
2. Implement signup, login, sessions, roles, and authenticated API access.
3. Define database schemas, encrypted provider credential storage, provider abstraction, and Groq adapter.
4. Create the React provider settings page for key entry, model selection, validation, replacement, and deletion.
5. Seed deterministic test data.
6. Build Chroma RAG, NetworkX GraphRAG, intent routing, and preflight assets.
7. Implement Redis, FastAPI, worker, and request status endpoints.
8. Implement safety nodes, MCP sessions, specialist agents, and LangGraph checkpointing.
9. Implement human approval state and role checks.
10. Build the React chat, approvals, analytics, and market-intelligence interface.
11. Add RAGAS, Prometheus, Grafana, Phoenix, and LangSmith reporting.
12. Containerize all services with Docker Compose.
13. Create GitHub Actions build and deployment workflows.
14. Configure public React hosting and HTTPS backend exposure.
15. Execute end-to-end testing and demonstration.

## 9. Acceptance Criteria

The project is complete when:

- Users can register, log in, log out, and maintain authorized sessions.
- Users can save a provider API key, select a model, validate it, replace it, and delete it.
- Groq works as the default provider through the provider abstraction.
- Each user's key remains isolated and encrypted server-side.
- API-key values never appear in browser storage, logs, traces, or source control.
- Setup, seed data, and preflight checks can be reproduced.
- The React UI submits requests successfully.
- FastAPI returns promptly and queues work in Redis.
- The worker executes requests and returns status/results.
- LangGraph routes requests to the correct specialist.
- RAG and GraphRAG answers are grounded in approved data.
- MCP access remains narrow and restricted.
- Prompt injection and PII are handled correctly.
- Refund and high-risk workflows remain paused until approved by an authorized role.
- Prometheus, Grafana, Phoenix, and LangSmith provide visible evidence.
- Docker Compose starts the complete stack.
- GitHub Actions passes build and test validation.
- React hosting and the HTTPS backend communicate successfully.
- A complete demonstration can be reproduced from the repository documentation.
