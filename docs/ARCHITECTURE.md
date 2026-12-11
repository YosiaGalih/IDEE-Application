# KodeKantor — Architecture (v1.0, MVP baseline)

> Status: **Accepted for MVP build** · Sumber kebutuhan: `docs/PRD.md` (PRD v1.0, 21 Okt 2026) · Keputusan terkait: `docs/DECISIONS.md`
> Dokumen ini adalah **kontrak teknis**. Semua agent/developer wajib mengikuti nama modul, interface, dan aturan dependensi di sini. Perubahan kontrak → ADR baru.

---

## 0. Prinsip arsitektur

| # | Prinsip | Konsekuensi teknis |
|---|---|---|
| P1 | **Evidence over claims** | Status `passed/tested/completed` hanya dapat ditulis oleh kode backend dari hasil tool nyata (exit code, artefak). Output LLM tidak pernah langsung menjadi status. |
| P2 | **Single door for side effects** | Semua aksi agent yang membaca/menulis workspace, menjalankan perintah, atau menyentuh Git lewat `ToolGateway`. Tidak ada jalur lain. |
| P3 | **Code never runs in control plane** | Kode project hanya dieksekusi di container sandbox yang dibuat `sandbox-manager`. API/worker tidak pernah `exec` kode project. |
| P4 | **PostgreSQL is the source of truth** | Status task, checkpoint, event, approval, usage disimpan di PostgreSQL. Redis hanya broker/pub-sub/cache. |
| P5 | **Human authority is not delegable to LLM** | Approval hanya dibuat oleh Tool Gateway/orchestrator dan hanya diputuskan oleh user terautentikasi via HTTP. Tidak ada tool yang dapat "approve". |
| P6 | **Provider isolation** | Domain workflow memakai interface `LLMProvider`; hanya `app/llm/anthropic_provider.py` yang mengimpor SDK `anthropic`. |
| P7 | **Deterministic before LLM** | Fungsi yang bisa deterministik (stack detection, git, test run, secret scan, indexing) diimplementasikan sebagai tool, bukan agent LLM. |
| P8 | **Incremental, single-node first** | Satu VPS, Docker Compose; batas proses jelas agar worker/sandbox bisa dipindah ke node lain tanpa desain ulang. |

---

## 1. Context (C4 level 1)

```mermaid
flowchart LR
  U[Developer / Reviewer / Admin\nBrowser] -->|HTTPS| KK[(KodeKantor\nself-hosted di VPS)]
  KK -->|HTTPS egress allowlist\nMessages API| CP[Claude Platform API]
  KK -.->|P2, butuh approval| GR[Remote Git provider\nGitHub/Gitea]
  KK -.->|P1, via egress proxy allowlist| PR[Package registries\nPyPI / npm]
```

Aktor & trust: browser = **untrusted client**; Claude API = **external processor** (menerima snippet kode minimum, lihat SECURITY_MODEL §7); kode project & isi repo = **untrusted data**.

## 2. Containers (C4 level 2)

```mermaid
flowchart TB
  subgraph public[public network]
    caddy[caddy\nTLS, security headers\n:443]
  end
  subgraph app[app network - private]
    web[web\nstatic SPA build]
    api[api\nFastAPI REST + SSE]
    worker[worker\nCelery: orchestrator + agents]
    beat[scheduler\nCelery beat: recovery sweep, retention]
    pg[(postgres)]
    redis[(redis)]
  end
  subgraph exec[exec network - private]
    sm[sandbox-manager\nFastAPI internal, fixed profiles]
    dsp[docker-socket-proxy\nallowlisted Docker API]
  end
  subgraph sbx[sandbox network: none / egress-proxy]
    box1[[task container\nnon-root, cap-drop ALL\nread-only rootfs]]
  end
  caddy --> web
  caddy --> api
  caddy -.->|preview-*.domain P1| box1
  api --> pg & redis
  worker --> pg & redis
  worker -->|Bearer token| sm
  api -->|kill / status| sm
  sm --> dsp -->|/var/run/docker.sock ro| docker[(Docker Engine)]
  docker --> box1
  worker -->|HTTPS| claude[(Claude Platform API)]
  vol[(workspaces volume\n/srv/kodekantor/workspaces)] --- api & worker & sm
```

| Container | Proses | Hak istimewa | Catatan |
|---|---|---|---|
| `caddy` | reverse proxy | port 80/443 publik | satu-satunya port publik |
| `web` | static file server (nginx-unprivileged / caddy file_server) | none | SPA hasil `vite build` |
| `api` | `uvicorn app.main:app` | none, uid 10001 | REST, SSE, auth; **tidak** memanggil LLM secara sinkron |
| `worker` | `celery -A app.worker.celery_app worker` | none, uid 10001 | Orchestrator, agent runtime, Tool Gateway; satu-satunya pemegang `ANTHROPIC_API_KEY` |
| `scheduler` | `celery beat` | none | recovery sweep 30 dtk, retention harian |
| `postgres` | PostgreSQL 16 | private | source of truth |
| `redis` | Redis 7 | private, password | broker + pub/sub + rate-limit |
| `sandbox-manager` | `uvicorn sandbox_manager.main:app` | akses Docker **hanya via** `docker-socket-proxy` | menjalankan **profil tetap**, bukan argv bebas |
| `docker-socket-proxy` | `kodekantor/socket-proxy` (tecnativa/docker-socket-proxy v0.5.0 + paket Alpine diperbaiki) | socket ro | hanya endpoint `containers`, `images`, `exec`=0, `volumes`=0, `networks`=0 dsb. (ADR-009) |
| task container | image `kodekantor/sandbox-python` / `-node` | uid 10001, no caps | per run; dihapus setelah log dikumpulkan |

**Keanggotaan network (mengikat):** `caddy` → `public`+`edge`; `web` → `edge`; `api` → `edge`+`app`; `worker` → `app`+`outbound` (HTTPS ke Claude API); `scheduler`, `migrate`, `postgres`, `redis` → `app`; `sandbox-manager` → `app`+`exec`; `docker-socket-proxy` → `exec` saja; `egress-proxy` → `kk-egress`+`egress-out`. Tidak ada service selain sandbox-manager yang boleh bergabung ke `exec`, karena proxy Docker tidak berautentikasi dan dapat membuat container (setara root host, ADR-009).

## 3. Repository layout & module ownership

```
kodekantor/
├── CLAUDE.md                     # aturan kerja agent/developer
├── README.md
├── .env.example
├── Makefile
├── agents/registry.yaml          # 41 specialist + orchestrator (sumber registry)
├── backend/                      # Python 3.12+, FastAPI, SQLAlchemy 2 async, Alembic
│   ├── pyproject.toml
│   ├── alembic/ , alembic.ini
│   ├── app/
│   │   ├── main.py               # create_app(), lifespan
│   │   ├── cli.py                # create-owner, seed-agents, recover, claude-smoke
│   │   ├── core/                 # config, db, errors, logging, redaction, rbac, security, events, audit, context
│   │   ├── models/               # SQLAlchemy ORM (satu file per domain)
│   │   ├── schemas/              # Pydantic v2 DTO (request/response)
│   │   ├── api/                  # deps.py, router.py, routes/*.py (tipis: validasi + panggil service)
│   │   ├── services/             # logika domain per modul
│   │   ├── workspace/            # safe paths, archive import, patch, stack detect, index/search, templates
│   │   ├── gitops/               # GitAdapter (git CLI, argumen tetap)
│   │   ├── llm/                  # LLMProvider interface, AnthropicClaudeProvider, ScriptedProvider, pricing
│   │   ├── tools/                # ToolSpec, registry, ToolGateway, policy, builtin tools
│   │   ├── agents/               # registry loader, AgentRuntime, prompts/, output contracts
│   │   ├── workflow/             # state machine, orchestrator/engine, steps, budget, lease, recovery
│   │   ├── sandbox/              # SandboxClient (HTTP), command profiles, junit parser
│   │   └── worker/               # celery_app, jobs
│   └── tests/                    # unit/, integration/, security/
├── sandbox_manager/              # service terpisah (pyproject sendiri)
├── sandbox-images/               # Dockerfile python & node + sandbox-profiles.yaml
├── frontend/                     # React + TS + Vite + Tailwind + shadcn-style + Monaco + xterm
├── infra/                        # compose.yml, Caddyfile, socket-proxy, scripts (backup/restore), egress proxy
├── tests/e2e/                    # Playwright happy path & acceptance remediation
└── docs/
```

### 3.1 Pemetaan modul PRD → kode

| Modul | Backend | Frontend (`src/features/…`) | Prioritas |
|---|---|---|---|
| M01 Auth & User Access | `api/routes/auth.py`, `services/auth.py`, `core/security.py`, `core/rbac.py` | `auth/` | P0 |
| M02 Dashboard | `api/routes/dashboard.py`, `services/dashboard.py` | `dashboard/` | P0 |
| M03 Project Management | `routes/projects.py`, `services/projects.py`, `workspace/templates/`, `workspace/archive.py` | `projects/` | P0 |
| M04 Repository & Context | `routes/repository.py`, `workspace/stack.py`, `workspace/index.py` | `workspace/` (explorer, search) | P0 |
| M05 Browser IDE | `routes/workspace.py`, `services/workspace.py`, `workspace/paths.py`, `workspace/patches.py` | `workspace/` | P0 |
| M06 AI Chat Workspace | `routes/conversations.py`, `services/conversations.py` | `workspace/ChatPanel` | P0 |
| M07 Agent Registry | `agents/registry.py`, `routes/agents.py` | `agents/` | P0 / P1 UI admin |
| M08 Orchestrator & Workflow | `workflow/*`, `routes/tasks.py`, `routes/events.py`, `worker/*` | `tasks/` | P0 |
| M09 Tool Gateway & Policy | `tools/*` | — | P0 |
| M10 Sandbox & Runtime | `sandbox/*`, `sandbox_manager/` | — | P0 |
| M11 Terminal & Command Runner | `sandbox/profiles.py`, `routes/terminal.py` (run profile + stream log) | `workspace/BottomPanel/Terminal` (xterm read-only) | P0 constrained |
| M12 Testing & Debugging | `routes/testing.py`, `services/testing.py`, `tools/builtin/tests.py`, debugger step | `testing/` | P0 core / E2E P1 |
| M13 Diff & Code Review | `routes/reviews.py`, `services/reviews.py` | `review/` | P0 |
| M14 User Proxy Acceptance | `routes/acceptance.py`, `services/acceptance.py`, `workflow/steps.py::validate` | `acceptance/` | P0 |
| M15 Git & Remote | `gitops/adapter.py`, `routes/git.py` | `workspace/GitPanel` | P0 lokal / P2 remote |
| M16 Documentation & Knowledge | `routes/knowledge.py`, `services/knowledge.py` | `knowledge/` | P1 |
| M17 Provider & Model Settings | `routes/settings.py`, `routes/usage.py`, `llm/*` | `settings/` | P0 |
| M18 Deployment & Environments | `routes/deployments.py`, `services/deployments.py` | `deployments/` | P2 (preflight + staging) |
| M19 Observability & Audit | `core/logging.py`, `core/audit.py`, `routes/audit.py`, `/metrics` | `settings/Audit` | P0 basics / P1 dashboards |
| M20 Admin & Governance | `routes/admin.py`, `services/admin.py` | `settings/Admin` | P1 |

### 3.1b Peta route UI (Phase 0 deliverable)

| Route | Layar PRD §4 | Modul |
|---|---|---|
| `/login` | 1 Login | M01 |
| `/` | 2 Dashboard | M02 |
| `/projects`, `/projects/new` | 3 Buat Project | M03 |
| `/projects/:projectId/workspace` | 4 Workspace / IDE | M04, M05, M06, M11 |
| `/agents` | 5 Panel AI Agents | M07 |
| `/projects/:projectId/tasks`, `/tasks/:taskId` | 6 Task Planning & Workflow | M08 |
| `/projects/:projectId/preview` | 7 Preview & Hasil (P1) | M18 |
| `/tasks/:taskId/testing`, `/projects/:projectId/testing` | 8 Testing & Debugging | M12 |
| `/tasks/:taskId/review` | 9 Code Review & Diff | M13 |
| `/tasks/:taskId/acceptance` | 10 Validasi User Proxy | M14 |
| `/approvals` | daftar approval tertunda | §10.4 |
| `/projects/:projectId/deployments` | Deployments | M18 |
| `/projects/:projectId/knowledge` | Knowledge | M16 |
| `/settings/{providers,usage,users,policies,audit}` | Teams & Settings | M17, M19, M20 |

### 3.2 Aturan dependensi (diuji di CI dengan `import-linter`)

```
api.routes  →  services  →  {workflow, workspace, gitops, sandbox, tools, agents, llm}  →  core, models
workflow    →  agents, tools, sandbox, llm, core, models
agents      →  tools, llm, core, models
tools       →  workspace, gitops, sandbox, core, models      (tools TIDAK boleh import workflow/agents)
llm         →  core                                          (hanya llm/anthropic_provider.py import `anthropic`)
core, models → (tidak boleh import layer di atasnya)
```

## 4. Backend internal design

### 4.1 Request path

`Caddy → FastAPI middleware (RequestID → SecurityHeaders → Session auth → CSRF for mutating) → route (Pydantic validation) → require_permission(perm, project_id) → service (unit-of-work AsyncSession) → response envelope`.

Semua respons memakai envelope (`API_CONTRACTS.md §1`). Operasi panjang (task, test, import remote, index) **tidak** ditahan di HTTP: endpoint mengembalikan `202 accepted` + `task_id`/`job_id`, progres lewat SSE.

### 4.2 Core interfaces (kontrak Python)

```python
# app/llm/base.py
class LLMProvider(Protocol):
    name: str                                     # "anthropic" | "scripted"
    async def create_message(self, req: LLMRequest, *,
                             on_text_delta: Callable[[str], Awaitable[None]] | None = None,
                             cancel: CancelToken | None = None) -> LLMResponse: ...
# LLMRequest(model, system: str, messages: list[Message], tools: list[ToolDef], max_tokens,
#            metadata: dict (call_id, task_id, agent_run_id, agent_id, output_contract[, scenario]),
#            cache_system: bool = True, timeout_s)   # metadata yang ditulis AgentRuntime (WP-3.1f2a)
# LLMResponse(content: list[TextBlock|ToolUseBlock], stop_reason, usage: Usage|None, model, request_id)
# LLMError(kind: rate_limited|overloaded|transient|timeout|refusal|bad_request|auth|malformed|cancelled|max_tokens,
#          retry_after_s: float|None, retryable: bool)

# app/tools/base.py  (ADR-070)
class RiskLevel(IntEnum): R0=0; R1=1; R2=2; R3=3; R4=4          # R4 tidak pernah bisa didaftarkan
@dataclass(frozen=True)
class AgentGrant:   # dari registry tervalidasi (app/agents/grants.py grant_for), bukan dari DB
    agent_id: str; tools: frozenset[str]; permissions: PermissionView; tool_quota: Mapping[str, int]
@dataclass(frozen=True)
class ToolSpec:
    name: str; description: str; input_model: type[BaseModel]   # extra="forbid"
    risk: RiskLevel; handler: Callable[[ToolContext, Any], Awaitable[ToolOutput]]
    timeout_s: float = 60; side_effect: bool = False           # setiap tool R1+ wajib side_effect
    write_paths: Callable[[Any], Iterable[str]] | None = None  # wajib untuk tool yang menulis file
@dataclass(frozen=True)
class ToolContext:  # dibangun oleh AgentRuntime, read-only bagi handler; tanpa sesi DB
    task_id: UUID; project_id: UUID; agent_run_id: UUID | None
    grant: AgentGrant; offered: frozenset[str]                  # yang ditawarkan ke model di turn ini
    correlation_id: str; cancel: CancelToken
    workspace: TaskWorkspace | None = None                      # akses file HANYA lewat ini (safe paths)
@dataclass(frozen=True)
class Untrusted: source: str; path: str | None = None          # isi repo/web: data, bukan perintah (T1, ADR-071)
@dataclass(frozen=True)
class ToolOutput: content: str | Mapping[str, Any]; evidence_refs: tuple[str, ...] = ()   # artifacts menyusul
    untrusted: Untrusted | None = None                         # gateway: redaksi → potong → <untrusted_content>
@dataclass(frozen=True)
class ToolResult: tool_call_id: UUID; status: Literal["ok","error","denied","timeout","approval_required","cancelled"]; content: str; is_error: bool

# app/tools/gateway.py  (memegang ToolPorts dan sesi DB sendiri; domain lewat port, ADR-022)
class ToolGateway:
    def register(self, spec: ToolSpec) -> None                 # menolak R4, submit_result, tool di luar katalog mvp
    def tool_defs_for(self, grant: AgentGrant) -> list[ToolDef]   # allowlist ∩ terdaftar ∩ prasyarat izin terpenuhi
    async def execute(self, ctx: ToolContext, tool_name: str, raw_input: object, *, tool_use_id: str | None = None) -> ToolResult

# app/agents/runtime.py  (WP-3.1f2a, ADR-075; Keputusan Lead 3.1f #21): hanya bergantung pada port di bawah,
# tanpa sesi DB; adaptor + perakitan (build_agent_runtime) di app/services/agent_runtime.py; proses api tidak
# mengimpor keduanya (import-linter)
class AgentRuntime:
    def __init__(self, *, registry: AgentRegistry, prompts: PromptBook, ports: RuntimePorts, config: RuntimeConfig,
                 redactor: Redactor, clock=time.monotonic, sleep=asyncio.sleep)
    async def run(self, request: AgentRunRequest) -> AgentRunResult
# AgentRunRequest(agent_id, task_id: UUID, project_id: UUID, agent_input: BaseModel, cancel: CancelToken,
#                 workspace: TaskWorkspace | None = None, scenario: str | None = None)   # scenario: scripted saja (ADR-015)
# AgentRunResult(agent_run_id, status: succeeded|failed|cancelled|budget_exceeded|approval_required,
#                output: BaseModel | None, usage: RunUsage, error_code: RunErrorCode | None, error: str | None,
#                budget: BudgetBreach | None, pending_tool: PendingTool | None)
# Kesalahan pemanggil, ditolak sebelum ada baris agent_runs: AgentNotRunnable (tidak terdaftar, tidak enabled, mode
# tool/planned, A01/C16, tanpa prompt), AgentInputInvalid (bukan kontrak input runtime-nya, atau task_id input ≠ task
# run), AgentInputTooLarge (blok <agent_input> yang dikirim, sesudah redaksi dan escape, > 60 KB, ADR-011), ScenarioNotAllowed. Sesudahnya setiap jalan keluar
# meninggalkan baris agent_runs yang tertutup.
# RuntimeConfig(max_tool_iterations, max_output_tokens, request_timeout_s, scripted, heartbeat_interval_s=20,
#               beat_timeout_s=None (max(interval/3, 1 dtk)), close_timeout_s=5, ledger_grace_s=5, retry_policy)
@dataclass(frozen=True)
class RuntimePorts:          # Protocol                                                     | adaptor (app/services/agent_runtime.py)
    gate: ProviderGate       # check(project_id) -> model efektif per tier | ProviderBlocked  | DbProviderGate
    budget: BudgetCheck      # before_model_attempt(ModelCall), before_tool(RunScope) | BudgetRefused | GuardBudget (BudgetGuard)
    ledger: UsageLedgerPort  # on_attempt(ModelCall) -> AttemptHandler                      | LedgerRecorder (UsageLedger)
    runs: RunStore           # start(RunStart) -> UUID, finish(id, RunEnd) -> RunUsage, fail(id) | AgentRunWriter
    events: RunEvents        # delta(scope, text, *, reset=False), usage_updated(scope)      | TaskRunEvents
    tools: ToolExecutor      # tool_defs_for(grant), execute(ctx, name, raw_input, *, tool_use_id) | ToolGateway
    heartbeat: Heartbeat     # beat(task_id) | LeaseLostError                               | LeaseHeartbeat (renew_lease)
    providers: ProviderFactory  # open(log_context) -> AsyncContextManager[LLMProvider], aclose() sesudah run; tanpa key ->
                                # ProviderBlocked("provider_not_ready")                        | SettingsProviderFactory
# ModelCall(request: LLMRequest, call_id, scope: RunScope(project_id, task_id, agent_run_id, agent_id)):
#   model = request.model, output_token_cap = request.max_tokens, input_token_bound = byte UTF-8 JSON ringkas
#   (system + messages + tools); task_id wajib UUID; request.metadata["call_id"] == call_id.
#   bind_model_call(call) -> BoundCall(bound: CallBound, ledger: UsageCallContext): satu-satunya konstruktor keduanya.

# app/sandbox/client.py
class SandboxClient(Protocol):
    async def run(self, req: SandboxRunRequest, *, on_log: Callable[[str,str],Awaitable[None]] | None = None) -> SandboxRunResult
    async def kill(self, run_id: str) -> None
    async def kill_task(self, task_id: UUID) -> int
    async def health(self) -> bool
# SandboxRunRequest(project_id, task_id, workspace_subpath, profile_id, args: list[str] = [], timeout_s, network: "none"|"egress")
# SandboxRunResult(run_id, status: succeeded|failed|timeout|killed|error, exit_code, stdout, stderr, truncated, duration_ms,
#                  image, image_digest, artifacts: dict[str, str])   # mis. {"junit": "<xml>"} dibaca dari /workspace/.kk/

# app/core/events.py
class EventBus(Protocol):
    async def publish(self, channel: str, message: dict) -> None
    def subscribe(self, channel: str) -> AsyncIterator[dict]
async def emit_task_event(db, bus, task_id, type: str, payload: dict, *, ephemeral=False) -> int | None  # returns seq

# app/workspace/fs.py
class TaskWorkspace:   # root = WORKSPACE_ROOT/<project_id>/tasks/<task_id>  (git worktree); WP-3.1d2a
    def __init__(self, root, *, repo: Path, branch: str, base_commit: str | None, lock_dir=None)
    root / repo / branch / base_commit      # baca-saja; builtin membangun GitTarget(repo, worktree=root)
    async def policy(self) -> Policy        # AGENT_READ: denylist + .agentignore worktree DAN repo/ (gabungan)
    def exclusive(self)                     # lock worktree (commit memegangnya, WP-2.1c I-b)
    async def detect_stack(self) -> Stack
    async def read_text(self, rel, start_line=None, end_line=None, max_bytes=None) -> FileContent   # AGENT_READ
    async def write_text(self, rel, content) -> FileChange                                        # AGENT_WRITE
    async def apply_unified_diff(self, diff: str) -> list[FileChange]
    async def delete(self, rel) -> FileChange
    async def tree(self, rel=".", depth=3, max_entries=500) -> TreeResult
    # Tidak ada resolve() publik: setiap akses lewat Workspace (fd-relative, AGENT_READ/AGENT_WRITE).

# app/gitops/adapter.py
class GitAdapter:
    async def init(self, path) ; async def status(self, path) ; async def diff(self, path, base: str|None=None, paths=None)
    async def create_worktree(self, repo, worktree_path, branch, base) ; async def remove_worktree(...)
    async def commit_all(self, path, message, author) -> str ; async def merge_branch(self, repo, branch, *, ff_only=False) -> MergeResult
    async def current_commit(self, path) -> str ; async def clone_https(self, url, dest, branch, depth=1)
```

### 4.3 Konfigurasi
`app/core/config.py::Settings` (pydantic-settings) membaca env sesuai PRD §7.6 + tambahan di `.env.example`. Aplikasi **gagal start** dengan pesan aman bila variabel wajib hilang/invalid (mis. `SECRET_KEY` < 32 byte, `APP_ENV=production` dengan `LLM_PROVIDER=scripted`, `SANDBOX_DRIVER=local-dev` di production).

## 5. Workflow engine (M08)

### 5.1 Task state machine (PRD §3.3 + deviasi ADR-006)

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> planned: intake+plan selesai
  draft --> needs_clarification: requirement ambigu
  draft --> failed
  draft --> cancelled
  draft --> waiting_approval: budget/R3 saat planning (ADR-021)
  needs_clarification --> draft: user menjawab
  needs_clarification --> cancelled
  planned --> queued: auto / user approve plan
  planned --> needs_clarification
  planned --> cancelled
  queued --> running
  queued --> cancelled
  running --> validating
  running --> waiting_approval: aksi R3 / budget_exceeded
  running --> failed
  running --> interrupted: lease habis / worker mati
  running --> cancelled: cancel_requested (ADR-006)
  validating --> completed
  validating --> needs_changes
  validating --> waiting_approval: apply_changes
  validating --> failed
  validating --> interrupted
  validating --> cancelled
  needs_changes --> queued: auto-remediation / user request fix
  needs_changes --> waiting_approval: user minta keputusan (waiver)
  needs_changes --> cancelled
  waiting_approval --> queued: approval R3/budget disetujui → resume
  waiting_approval --> completed: apply_changes disetujui & berhasil
  waiting_approval --> rejected
  waiting_approval --> cancelled
  waiting_approval --> needs_changes: konflik merge saat apply (ADR-021)
  waiting_approval --> failed: aksi R3 ditolak (ADR-021)
  waiting_approval --> draft: approval saat planning disetujui (ADR-021)
  interrupted --> queued
  interrupted --> failed
  interrupted --> cancelled
  failed --> queued: manual retry
  failed --> draft: retry planning (ADR-076)
  failed --> cancelled
  completed --> queued: reopen (iterasi baru)
  cancelled --> [*]
  rejected --> [*]
```

Implementasi (diperbarui ADR-006 & ADR-021): `workflow/states.py` berisi `TaskStatus` enum, `ALLOWED: dict[TaskStatus, set[TaskStatus]]`, dan `async def transition(db, task, to, *, reason, actor) -> None` yang (1) memvalidasi transisi, (2) update dengan optimistic lock (`tasks.version`), (3) menulis `audit_events`, (4) `emit_task_event("task.status_changed")`. **Tidak ada kode lain yang boleh menulis `tasks.status`.** Di UPDATE yang sama (WP-3.2f2), `transition` me-NULL-kan `completed_at` untuk target `queued|draft` (run baru belum selesai; `iteration` hanya naik untuk `completed|needs_changes → queued`) dan mereset `pause_requested` ke `false` untuk target di luar `PAUSABLE` (`{running}`). Jadi flag pause hanya hidup selama task masih bisa berhenti di batas langkah, dan tidak ada penulis yang bisa meninggalkan flag basi untuk run berikutnya.

### 5.2 Pipeline langkah (checkpointed)

```
PLANNING (status draft):
  S1 intake      : A02 Requirement Analyst (+fungsi A01) → intent, workflow_type, requirements[], acceptance_criteria[], clarifications[]
                   → jika clarifications wajib ada → needs_clarification
  S2 context     : A04 Codebase Explorer (tool-mode, deterministik) → context package (file refs + ringkasan)
  S3 plan        : A03 Planner → plan DAG (steps: specialist, goal, files, depends_on), test plan (C16)
                   → status planned → (project.settings.plan_approval_required ? tunggu user : queued)
EXECUTION (status running):
  S4 implement   : per step plan (urut topologis) → specialist profile (B14 default; B09/B10/G35 profile) menulis patch di task worktree
  S5 test        : test runner (deterministik) jalankan profil sesuai stack/risiko: lint → unit → build
  S6 debug loop  : bila S5 gagal → C20 Debugger (maks TASK_MAX_DEBUG_ATTEMPTS, default 5) → kembali ke S5
VALIDATION (status validating):
  S7 review      : D22 Code Review (LLM read-only) + D23 security baseline (scanner deterministik) → findings
  S8 user proxy  : A07 User Proxy → acceptance report; backend memverifikasi evidence (USER_PROXY_ACCEPTANCE.md)
  S9 gate        : semua kriteria wajib passed/waived & tidak ada finding critical terbuka → waiting_approval(apply_changes)
                   ada kriteria wajib failed → needs_changes (auto-remediation ≤ TASK_AUTO_REMEDIATION_MAX, default 1)
                   hanya unverified/blocked → waiting_approval(apply_changes) dengan peringatan eksplisit
DECISION:
  S10 apply      : user approve → merge branch task ke default branch (fast-forward bila bisa; konflik → needs_changes) → completed
                   user reject → rejected (branch dipertahankan sesuai retensi)
```

Checkpoint (`tasks.checkpoint` JSONB): `{"phase": "...", "completed_steps": [...], "plan": {...}, "context_ref": "...", "debug_attempts": n, "last_test_run_id": "...", "iteration": k, "gap_feedback": [...]}`. Setiap langkah dicek idempoten: bila sudah ada di `completed_steps`, dilewati saat resume.

### 5.3 Eksekusi, lease, cancellation, recovery

- Dispatch (WP-3.2c1, N12): port `Dispatcher.enqueue_task(task_id)` (`workflow/dispatch.py`). Adaptornya `CeleryJobQueue` (`services/job_queue.py`) mengirim `send_task("app.worker.jobs.run_task", args=[task_id], queue="ide")`. Job `run_task` (`acks_late=True`, `reject_on_worker_lost=True`, prefetch 1) memanggil `TaskEngine.run` lewat `build_orchestrator()` (`services/orchestrator.py`). Yang memanggil `enqueue_task` untuk task baru (pembuat task, 3.2d) belum ada, dan registry langkah produksi masih kosong sampai 3.2c2/3.2d/3.2e, jadi gerbang pembuatan tetap menjawab 503 `workflow_engine_unavailable`.
- Claim (`workflow/lease.py::claim_lease`): satu `UPDATE tasks SET lease_owner=:w, lease_expires_at=clock_timestamp()+60s` yang syaratnya: status ∈ `claimable`, lease NULL atau kedaluwarsa, dan jumlah lease hidup task lain < `MAX_ACTIVE_TASKS`. `claimable` bawaan `{queued}` (pemanggil lama); engine memakai `{draft, queued}`. Hasilnya `ClaimResult`:
  - `ACQUIRED`: lease diambil;
  - `HELD`: pemegang lain punya lease hidup;
  - `AT_CAPACITY`: `MAX_ACTIVE_TASKS` lease hidup di task lain;
  - `BUSY`: kunci advisory claim tidak didapat dalam 5 dtk;
  - `NOT_CLAIMABLE`: status di luar `claimable`;
  - `NOT_FOUND`: task tidak ada.
- Kapasitas (N12): `MAX_ACTIVE_TASKS` dihitung dari **lease hidup** (`lease_expires_at > clock_timestamp()`) di task lain, apa pun statusnya, di bawah kunci advisory global. Bukan lagi hitungan task `running|validating`. Task `draft` yang sedang direncanakan memakai slot yang sama (Keputusan Lead 3.2 #3).
- Claim engine (`workflow/engine.py`): claim dan transisi `queued → running` ada di satu transaksi. Untuk task `draft`, transaksi itu menaikkan `checkpoint.dispatch.planning_attempts`; claim ke-4 (lebih dari `MAX_PLANNING_ATTEMPTS = 3`) membuat task `failed` dengan `error_code=planning_interrupted`, lalu lease dilepas. Claim yang ditolak karena kapasitas tidak dihitung. `ACQUIRED` menjalankan `PIPELINE[status]` (`draft`: `intake`, `context`, `plan`; `running`: `implement`) dan melewati langkah di `checkpoint.completed_steps`.
- Hasil claim selain `ACQUIRED`: `AT_CAPACITY` dan `BUSY` membuat job keluar tanpa error dan mencatat log `task_claim_deferred` (`reason`); tidak ada retry Celery, karena ETA di transport Redis bergantung pada `visibility_timeout`. Pengiriman ulang dilakukan sweep dispatch. `HELD`, `NOT_CLAIMABLE`, dan `NOT_FOUND`: delivery ini tidak punya pekerjaan (duplikat delivery aman, NFR-05).
- Heartbeat tiap `HEARTBEAT_SECONDS` (20 dtk) memperpanjang lease selama langkah berjalan (lease `LEASE_SECONDS` = 60 dtk). Tulisan engine di antara langkah juga memperpanjang lease dan membaca ulang status; status yang berubah dari luar hanya melepas lease. Margin (WP-3.2c2b1, spec §16.4 #77, §16.5a #1, #5):
  - Engine menyerah `lease_safety_s` lebih awal (`WorkflowPorts.lease_safety_s`, produksi `LEASE_SAFETY_SECONDS` = 10 dtk): `H = last_ok + lease - lease_safety_s`, pada jam loop. `last_ok` diambil sebelum perpanjangan yang menghasilkannya, sehingga lease DB tidak mungkin habis sebelum `last_ok + lease`.
  - Tiap percobaan dibatasi `asyncio.timeout_at(min(percobaan + heartbeat_s, H, percobaan + ENGINE_WRITE_TIMEOUT_S))`. Engine menyerah (`LeaseLost`, log `lease_heartbeat_gave_up`) bila `H` sudah lewat, atau bila yang berbunyi adalah timeout `H` itu sendiri; tidak ada retry yang dipercepat. Di awal putaran, `H - now <= 0` langsung menyerah; bila tidak ada perpanjangan yang gagal sebelumnya, log memuat `reason=lease_margin_spent`, selain itu `error_type` galat yang menghabiskan margin. Langkah dibatalkan dan engine berhenti tanpa menulis apa pun (sweep recovery memegang task).
  - Invarian saat `TaskEngine` dibuat (`ValueError` bila dilanggar): `heartbeat_s > 0`, `lease_safety_s > 0`, `heartbeat_s + lease_safety_s < lease`, dan `delivery_limit_s > 0`.
  - Overrun penutupan koneksi ±2 dtk (F19): SQLAlchemy menutup koneksi asyncpg yang dibatalkan lewat `close(timeout=2)` yang tidak dapat dibatalkan, sehingga tiap `asyncio.timeout(T)` membatasi tulisan pada ±T+2 dtk. Margin heartbeat efektif = `lease_safety_s` - 2 = 8 dtk di produksi (SECURITY_MODEL §13). Rumus lama (tanpa safety) menyisakan sekitar -2 dtk pada kasus terburuk.
- Hasil langkah (WP-3.2c2b1, spec §16.5, §16.5a #6; kontrak lengkap di API_CONTRACTS §5):
  - `StepResult.kind` ∈ `done | fail | transition | interrupt`. `interrupt(reason)` = `running → interrupted` dengan langkah tidak masuk `completed_steps`. Kode `fail` dan `reason` dicek `states.check_error_code` saat hasil dibuat, begitu pula `StepAbandoned.reason`.
  - Target `transition` dibatasi `ALLOWED_STEP_TARGETS[pipeline]` (`draft`: `planned`, `needs_clarification`; `running`: `interrupted`) dan dicek sebelum `step_finished("done")` ditulis. Pelanggaran → task `failed` `step_result_invalid` di savepoint `_finish`, tanpa raise.
  - `StepAbandoned(reason)`: tidak ada status, event, atau checkpoint; lease dilepas; `run_task` kembali normal. `draft` dikirim ulang sweep dispatch (claim itu dihitung percobaan planning); `running` diambil recovery.
- Owner per delivery (WP-3.2c2b1, spec §16.4 #80, §16.5a #9): `execute_task` membuat `delivery_owner()` (`worker/identity.py`) sekali per delivery dan meneruskannya sebagai `worker_id` orkestrator. Nilainya `worker_id()` + `:` + `token_hex(4)`; `worker_id()` memesan 9 karakter untuk sufiks itu, sehingga panjangnya paling banyak `LEASE_OWNER_LENGTH` = 120 (kolom `lease_owner`, satu sumber di `workflow/lease.py`) berapa pun panjang hostname. Dua delivery di satu proses tidak lagi berbagi owner, jadi yang lama dapat ditolak `LeaseLost` begitu yang baru meng-claim (AG-13 3.2c1 L6).
- Transaksi berbatas (spec §16.4 #76, §16.5a #7): tujuh jenis transaksi engine lewat `TaskEngine._transaction()`: claim, `_start` dan `_finish` (keduanya memanggil `_locked`), `_stop_before_step` (batas delivery di antara langkah, §16.5a #2; spec #76 menulis "keenam" sebelum transaksi ini ada), heartbeat, release di akhir pipeline, release sesudah galat. Bentuknya: `asyncio.timeout(ENGINE_WRITE_TIMEOUT_S)` (15 dtk, konstanta modul, dibaca saat dipanggil) di luar sesi, dan `bound_transaction` sebagai statement pertama: tiga GUC `SET LOCAL` sisi server, `lock_timeout` 5s, `statement_timeout` 10s, dan `idle_in_transaction_session_timeout` 30s (`IDLE_IN_TRANSACTION_TIMEOUT`, `core/db.py`; WP-3.2c2c1, spec §16.6.2 #86). Yang ketiga menjawab klien yang diam di dalam transaksi (partisi, proses beku): server mengakhiri sesinya dan kunci baris task lepas, tanpa menunggu keepalive TCP. Urutannya `ENGINE_WRITE_TIMEOUT_S` (15) < 30 < `LEASE_SECONDS` (60), dijaga `tests/unit/test_db_bounds.py`. Transaksi yang sudah aborted tidak tercakup (nilai `SET LOCAL` kembali ke bawaan begitu transaksi gagal); itu tidak berbahaya, karena kunci sudah lepas saat galat (BC-12, SECURITY_MODEL §13). Timeout klien menangkap koneksi yang di-black-hole, yang tidak pernah menjawab timeout server. `commit_and_publish` ada di dalam batas itu: publish yang macet mengakhiri transaksi seperti statement yang macet (F28, diterima). `UPDATE` claim di `claim_lease` dibungkus savepoint: lock timeout (`55P03`, dikenali dari sqlstate saja, bukan teks pesan) di sana → `ClaimResult.BUSY`, seperti advisory lock; statement timeout dan galat lain tetap galat. Sesudah `BUSY`, advisory lock claim dapat masih dipegang sampai pemanggil mengakhiri transaksinya, jadi pemanggil wajib segera commit atau rollback (`_claim` melakukannya). Lock timeout pada tulisan langkah tetap galat delivery; sweep yang memulihkan.
- Lease guard (`LeaseGuard` di `workflow/lease.py`, field kelima `StepContext`; spec §16.5a #8; field keenam `pipeline` ∈ `draft|running`, WP-3.2c2c1 #83): `hold(db)` memperpanjang lease di transaksi pemanggil dan melempar `LeaseLost` bila gagal, supaya tulisan langkah sendiri tidak mendarat sesudah takeover. Lima aturan: (1) `hold` pertama di transaksi, karena perpanjangan mengunci baris task sampai commit; (2) hanya untuk transaksi pendek, karena heartbeat menunggu di belakang kunci itu, dan server mengakhiri sesi transaksi yang diam lebih dari 30 dtk (`IDLE_IN_TRANSACTION_TIMEOUT`), jadi langkah yang `hold` lalu menunggu IO non-database terputus; (3) pemanggil membuka transaksi dengan `bound_transaction` dan batas waktunya sendiri, `hold` tidak memasang batas; (4) `hold` tidak memajukan `last_ok` heartbeat; (5) sesudah engine mencabut owner (lihat "Pencabutan owner" di bawah) `hold` melempar `LeaseLost` tanpa SQL, dan langkah harus berhenti tanpa menulis lagi. `hold` tidak memeriksa status task. Frozen; `owner` tidak tampil di `repr`.
- Batas delivery (spec §16.4 #74, §16.5a #2, #3, #4): `WorkflowPorts.delivery_limit_s` = `TASK_DELIVERY_MAX_MINUTES` × 60 (bawaan 60 menit; `TASK_MAX_DURATION_MINUTES` tetap budget total task dan tidak dipakai di sini), diukur pada jam monotonic loop sejak claim ter-commit.
  - Tenggat dicek sebelum `_start` (lewat → status jujur lewat `_locked`, tanpa `step_finished`) dan sesudah `_start` sebelum langkah berjalan (lewat → ditulis lewat `_finish` dengan `step_finished`).
  - Saat langkah berjalan, engine menunggu `asyncio.wait((langkah, heartbeat), timeout=sisa, FIRST_COMPLETED)`. Bila tenggat lebih dulu, langkah dibatalkan **sekali** (`work.cancel()`; Python 3.11+ menghitung permintaan cancel, sehingga cancel kedua memutus `shield` penutupan run) dan heartbeat tetap hidup selama langkah membersihkan diri, sampai langkah selesai atau heartbeat menang (`LeaseLost` menang atas batas). Galat langkah selama pembersihan di-log `step_error_dropped` (tipe saja); langkah yang menelan cancel lalu mengembalikan hasil di-log `step_result_dropped` (`kind`), dan batas tetap menang.
  - Pembersihan sesudah cancel dibatasi (AG-13 3.2c2b1 C1): engine menunggu paling lama `cleanup_grace_s` (`STEP_CLEANUP_GRACE_S` = 300 dtk). Bila langkah belum juga selesai, hanya heartbeat yang dibatalkan (log `step_cleanup_overrun`, error; langkah tidak dibatalkan kedua kali): lease tidak diperpanjang lagi dan kedaluwarsa, recovery mengambil task (`interrupted` `lease_expired`), dan slot kapasitas lepas. Engine tetap menunggu langkah itu tanpa batas (`step_cleanup_waiting` di-log bila menunggu lebih dari `CLEANUP_NOTICE_S` = 1 dtk), lalu berhenti dengan `lease_lost` tanpa tulisan. Margin: `cleanup_grace_s` + lease (60) + sweep recovery (30) + `ENGINE_WRITE_TIMEOUT_S` (15) = 405 < `DELIVERY_MARGIN_SECONDS` (600); test unit menjaga ketidaksamaan ini.
  - Pencabutan owner (WP-3.2c2c1, spec §16.6.2 #84, §16.6.4 butir 1 dan 5, ruling R-C1): `revoke_lease_owner(owner)` memasukkan owner ke himpunan `_REVOKED_OWNERS` (modul `workflow/lease.py`, per proses, hanya tumbuh), dan `renew_lease` untuk owner itu melempar `LeaseLost` sebelum SQL apa pun, sehingga `LeaseGuard.hold` dan heartbeat runtime (`LeaseHeartbeat.beat`) yang memakai owner yang sama berhenti memperpanjang lease. Engine mencabut pada tiga kejadian: (a) pembersihan melewati grace: owner dicabut **dulu**, baru `beat.cancel()` (`step_cleanup_overrun`); (b) heartbeat menyerah (`_give_up`, sebelum log `lease_heartbeat_gave_up`); (c) cancel luar pertama selama langkah belum selesai (R-C1: tanpa ini, heartbeat runtime dengan owner yang sama memperpanjang lease selama cancel ditahan, dan batas C1 tidak berlaku). Batasnya: perpanjangan yang sudah terkirim ke DB sebelum pencabutan masih dapat mendarat, sehingga lease berakhir paling lama pencabutan + `LEASE_SECONDS`; recovery lalu mengambil task, dan tulisan langkah lama dipagari `LeaseLost`. Lease tidak *dilepas* engine selama langkah hidup, yang dihentikan hanya perpanjangannya. Owner unik per delivery (#80) dan satu delivery per child prefork, jadi owner yang dicabut tidak pernah melayani delivery lain; test mengosongkan himpunan itu lewat fixture autouse `_forget_revoked_lease_owners` (`tests/conftest.py`), `app/` tidak punya fungsi reset.
  - Cancel luar ditahan (WP-3.2c2c1, #85, LOW-D2): `finally` `_run_step` memanggil `TaskEngine._settle` menggantikan `asyncio.gather`. Loop `asyncio.wait((langkah, heartbeat))` menghitung dan menahan tiap `CancelledError` luar (tidak diteruskan ke langkah; `gather` membatalkan anaknya, itu cancel kedua). Langkah dibatalkan satu kali oleh engine, tanpa batas waktu menunggu (satu baris `step_cleanup_waiting` bila lewat `CLEANUP_NOTICE_S`; sesudah langkah selesai, menunggu heartbeat tanpa timeout, tanpa spin). Cancel luar pertama mencabut owner (c di atas). Sesudah langkah dan heartbeat berakhir, `run()` melempar `CancelledError`, mengalahkan hasil lain, dan melepas lease; `task_engine_cancelled` di-log sekali.
  - Setiap jalur batas me-log `task_delivery_limit` (warning; `task_id`, `step` atau kosong, `cancelled`).
  - Hasilnya ditulis lewat `_finish`: `running` → `interrupted` `status_reason=duration_exceeded`; `draft` → `failed` `error_code=duration_exceeded`. Engine berhenti dengan `Stopped = "duration_exceeded"`. Tulisan itu memperpanjang lease lebih dulu; bila lease hilang, engine berhenti tanpa tulisan.
  - `create_celery` menolak start (`ConfigError`, tanpa menyebut nilai) bila `TASK_DELIVERY_MAX_MINUTES` × 60 > `VISIBILITY_TIMEOUT_SECONDS` - `DELIVERY_MARGIN_SECONDS` (7200 - 600 = 6600 dtk, jadi maksimum 110 menit).
  - Nilai `Stopped` yang baru: `interrupted`, `abandoned`, `step_result_invalid`, `duration_exceeded`.
- Langkah yang melempar exception tak terduga: engine melepas lease sebisanya lalu melempar ulang; tidak ada status yang ditulis. Pemulihnya sweep yang ada: task `draft` dikirim ulang sweep dispatch (percobaan dibatasi `planning_attempts`), task `running` tanpa lease dipindah ke `interrupted` oleh recovery. Batas durasi per delivery: lihat "Batas delivery" di atas (WP-3.2c2b1).
- Sweep dispatch (`workflow/dispatch.py::redispatch_orphans`, job beat `dispatch-sweep` = `app.worker.jobs.dispatch_sweep`, tiap `DISPATCH_SWEEP_SECONDS` 30 dtk, `expires` 25 dtk, batas waktu 25 dtk; terpisah dari `recovery_sweep`). Kandidat: task `draft|queued` yang (a) memiliki `checkpoint.dispatch.at` (keberadaan objek `dispatch` saja tidak cukup, karena claim draft pertama engine membuatnya hanya dengan `planning_attempts`), (b) lease-nya mati (NULL atau kedaluwarsa, jam DB), dan (c) `dispatch.at` lebih tua dari `DISPATCH_GRACE_S` (60 dtk). Diproses dari `dispatch.at` tertua, paling banyak `min(DISPATCH_BATCH, kapasitas)` per sweep (`DISPATCH_BATCH` = 100). Kapasitas (WP-3.2c2b1, spec §16.4 #78, §16.5a #10) = `max_active` - lease hidup (task apa pun) - in flight, dihitung di `_list_candidates` dalam sesi yang sama. In flight = task `draft|queued` ber-`dispatch.at` yang lease-nya mati dan `dispatch.at` masih di dalam `DISPATCH_GRACE_S`: sudah dikirim, belum di-claim. Ketiga hitungan (lease hidup, in flight, yatim) dibaca dalam satu statement yang hanya memindai baris berlease hidup atau berstatus menunggu. Kapasitas ≤ 0 → sweep berhenti sebelum query kandidat; bila ada yatim, ia me-log `task_dispatch_no_capacity` (warning; `live`, `in_flight`, `max_active`, `orphans`), sehingga task yang tertahan tidak terlihat seperti "tidak ada pekerjaan". Kapasitas lebih kecil dari jumlah yatim → `task_dispatch_capped` (info; `capacity`, `orphans`). `redispatch_orphans(..., max_active)` adalah kwarg wajib; `sweep_dispatch` meneruskan `settings.max_active_tasks`. `DispatchResult` tidak berubah. Tiap kandidat dicek ulang dengan `FOR UPDATE SKIP LOCKED` di transaksi pendek yang mengisi `dispatch.at = clock_timestamp()` dan `dispatch.count += 1`; sesudah commit, baru `enqueue_task`. Enqueue yang gagal di-log (`task_redispatch_failed`) dan baru dicoba lagi sesudah grace berikutnya. Hasilnya `DispatchResult(candidates, dispatched, failed, skipped)`. Penulis awal `dispatch.at` adalah pembuat task di 3.2d.
- Registry agent di worker (WP-3.2c2a, spec WP-3.2 §16.3 #68): `RegistryStep` (`worker/registry.py`), bootstep worker seperti `PricingStep`, memuat `AGENT_REGISTRY_PATH` sekali saat worker dibangun, sebelum koneksi broker; file tidak valid → `celery worker` tidak start. Log kegagalan hanya memuat tipe galat (dan jumlah masalah), bukan teks. `celery beat` dan api tidak membangun step worker. Pemanggil di `app/worker` membaca `worker_registry()` dan menyuntikkannya (`app.services` tidak mengimpor modul ini).
- `worker_id()` (`worker/identity.py`): `{hostname}:{pid}:{token_hex(4)}`, satu nilai per proses (dikunci pada pid, karena pool prefork mem-fork sesudah import). Ia **bukan** owner lease: owner lease adalah `delivery_owner()` = `worker_id():token_hex(4)`, satu per delivery, paling panjang 120 karakter (`LEASE_OWNER_LENGTH`, kolom `lease_owner`; lihat "Owner per delivery"). Celery `broker_transport_options.visibility_timeout` = 7200 dtk (`VISIBILITY_TIMEOUT_SECONDS`), terikat pada `TASK_DELIVERY_MAX_MINUTES` ditambah margin `DELIVERY_MARGIN_SECONDS` = 600 dtk (bukan `TASK_MAX_DURATION_MINUTES`: itu budget total task, bukan lama satu delivery); delivery yang dibatasi 110 menit atau kurang selesai sebelum broker mengirim ulang, dan redelivery tetap aman karena claim mengembalikan `HELD`. Nilai 7200 berlaku untuk seluruh transport, jadi pesan `import_archive`/`index_repository` dari worker yang mati paksa dipulihkan setelah 2 jam, bukan 1 jam.
- Log engine: `pipeline_exhausted` (warning) bila semua langkah pipeline selesai tetapi status tidak berubah, lalu lease dilepas; `task_delivery_limit`, `step_cleanup_overrun`, `step_cleanup_waiting`, `step_result_dropped` (batas delivery, di atas); `step_result_invalid` juga untuk hasil yang bukan `StepResult` (log `kind` = nama tipenya) atau `kind` yang tidak dikenal; `step_error_dropped` (error, hanya tipe exception) bila exception langkah sendiri tertelan karena `LeaseLost` dari heartbeat menang balapan atau run dibatalkan.
- Log dan exception tambahan (WP-3.2c1, hanya tipe exception, tanpa pesan dan tanpa `exc_info`):
  - `task_engine_failed` (error; `task_id`, `worker_id`, `step`, `error_type`): exception tak terduga di engine, dicatat sebelum lease dilepas sebisanya dan exception dilempar ulang. `task_engine_cancelled` (warning; `task_id`, `step`): run dibatalkan (`CancelledError`), lalu dilempar ulang. `step` adalah langkah yang terakhir dimulai, atau `null` bila belum ada.
  - `lease_heartbeat_gave_up` (warning; `task_id`, `error_type`): perpanjangan lease melewati batas waktu dan heartbeat menyerah dengan `LeaseLost`. Tanpa baris ini, DB yang mati terlihat seperti lease diambil worker lain. `lease_heartbeat_failed` tetap mencatat tiap percobaan ulang sebelum batas.
  - `task_not_found` (warning; `task_id`, `reason`): claim `NOT_FOUND`. `task_claim_skipped` (info; `task_id`, `reason`): claim `HELD` atau `NOT_CLAIMABLE`, delivery ini tidak punya pekerjaan.
  - `RunTaskFailed(error_type)` (`worker/jobs.py`): exception yang dilempar `run_task` bila `execute_task` gagal; membawa tipe saja (`from None`), sehingga baris gagal Celery tidak memuat pesan mentah atau traceback berantai. `run_task` mencatat `run_task_failed` (error; `task_id`, `error_type`) sebelum melempar, dan log ini mencakup setiap kegagalan, termasuk kegagalan setup dan claim yang tidak pernah dicatat engine. `task_engine_failed` menambahkan `step` untuk kegagalan di dalam run; kegagalan langkah karena itu tercatat dua kali, dan duplikat itu diterima. Id task tak valid tetap tidak dilempar (R-T5a).
  - `DispatchIncomplete(result)` (`workflow/dispatch.py`): dilempar job `dispatch_sweep` bila `result.failed > 0`, seperti `RecoveryIncomplete` di `recovery_sweep`, supaya job tercatat gagal, bukan sukses. Log ringkasan `task_redispatch_sweep` memuat `candidates`, `dispatched`, `failed`, `skipped`.
- Pause dan resume: butir "Pause (WP-3.2f2)" dan "Recovery task" di bawah; cancel: butir "Cancel (WP-3.2f1)". Mereset `completed_steps` dan `planning_attempts` saat task masuk ulang ke satu pipeline dimiliki penulis tiap edge masuk-ulang di sub-WP berikutnya (3.2d/3.2f/3.2g).
- Lease selama agent run (WP-3.1f2a, Keputusan Lead 3.1f #18, #33; ADR-075): runtime dipanggil dengan lease dipegang pemanggil, lalu memperpanjangnya sebelum run, sebelum setiap percobaan model (`before_attempt`, termasuk retry), dan sebelum setiap tool. Selain itu tugas latar memperpanjangnya tiap `HEARTBEAT_SECONDS` sepanjang run, karena lease 60 dtk lebih pendek dari satu percobaan (`CLAUDE_REQUEST_TIMEOUT_SECONDS` 120, `retry-after` sampai 60 dtk, timeout tool 60 dtk). Perpanjangan yang gagal dicoba ulang dua kali di dalam intervalnya, masing-masing dibatasi `max(interval/3, 1 dtk)` dan sisa tenggat; hanya `LeaseLostError` atau percobaan ulang yang habis membatalkan token berhenti run: run `failed` `lease_lost` dan tidak ada yang dikirim lagi (review 42bcb2e L2). Setiap perpanjangan di transaksinya sendiri lewat `bound_transaction`: `SET LOCAL lock_timeout = '5s'`, `statement_timeout = '10s'`, dan (sejak WP-3.2c2c1) `idle_in_transaction_session_timeout = '30s'`. `renew_lease` menolak owner yang dicabut engine (`LeaseLost`, tanpa SQL; "Pencabutan owner" di atas), jadi heartbeat ini berhenti memperpanjang sesudah engine menyerah atau dibatalkan dari luar. Lock baris task milik pihak lain (cancel, keputusan approval, idle-in-transaction) menahan run paling lama sekitar tenggat + 25 dtk dengan konstanta produksi (grace tool 10 dtk, penutupan 2 × 5 dtk, akhir minimal 5 dtk), bukan tanpa batas; lock yang bertahan ≥ ~15 dtk dapat mengakhiri run sehat sebagai `lease_lost` walau lease masih tersisa (konservatif; AG-13 LOW-2, D-I2, D-I3). Runtime tidak memegang sesi DB atau lock baris task selama panggilan model atau tool (ADR-070).
- Cancel (WP-3.2f1, spec §16.7.2 #100–#114, §16.7.3, ruling R-F1–R-F10; `POST /tasks/{id}/cancel`, API_CONTRACTS §5) [Pasti]: **penulis `cancelled` bersifat hibrida**, ditentukan oleh ada tidaknya lease hidup di bawah kunci baris.
  - **API** (`workflow/control.py::request_cancel`, daftar `TRANSITION_WRITERS`; diorkestrasi `services/task_control.py::cancel_task`): `SELECT … FOR UPDATE`, pasang flag dengan Core `UPDATE tasks SET cancel_requested = true` (tanpa menaikkan `version`, R-F8), lalu `transition(→ cancelled)` dengan aktor user **hanya bila tanpa lease hidup** (`lease_owner` null atau `lease_expires_at <= clock_timestamp()`, jam DB). Dengan lease hidup hanya flag. Task ber-flag yang lease-nya sudah mati ditransisi sekarang (R5). Sesudah commit, bila lease hidup atau status `running|validating`, API memanggil `sandbox.kill_task(task_id)` di luar sesi DB, dibatasi `KILL_TIMEOUT_S` = 10 dtk; kill yang gagal ditandai `cancel_unconfirmed` (event `task.log` + audit) dan tidak membalik status.
  - **Token milik engine, bukan runtime** (#102): `StepContext.cancel` adalah `CancelToken` baru untuk setiap percobaan langkah; `AgentStep` meneruskannya ke `AgentRunRequest.cancel`. Heartbeat engine memanggil `renew_lease_flags` (= `renew_lease` + `RETURNING cancel_requested, pause_requested`, `LeaseFlags`; `LeaseLost` persis seperti `renew_lease`, R-F5), lalu memicu token sekali dan me-log `task_cancel_signalled`. Latensi pembatalan langkah yang berjalan ≤ `HEARTBEAT_SECONDS` (20 dtk). `LeaseHeartbeat` runtime tidak berubah; `pause_requested` tidak memicu token (3.2f2).
  - **Engine** menulis `cancelled` (aktor `system:engine`, alasan `cancel_requested`, lalu lease dilepas, `Stopped="cancelled"`) di titik baca: claim (sebelum `count_planning_attempt` dan sebelum `queued → running`, R-F6); setiap `_locked` (hasil langkah yang dibuang di-log `step_result_dropped`, event `task.step_finished {status:"cancelled"}`, tidak masuk `completed_steps`); sesudah `StepAbandoned` selama lease dipegang; sebelum hasil batas delivery (`cancelled` menang atas `duration_exceeded`); dan di setiap pelepasan lease tanpa transisi akhir (`pipeline_exhausted`, `abandoned`; R-F3, R-F4: `_release_or_cancel`, baca flag di bawah kunci). **Pengecualian disengaja:** jalur `except Exception` (`_release_after_error`, `task_engine_failed`) hanya melepas lease dan melempar ulang; task itu menyatu lewat pembacaan claim pada redelivery atau lewat recovery. `LeaseLost` tidak menulis apa pun: recovery menutup task `cancelled` (≤ lease 60 dtk + sweep). Efek samping langkah yang sudah terjadi (mis. commit) tidak dibatalkan; `cancelled` final, tanpa resume.
  - **Environment sendiri** (R-F1): `task_control_env()` merakit `TaskControlEnv(sessions, audit, sandbox)`; `ProjectEnv` dan worker tidak berubah, dan `SandboxClient` (Protocol, kini dengan `aclose`) adalah tipe `Dependencies.sandbox`. Route tidak digerbang `ensure_engine_available`.
  - **`cancel_open_tasks`** (hapus project, #112) memasang flag di UPDATE yang sama lalu men-`transition` langsung, tanpa kill (batas yang diterima, SECURITY_MODEL §13). Approval `pending` pada task yang dibatalkan dibiarkan sampai kedaluwarsa (#113, 3.2g).
- Pause (WP-3.2f2, ADR-031, ADR-076; `POST /tasks/{id}/pause`, API_CONTRACTS §5) [Pasti]: `interrupted` dengan `status_reason=paused_by_user`, ditulis di batas langkah dan tanpa token (#103).
  - **API** (`workflow/control.py::request_pause`, di `TRANSITION_WRITERS`; diorkestrasi `services/task_control.py::pause_task`): di bawah kunci baris, hanya dari `PAUSABLE` (`running`; `validating` menyusul di WP-4.1). Dengan lease hidup hanya flag `pause_requested` (Core `UPDATE`, tanpa menaikkan `version`). Tanpa lease hidup API menulis `interrupted` sendiri (P2) lalu mengosongkan `lease_owner` dan `lease_expires_at` seperti recovery (R-G5, `lease.clear_lease`). Task yang sudah `interrupted paused_by_user` dijawab `noop` (P9); flag `cancel_requested` menolak pause (409 `cancel_requested`, P8).
  - **Engine** membaca flag hanya di batas (`_start`, `_stop_before_step`, `_release_or_cancel`, argumen `boundary=True` pada `_locked`) dan hanya bila status di `PAUSABLE` (P13): `interrupted paused_by_user`, lease dilepas, commit, log `task_paused` (`step` = langkah yang tidak jadi dimulai, atau `null`), lalu `_Paused`. Cancel dibaca lebih dulu dan menang. `_finish` tidak membaca pause: hasil langkah (`fail`, `interrupt`, `transition`) menang dan langkah yang selesai dicatat di `completed_steps` (R-T3g). Heartbeat hanya me-log `task_pause_pending` sekali dan tidak memicu token.
  - **Invarian flag** (P3): `transition` mereset `pause_requested` untuk setiap target di luar `PAUSABLE`, sehingga run berikutnya tidak berhenti tanpa diminta.
- Recovery task (`workflow/recovery.py`, dipanggil saat startup worker dan tiap 30 dtk oleh beat): task `running|validating` dengan lease kedaluwarsa → `cancelled` (alasan `cancel_requested`) bila `cancel_requested`, selain itu `interrupted` dengan alasan `paused_by_user` bila `pause_requested` (sejak WP-3.2f2) atau `lease_expired`; lease dikosongkan (`clear_lease`).
- Resume dan retry (WP-3.2f2, `workflow/control.py::request_resume`, `POST /tasks/{id}/resume`; API_CONTRACTS §5): `interrupted → queued`, dan `failed → queued` atau `failed → draft` (rute dari dua event `task.status_changed` terakhir, N78), alasan `resumed_by_user`. Dalam satu savepoint: kolom `error_*` dihapus, `dispatch.at` dicap (`stamp_dispatch`; `dispatch.count` hanya milik sweep), dan retry `→ draft` membuang langkah planning serta `REPLAN_DROPPED_KEYS` dari checkpoint (`drop_completed_steps`) dan mengosongkan `planning_attempts`. Sesudah commit service mengirim `run_task` lewat `Dispatcher` dalam `ENQUEUE_TIMEOUT_S`; kiriman yang gagal dikirim ulang sweep, dan engine melanjutkan dari checkpoint tanpa mengulang langkah selesai (AC-17, UC-09).
- Recovery run (`app/services/run_recovery.py` `recover_runs`, WP-3.1f2b1; Keputusan Lead 3.1f2b #3–#8): dijalankan job `recovery_sweep` sesudah recovery task, di transaksinya sendiri, karena `app.workflow` tidak boleh mengimpor `app.services` (konflik K2). Predikat memakai jam DB `clock_timestamp()`, tidak pernah jam worker:
  - `lease_dead` = `tasks.lease_expires_at IS NULL OR tasks.lease_expires_at < clock_timestamp()`;
  - `stale` = `agent_runs.started_at + make_interval(secs => timeout + 60) < clock_timestamp()`, dengan `agent_profiles` di-outer-join. `timeout` = `limits->'timeout_seconds'` yang dijepit ke 0..3600 bila bertipe angka JSON, selain itu 3600 (profil atau kunci tidak ada, atau nilai bukan angka hasil edit tangan), sehingga satu profil rusak tidak menggagalkan query kandidat seluruh sweep (ruling R3). `RUN_CLOSE_BOUND_S` 60 dtk di atas batas penutupan run (±25 dtk, di atas); 3600 = batas atas registry;
  - run `running` ditutup bila `lease_dead` atau `stale`: `failed`/`interrupted`, usage dari `incomplete_run_totals` (tidak pernah lengkap), `agent.run_finished` di transaksi yang sama;
  - tool call `running` ditutup bila `lease_dead`, run-nya ikut ditutup di transaksi itu, atau run-nya sudah tidak `running`: `error`/`outcome_unknown` lewat `close_abandoned_calls` di gateway, tanpa menjalankan ulang handler.
  - Syarat untuk WP-3.2 [Kemungkinan Besar]: karena predikat (c) menutup tool call `running` yang run-nya tidak `running` lagi, resume panggilan `tool_r3` yang sudah disetujui di bawah `agent_run_id` yang sama wajib mempertahankan atau membuka kembali run itu sebagai `running` sebelum tool berjalan; bila tidak, recovery menutup panggilan yang disetujui itu selagi handler-nya berjalan (ruling R4). Sejak ruling R5 dan R10 syarat ini *fail-closed* [Pasti]: start **pertama** sebuah request (`RunStore.start(run, retry=False)`) yang INSERT-nya tidak membuat baris ditolak `AgentRunIdConflict`, apa pun task, agent, atau status baris yang ada (`running` maupun sudah berakhir). Hanya start ulang sesudah ack hilang (`retry=True`) yang idempoten untuk baris `running` miliknya; baris yang sudah berakhir tetap ditolak (`RunAlreadyFinished`). Akibatnya `run()` tidak pernah memanggil model atau tool di bawah baris run lain [Pasti]. Start **pertama** tidak pernah mengambil alih run yang masih hidup (request ganda di worker yang sama maupun lain, AG-13 delta MEDIUM-2), dan run tidak dapat dibuka kembali lewat `start` [Pasti]. **Jendela retry** (AG-13 delta-2 LOW-1) **ditutup di WP-3.2c2a** [Pasti]: setiap `_Run` membawa `start_token` yang disimpan di `agent_runs.start_token` saat INSERT (migrasi 0013). Start ulang (`retry=True`) pada baris yang ada memeriksa identitas lebih dulu, baru status: task, agent, dan token harus milik run itu (token NULL tidak pernah cocok), bila tidak `AgentRunIdConflict` apa pun statusnya; baris milik request ganda B tidak lagi dianggap milik A, dan `fail` A tidak mengenainya (§6.1). Baris sebelum 0013 bertoken NULL dan hanya ditutup recovery. Syarat pemanggil di §6.1 (`agent_run_id` baru untuk setiap `run()`) tetap berlaku; token adalah lapisan kedua, bukan pengganti. WP-3.2 butuh jalur penulis "reopen" yang eksplisit dan ditinjau AG-13 untuk melanjutkan di bawah id yang sama. Syarat kedua, tentang lease [Pasti]: predikat (a) menutup **setiap** tool call `running`, dengan atau tanpa run (`agent_run_id` NULL, pemanggil engine), yang lease task-nya NULL atau kedaluwarsa, tanpa grace (berbeda dengan `NO_LEASE_GRACE` recovery task). Karena itu WP-3.2 wajib memegang lease hidup selama tool apa pun berjalan, juga untuk tool yang dipanggil engine di luar agent run (backend L2, AG-13 LOW-2; dipatok `test_running_tool_call_without_a_run_on_a_task_without_a_lease_closes`).

  Unit recovery = satu task dalam satu transaksi. Baris task dikunci `FOR NO KEY UPDATE SKIP LOCKED` (urutan gateway: task sebelum tool call; `lease_dead` dan `lock_task_row` ada di `workflow/recovery.py`, karena modul yang menulis `agent_runs.status` tidak memegang model `Task`, guard `test_status_writer_guard.py`), lalu run dan tool call yang cocok `FOR UPDATE SKIP LOCKED`; setiap UPDATE bersyarat `status='running'`, lalu commit, lalu publish. Run yang lease task-nya hidup dan masih dalam tenggat tidak disentuh, begitu pula tool call-nya [Pasti, `tests/integration/test_recovery.py`]. Bila recovery menang balapan, `finish` runtime mendapat `AgentRunAlreadyFinished`; bila runtime menang, recovery melewatinya. Task yang gagal dihitung dan di-log dengan tipe galatnya saja; sweep berikutnya mengulangnya. Baris yang dilewati `SKIP LOCKED` (baris task yang sedang dipegang, atau run/tool call kandidat yang dikunci transaksi lain) dihitung `skipped`, di-log `run_recovery_skipped` dengan `task_id`, dan dicetak `runs_skipped` oleh CLI `recover`; skip tidak menggagalkan job, karena transaksi gateway yang hidup memang memegang baris task sebentar (silent M1) [Pasti]. Job `recovery_sweep` memberi tiap fase separuh `SWEEP_TIMEOUT_SECONDS`; galat atau timeout fase task ditahan dan di-log, recovery run tetap berjalan, lalu satu galat dinaikkan dengan urutan: galat fase task, `RecoveryIncomplete`, galat fase run, `RunRecoveryIncomplete` (ruling R8) [Pasti, `tests/integration/test_recovery.py`].

### 5.4 Budget (NFR-11, PRD §7.3.4)

`workflow/budget.py::BudgetGuard.check_before_attempt(task_id, CallBound)` dipanggil sebelum **setiap** percobaan request LLM, termasuk retry: runtime menyerahkannya ke `create_with_retry` sebagai hook `before_attempt`, dan exception dari hook menghentikan panggilan tanpa mengirim request (WP-3.1f1, Keputusan Lead 3.1f #14; konflik M: retry mengirim sampai 5 percobaan). Setiap pemeriksaan membaca segar tanpa lock baris: pemakaian task di `usage_records` ditambah batas atas percobaan berikutnya (`CallBound` = model, `input_token_bound`, `output_token_cap`) dibandingkan dengan plafon efektif per field `tasks.budget_limit` → `projects.settings.budget` → env (`max_duration_minutes`, `max_tool_iterations`, `max_tokens`, `max_cost_usd`; `max_tool_iterations` tanpa default env). Terlampaui → `BudgetExceeded(kind, limit, used)` → pemanggil (3.1f2/3.2) membuat approval `budget_increase` (R3) + status `waiting_approval`, event `usage.budget_exceeded`. Sebelum setiap tool, runtime memanggil `BudgetGuard.check_before_tool(task_id)` (WP-3.1f2a, Keputusan Lead 3.1f #19, #32; AG-13 3.1f1 L5): durasi `elapsed ≥ limit`; iterasi tool `used + 1 > limit` (tool yang akan berjalan ikut dihitung, sehingga plafon N mengizinkan tepat N tool; panggilan `denied` dan `approval_required` tidak dihitung); token dan biaya terhadap bound nol (`used > limit`, biaya yang tidak dapat dibatasi ditolak). `CallBound` tetap menolak `output_token_cap = 0`. Di runtime 3.1f2a budget yang habis mengakhiri agent run `budget_exceeded` (dengan `BudgetBreach`, event `usage.budget_exceeded {kind, limit, used}`, audit `budget.exceeded`); approval `budget_increase` dan status task milik engine WP-3.2. Biaya = estimasi dari `config/pricing.yaml` (berversi); `actual_cost` = `null` dan ditampilkan "unavailable" karena API tidak mengirim biaya (R-09).

Tambahan (review desain): `budget_limit.max_duration_minutes` (default `TASK_MAX_DURATION_MINUTES`) diperiksa di setiap batas langkah → perlakuan sama dengan budget habis. Approval `budget_increase` **ditolak** → `cancelled`. **Readiness gate (ADR-032, ADR-073):** sebelum run dan sebelum setiap percobaan model, AgentRuntime membaca gerbang provider segar dari DB: `provider_ready` dengan key worker lebih dulu, lalu kill switch project. Provider belum siap (`not_ready`/`unknown`, atau worker tanpa key) → run `failed` `provider_not_ready`; provider `disabled` atau kill switch mati → `failed` `PROVIDER_DISABLED` (WP-3.1f2a, Keputusan Lead 3.1f #16). Kalimat lama "task berhenti di `draft`" tidak berlaku lagi: runtime tidak mentransisi task, dan task yang sudah `running` tidak dapat kembali ke `draft` (`running → draft` tidak ada). Pemetaan task milik engine WP-3.2 **difinalkan di WP-3.2c2c2** (spec WP-3.2 §16.6.5 A, tabel final #8, N21/F31; menggantikan "usul" Keputusan Lead 3.1f #15) [Pasti]: task `running` → `interrupted` dengan `status_reason` = kode run huruf kecil (`provider_not_ready`, `provider_disabled`, `provider_auth`), dan task `draft` → `failed` dengan `error_code` kode yang sama, karena `draft` tidak dapat `interrupted`. UI menampilkan banner menuju Settings → Provider.

## 6. Agent model (M07)

- Registry sumber: `agents/registry.yaml` (skema di `docs/AGENT_CATALOG.md`), disinkronkan ke tabel `agent_profiles` oleh `python -m app.cli seed-agents` dan saat startup. AgentRuntime membaca registry tervalidasi (`AgentRegistry`, `grant_for`), bukan baris `agent_profiles` (3.1b C3; kontrak import-linter); baris itu tetap harus ada karena FK `agent_runs.agent_id`.
- `mvp_mode` tiap profil: `llm` (dijalankan AgentRuntime), `profile` (memakai runtime agent lain dengan prompt/permission berbeda), `tool` (diwujudkan sebagai tools deterministik), `planned` (belum aktif; tampil di katalog dengan status).
- **Runtime LLM MVP (6):** A02 Requirement Analyst (merangkum A01), A03 Planner (merangkum C16), B14 Code Implementer (+profil B09/B10/B13/G35), C20 Debugger (+profil C21), D22 Code Reviewer, A07 User Proxy.
- **Tool-mode MVP:** A04 Explorer, C17 test runner, D23 secret/static scan, E27 Git, G37 memory/index, H41 stack profile.
- Output terstruktur: setiap agent punya tool terminal `submit_result` dengan `input_schema` = `model_json_schema()` kontrak output agent (`backend/app/agents/contracts.py`; field di AGENT_CATALOG §7). Loop berakhir saat `submit_result` valid. Teks bebas model **tidak** dianggap hasil.
- Prompt: `backend/app/agents/prompts/<agent_id>.md` (ikut paket aplikasi, Dockerfile tidak berubah; WP-3.1f2a, Keputusan Lead 3.1f #26). Ada 11 file: enam runtime ditambah profil yang di-dispatch (B09, B10, B13, G35, C21). A01 dan C16 diserap (AGENT_CATALOG §4.2): runtime menolaknya, dan keduanya tidak punya prompt. `prompt_version` = 12 hex pertama SHA-256 isi file, dicatat di `agent_runs`. Setiap prompt memuat lima aturan wajib kata per kata (`REQUIRED_RULES` di `app/agents/prompt_book.py`): konten `<untrusted_content>`/`<agent_input>` dan hasil tool = data tak tepercaya; tidak bisa memberi approval; hanya hasil tool yang menjadi bukti; hasil hanya lewat satu `submit_result`; tidak menulis secret. `PromptBook.load()` menolak start bila satu aturan hilang.

### 6.1 Tool-use loop (PRD §7.3.2)

```mermaid
sequenceDiagram
  participant O as Engine (worker, WP-3.2)
  participant R as AgentRuntime
  participant H as Heartbeat (lease)
  participant K as ProviderGate
  participant B as BudgetGuard
  participant P as LLMProvider (create_with_retry)
  participant L as UsageLedger
  participant G as ToolGateway
  participant S as Sandbox/Workspace
  O->>R: run(AgentRunRequest)
  R->>R: tolak tanpa baris: agent tak dapat dijalankan, kontrak input salah, > 60 KB, scenario di luar scripted
  R->>H: beat
  R->>K: check(project_id) → model per tier, atau ProviderBlocked
  R->>R: providers.open(), agent_runs=running + agent.run_started
  Note over R,H: heartbeat latar tiap 20 dtk sepanjang run (gagal → token berhenti → lease_lost)
  loop sampai submit_result valid / plafon iterasi / tenggat / lease hilang / cancel
    loop setiap percobaan, termasuk retry (before_attempt)
      R->>H: beat
      R->>K: check (segar)
      R->>B: check_before_attempt(used + bound(next))
      R->>P: create_message(stream → agent.delta teredaksi)
      P-->>R: content + usage
      R->>L: on_attempt (gagal → usage_unrecorded)
    end
    R->>R: usage.updated
    alt submit_result
      R->>R: validasi kontrak output (valid → succeeded, tidak valid → tool_result is_error)
    else tool_use lain, berurutan satu per satu
      R->>B: check_before_tool(used + 1)
      R->>H: beat
      R->>G: execute(ctx, name, input, tool_use_id)
      G->>G: offered+allowlist → izin → schema → scope/path → replay → quota → risk/approval
      G->>S: handler (timeout)
      S-->>G: real output
      G-->>R: tool_result (redacted, truncated) + tool_calls row + audit, atau approval_required → run berhenti
    else tanpa tool_use
      R->>R: nudge sekali "panggil submit_result", kali kedua → failed invalid_output
    end
  end
  R->>R: agent_runs selesai + agent.run_finished (budget habis: + usage.budget_exceeded, audit budget.exceeded)
  R-->>O: AgentRunResult (tanpa transisi task)
```

Realisasi WP-3.1f2a (ADR-075; Keputusan Lead 3.1f #15–#35):
- **Satu jalur panggilan model** (Keputusan Lead #17). Di `app/`, `create_with_retry` hanya dipanggil dari `AgentRuntime._call_model`, dan selalu dengan dua hook. `before_attempt` = heartbeat → gerbang provider → BudgetGuard, sebelum setiap percobaan. `on_attempt` = ledger. `provider.create_message` hanya dipanggil di `app/llm/retry.py` dan runner readiness `app/llm/readiness.py` (test AST `tests/unit/test_model_call_guard.py`). Exception dari hook menghentikan panggilan tanpa request dan tanpa baris ledger. Kegagalan ledger menjadi `UsageUnrecorded`, sehingga jawaban berbayar yang tidak tercatat tidak pernah dikembalikan (`failed usage_unrecorded`). Bound budget dan konteks ledger dibangun dari `ModelCall` yang sama (`bind_model_call`).
- **Iterasi** (Keputusan Lead #19). Satu iterasi = satu panggilan model logis beserta retry-nya. Plafon = `min(limits.max_iterations, CLAUDE_MAX_TOOL_ITERATIONS)`; `submit_result` yang tidak valid ikut dihitung; plafon habis → `failed iteration_limit`.
- **`submit_result`** (ADR-013). Runtime mencegatnya, jadi ia tidak pernah dikirim ke gateway. Ia ditawarkan terakhir, sesudah `tool_defs_for(grant)`, dengan `input_schema` = `model_json_schema()` kontrak output. Satu yang valid → `succeeded`, dan tool lain di giliran yang sama tidak dijalankan. Yang tidak valid → `tool_result is_error` berisi lokasi field dan jenis galat tanpa nilai input, dan tool lain di giliran itu tetap dijalankan. Lebih dari satu dalam satu giliran → semuanya `is_error`. Teks bebas, juga JSON yang sah, bukan hasil.
- **Nudge.** Respons tanpa `tool_use` mendapat satu pesan nudge per run; respons berikutnya tanpa `tool_use` → `failed invalid_output`.
- **Tenggat dan timeout percobaan.** `limits.timeout_seconds` = wall-clock per run; lewat → `failed timeout`, termasuk memotong percobaan yang sedang berjalan. `timeout_s` per percobaan = `min(30 + max_tokens / 40, CLAUDE_REQUEST_TIMEOUT_SECONDS, sisa tenggat)` [Menebak untuk kedua konstanta; diuji ulang di WP-INT-07].
- **Token berhenti.** Satu `CancelToken` per run diteruskan ke provider dan ke `ToolContext.cancel`. Alasan pertama yang membatalkannya menentukan akhir run: cancel pemanggil (`cancelled`), tenggat (`timeout`), atau heartbeat latar yang gagal (`lease_lost`). Token diperiksa sesudah setiap percobaan model, sesudah setiap tool, dan sebelum `iteration_limit`; `succeeded` hanya ditulis sesudah satu perpanjangan lease terakhir berhasil (review 42bcb2e M1, M2).
- **Await port dibatasi** (AG-13 LOW-2). Setiap await port runtime (heartbeat, gerbang, budget, ledger, writer, event, tool) dibatasi `asyncio.timeout` atas sisa tenggat atau interval heartbeat (tool: tenggat + `TOOL_STOP_GRACE_S` 10 dtk; `gate.reject` sesudah `auth`/404 nyata: tenggat + `REJECT_GRACE_S` 5 dtk, dengan akhir run yang sudah ditetapkan sebelumnya, WP-3.1f2b2 ruling R3). Port milik runtime yang menulis baris task memakai `lock_timeout`/`statement_timeout` di atas; tulisan gateway tidak (dibatasi tenggat + grace saja). `TimeoutError` yang bukan milik batas ini (mis. timeout koneksi di dalam port) tidak dilaporkan sebagai `timeout`, melainkan `internal_error`.
- **Tool** (syarat 3.1d2a #5). Satu per satu dan berurutan: `check_before_tool` → heartbeat → `ToolGateway.execute`. `approval_required` menghentikan run dengan tool yang menunggu di `agent_runs.output.pending_tool`; resume milik WP-3.2. Status lain kembali ke model sebagai `tool_result`.
- **Akhir run** (Keputusan Lead #15, #30). Runtime hanya mengakhiri agent run (`succeeded`, `failed` + `error_code`, `cancelled`, `budget_exceeded`, `approval_required`; API §11.2). Ia tidak mentransisi task dan tidak menulis `tasks.error_code` atau `tasks.title` (kontrak import-linter "The runtime ends agent runs; it never moves a task"). Sesudah pemeriksaan awal, setiap jalan keluar meninggalkan baris `agent_runs` yang tertutup. Pembatalan asyncio dari luar (`worker_cancelled`; `interrupted` hanya milik recovery, Keputusan Lead #35, #38) dan galat tak terduga (`internal_error`) menutup run dengan tulisan yang di-shield, lalu diteruskan ke pemanggil. Penutupan (penghentian watcher, `finish`) di-shield dan dibatasi `close_timeout_s` (5 dtk), dengan satu percobaan ulang; bila tetap gagal, `AgentRunWriter.fail` menulis akhir minimal `failed internal_error` untuk baris yang masih `running`, runtime me-log `agent_run_unfinished` dengan id run dan task, lalu menaikkan `AgentRunUnfinished` (review 42bcb2e M5). `agent_runs.error` berisi nama tipe atau id ditambah kalimat tetap, tidak pernah pesan exception. Event `usage.updated` dan `agent.delta` best-effort: kegagalannya di-log (id + tipe) dan run berlanjut; ledger sumber kebenaran. Ringkasan usage run yang ledger-nya diketahui tidak lengkap tidak pernah nol "estimated" (`partial`/`unavailable`, API §5.1). Setiap baris log runtime membawa `task_id` dan `correlation_id = agent_run:<id>`; baris sebelum baris `agent_runs` dibuat membawa `task_id` dengan `correlation_id = null`.
- **Provider per run** (Keputusan Lead #27, #28). `ProviderFactory.open()` membangun provider dari settings worker dan menutupnya (`aclose()`, kini bagian protocol `LLMProvider`) sesudah run, juga saat run gagal atau dibatalkan; kegagalan `aclose()` di-log dan tidak pernah membuang hasil run yang sudah selesai. Worker tanpa key → `failed provider_not_ready`. Skenario scripted hanya lewat `AgentRunRequest.scenario` dan hanya untuk provider scripted (ADR-015).
- **Isolasi** (Keputusan Lead #21, ADR-022). `app/agents/runtime.py` hanya bergantung pada port; import-linter melarangnya mengimpor `sqlalchemy`, `redis`, `app.models`, `app.core.db`, `app.core.events`, `app.core.audit`, factory/adaptor provider, `app.llm.readiness`, `app.llm.pricing`, dan `app.tools.gateway`. Proses `api` tidak mengimpor `app.agents.runtime` maupun `app.services.agent_runtime`.

**Kontrak pemanggil untuk setiap jalan keluar `run()` selain `AgentRunResult`** (WP-3.1f2b1, Keputusan Lead #11; ruling R5, R6) [Pasti]. Pemanggil (engine WP-3.2) memegang `AgentRunRequest.agent_run_id`. Pada jalan keluar apa pun selain `AgentRunResult` (`AgentRunUnfinished`, galat tak terduga, `CancelledError`), pemanggil tidak menulis status task dari exception. Ia membaca `read_run_outcome(session, request.agent_run_id, task_id=request.task_id, agent_id=request.agent_id)` (`app/services/agent_runtime.py`, hanya membaca; hanya baris milik id, task, dan agent itu yang dibaca, baris task atau agent lain terbaca `missing`): `finished` membawa `status` dan `error_code` baris; `paused` berarti `approval_required`, yaitu run berhenti menunggu keputusan manusia dan belum berakhir (silent L1); `running` milik recovery (pemanggil tidak menutupnya); `missing` berarti tidak ada baris yang ditulis untuk task itu. `AgentRunUnfinished` membawa `agent_run_id` dan `task_id` untuk log dan pembacaan itu. Akhir minimal `RunStore.fail(agent_run_id, task_id=…, agent_id=…, start_token=…)` hanya mengenai baris dengan id, task, agent, dan token start run itu yang masih `running` (WP-3.2c2a; baris request ganda dengan id yang sama atau baris bertoken NULL tidak), sehingga id asing tidak pernah ditutup, juga saat kedua percobaan penutupan habis waktu (ruling R6). Pengecualian: `AgentRunIdConflict` berarti id pemanggil milik run lain, atau sudah terpakai karena run-nya untuk task dan agent yang sama sudah berakhir (ruling R5). Untuk request itu tidak ada yang dijalankan atau ditulis (tidak ada panggilan model, tool, penutupan, maupun akhir minimal), sehingga `read_run_outcome` **tidak** boleh dipakai untuknya: baris itu milik run lain atau run terdahulu. Itu bug pemanggil dan dinaikkan apa adanya. Bila `CancelledError` atau galat tak terduga sudah berjalan saat konflik itu muncul di penutupan, galat asli yang dinaikkan dan konfliknya di-log `agent_run_id_conflict` dengan id run (silent M3); pada jalan keluar itu `read_run_outcome` **tidak** menggambarkan request ini, karena baris dengan id tersebut milik run lain. **Syarat pemanggil untuk WP-3.2** (AG-13 delta LOW-2) [Pasti]: setiap pemanggilan `run()` memakai `agent_run_id` baru; id tidak pernah dipakai ulang untuk retry pemanggil, redelivery job, atau request kedua. Hanya runtime sendiri yang mengulang `start` dengan id yang sama, dan hanya sesudah ack-nya hilang (`retry=True`, ruling R10).

**Realisasi WP-3.2c2c2: runtime masuk lewat langkah, bukan lewat port engine** (spec WP-3.2 §16.6.5 B–C, N58; Keputusan Lead #91, #93–#96, #99) [Pasti]. Diagram di atas menyebut `Engine` sebagai pemanggil `run()`; yang memanggilnya di kode adalah adapter langkah:
- **Perakitan per delivery.** `build_orchestrator` (`app/services/orchestrator.py`) membangun `build_agent_runtime(...)` hanya bila ada ≥ 1 `AgentStep` (produksi: `AGENT_STEPS` kosong sampai 3.2d, N27), dengan `worker_id` yang sama dengan `WorkflowPorts.worker_id`, yaitu owner lease delivery (`delivery_owner()`). Jadi heartbeat runtime memperpanjang lease milik claim engine, dan pencabutan owner oleh engine (§5.3, N53) menghentikan keduanya (syarat AG-13 C2). Satu runtime per delivery karena `LeaseHeartbeat` memegang owner. `execute_task` memuat registry dan tarif (`worker_registry()`, `worker_pricing()`) sebelum koneksi dan claim.
- **Adapter.** `app/services/agent_step.py::AgentStep(agent_id, build_input, on_success)` diikat ke engine oleh `bind_agent_steps` menjadi `Step` biasa. Satu panggilan langkah: cek baris `agent_profiles` (tidak ada → `StepAbandoned("agent_profile_missing")`, N56), `build_input`, id run baru per panggilan (N59), `runtime.run(...)`. `CancelledError`, `LeaseLost`, dan `AgentRunIdConflict` diteruskan tanpa membaca baris; galat pemanggil sebelum baris menjadi `agent_unavailable`/`agent_input_invalid`; jalan keluar lain lewat `read_run_outcome` (urutan tangkap N57). Adapter tidak menulis status task; ia mengembalikan `StepResult` atau melempar `StepAbandoned`/`LeaseLost`, dan engine yang menulis.
- **Pemetaan.** `app/workflow/run_outcomes.py` memetakan akhir run (hasil atau baris) ke satu verdict; tanpa IO dan tanpa log. Tabelnya ada di API_CONTRACTS §5 (WP-3.2c2c2) dan spec §16.6.5 A. Himpunan `tasks.error_code` tertutup 19 kode (DATA_MODEL).
- **Layer.** `app.workflow.run_outcomes` hanya mengimpor `app.workflow.engine` dan `app.workflow.lease`. `app.services.agent_step` masuk kontrak "The runtime ends agent runs; it never moves a task", dan dua kontrak baru melarangnya (dan paket langkah 3.2d, `app.services.steps`) menjangkau `project_tasks`/`tool_r3`/`workflow.recovery` (tidak langsung juga) serta mengimpor `workflow.states`/`workflow.lease` secara langsung (`TaskStatus` dan `LeaseLost` diekspor ulang engine). `app.services.orchestrator` dan `app.services.agent_step` tidak boleh dijangkau proses api. Total 12 kontrak import-linter.
- **Akhir delivery (N54).** Sebelum `engine.dispose()` dan penutupan Redis, `execute_task` menunggu task asyncio yang lahir di delivery itu (mis. penutupan run oleh runtime: dua tulisan dan satu `fail`, masing-masing dibatasi `CLOSE_TIMEOUT_S`) paling lama `RUNTIME_DRAIN_S` = 3 × `CLOSE_TIMEOUT_S` = 15 dtk. Yang tersisa di-log `delivery_tasks_abandoned` (hanya jumlah) dan recovery run menutup baris yang masih `running`.

Retry LLM: `rate_limited/overloaded/transient/timeout` → exponential backoff + jitter (maks 4, hormati `retry-after`). `refusal/bad_request/auth/malformed` → tidak di-retry, agent_run `failed` (`provider_auth` untuk `auth`; `model_error` untuk jenis lain dan untuk jenis retryable yang retry-nya habis, WP-3.1f2a). Tool side effect **tidak** diulang tanpa idempotency (`tool_calls.idempotency_key = sha256(agent_run_id|tool_use_id)`).

## 7. Workspace & Git (M03/M04/M05/M15)

```
WORKSPACE_ROOT/
  <project_id>/
    repo/                 # git repo utama (default branch), working tree user
    tasks/<task_id>/      # git worktree, branch kk/task-<shortid>, satu-satunya tempat agent menulis
    artifacts/<task_id>/  # patch, log, junit, screenshot, laporan (metadata di tabel artifacts)
    uploads/              # arsip import sementara (dihapus setelah ekstraksi)
```

- **Review-first mode (default):** agent hanya menulis ke worktree task. User melihat diff (`git diff <base>...kk/task-x`) dan memutuskan apply. Edit manual user di IDE menulis ke `repo/` (main) lewat `PUT /files` dengan `expected_sha256` (version check, R-07).
- Safe path (`workspace/paths.py`): normalisasi, tolak absolut/`..`/NUL, `resolve(strict=False)` harus `is_relative_to(root)`, tolak symlink yang keluar root, denylist tulis: `.git/**`, `.env*`, `*.env` (ADR-071), `.kk/` untuk agent (keluaran sandbox, WP-3.1d2b), `*.pem`, `*.key`, `id_rsa*`, `.agentignore` patterns; denylist kirim-ke-LLM: + `node_modules/`, `dist/`, `build/`, `.venv/`, binary, file > 256 KB.
- Archive import (`workspace/archive.py`): zip/tar.gz; batas ukuran arsip (200 MB), total ekstraksi (1 GB), jumlah file (50k), rasio kompresi (> 100 → tolak), tolak symlink/hardlink/device/path traversal, tidak menimpa file existing.
- Git CLI dipanggil dengan argumen list (tanpa shell), env bersih: `GIT_TERMINAL_PROMPT=0`, `GIT_CONFIG_NOSYSTEM=1`, `-c core.hooksPath=/dev/null`, `-c protocol.allow=never -c protocol.https.allow=always`. Push/merge remote/force-push = R3/R4 (P2).

## 8. Sandbox (M10/M11) — detail di `SECURITY_MODEL.md §4`

- Worker meminta `POST /v1/runs` ke sandbox-manager dengan `profile_id` (mis. `python.pytest`), bukan perintah bebas. Profil (argv, image, timeout default, network) didefinisikan di `sandbox-images/sandbox-profiles.yaml`, dibaca **read-only** oleh sandbox-manager dan backend.
- Container: `user=10001:10001`, `cap_drop=[ALL]`, `security_opt=[no-new-privileges]`, `read_only=True`, `tmpfs=/tmp,/home/sandbox`, `network_mode=none` (default), `pids_limit`, `mem_limit`, `nano_cpus`, `ulimits nofile`, mount **hanya** `WORKSPACE_ROOT/<project>/tasks/<task>` → `/workspace`, label `kk.task_id`/`kk.run_id`, runtime `runsc` bila `SANDBOX_RUNTIME=runsc`.
- `target: main` (menjalankan test di repo utama user) selalu `read_only=true`: workspace di-mount read-only dan `/workspace/.kk` berupa tmpfs; artefak dibaca lewat Docker archive API sebelum container dihapus. Hanya worktree task yang di-mount read-write (ADR-033).
- Disk: pertumbuhan workspace per run diukur sebelum/sesudah; melebihi `SANDBOX_MAX_WORKSPACE_GROWTH_MB` → run `error` (`DISK_LIMIT`) dan task diberi tahu. Production: kuota XFS project per direktori project (RUNBOOK).
- Output dibatasi `SANDBOX_MAX_OUTPUT_BYTES` (1 MB); timeout → kill; container dihapus setelah log/artefak (`/workspace/.kk/junit.xml`, `coverage.xml`) dibaca.
- Driver: `docker` (produksi) dan `fake` (unit test). Tidak ada driver yang mengeksekusi kode di host.

## 9. Event streaming (PRD §7.2, AC-05)

- `task_events(task_id, seq, type, payload, created_at)`; `seq` monotonic per task dari `UPDATE tasks SET event_seq = event_seq + 1 RETURNING event_seq` dalam transaksi yang sama.
- Setelah commit → publish ke Redis channel `kk:task:{id}`. Event `ephemeral` (`agent.delta`, `test.output`) hanya dipublish (tanpa seq), tidak disimpan.
- Rollback (hook sesi di `app/core/events.py`) membuang dari antrean publish persis apa yang di-rollback database: rollback penuh membuang semua event yang belum di-commit; savepoint yang di-rollback, termasuk karena flush gagal di dalamnya (subtransaction SQLAlchemy yang batasnya savepoint itu), hanya membuang event yang di-queue sejak savepoint itu dimulai. Event sebelum savepoint tetap dipublish sesudah commit (WP-3.1f2b1 G3) [Pasti, `tests/integration/test_task_events.py`].
- SSE `GET /api/v1/tasks/{id}/events` mendukung header `Last-Event-ID` (menang) / query `after_seq`. Urutan (WP-3.2b, kontrak API §5.1): listener didaftarkan di hub **sebelum** replay dari DB (halaman 500, sesi pendek, tidak ada sesi DB selama stream hidup) → pesan live disaring per `seq` (dibuang, dikirim, atau memicu isi celah) → heartbeat `: ping` tiap 15 dtk. UI selalu dapat memulihkan status dari `GET /tasks/{id}` + replay.
- **Hub per proses** (`TaskEventHub`, `app/services/task_events.py`): satu koneksi pubsub `psubscribe kk:task:*` per proses api (klien Redis sendiri tanpa `socket_timeout`), dimulai di lifespan, menyebar ke antrean per stream (1000 pesan). Pesan diperiksa bentuk dan kanalnya lalu dibangun ulang dari lima field (`task_id, seq, type, ts, payload`); yang rusak dibuang dan di-log, pembacanya tidak pernah mati (berhenti di luar `stop()` di-log `task_event_hub_stopped`). Antrean penuh (di-log sekali per episode) atau koneksi putus menandai stream tertinggal, lalu stream membaca ulang dari DB; Redis putus menyambung ulang dengan backoff. Redis hanya kanal live, DB adalah catatan: pesan live ber-`seq` yang tidak dapat dikirim apa adanya memicu pembacaan DB, dan type cadangan (`stream.end`, `event.invalid`) tidak pernah dikirim ke klien (ditolak oleh stream). Asumsi kepercayaan (SECURITY_MODEL §8): penerbit yang punya akses Redis dapat menyisipkan event ephemeral dan mengganti event persisten di `seq = cursor + 1` pada stream yang sedang hidup; Redis internal dan berpassword, dan riwayat/replay selalu dari DB.
- **Gap-fill per ping:** tiap ping satu query atas `tasks.status`/`event_seq`; `event_seq` di atas cursor diisi dari DB. Ini menutup penulis yang commit tanpa publish (`tool_r3._move`, `cancel_open_tasks`) dan Redis yang mati. Ephemeral (`agent.delta`, `test.output`) yang terbuang tidak dipulihkan.
- **Akhir dan umur:** task `completed`/`failed`/`cancelled`/`rejected` dengan semua event terkirim → frame `stream.end` lalu tutup (task hilang: `status` null). Keputusan itu hanya diambil dari pembacaan baris task yang segar pada putaran yang sama; `task.status_changed` yang terkirim memicu pembacaan itu segera, jadi transisi akhir tidak menunggu ping dan task yang dibuka lagi tidak mendapat `stream.end` basi. Koneksi paling lama 55 menit (di bawah `read_timeout` Caddy 1 jam), umurnya diacak hanya ke bawah (49,5–55 menit, ruling R7), tanpa `stream.end`; klien menyambung ulang. Respons (`TaskEventResponse`, `app/api/routes/tasks.py`) dibatasi umur efektif + 30 dtk, dan `finally`-nya melepas slot serta menutup generator (listener hub keluar) pada setiap jalur: selesai, gagal, klien pergi sebelum/saat body, atau klien berhenti membaca. Tiap 60 dtk sesi dan `task:read` dicek ulang **tanpa menyentuh sesi** (`resolve_session(touch=False)`), jadi stream atau reconnect-nya tidak memperpanjang sesi idle; gagal → tutup tanpa `stream.end`.
- **Batas:** 8 stream per user dan 256 per proses (429 `too_many_streams`, `Retry-After: 5`), dihitung di memori proses. Itu benar untuk satu proses uvicorn (tier S); tier yang lebih tinggi (banyak proses api) memindahkan penghitung ke Redis.

## 10. Approval (PRD §10.4, AC-13)

- `approvals.payload_hash = sha256(canonical_json({action_type, target, payload}))`. Approval bersifat **satu kali**: `consume()` atomik `UPDATE … SET status='consumed' WHERE id=:id AND status='approved' AND payload_hash=:h AND (expires_at IS NULL OR expires_at > now())`.
- Dibuat hanya oleh kode server: `ToolGateway` (R3), orchestrator (`apply_changes`, `budget_increase`), dan service untuk aksi user berisiko (`project_delete`, `deploy_*`) — **tidak pernah** dari output LLM. Diputuskan hanya via `POST /approvals/{id}/decision` oleh user dengan izin sesuai `action_type` (API_CONTRACTS §11.1) + CSRF. Teks agent yang "menyetujui" tidak memiliki efek apa pun.

## 11. Observability (M19)

- `structlog` JSON ke stdout; processor redaksi (`core/redaction.py`) menghapus API key (`sk-ant-…`), `Authorization`, cookie, pola secret umum, isi `.env`.
- Context vars: `request_id`, `correlation_id` (= task_id untuk kerja task), `user_id`, `agent_run_id` otomatis masuk setiap log.
- `audit_events` append-only (trigger DB menolak UPDATE/DELETE). `/metrics` Prometheus (P1). OpenTelemetry aktif bila `OTEL_EXPORTER_OTLP_ENDPOINT` di-set.

## 12. Deployment topology (PRD §7.5) — detail `infra/` dan `docs/RUNBOOK.md`

Docker Compose di Ubuntu Server LTS. Networks: `public` (caddy), `app` (internal), `exec` (internal), `sandbox-none` (per run). Volumes: `pgdata`, `redisdata`, `/srv/kodekantor/workspaces` (bind, path identik host↔container agar bind mount sandbox valid), `caddy_data`. Health checks semua service; `restart: unless-stopped`; backup harian `pg_dump` + tar workspace metadata; restore drill di runbook.

## 13. Scale-out path (PRD §7.7)

1. Pindahkan `worker` + `sandbox-manager` + Docker ke node "executor"; workspace via NFS/volume replikasi atau object storage + sync per task.
2. Ganti driver sandbox ke microVM (Firecracker/Kata) untuk multi-tenant publik.
3. Tambah vector index hanya bila metrik context selection gagal mencapai target.
4. Provider kedua hanya lewat ADR + contract test `tests/contract/test_llm_provider.py`.

## 14. Arah v2, v2.1 & v2.2 (rancangan, belum diimplementasikan)

- **v2 — tiga portal satu core:** `PLATFORM_EXPANSION.md` §9b, `IMPLEMENTATION_DESIGN_V2.md`, ADR-036..056 (worker per antrean & secret per role: ADR-053; `api` tetap tanpa akses outbound).
- **v2.1 — SDLC end-to-end, Developer Workspace v2, tier S/M/L:** `SDLC_SCALE_DESIGN.md`, `IMPLEMENTATION_DESIGN_V2.md` §13, ADR-057..062. Perubahan terhadap dokumen ini: pengecualian WebSocket hanya untuk terminal user (ADR-059, §5 streaming tetap SSE); transisi take-over `→ interrupted (user_takeover)` dan `interrupted → queued` validasi-saja (ADR-058, §5.1); jalur scale-out §13 diformalkan sebagai tier M/L (ADR-060).
- **v2.2 — polyglot language packs, lingkungan integrasi multi-service, monitoring biaya & token realtime:** `POLYGLOT_INTEGRATION_DESIGN.md` (§7 KONTRAK v2.2), `IMPLEMENTATION_DESIGN_V2.md` §14, ADR-063..068 (*Proposed*, `DECISIONS.md`; amandemen K21). Perubahan terhadap dokumen ini: (1) **language pack** = data berversi (image toolchain dipin digest, deteksi stack, profil tetap, registry dependensi, template, petunjuk & eval agent; L1/L2) — `sandbox-profiles.yaml` tetap satu daftar tetap, dibangkitkan dari manifest pack; satu-satunya egress sandbox tetap `*.deps_install`, kini lewat `dep-proxy` per ekosistem (ADR-064 memperluas ADR-007, §8); (2) **sandbox lingkungan integrasi**: sandbox-manager node executor (tier M/L saja) menjalankan beberapa container (service + DB + broker) dari spec deklaratif yang divalidasi ganda di satu network Docker `internal` per env tanpa egress, dengan kuota & TTL dan teardown otomatis (ADR-065 memperluas ADR-009 dari profil tetap menjadi template env tetap; izin `NETWORKS` socket proxy hanya di node env); tier S = mode kontrak + mock; (3) **stream usage**: provider meneruskan `usage` `message_start`/`message_delta` (kumulatif) → satu `usage_records` + satu `usage_events` per panggilan → Redis pub/sub → SSE `GET /usage/live` (§9 tetap SSE, tanpa WebSocket baru), rollup per menit, alert budget, dan rekonsiliasi opsional Usage & Cost Admin API hanya dari `worker-integrations` (ADR-067, pola ADR-053; §11 observability diperluas). Monolith tetap: service/DB/broker di env adalah beban kerja project user di sandbox, bukan komponen KodeKantor (ADR-036/049).
