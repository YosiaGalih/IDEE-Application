# KodeKantor — Implementation Tracker

> Snapshot: **21 Oktober 2026**, commit `wave 2 snapshot`. Sumber kebenaran pembagian kerja: `2026-10-21-kodekantor-wbs-agentic.xlsx` (sheet *WBS*). Tracker ini merangkum statusnya per modul dan per acceptance criterion.
>
> **Status program:** rancangan (Phase 0) **selesai disusun dan direview independen** (21 Okt 2026); **penguncian formal menunggu gate G0** (keputusan PO atas 9 ADR *Proposed* dan FR turunan). Implementasi Wave 1–2 sempat berjalan, lalu **dihentikan atas instruksi Product Owner** ("jalankan rancangannya saja, jangan sampai implementasi"). Kode yang sudah ada disimpan sebagai *snapshot* dan **belum diintegrasikan end-to-end**. Tidak ada klaim "MVP selesai".

## Legenda

| Simbol | Arti |
|---|---|
| ✅ | Selesai dan terverifikasi (perintah dijalankan, output dikutip) |
| 🟢 | Kode snapshot ada + test unit/integrasi lulus; **belum** E2E/integrasi penuh |
| 🟡 | Sebagian (ada gap tercatat) |
| ⬜ | Belum dimulai |
| 🔒 | Wajib sign-off Security Reviewer |

## 1. Bukti eksekusi snapshot (dijalankan Lead, 21 Okt 2026)

| Suite | Perintah | Hasil aktual |
|---|---|---|
| Backend (semua) | `cd backend && uv run pytest -q` | **1314 passed, 2 failed** (151 dtk). Gagal: `test_config::test_every_documented_variable_is_a_setting` (CONFIGURATION.md kini memuat variabel infra/`TASK_MAX_ITERATIONS` yang belum ada di `Settings`) dan `test_core_worker_cli::test_celery_configuration` (ekspektasi lama daftar `imports` Celery). Keduanya ketidaksesuaian test↔dokumen, bukan bug runtime; perbaikannya masuk WP-INT-01. |
| Backend lint/type | `ruff check .` · `pyright` · `lint-imports` | All checks passed · 0 errors · 3 contracts kept (catatan: ADR-022 — dua bypass `importlib` belum terdeteksi linter) |
| Sandbox manager | `cd sandbox_manager && uv run pytest tests/unit -q` | **207 passed** |
| Sandbox Docker nyata | `cd sandbox_manager && uv run pytest tests/integration -m docker -q` | **23 passed in 19.32s** dijalankan ulang oleh Lead (raw socket); 0 container `kk.managed` tersisa. Varian via socket-proxy: 23 passed (laporan agent). Sign-off Security Reviewer (AG-13) 🔒 **belum**; bukti: uid 10001, CapEff 0, rootfs EROFS, network unreachable, pids & OOM limit, timeout, `.git` tersembunyi |
| Frontend | `cd frontend && npx vitest --run` | **29 files, 259 tests passed** |
| Registry agent | `python3 scripts/validate_registry.py` | OK: 42 agents; llm 6 / profile 7 / tool 7 / planned 22 |
| Integrasi E2E (Playwright) | – | ⬜ **belum dijalankan** (dihentikan sebelum Wave 3) |
| Claude API readiness gate | `python -m app.cli claude-smoke` | ⬜ **belum** — tidak ada API key di lingkungan build; hanya diuji dengan mock |

## 2. Status per modul

| Modul | FR | Prio | Desain | Kode snapshot | Integrasi/E2E | Gap & WP lanjutan |
|---|---|---|---|---|---|---|
| M01 Auth & User Access | FR-001–006 | P0 | ✅ | 🟢 login/logout/sesi/CSRF/lockout/rate-limit/reset, RBAC | ⬜ | SSO = fase lanjut |
| M02 Dashboard | FR-007–011 | P0 | ✅ | 🟢 API + UI | ⬜ | – |
| M03 Project Management | FR-012–018 | P0 | ✅ | 🟢 blank/template/git_https/arsip aman, archive, delete via approval | ⬜ | delete belum membatalkan task aktif (WP-INT-04) |
| M04 Repository & Context | FR-019–025 | P0 | ✅ | 🟢 tree, search text/symbol, index, stack detect | ⬜ | – |
| M05 Browser IDE | FR-026–032 | P0 | ✅ | 🟢 explorer, Monaco lokal, save + version conflict, patch | ⬜ | Monaco nyata hanya terverifikasi via build; uji browser di E2E |
| M06 AI Chat Workspace | FR-033–040 | P0 | ✅ | 🟢 conversation → task, streaming delta, cancel | ⬜ | – |
| M07 Agent Registry | FR-041–047 | P0/P1 | ✅ | 🟢 registry 42 profil, sync, katalog UI | ⬜ | admin enable/disable UI P1 |
| M08 Orchestrator & Workflow | FR-048–058 | P0 | ✅ | 🟡 pipeline S1–S10, lease, checkpoint, recovery, cancel | ⬜ | ADR-021 (3 transisi), ADR-022 (ports), ADR-024 (handler commit) → WP-INT-02/03 |
| M09 Tool Gateway & Policy | FR-059–067 | P0 🔒 | ✅ | 🟢 allowlist, schema, permission, R3 approval, idempotensi, redaksi | ⬜ | ADR-023 encoding nama tool sudah; ADR-030 redaksi huruf kecil → WP-INT-05 |
| M10 Sandbox & Runtime | FR-068–076 | P0 🔒 | ✅ | 🟢 terbukti di Docker nyata (dijalankan ulang Lead); sign-off 🔒 belum | ⬜ (via stack penuh) | gVisor belum diuji; TOCTOU bind mount tercatat |
| M11 Terminal & Command Runner | FR-077–083 | P0 | ✅ | 🟢 profil tetap, viewer read-only (tanpa shell) | ⬜ | – |
| M12 Testing & Debugging | FR-084–094 | P0/P1 | ✅ | 🟡 runner + junit/coverage + debug loop | ⬜ | E2E browser QA (C19) = P1, belum |
| M13 Diff & Code Review | FR-095–102 | P0 | ✅ | 🟢 diff terstruktur, findings, apply/reject | ⬜ | field `author` finding (API §11 #4) |
| M14 User Proxy Acceptance | FR-103–112 | P0 | ✅ | 🟢 verifikasi evidence backend, gate, remediasi; skenario `calc`, `calc-debug`, `calc-gap` lulus di level service | ⬜ (UI E2E) | – |
| M15 Git & Remote | FR-113–120 | P0 lokal / P2 | ✅ | 🟡 git lokal + hardening config | ⬜ | push/PR remote = P2 |
| M16 Documentation & Knowledge | FR-121–127 | P1 | ✅ | 🟡 ADR/decision CRUD, freshness, docs generate | ⬜ | FR-127 (cari riwayat percakapan/task) belum |
| M17 Provider & Model Settings | FR-128–135 | P0 | ✅ | 🟡 adapter Claude (streaming, retry, cache), pricing, budget, usage | ⬜ | readiness gate dengan API key nyata (WP-INT-07, butuh Operator) |
| M18 Deployment & Environments | FR-136–143 | P2 | ✅ | 🟡 preflight + staging (build+smoke di sandbox) | ⬜ | routing preview (ADR-008), production gated |
| M19 Observability & Audit | FR-144–151 | P0/P1 | ✅ | 🟡 log JSON + redaksi, audit append-only, `/metrics` | ⬜ | dashboard P1 |
| M20 Admin & Governance | FR-152–159 | P1 | ✅ | 🟢 users/roles/reset token, policies, kill switch provider | ⬜ | – |

## 3. Status acceptance criteria (PRD §12.1)

"Test ada" = test otomatis tersedia di snapshot dan suite-nya lulus (lihat §1); belum berarti AC terpenuhi karena **bukti E2E di CI dan staging (PRD §13.1) belum ada**.

| AC | Kriteria (ringkas) | Desain | Test ada (snapshot) | E2E/CI | Status AC |
|---|---|---|---|---|---|
| AC-01 | Login/logout; isolasi project antar user | ✅ | ✅ auth + cross-project (semua route family) | ⬜ | 🟢 |
| AC-02 | Project blank/template + import arsip aman | ✅ | ✅ template, zip-slip, bomb, symlink | ⬜ | 🟢 |
| AC-03 | IDE baca/cari/tab/edit via workspace API | ✅ | ✅ API + unit UI | ⬜ | 🟢 |
| AC-04 | Prompt → task dengan requirement, plan, status, ID | ✅ | ✅ workflow integration | ⬜ | 🟢 |
| AC-05 | Stream progres; reconnect ambil event hilang | ✅ | ✅ SSE replay `Last-Event-ID` | ⬜ | 🟢 |
| AC-06 | Agent hanya memanggil tool yang diizinkan | ✅ | ✅ gateway policy & denied calls | ⬜ | 🟢 |
| AC-07 | Kode jalan di sandbox dengan limit | ✅ | ✅ Docker nyata (dijalankan ulang Lead) | ⬜ | 🟢 (komponen; menunggu sign-off 🔒) |
| AC-08 | Runner menyimpan exit code/log/status/durasi/artefak | ✅ | ✅ | ⬜ | 🟢 |
| AC-09 | Diff file/hunk; user dapat menolak patch | ✅ | ✅ | ⬜ | 🟢 |
| AC-10 | Code review findings + evidence; reviewer read-only | ✅ | ✅ | ⬜ | 🟢 |
| AC-11 | User Proxy status per kriteria + link evidence | ✅ | ✅ termasuk downgrade tanpa bukti | ⬜ | 🟢 |
| AC-12 | Requirement wajib gagal tidak bisa diterima tanpa waiver | ✅ | ✅ gate matrix | ⬜ | 🟢 |
| AC-13 | R3 butuh approval valid; payload berubah → batal | ✅ | ✅ | ⬜ | 🟢 |
| AC-14 | Task dapat dibatalkan; sandbox dihentikan | ✅ (ADR-006) | ✅ | ⬜ | 🟢 |
| AC-15 | Secret tidak muncul di frontend/log/artefak | ✅ | 🟡 ada gap pola huruf kecil (ADR-030) | ⬜ | 🟡 |
| AC-16 | Laporan token/biaya aktual atau "unavailable" | ✅ (ADR-025) | ✅ | ⬜ | 🟢 |
| AC-17 | Restart backend tidak menghilangkan task running | ✅ | ✅ recovery + resume dari checkpoint | ⬜ | 🟢 |
| AC-18 | Perbaikan gap + revalidasi terbatas | ✅ (ADR-027) | ✅ skenario `calc-gap` | ⬜ | 🟢 |
| AC-19 | Semua perubahan punya referensi task + audit | ✅ | 🟡 sebagian (audit trace test end-to-end belum) | ⬜ | 🟡 |
| AC-20 | MVP jalan dari prosedur deployment terdokumentasi | ✅ | 🟡 compose tervalidasi; clean-install smoke belum diulang setelah Wave 2 | ⬜ | 🟡 |

## 4. Pekerjaan berikutnya (bila Product Owner membuka kembali implementasi)

Urutan dan pemilik ada di sheet *WBS* (Wave 3 → Phase 7). Ringkasnya:

1. **WP-INT-01..06** (Wave 3 — Integration): implementasi ADR-021..030, bootstrap handler approval di API, perbaiki 2 test yang tidak sinkron, stack penuh `make up` dengan scripted provider.
2. **WP-E2E-01..03**: Playwright happy path (login → project → prompt → patch → test → diff → User Proxy → approve) dan skenario remediasi AC-18; clean-install smoke AC-20.
3. **WP-SEC-01**: review keamanan independen + sign-off 🔒 (M09, M10, approvals, redaksi).
4. **WP-INT-07** (butuh Operator manusia): readiness gate Claude API dengan API key dan model ID nyata.
5. **Phase 6–8**: kelengkapan P1, staging di VPS, rollout specialist bertahap.

## 5. Keputusan yang masih menunggu Product Owner

- Review dan persetujuan `FR_CATALOG.md` (159 FR turunan, ADR-020).
- Konfirmasi 9 ADR berstatus *Proposed* (ADR-002, 003, 004, 005, 007, 008, 010, 011, 020) sebelum production.
- Apakah snapshot kode dipakai sebagai basis implementasi lanjutan atau dibuang (tidak dihapus tanpa konfirmasi).

## 6. Lampiran B PRD — checklist review sebelum implementasi

| # | Item Lampiran B | Status rancangan | Bukti / keputusan tertunda |
|---|---|---|---|
| 1 | Owner/identity model disepakati & RBAC dasar | 🟡 didesain (ADR-002 *Proposed*, API §2, ADR-034) | Keputusan PO di G0 |
| 2 | Claude Platform API, model ID, budget per task, secret storage diuji | 🟡 didesain (ADR-004, ADR-032) | Readiness gate dengan key nyata belum (WP-INT-07) |
| 3 | Sandbox model & batas network/resource disepakati | ✅ didesain & terbukti komponen (ADR-007/009/026/033) | Sign-off 🔒 AG-13; ADR-007 *Proposed* |
| 4 | Task statuses, retries, cancellation, checkpoint, event stream disetujui | ✅ didesain (ARCH §5, ADR-006/021/031) | Persetujuan PO di G0 |
| 5 | Kontrak User Proxy & schema evidence dikunci | ✅ (USER_PROXY_ACCEPTANCE, contracts.py, ADR-027) | – |
| 6 | Modul P0, AC, environment test, release gate disetujui | 🟡 (FR_CATALOG turunan, TEST_STRATEGY, Gates) | Review FR oleh PO (ADR-020) |
| 7 | Ukuran VPS awal & batas concurrency | 🟡 (ADR-010 *Proposed*) | Keputusan PO/Operator |
| 8 | PRD disalin ke repo sebagai source of truth | ✅ `docs/PRD.md` | – |

## 7. Hasil review desain independen (21 Okt 2026)

Reviewer independen menemukan 11 isu (4 High, 6 Medium, 1 Low). Semua ditindaklanjuti di dokumen: siklus dependensi WBS & gate G2/G5/G6 (WBS), G3 setelah staging (WBS), klaim status diturunkan (WBS & tracker), keanggotaan network `exec` (ARCH §2, API §10, SECURITY_MODEL), DATA_MODEL selaras ADR-025, matriks approval (API §11.1, ADR-034), izin RBAC (API §2), FR P0 tanpa desain (ADR-031, 032, 035), kontrol sandbox (ADR-033), penyelarasan ID ROADMAP↔WBS, dan label estimasi.

## 8. Pembaruan 21 Okt 2026 (sesi lanjutan)

- **Perbaikan approval (bagian WP-INT-03):** handler approval kini didaftarkan di proses API (`backend/app/main.py`, commit `91e8e7d`); test baru `tests/unit/test_main_approval_handlers.py`. Suite backend: **1316 passed, 2 failed** (2 kegagalan lama sinkronisasi dokumen).
- **Eksekusi nyata (WP-INT-06 sebagian):** stack dev tanpa compose (API + worker + sandbox-manager Docker) menjalankan skenario `calc`, `calc-debug`, `calc-gap` sampai `completed` termasuk merge ke `main`.
- **Live demo:** artifact *KodeKantor Replay* memutar ulang rekaman nyata tersebut (WP-DEMO-01).
- **Perluasan platform (Proposed):** `docs/PLATFORM_EXPANSION.md`, ADR-036..045, modul M21–M24, fase P9–P12, kriteria AX-01..AX-09. Belum ada implementasi; dimulai setelah gate G3.

## 9. Paket dokumen v2 (21 Okt 2026) — rancangan, belum ada implementasi

- **Agent v2:** `agents/registry.v2.yaml` (schema 2, 53 entri: 41 specialist + ORCH + 11 agent baru I42–I47, J48, K49–K51, S52; E29 dipromosikan). `agents/registry.yaml` sengaja tetap schema 1 (42 entri) karena loader backend snapshot hanya menerima schema 1 — saat v2 dicoba dimuat, 14 test backend gagal. Migrasi loader = WP-9.0. Bukti: `python3 scripts/validate_registry.py` → `OK: 53 agents … schema_version 2`; `python3 scripts/validate_registry.py agents/registry.yaml` → `OK: 42 agents` (didelegasikan ke `validate_registry_v1.py`); `pytest scripts/test_validate_registry.py scripts/test_validate_registry_v1.py` → `65 passed`; `pytest tests/unit -k "registry or agent"` (backend) → `52 passed`.
- **Spesifikasi sistem:** `docs/SYSTEM_SPEC.md` (SRS v2), `docs/FR_CATALOG.md` §7 (FR-160..FR-220).
- **Desain implementasi:** `docs/IMPLEMENTATION_DESIGN_V2.md`; kontrak `API_CONTRACTS.md` §12, `DATA_MODEL.md` Ekstensi v2 (migrasi 0002–0006), `TOOL_CATALOG.md` v2, `CONFIGURATION.md` v2; usulan U-01..U-07 dicatat sebagai **ADR-050..056 (Proposed)**.
- **PRD v2.0:** `docs/PRD_v2.md` (+ Word/PDF di outputs) dengan bab Tech Stack v2 dan Desain Mockup; mockup hi-fi di `docs/mockups/` (25 layar + 5 gambar gabungan; layar non-IDE = prototipe data contoh).
- **Rekonsiliasi konflik:** sisa pgvector dihapus (ADR-046); private key GitHub App hanya di `worker-integrations` (ADR-053) di PE, CONFIGURATION, FR-195, registry, WBS; M24 = P0 perluasan; AX-10/AX-11, WP-9.0, WP-0.13 masuk WBS (86 WP, dependensi tanpa siklus); syarat push-PR = task `completed` (API §12); 23 diagram mermaid lolos render.
- **Review konsistensi independen:** 24 temuan (2 High, 9 Medium, 13 Low) — semua High dan Medium ditindaklanjuti; Low ditindaklanjuti kecuali yang dicatat di bawah.
- **Temuan yang sengaja belum diubah:** `infra/compose.yml` `docker-socket-proxy` masih `INFO: 1`, padahal ADR-026 menetapkan `INFO=0` — file infra, tidak diubah karena PO meminta tanpa implementasi; masuk WP keamanan (AG-06/AG-13).
- **Keputusan PO terbuka:** PRD v2 §15.3 (13 butir) dan `SYSTEM_SPEC.md` §11.3–11.4.

## 10. Paket v2.1 (22 Okt 2026) — SDLC end-to-end, Developer Workspace v2, tier S/M/L — rancangan, 0 kode produk

- **Permintaan PO:** Portal IDE untuk SDLC end-to-end dari project kecil sampai mega project enterprise, dan dapat dipakai PO untuk mengedit kode sendiri. Keputusan PO: tier S/M/L bertahap (pilot tetap 1 VPS), demo menjalankan test hasil editan via Pyodide, PRD v2.1 file baru.
- **Kontrak:** `docs/SDLC_SCALE_DESIGN.md` (KONTRAK v2.1 + amandemen K13): modul M25–M27, FR-221..FR-258 (38), UC-21..24, NFR-23..27, AX-12..18, T19–T23, ADR-057..062 (*Proposed*, belum diputuskan PO), fase P13–P14, gate G13–G14. Tidak ada agent baru; 21 agent `planned` dijadwalkan aktif di P13 (8) dan P14 (13) per G8.
- **Dokumen tersinkron:** FR_CATALOG §8, SYSTEM_SPEC §12, IMPLEMENTATION_DESIGN_V2 §13, API_CONTRACTS §13, DATA_MODEL V2.9–V2.10, SECURITY_MODEL T19–T23, CONFIGURATION v2.1, AGENT_CATALOG §13, TOOL_CATALOG v2.1, ARCHITECTURE §14, WBS (112 WP, G0–G14, W0–W12), PRD v2.1 (`docs/PRD_v2.1.md` + Word/PDF).
- **Demo (WP-DEMO-03):** artifact *KodeKantor Replay* versi 3–4: Editor kode atas file project hasil rekaman (rekonstruksi patch commit, sha256 cocok 3/3; 7 file template dari repo rekaman pada commit yang sama), konflik 409 3-way (simulasi), test hasil editan dijalankan **di browser via Pyodide 0.26.4** — tanpa editan 11/11 lulus dan cocok dengan run nyata `b8a1fe83`; editan `a + b` → FAILED `assert 7 == 12`; fallback ke rekaman bila Pyodide gagal dimuat. Papan SDLC 8 fase dari bukti nyata; halaman tier S/M/L berlabel rancangan. Pyodide **bukan** sandbox KodeKantor.
- **Review independen v2.1:** 17 temuan (2 High, 6 Medium, 9 Low) — semua ditindaklanjuti (take-over tanpa `continue_agent`, aktivasi B08/B11/B12/B15, migrasi 0008 di WP-13.0, AX-17 OIDC di G13, pemisahan WP-13.5/WP-13.12, aturan CI K13, cakupan NFR-27, data demo diperbarui).
- **Belum diuji / terbuka:** kompatibilitas WebAssembly & Web Worker di halaman claude.ai (demo jatuh ke rekaman bila diblokir); attach stream Docker lewat socket proxy untuk terminal [Kemungkinan Besar]; OI-25, OI-26, OI-32, OI-34; keputusan PO OQ-01..OQ-03.

## 11. Paket v2.2 (22 Okt 2026) — polyglot language packs, lingkungan integrasi multi-service, monitoring biaya & token — rancangan, 0 kode produk

- **Permintaan PO:** (1) satu halaman monitoring biaya dan token realtime; (2) aplikasi harus dapat menciptakan sistem level enterprise yang terintegrasi dari berbagai teknologi dan bahasa pemrograman secara end-to-end. Keputusan PO: gelombang 1 = Java/Kotlin (Spring), C#/.NET, Go, PHP/Laravel, Python, SQL, Node.js, JavaScript/TypeScript, React, React Native, Flutter, Ruby, C++; integrasi diuji di lingkungan multi-service ephemeral; monitoring = estimasi realtime + rekonsiliasi Admin API.
- **Kontrak:** `docs/POLYGLOT_INTEGRATION_DESIGN.md` (KONTRAK v2.2 K14–K20 + amandemen K21): M28–M30, FR-259..FR-292 (34; total 292), UC-25..27, NFR-28..31, AX-19..24, ADR-063..068 (*Proposed*), T24–T28, fase P15/P16 + tambahan P6/P10, gate G15/G16. Tidak ada agent baru; D24 → P15 (WP-15.10), B11 → P16 (WP-16.6).
- **Dokumen tersinkron:** FR_CATALOG §9, SYSTEM_SPEC §13 (OI-37..51 → K21), IMPLEMENTATION_DESIGN_V2 §14, API_CONTRACTS §14, DATA_MODEL V2.11–V2.12, SECURITY_MODEL T24–T28, CONFIGURATION v2.2 (satu sumber tarif `PRICING_PATH`; filter rekonsiliasi `USAGE_RECONCILE_API_KEY_IDS`/`_WORKSPACE_ID`), AGENT_CATALOG §13–§14, TOOL_CATALOG v2.2 (`deps.audit`), ARCHITECTURE §14, DECISIONS ADR-063..068, WBS (137 WP, G0–G16, W0–W14), PRD v2.2.
- **Demo (WP-DEMO-04):** halaman *Monitoring biaya & token* me-replay 61 event usage dari rekaman nyata (scripted provider → biaya `tidak tersedia`, bukan 0), simulasi tarif dari input user berlabel estimasi, alert budget 50/80/100%, rekonsiliasi "tidak tersedia di demo". Halaman *Language packs & integrasi* berlabel rancangan. Uji Playwright 1662/1662 lulus.
- **Belum diuji / terbuka:** filter `api_key_ids[]`/`workspace_ids[]` belum dicoba terhadap Admin API nyata (butuh akun organisasi); ukuran image toolchain & waktu build per pack [Menebak]; OI-39, OI-45, OI-48 (default usulan, keputusan PO); OI-49 (produk proxy, CI eksternal); OI-50 (LSP/DAP pack baru → backlog WP-14.6).

## 12. Pembaruan 24 Okt 2026 — repo `YosiaGalih/IDEE-Application`, implementasi dibuka PO

- **Keputusan PO (24 Okt 2026, di sesi Claude Code):** "jalankan implementasi sekarang". Instruksi lama "jalankan rancangannya saja" belum dicabut secara formal, tetapi perintah terbaru PO membuka implementasi.
  - Q3: branch `main` boleh dibuat.
  - Q4: ECC dipakai selektif.
  - Q5: batas kredit cloud **$207**.
- **Basis kode:** snapshot Wave 1–2 **tidak tersedia**. ZIP v2 (21 Okt) dan v2.1 (22 Okt) hanya berisi dokumen + `scripts/validate_registry*.py`.
  - Jalur yang dipakai: B (greenfield), lihat `docs/superpowers/specs/2026-10-24-development-system-design.md` §4.1.
  - Status "Snapshot/Selesai" WP kode P1–P5 di WBS tidak berlaku untuk repo ini.
- **Gate G0 tetap belum diputuskan**: 9 ADR v1 *Proposed*, ADR-036..068, dan FR turunan. WP-1.1a hanya memakai keputusan yang sudah *Accepted* (ADR-001, ADR-015, ADR-017, ADR-018, ADR-030 desain).

### WP-1.1a — kerangka backend core (FR-144, FR-149; sebagian AC-15, AC-20)

Spec: `docs/superpowers/specs/2026-10-24-wp-1.1a-backend-core-skeleton-design.md`. Plan: `docs/superpowers/plans/2026-10-24-wp-1.1a-backend-core-skeleton.md`.

| Pemeriksaan | Perintah | Hasil aktual (24 Okt 2026, container cloud, PostgreSQL 16 + Redis lokal) |
|---|---|---|
| Test backend | `cd backend && uv run pytest -q` | **117 passed** setelah perbaikan review, termasuk readiness terhadap DB/Redis nyata; stabil berulang |
| Lint & format | `uv run ruff check .` · `uv run ruff format --check .` | All checks passed · 24 files already formatted |
| Tipe | `uv run pyright` | 0 errors, 0 warnings |
| Layer | `uv run lint-imports` | Contracts: 2 kept, 0 broken |
| Migrasi | `alembic upgrade head` → `downgrade base` → `upgrade head` | exit 0 ×3 (belum ada revisi; `0001_initial` = WP-1.1b) |
| Registry | `python scripts/validate_registry.py agents/registry.v2.yaml` | `OK: 53 agents (41 specialists + ORCH + 11 K2) — schema_version 2` |
| Audit dependensi | `uvx pip-audit --strict -r <uv export>` | No known vulnerabilities found. Sebelumnya `certifi 2026.7.22` PYSEC-2026-4320; dinaikkan ke 2026.10.23 lewat pengecualian umur per paket di `pyproject.toml`. |
| Audit dependensi (14 Nov) | `uvx pip-audit --strict -r <uv export>` untuk `backend/uv.lock`, `sandbox_manager/uv.lock`, `sandbox-images/python/requirements.txt` | No known vulnerabilities found (ketiganya). Sebelumnya `opentelemetry-api 1.45.1` CVE-2026-126360 (job `security-scan` di `main` 6d20bd2 merah); dinaikkan ke 1.45.2 (rilis 29 Okt) lewat pengecualian umur per paket di kedua `pyproject.toml` dan `sandbox-images/lock.sh`, preseden certifi. |
| Audit uv (alat build, 30 Okt) | `uvx pip-audit --strict -r infra/build/uv-requirements.txt` | No known vulnerabilities found. Sebelumnya uv 0.11.32 PYSEC-2026-4321 (EX-01); dinaikkan ke 0.13.4 (rilis 20 Okt) lewat pengecualian umur per paket di `infra/build/lock-uv.sh`. Dengan uv 0.13.4: `uv sync --locked` tidak mengubah kedua `uv.lock`; backend 1243 passed, 1 skipped; sandbox_manager 151 passed; image ter-build; stack `ci.env` healthy, live/ready/`/` 200 lewat Caddy. |
| CI | `.github/workflows/backend.yml` | ⬜ belum berjalan — push ke GitHub ditolak 403 (akses Claude GitHub App belum ada) |

Gap yang diketahui:
- `/health/ready` akan `503` (`sandbox_manager: unavailable`) sampai WP-1.3 membangun sandbox-manager.
- Test kontrak "setiap variabel terdokumentasi ada di `Settings`" baru mencakup tabel variabel aplikasi v1. Variabel infra dan v2+ masuk bersama WP-nya.

Review WP-1.1a: `kk-backend-reviewer`, `kk-security-reviewer` (pra-review, bukan sign-off gate), `kk-silent-failure-hunter`; semuanya model Sonnet demi budget.

Awalnya: BLOCK, 4 HIGH. Sudah ditutup dengan test regresi:
- redaksi berdasarkan nama kunci dan nama majemuk (`GITHUB_TOKEN=`);
- nilai non-string (exception/bytes) dan header di tengah baris/JSON;
- JSON ter-escape, nilai multi-kata, PEM terpotong, userinfo tanpa password;
- log stdlib/uvicorn (traceback dan `?ticket=`) lewat filter redaksi + format JSON;
- head Alembic dibaca sekali saat startup (bukan I/O blocking per poll);
- `APP_ENV` wajib eksplisit (fail-closed);
- `repr(settings)` tanpa secret;
- header `Allow` dipertahankan;
- error ≥ 500 di-log;
- `request_id` stabil per request;
- deteksi tabel `alembic_version` lewat `to_regclass`;
- `aclose` berantai `try/finally`;
- OpenAPI tidak disajikan di production;
- import-linter melarang `subprocess`.

Ditunda dengan alasan:
- `ANTHROPIC_API_KEY` wajib bila `LLM_PROVIDER=anthropic` → menunggu `KK_PROCESS_ROLE` (ADR-053), karena `api` memang tidak memegang kunci.
- Literal secret < 8 karakter tidak dicocokkan, untuk menghindari penyensoran kata biasa. `gen-secrets.sh` (WP-1.5) wajib membangkitkan password panjang.
- Logging dan lock pada `alembic/env.py` → WP-1.1b.
- Rate limit `/health/ready` → bersama rate limiter WP-1.1.
- Digest image service CI.

### WP-1.1b — audit append-only (FR-146, sebagian AC-19)

Spec: `docs/superpowers/specs/2026-10-24-wp-1.1b-audit-append-only-design.md`.

| Pemeriksaan | Hasil aktual (24 Okt 2026) |
|---|---|
| `uv run pytest -q` | **138 passed**. Termasuk `test_core_audit.py`: UPDATE/DELETE/TRUNCATE ditolak, role runtime tidak bisa `ALTER … DISABLE TRIGGER`, trigger `ENABLE ALWAYS`, dan redaksi metadata. |
| ruff · pyright · lint-imports | bersih · 0 error · 2 kontrak dipatuhi |
| `alembic downgrade base → upgrade head → check` | exit 0; "No new upgrade operations detected" |

Review `kk-backend-reviewer` (Sonnet): BLOCK 2 HIGH + 3 MEDIUM, semuanya ditutup dengan test.
- **HIGH 1:** role aplikasi bisa mematikan trigger. Perbaikan:
  - trigger `ENABLE ALWAYS`;
  - `REVOKE ALL … FROM PUBLIC`;
  - `audit_guard_problems()` yang membuat app **gagal start di production** bila role runtime adalah superuser, pemilik tabel, atau punya UPDATE/DELETE/TRUNCATE.
- **HIGH 2:** redaksi belum lengkap. Ditambahkan kunci camelCase/hyphen/jamak, `jwt`/`bearer`, pola JWT, kunci dict, dan kolom teks bebas.
- **MEDIUM:** metadata dinormalisasi ke JSON (set → list, NaN → null); panjang kolom divalidasi; `write_detached()` untuk event denied/error agar tidak hilang saat rollback.

Wajib di WP-1.5 (deployment):
- Migrasi dijalankan oleh role pemilik.
- `api`/`worker` memakai role terpisah dengan `INSERT, SELECT ON audit_events` + `USAGE` pada sequence. Tanpa itu, production tidak akan start (fail-closed, disengaja).
- Purge retensi audit 365 hari tetap terbuka (spec sistem pengembangan §8 #17).

### WP-1.1c — skema identitas, RBAC, hash password, `create-owner` (FR-003, dasar FR-001/002/004/005)

Spec: `docs/superpowers/specs/2026-10-24-wp-1.1c-identity-rbac-design.md`. Dibangun di atas ADR-002 (*Proposed*) atas perintah PO.

| Pemeriksaan | Hasil aktual (24 Okt 2026) |
|---|---|
| `uv run pytest -q` | **159 passed**. Mencakup:<br>• `test_rbac.py`: matriks role, global vs project, global-only, owner project<br>• argon2id<br>• skema identitas: email lower-case unik, CHECK role/scope, cascade<br>• `create-owner` sekali + audit<br>• CLI lewat stdin |
| ruff · pyright · lint-imports | bersih · 0 error · 2 kontrak dipatuhi |
| `alembic downgrade base → upgrade head → downgrade -1 → upgrade head → check` | exit 0 |

Catatan:
- Panjang password minimum 12 adalah pilihan saya (dokumen tidak menetapkan) [Kemungkinan Besar, NIST SP 800-63B].
- Endpoint `/auth/*`, CSRF, rate limit, dan lockout = WP-1.1d (🔒).

**Pre-review keamanan (kk-security-reviewer, bukan sign-off gate) @ d837fff:** tidak ada CRITICAL atau HIGH. Ada 2 MEDIUM dan 2 LOW:

| Temuan | Status | Bukti |
|---|---|---|
| MEDIUM T5: `IntegrityError` dari `create-owner` membawa hash argon2id di teks exception/traceback | **ditutup**:<br>• `make_engine(..., hide_parameters=True)`<br>• pola `$argon2…` di `Redactor`<br>• duplikat email → `EmailTakenError` tanpa exception asal<br>• CLI exit 1 dengan pesan polos | `tests/security/test_owner_bootstrap.py`:<br>• `::test_duplicate_email_error_carries_no_password_hash`<br>• `::test_engine_hides_bind_parameters_in_db_errors`<br>• `::test_cli_duplicate_email_prints_no_hash`<br>• `test_redaction.py::test_argon2_hash_is_redacted` |
| MEDIUM ADR-002: `create_owner` check-then-insert, sehingga dua owner global bisa lahir saat bersamaan | **ditutup di service**: `pg_advisory_xact_lock` sebelum cek | `::test_concurrent_bootstrap_creates_exactly_one_owner` (6 panggilan paralel → 1 owner, 5 `OwnerExistsError`). Sebelum fix: 3 test merah. |
| LOW T6: `RoleGrant` menerima scope dengan newline di akhir | **ditutup**: `fullmatch` | `test_rbac.py::test_unknown_role_or_scope_is_rejected` |
| LOW T6: (a) tanpa `project_id`, role global memberi izin project; (b) admin global + grant `readonly` project tetap admin di project itu | **dibawa ke WP-1.2/1.1d**: `require_permission` wajib menerima `project_id` untuk resource project, dengan test. (b) sesuai API_CONTRACTS §2 apa adanya. | — |

Diusulkan ke AG-00 (perubahan kontrak, belum dibuat): partial unique index `user_roles(role_name) WHERE role_name='owner' AND scope='global'`. Tujuannya agar invarian single-owner juga dijaga DB, tidak hanya service. Usulan ini menunggu keputusan desain `owner:transfer`.

Hasil setelah perbaikan: `uv run pytest -q` → **164 passed**; ruff, format, pyright, dan lint-imports bersih.

Scanner belum dijalankan oleh reviewer:
- gitleaks dijalankan di CI;
- pip-audit dijalankan di CI;
- semgrep dan trivy belum ada.

Sign-off formal AG-13 tetap diperlukan sebelum G1.

### WP-1.1d (🔒) — auth, sesi, CSRF, rate limit, lockout, reset password (FR-001–006 dasar, AC-01 backend)

Spec: `docs/superpowers/specs/2026-10-24-wp-1.1d-auth-session-csrf-design.md`. Plan: `docs/superpowers/plans/2026-10-24-wp-1.1d-auth-session-csrf.md`.

Eksekusi inline (native), bukan subagent per task, demi batas kredit. Rulings dicatat di ledger plan.

| Pemeriksaan | Hasil aktual (24 Okt 2026) |
|---|---|
| `uv run pytest -q` | **206 passed** setelah WP-1.1d. Test kontrak:<br>• `test_auth_flow.py::test_login_sets_cookies_and_me`, `::test_logout_revokes_session_and_clears_cookies`, `::test_lockout_after_five_failures`<br>• rate limit, sesi kedaluwarsa, rotasi, CSRF terikat sesi, lockout paralel, fail-closed Redis<br>• forgot/reset/change<br>• `tests/security/test_auth_hardening.py`: 8 test, masing-masing dibuktikan merah lewat sabotase |
| ruff · format · pyright · lint-imports | bersih · 0 error · 2 kontrak dipatuhi |
| alembic upgrade + check | exit 0, "No new upgrade operations detected" (tanpa migrasi baru) |

**Review WP-1.1d** (`kk-backend-reviewer` + `kk-security-reviewer`, pra-review, bukan sign-off gate):

| Temuan | Status | Bukti |
|---|---|---|
| HIGH (kedua reviewer): login gagal memegang 2 koneksi. Sekitar 16 login gagal paralel membuat pool habis selama 30 detik, dan bisa dipicu tanpa autentikasi. | **ditutup**: setiap jalur auth memegang paling banyak 1 koneksi | `test_failed_logins_never_hold_two_connections` (pool 2 koneksi, 9 login paralel) merah → hijau |
| HIGH: argon2 memblokir event loop | **ditutup**: thread pool 4 worker (`averify_password` / `ahash_password`), di luar row lock | `test_argon2_runs_off_the_event_loop` merah → hijau |
| MEDIUM (keamanan): burst paralel mengevaluasi 15 tebakan | **ditutup**: reservasi percobaan atomik sebelum verifikasi | `test_lockout_cannot_be_bypassed_by_a_burst` (20 IP, ≤ 5 dievaluasi) merah → hijau |
| MEDIUM: test race token reset tidak membuktikan `FOR UPDATE` | **ditutup**: test deterministik | `test_reset_waits_for_the_token_row_lock`; mutan tanpa `FOR UPDATE` terbunuh |
| MEDIUM/LOW lain:<br>• lockout lewat change tidak diaudit<br>• counter lockout membengkak<br>• token reset hidup setelah change<br>• 429 tidak di-log<br>• timeout Redis<br>• `no-store`<br>• reset untuk user disabled<br>• forgot bersamaan<br>• timing forgot<br>• `Depends`<br>• kontrak services ↛ fastapi | **ditutup** | test merah → hijau per butir. Timing forgot: perbaikan struktural (token diterbitkan di background setelah respons). |
| MEDIUM: `response_model` / `Envelope[T]` | **ditunda ke WP-1.2** | — |
| MEDIUM (keamanan): kunci IP di belakang proxy (XFF, IPv6 /64, `ip=None`) | **syarat sign-off 🔒 WP-1.5** | — |
| LOW/NIT: prefix `__Host-` (#29), `csrf_token` mentah (#28), parse header ganda, Origin WebSocket (ADR-059) | dicatat | konflik dokumen dilaporkan |

Hasil setelah perbaikan: `uv run pytest -q` → **432 passed** (commit 7713d59). Sign-off formal AG-13 tetap diperlukan sebelum G1.

Keputusan yang perlu dicek PO ada di spec bagian "Keputusan saya (cek)":
- TTL token reset 30 menit [Menebak].
- `remember_me` hanya mengatur `Max-Age`.
- Token reset hanya muncul di log development. Ini **konflik dokumen #27**.

### WP-1.1e — state machine task + task events (FR-048, dasar FR-145, AC-14 bagian state)

Spec: `docs/superpowers/specs/2026-10-24-wp-1.1e-task-state-machine-design.md`. Plan: `docs/superpowers/plans/2026-10-24-wp-1.1e-task-state-machine.md`.

| Pemeriksaan | Hasil aktual (24 Okt 2026) |
|---|---|
| `uv run pytest -q` (DB terpisah `kodekantor_main`) | **412 passed**. Mencakup:<br>• matriks 13×13 `ALLOWED` vs tabel edge diagram §5.1 (ADR-006/021)<br>• `transition`: 409 `INVALID_TRANSITION` / `VERSION_CONFLICT`, writer paralel, objek basi, iterasi, timestamp<br>• event: seq tanpa celah pada 20 emit paralel, publish hanya setelah commit, rollback dibuang, payload diredaksi, ephemeral tidak disimpan<br>• schema `0003_tasks` |
| Penjaga "satu penulis status" | `tests/unit/test_status_writer_guard.py`. Test sanity menemukan celah `.values(**dict)`, lalu detektor diperluas. |
| `alembic downgrade base → upgrade head → downgrade -1 → upgrade head → check` | exit 0 |
| ruff · format · pyright · lint-imports | bersih · 0 error · 2 kontrak dipatuhi (`app.workflow` masuk kontrak layers) |

Catatan:
- Reviewer paralel yang memakai DB uji yang sama membuat test saling mengganggu. Mulai sekarang setiap proses memakai DB sendiri: `kodekantor_main`, `kodekantor_review`.
- `dump.rdb` Redis sempat ter-commit, lalu dihapus dari tracking dan diabaikan.

**Review WP-1.1e** (`kk-silent-failure-hunter` + `kk-backend-reviewer`):

| Temuan | Status | Bukti |
|---|---|---|
| HIGH F1: event dari transaksi atau savepoint yang di-rollback ikut terpublish, dengan seq yang dipakai ulang | **ditutup**: hook session (commit → daftar committed; rollback → buang); `publish_pending` hanya mengirim event yang sudah commit | 4 test merah → hijau |
| MEDIUM F2: audit gagal setelah UPDATE meninggalkan perubahan status tanpa audit | **ditutup**: UPDATE + audit + event dalam satu savepoint; aktor divalidasi dulu | `test_failed_audit_leaves_no_status_change` |
| MEDIUM F3/F4: `reason` tidak diredaksi; reason > 200 karakter menggagalkan transisi | **ditutup**: `audit` wajib, redaktor-nya dipakai di kolom/event/audit; kolom memotong 200 karakter, event menyimpan utuh | 2 test |
| MEDIUM F5/F6: kegagalan publish tanpa konteks; publish terlupa | **ditutup sebagian**: log memuat `type`/`seq`/`error_type`, ditambah `commit_and_publish`. Guard statis untuk pemanggil ditunda ke WP-3.x. | 2 test |
| LOW F8–F11 | **ditutup**:<br>• masuk `queued` menghapus `completed_at`<br>• task yang dihapus → NOT_FOUND; detail versi saat konflik<br>• task dari sesi lain atau status lokal yang diubah ditolak<br>• guard statis diperluas<br>• **trigger DB `tasks_status_guard`** sebagai backstop CLAUDE.md #4 | test per butir |
| LOW F7 (lock/publish timeout); audit transisi yang ditolak | **ditunda ke WP-3.x**: `write_detached` butuh koneksi kedua, bahaya pool yang sama seperti WP-1.1d | — |

Temuan tambahan dari `kk-backend-reviewer`. Review ini dibuat atas commit sebelum fix pass, jadi HIGH-1, HIGH-3, MEDIUM-5, dan sebagian HIGH-2 sudah tertutup di fa30f1b. Yang ditutup di pass berikutnya:

| Temuan | Status | Bukti |
|---|---|---|
| Bug baru dari fix pass sendiri: `after_commit` juga terpicu saat savepoint di-release, sehingga event transisi yang di-rollback tetap terpublish | **ditutup**: hanya commit akar yang dihitung | `test_rolled_back_transition_leaves_nothing` merah → hijau |
| MEDIUM-4: predikat `version` tidak dilindungi test | **ditutup** | `test_aba_stale_version_conflicts`; mutan tanpa predikat terbunuh |
| MEDIUM-6a: `failed → cancelled` menimpa `completed_at` | **ditutup**: `coalesce` | test |
| MEDIUM-6b: aturan iterasi vs API_CONTRACTS §5 | **konflik dokumen #30** | — |
| MEDIUM-7: lokasi test sesuai TEST_STRATEGY | **ditutup**: `tests/integration/test_states_transition.py` menguji 169 pasangan lewat `transition()` | 169 test |
| MEDIUM-8: publish tanpa timeout; kegagalan ephemeral merambat | **ditutup**: timeout 2 dtk per publish; ephemeral di-log, tidak dilempar | 2 test |
| MEDIUM-9: test glue | **ditutup**: subscriber menerima `task.status_changed`; rollback bersih | 2 test |
| LOW-10: indeks FK | **ditutup**: `tasks.parent_task_id`, `conversation_id`, `created_by`, `conversations.user_id` | test `pg_indexes` |
| LOW-12/13: instance kedaluwarsa; payload tidak aman-JSON | **ditutup** | 2 test |
| HIGH-2 sisa: bypass penanda trigger | **ditutup**: hanya `states.py` dan `models/tasks.py` yang boleh menyebut `kk.status_writer`; guard menangkap `Task(status=)` dan `set_committed_value` | 2 test |
| LOW-11 (`now()` = awal transaksi), LOW-14 (urutan publish antar-committer: WP-3.2 wajib mengisi celah seq dari DB), LOW-15 (isolasi DB test), NIT-16/20 (konflik #31, #32) | dicatat | — |

Hasil akhir: `uv run pytest -q` → **630 passed** (DB baru `kodekantor_main`). Migrasi naik-turun dan `check` exit 0.

`0003_tasks` diedit di tempat, karena belum pernah diterapkan di luar DB uji. Akibatnya DB lokal yang sudah berada di 0003 versi lama harus dibuat ulang; CI selalu memakai DB baru.

### WP-1.1f — Celery worker, lease, recovery sweep, Idempotency-Key (NFR-05, AC-17 bagian state, API_CONTRACTS §1)

Spec: `docs/superpowers/specs/2026-10-24-wp-1.1f-worker-lease-recovery-idempotency-design.md`. Plan: `docs/superpowers/plans/2026-10-24-wp-1.1f-worker-lease-recovery-idempotency.md`.

| Pemeriksaan | Hasil aktual (24 Okt 2026) |
|---|---|
| `uv run pytest -q` (DB `kodekantor_main`) | **655 passed**. Mencakup:<br>• lease: satu pemenang dari 6 claim paralel; overlap deterministik `MAX_ACTIVE` (mutan tanpa advisory lock terbunuh); renew dan release hanya oleh pemilik<br>• recovery: kedaluwarsa → `interrupted`/`cancelled`; lease hidup tidak disentuh; 3 sweep paralel tanpa kegagalan (mutan tanpa `SKIP LOCKED` terbunuh); satu task gagal tidak menghentikan sweep; CLI `recover`; job Celery<br>• idempotency: replay, tanpa `Set-Cookie`, beda body → 409, in-flight → 409, scope per sesi (mutan tanpa scope terbunuh), 5xx tidak disimpan, kunci invalid → 400, Redis mati → 503 |
| `celery -A app.worker.celery_app report` | exit 0; `accept_content: ['json']`, `task_acks_late: True`, `include: ['app.worker.jobs']` |
| `pip-audit --strict` (setelah menambah celery 5.6.3) | No known vulnerabilities found |
| ruff · pyright · lint-imports | bersih · 0 error · 3 kontrak dipatuhi (`app.main | app.worker` sejajar) |

Keputusan yang perlu dicek ada di spec bagian "Keputusan saya (cek)":
- scope kunci = sesi;
- 5xx tidak disimpan;
- batas 1 MiB;
- Redis mati → 503;
- `MAX_ACTIVE` dihitung dari semua lease yang hidup (diperketat dari §5.3);
- marker pending 300 dtk [Menebak].

**Review WP-1.1f** (`kk-backend-reviewer` + `kk-silent-failure-hunter`). Awalnya BLOCK: backend 1 CRITICAL dan 6 HIGH, silent-failure 5 HIGH. Semua ditutup di 303aa0c:

| Temuan | Perbaikan | Bukti |
|---|---|---|
| CRITICAL: log worker dan CLI `recover` melewati redaktor | sinyal `setup_logging` + `worker_hijack_root_logger=False` + `configure_worker_logging` | `test_worker_logging_is_redacted`; worker Celery sungguhan menulis JSON |
| HIGH: replay tanpa validasi sesi (logout → tetap di-replay); cookie palsu menulis ke Redis | validator sesi disuntikkan dari `main.py`; sesi tidak hidup → diteruskan ke auth route | `test_replay_requires_a_live_session`, `test_invalid_sessions_never_touch_the_store` |
| HIGH: body terpotong dieksekusi; streaming membekukan loop | disconnect → tidak dieksekusi, tidak di-claim; `receive` diteruskan | test ASGI mentah (sebelumnya merah / hang) |
| HIGH: body tanpa batas sebelum auth; query string di luar sidik jari | 413 > 10 MiB; sidik jari = query + content-type + body | 2 test |
| HIGH: gagal simpan / body > 1 MiB / marker kedaluwarsa → eksekusi ulang | marker berpemilik (Lua CAS), diperpanjang selama berjalan; `executed` → 409; gagal simpan → marker dipertahankan | 3 test |
| HIGH/MEDIUM: `claim_lease` mengambil task selesai; `False` ambigu | `ClaimResult` (ACQUIRED/HELD/AT_CAPACITY/BUSY/NOT_CLAIMABLE/NOT_FOUND); hanya `queued` | `test_only_queued_tasks_are_claimable`, `test_duplicate_delivery_single_execution` |
| HIGH/MEDIUM: `running` tanpa lease tidak pernah pulih | lease NULL + tidak berubah > 60 dtk → yatim | `test_active_task_without_a_lease_is_recovered_after_a_grace_period` |
| MEDIUM: 4xx sementara terkunci 24 jam; replay kehilangan header | 401/403/408/422/425/429 tidak disimpan; allowlist header aman | 2 test |
| MEDIUM: sweep tanpa sinyal/timeout; `renew` mudah diabaikan; lock global | `RecoveryIncomplete` menggagalkan job; timeout 25 dtk; `expires` beat; `LeaseLost`; `lock_timeout` → `BUSY` | 4 test |

Hasil akhir: `uv run pytest -q` → **673 passed**; ruff, pyright, dan lint-imports bersih.

Usulan ke Lead (dokumen kontrak, belum diubah):
- **API_CONTRACTS §1:** tambahkan perilaku Idempotency-Key:
  - header `Idempotent-Replay`;
  - 400/409/413/503;
  - status yang tidak disimpan;
  - catatan bahwa keberhasilan yang tidak tercatat menghasilkan 409, bukan eksekusi ulang.
- **SQL claim di ARCHITECTURE §5.3:**
  - hanya task `queued` yang bisa di-claim;
  - kapasitas dihitung dari lease yang hidup;
  - hasil claim bertipe.

Risiko yang dicatat:
- **Versi redis.** kombu 5.6.2 mendeklarasikan `redis<6.5` untuk extra `[redis]`, sedangkan repo memakai redis 8.1. Worker Celery sungguhan berjalan (broker round-trip lewat sweep startup), tetapi kombinasi ini di luar matriks yang didukung kombu.
- **`visibility_timeout`.** Nilai bawaan 1 jam perlu diset di atas `TASK_MAX_DURATION_MINUTES` di WP-3.x.
- **Task `queued` yatim** (pesan broker hilang) belum dipulihkan oleh sweep mana pun (WP-3.x).

### Merge PR #1 ke `main` (24 Okt 2026)

- **Keputusan PO:** "lanjutkan dan merge ke main". PR [YosiaGalih/IDEE-Application#1](https://github.com/YosiaGalih/IDEE-Application/pull/1) di-merge sebagai merge commit `ae11c5d` (bukan squash), sehingga SHA yang dirujuk tracker ini tetap ada di riwayat `main`.
- **Kondisi saat merge:** head `beb9aad`, 4 check CI sukses (backend-lint, backend-types, backend-test, security-scan), `mergeable_state: clean`.
- **Yang belum terpenuhi:**
  - WP-1.1d (🔒) masuk `main` **tanpa sign-off formal AG-13 di sesi terpisah** (§6 #10 spec sistem pengembangan). Yang ada hanya pra-review `kk-security-reviewer` di sesi yang sama.
  - Sign-off formal tetap wajib sebelum G1 diputuskan.
- **Aturan CLAUDE.md** "manusia yang me-merge": merge dijalankan agent atas perintah eksplisit PO di sesi ini, bukan oleh manusia lewat UI GitHub. Ini dicatat sebagai pengecualian, bukan perubahan aturan.

### WP-1.2a (🔒) — safe path, operasi file, patch atomik (FR-028, FR-029, FR-031 apply, FR-032, T2, T9)

Spec: `docs/superpowers/specs/2026-10-24-wp-1.2-workspace-git-design.md`. Plan: `docs/superpowers/plans/2026-10-24-wp-1.2a-safe-paths-fs-patches.md`.

| Pemeriksaan | Hasil aktual (24 Okt 2026) |
|---|---|
| `uv run pytest -q` (DB `kodekantor_main`) | **882 passed** (sebelum test sintaks glob ditambahkan; test workspace saja: 219 passed) |
| ruff · ruff format · pyright · lint-imports | bersih · 89 file terformat · 0 error · 3 kontrak dipatuhi (layer baru `app.workspace \| app.gitops`) |
| Coverage `app/workspace` (`coverage` 7.x sementara lewat `uv run --with`, tidak masuk lock) | total 96%: `paths.py` 98%, `policy.py` 95%, `fs.py` 95%, `patches.py` 95% (target TEST_STRATEGY ≥ 85% untuk `paths.py`) |
| `tests/security/test_no_host_exec.py` | proses hanya di `app/gitops/`; self-test membuktikan checker bisa gagal |

Mutasi yang membuktikan test bisa gagal (setiap mutan dikembalikan setelahnya):

| Kontrol dihapus | Hasil |
|---|---|
| `O_NOFOLLOW` di walk folder | `test_race_swap_detected` merah |
| cek `commonpath` (containment) | 12 test merah |
| larangan tulis lewat symlink | `test_write_through_symlink_rejected` merah |
| `flock` pada root | `test_concurrent_writers_one_conflict` merah (8 penulis sukses) |
| cek konflik sebelum commit patch | `test_conflict_changes_nothing` merah |
| `O_NONBLOCK` saat membuka file | test FIFO menggantung sampai di-kill `timeout 40` |

Keputusan yang perlu dicek ada di spec bagian "Keputusan saya (cek)" no. 1–5 dan 8. Konflik dokumen #33–#35 ada di `docs/superpowers/specs/2026-10-24-development-system-design.md` §8.

**Review WP-1.2a** (`kk-security-reviewer` pra-review + `kk-backend-reviewer`). Keduanya awalnya **BLOCK**. Tidak ada workspace escape; temuan yang ditutup di 5cb94ea:

| Temuan | Perbaikan | Bukti |
|---|---|---|
| HIGH (keduanya): ReDoS `.agentignore`. Pola 21 byte membekukan proses 13 dtk (PoC reviewer) | matcher per segmen dengan `fnmatch.translate` + walk `**` ber-memo; batas 1000 pola / 256 karakter / 8 run `*` / 4 `**` / kedalaman path 128; melewati batas → gagal tertutup untuk AGENT_* saja | `test_agentignore_patterns_cannot_freeze_matching`, `test_worst_case_policy_is_bounded`, `test_over_cap_agentignore_fails_closed_for_agents_only`. Matcher lama dengan pola `"*a"*8+"b"` tidak selesai dalam 120 dtk |
| HIGH (keduanya): denylist lebih sempit dari kontrak `.env*` (`.envrc`, `.env-prod`, `.envs/` lolos ke LLM) | `.env*` per segmen + `.aws`, `.ssh`, `.docker`, `.kube`, `.gnupg`, `*.ppk`, `.pgpass`, `.htpasswd` | `test_policy_matrix` (mutan `.env` sempit → 18 test merah) |
| HIGH: body hunk melebihi hitungan header dibuang diam-diam | `PatchRejected("malformed")` | `test_body_longer_than_header_counts_is_rejected` |
| HIGH/MEDIUM: path alias (`./a.py`, `a.py/`, `src//b.py`) saling menimpa | dedup pada path hasil resolve → `duplicate_path` | `test_alias_paths_are_one_file` (3 kasus) |
| MEDIUM: `flock` pada root bisa ditahan sandbox | file lock di `<root>/../.kk-locks/` (di luar mount sandbox), `LOCK_NB` dengan batas tunggu → `WorkspaceBusy` | `test_sandbox_lock_on_root_does_not_block_writes`, `test_lock_wait_is_bounded` |
| MEDIUM: hashing tanpa batas (file sparse 4 GiB = 23 dtk) | tanpa hash di atas 64 MiB; `.agentignore` dibatasi `fstat` + baca terbatas; snapshot satu pembacaan terbatas | `test_sparse_file_is_not_hashed`, `test_sparse_agentignore_is_not_read` |
| MEDIUM: commit patch tidak di-stage dulu; celah rollback | semua temp di-stage dulu, lalu swap; rollback menghapus file yang ditambahkan; rollback gagal → `PatchRollbackFailed` (500) | `test_rollback_removes_added_files`, `test_failed_rollback_is_reported` |
| MEDIUM: newline akhir file, EOL campuran, mode, range baris `splitlines`, jenis akses | EOF wajib cocok dengan file; baris tak tersentuh mempertahankan EOL-nya; mode 120000/160000 ditolak dan 100755 diterapkan; range baris hanya memakai `\n`; jenis akses wajib cocok dengan operasi | `test_final_newline_must_agree_with_the_file`, `test_mixed_line_endings_*`, `test_non_regular_modes_rejected`, `test_executable_mode_is_applied`, `test_line_range_counts_newlines_only`, `test_access_kind_must_match_operation` |
| MEDIUM: guard T3 bisa di-bypass; AGENT_WRITE ke `.github/workflows` | checker menangkap alias `os`, `posix_spawn`, `loop.subprocess_*`, `ctypes`, `multiprocessing`, import dinamis; `.github/workflows\|actions` ditolak untuk AGENT_WRITE (TOOL_CATALOG R4) | self-test checker (17 kasus), `test_policy_matrix` |
| LOW (beberapa) | socket, entri yang hilang saat listing, rantai symlink 1200, lone surrogate → error klien; `disk_usage` via `fwalk`+`dir_fd`; `max_bytes` agen di-clamp; `.GIT` case-insensitive; `Access` di-coerce; escape `\#`/`\!` | `tests/security/test_workspace_hostile.py`, `tests/unit/test_paths.py` |

Diserahkan ke WP-2.1/WP-3.1 (usulan ke Lead, belum diubah):
- **Kontrak API.**
  - `TreeResult.truncated` belum punya tempat di respons tree API_CONTRACTS §3 yang berupa list polos. Usulan: `meta.truncated`.
  - Route harus memetakan `?path=` kosong ke `"."`.
  - `FileChange` sudah diselaraskan (`added`, `sha256`) ditambah field `old_sha256` dan `size`.
- **Thread dan lock (WP-3.1).**
  - Tool yang timeout/cancel tidak menghentikan thread `to_thread`. Hasilnya harus dianggap "outcome unknown".
  - Sandbox tidak ikut `flock`, sehingga version check tidak mencegah lost update dari tulisan sandbox.
- **`.agentignore` tidak tepercaya.** File ini dibaca dari worktree yang bisa ditulis sandbox. Pertimbangkan memuat policy dari `repo/` dan mengandalkan content scan WP-3.1.
- **Mutan yang selamat (redundan):**
  - cek ukuran `.agentignore`. Kontrol yang menahan beban adalah `os.read` berbatas;
  - test FIFO yang menggantung (bukan merah) di bawah mutan `O_NONBLOCK`.

### WP-1.2b (🔒) — import arsip aman (FR-015, AC-02, T2, T4)

Plan: `docs/superpowers/plans/2026-10-24-wp-1.2b-archive-import.md`. Commit f2728fd.

| Pemeriksaan | Hasil aktual |
|---|---|
| `tests/security/test_archive_import.py` | **29 passed**. Kasus `test_rejects`: traversal, absolute, symlink (tar dan zip), hardlink, device, fifo, zip_bomb, gzip_bomb, pax_bomb, too_many_files (50.001 entri, < 15 dtk), oversize, total_oversize, overwrite, file_then_dir, git_dir, backslash, not_an_archive, corrupt_gzip, encrypted_zip, size_lie. Setiap kasus memastikan `dest` tidak ada dan tidak ada folder staging tersisa |
| Mutasi | penghitung stream dihapus → `pax_bomb` merah; cek link tar → 2 merah; cek `.git` → merah. Map duplikat dan `O_EXCL` saling menjaga: masing-masing sendiri selamat, keduanya dihapus → merah. Rasio per entri zip dijaga juga oleh penghitung output |
| Coverage `archive.py` | 95% |

Revisi rancangan: folder pembungkus tunggal **tidak** dikupas secara default. Test menemukan bahwa pengupasan default mengubah project yang hanya berisi `src/` secara diam-diam. Spec keputusan #7 diperbarui.

Risiko sisa: header pax besar bisa memakan memori sampai batas penghitung stream, yaitu ≤ 100 × ukuran arsip dan maksimal 1 GiB.

### WP-1.2c (🔒) — GitAdapter ter-hardening (FR-113–116, ADR-016, T3; temuan snapshot ".git/config → eksekusi host")

Plan: `docs/superpowers/plans/2026-10-24-wp-1.2c-git-adapter.md`. Commit 8def94a.

| Pemeriksaan | Hasil aktual |
|---|---|
| `tests/integration/test_git_adapter.py` + `tests/security/test_git_hardening.py` | **56 passed** (git 2.43 nyata di folder tmp). Mencakup: unborn repo; status/log/branch/commit; worktree `kk/task-*` yang tidak menyentuh main; diff working tree (untracked sebagai `added`, biner, nomor baris, truncation, index user tidak berubah); merge bersih/up_to_date/konflik (abort, tree bersih, HEAD tetap)/dirty/untracked-overwrite; remove_worktree; timeout membunuh process group; batas stdout; error tanpa path absolut |
| Keamanan | hook (`pre-commit`, `post-commit`, `post-merge`, …) tidak berjalan. `<worktree>/.git` yang ditulis ulang ke repo jahat (`filter.evil.clean`, `core.fsmonitor`, `core.hooksPath`) tidak dibaca dan marker tidak muncul. Env persis allowlist (tidak mewarisi env proses), flag `-c`, `--git-dir` eksplisit. Input branch/ref/pesan/author ditolak. Tidak ada `push`/`fetch`/`clone`/`reset`/`clean`/`--force` selain `worktree remove` |
| Mutasi | percaya `<worktree>/.git` → merah; tanpa `core.hooksPath` → merah (post-commit); index asli dipakai → merah; tanpa `merge --abort` → merah; `proc.kill()` alih-alih `killpg` → merah (anak proses selamat) |
| Coverage | `adapter.py` 95%, `diffparse.py` 98% |

Ditunda: `clone_https` (FR-016, P1) ke WP yang mengerjakan `git_https`. Flag protokol sudah dipasang di setiap panggilan.

### WP-1.2d — deteksi stack + 6 template (FR-014, FR-022)

Plan dan implementasi dikerjakan bersamaan. Ini deviasi proses: plan terpisah tidak ditulis sebelum kode, dan test ditulis setelah kode, lalu dibuktikan dengan mutasi. Commit 9868bfa.

| Pemeriksaan | Hasil aktual |
|---|---|
| `tests/unit/test_stack.py` + `tests/integration/test_templates.py` | **22 passed**. Deteksi uv/poetry/pipenv/pip, fastapi/flask/django, pnpm/yarn/npm, react/vite/express, monorepo satu level, Go/Rust/Java, marker rusak diabaikan, folder denylist/dependensi tidak dibaca. Enam template (`python-basic`, `python-cli`, `python-fastapi`, `node-basic`, `node-http-api`, `static-site`) di-materialize lalu test-nya lulus **offline**: pytest + `ruff check/format --isolated` untuk Python, `npm test` (`node --test`) untuk Node. Nama project disisipkan literal |
| Mutasi | akses USER (tanpa denylist) → merah; `pip` untuk folder mana pun → 2 merah; skrip test default npm dihitung → merah |

### Ringkasan WP-1.2 (24 Okt 2026)

| Pemeriksaan | Hasil aktual |
|---|---|
| `uv run pytest -q` (DB `kodekantor_main`) | **1109 passed** |
| ruff · format · pyright · lint-imports | bersih · 101 file · 0 error · 3 kontrak dipatuhi |
| Coverage `app/workspace` + `app/gitops` (`coverage` sementara) | total 95%: `paths.py` 93%, `policy.py` 100%, `fs.py` 94%, `patches.py` 96%, `archive.py` 95%, `adapter.py` 95% |
| Re-review putaran 2 | lihat tabel di bawah |

**Re-review putaran 2** (atas 9868bfa). Hasilnya:

| Sub-WP | Security | Backend |
|---|---|---|
| 1.2a | belum lolos (1 HIGH) | BLOCK (sisa H1) |
| 1.2b | lolos bersyarat (1 MEDIUM) | WARN |
| 1.2c | lolos | WARN |
| 1.2d | — | WARN |

Semua temuan berikut ditutup di 0ffc109:

| Temuan | Perbaikan | Bukti (mutan membuat test merah) |
|---|---|---|
| Security HIGH: pola `.agentignore` seragam dalam batas = 1 dtk per `denied()`, diperbesar `tree` menjadi ±82 menit | DP iteratif dengan biaya pasti dibebankan ke `Budget`; `DENY_BUDGET` per panggilan (habis → ditolak); `TREE_POLICY_BUDGET` per `tree()` (habis → `truncated`); batas 200 pola / 2 `**` | `test_uniform_worst_case_single_call_is_bounded`, `test_tree_with_hostile_agentignore_is_bounded` (tanpa budget tree: 14 dtk, merah) |
| Security MEDIUM: path hasil resolve lebih dalam dari batas → `RecursionError` | `resolve()` menolak > `MAX_DEPTH`; DP tanpa rekursi | `test_link_into_a_deeper_tree_is_too_long` |
| Security MEDIUM: pencarian offset O(n²) di bawah lock | anggaran `OFFSET_SEARCH_BUDGET` → `HunkConflict("too_complex")` | `test_offset_search_is_bounded` |
| Security MEDIUM (1.2b): member zip LZMA/BZIP2 di-inflate tanpa batas di RAM | hanya STORED/DEFLATED | `test_rejects[lzma_zip]`, `test_rejects[bzip2_zip]` |
| Backend HIGH (sisa H1): hunk setelah baris kosong/prosa dilewati | `@@` di luar konteks file → `malformed` | `test_hunk_after_blank_or_prose_line_is_rejected` |
| Backend MEDIUM: `disk_usage` `RecursionError` pada tree dalam | walk fd iteratif, maks 256 folder terbuka → `too_deep` | `test_disk_usage_survives_deep_trees` |
| Backend MEDIUM (1.2b): zip korup → 500 | `ValueError`, `struct.error`, `OSError(EINVAL)` → `format`; `.GIT` case-insensitive | `test_corrupt_zips_are_format_rejections`, `test_rejects[git_dir_upper]` |
| Backend MEDIUM (1.2c) | type change memasangkan 2 blok; output besar → diff `truncated`; diff working tree memakai object store sementara (repo tidak ditulis); `merge_branch(into=)` → `wrong_branch`; I/O registry worktree via `to_thread`; karakter kontrol di pesan commit ditolak | 5 test baru di `test_git_adapter.py` + kasus input |
| Backend MEDIUM (1.2d) | parser marker tahan tipe salah dan nesting dalam; nama project di-escape di `.html`; `materialize` lewat staging | `test_hostile_markers_never_crash`, `test_project_name_is_escaped_in_html`, `test_failed_materialize_leaves_nothing` |

Hasil: `uv run pytest -q` → **1140 passed**; ruff, format, pyright, dan lint-imports bersih; gitleaks lokal (v8.24.3) tidak menemukan temuan baru.

**Hand-off ke WP-2.1 / WP-3.1** (usulan ke Lead, belum diubah):

| Area | Hand-off |
|---|---|
| Diff untuk LLM | Tool `git.diff` wajib menyaring file dengan `Policy.denied(AGENT_READ)`; `diff()` mengembalikan isi semua path, termasuk `.env` yang untracked. |
| `commit_all` | `POST /git/commit {paths?}` butuh parameter `paths`; sekarang `commit_all` men-stage semuanya. |
| Lock bersama | Satu serialiser per project untuk tulis IDE, `commit_all`, dan `merge`, karena sandbox tidak ikut `flock`. |
| ARCHITECTURE §4.2 dan SECURITY_MODEL T2 | Signature perlu diperbarui: `TaskWorkspace` async dengan `tree` → `TreeResult`, tanpa `resolve`; `GitTarget`; `merge_branch(..., into=)`; `commit_all -> str \| None`; `ff_only` dihapus; `clone_https` ditunda. |
| Panggilan sync | `import_archive` dan `materialize` sinkron, jadi service memanggilnya lewat `to_thread`. |
| Sisa folder | Folder `.*.importing-*`, `.*.creating-*`, dan file `.kk-locks/*.lock` yang tertinggal saat crash belum di-sweep. |
| `*.env` | Nama dengan akhiran `.env` (mis. `config/prod.env`) tidak tercakup kontrak `.env*`; perlu keputusan Lead. |


**Status review akhir WP-1.2 (atas 0ffc109, dengan LOW ditutup di commit berikutnya):**

| Sub-WP | `kk-security-reviewer` (pra-review) | `kk-backend-reviewer` |
|---|---|---|
| 1.2a 🔒 | **SIGNED OFF** (pra-review): T2 `test_paths.py` + `test_workspace_hostile.py`; T5 `test_policy_matrix`; T9 test konkurensi/konflik; T3 `test_no_host_exec.py` | **APPROVE** |
| 1.2b 🔒 | **SIGNED OFF** (pra-review): T2/T4 `test_archive_import.py` | **APPROVE** |
| 1.2c 🔒 | **SIGNED OFF** (pra-review): T3 + temuan snapshot ".git/config → eksekusi host" ditutup oleh `test_git_hardening.py` | **APPROVE** |
| 1.2d | — | **APPROVE** |

- **LOW yang ditutup setelah verdict:**
  - `tree()` mempertahankan entri yang sudah dicek saat budget habis;
  - path raw yang terpotong di diff yang di-cap dibuang;
  - kegagalan `copytree` tidak meninggalkan folder staging.
- **LOW dan INFO yang tetap terbuka (dicatat, bukan blocker):**
  - **Policy berat.** `.agentignore` besar tanpa jangkar (±200 pola) bisa menolak path agen di kedalaman ≥ 100. Ini gagal tertutup.
  - **Zip.** Central directory zip di-parse penuh sebelum cek jumlah entri; dibatasi oleh cap arsip 200 MiB.
  - **Spec #7.** Keputusan `strip_single_root=False` perlu direkonsiliasi oleh Lead. Spec sudah diperbarui, tetapi rancangan awal berbeda.
  - **Log git.** `_log_failure` meredaksi `tree.parent` saja. Path git dir worktree bisa muncul di log server, tidak pernah di respons klien.
- **Sign-off formal AG-13** untuk WP-1.2 🔒 tetap wajib dari **sesi terpisah** sebelum G1. Pra-review di atas dilakukan di sesi yang sama yang membangun WP ini (§6 #10 spec sistem pengembangan).

### Perbaikan pasca-merge — ADR-026 (4) di GitAdapter (24 Okt 2026)

Celah ini ditemukan agent sendiri saat membaca ADR untuk WP-1.3; tidak ditangkap oleh dua reviewer. WP-1.2c (sudah di `main` lewat PR #2) **belum memenuhi ADR-026 butir (4)**, padahal ADR tersebut berstatus Accepted. Butir itu mewajibkan GitAdapter *menolak*:
- key config di luar allowlist;
- object alternates;
- file `.git` worktree yang dipalsukan.

Implementasi sebelumnya hanya *mengabaikan* `.git` palsu lewat `--git-dir` eksplisit, dan tidak memeriksa config maupun alternates.

| Perbaikan | Bukti |
|---|---|
| Config repo dibaca dengan `git config --file --no-includes --list --name-only`. Key di luar allowlist → `git_metadata_unsafe`. Allowlist: `core.{repositoryformatversion,filemode,bare,logallrefupdates,ignorecase,precomposeunicode,symlinks}`, `remote.*.{url,fetch}`, `branch.*.{remote,merge}` | `test_unsafe_repository_config_is_refused` (9 key: fsmonitor, hooksPath, sshCommand, filter, diff.external, include.path, alias, extensions.worktreeConfig, core.worktree); `test_clone_style_config_is_allowed` |
| `objects/info/{alternates,http-alternates}` → `git_metadata_unsafe` | `test_object_alternates_are_refused` |
| `<worktree>/.git` wajib file reguler `gitdir: <git dir terdaftar>`. Bila tidak → `git_metadata_unsafe`; `remove_worktree` tetap bisa membersihkan | `test_forged_worktree_gitdir_is_refused` |
| Mutasi | allowlist dihapus → 9 merah; cek alternates dihapus → merah; verifikasi gitfile dihapus → merah |

Hasil: `uv run pytest -q` → **1153 passed**; pyright 0 error; lint-imports 3 kontrak dipatuhi.

Catatan proses: checklist kontrak per sub-WP belum memaksa pembacaan semua ADR *Accepted* yang menyebut modul terkait. Usulan retro: spec WP wajib punya tabel "ADR Accepted yang menyebut modul ini → butir → test".

### WP-1.3 (🔒) — sandbox manager + image + klien (FR-068–083 runtime, AC-07, AC-08 bagian runner)

Spec: `docs/superpowers/specs/2026-10-24-wp-1.3-sandbox-manager-design.md` (dengan tabel ADR → test). Plan: `docs/superpowers/plans/2026-10-24-wp-1.3-sandbox-manager.md`. Commit 0961666.

| Pemeriksaan | Hasil aktual |
|---|---|
| `cd sandbox_manager && uv run ruff check . && uv run ruff format --check . && uv run pyright` | bersih; pyright 0 error |
| `uv run pytest -q` (sandbox_manager, tanpa Docker) | **101 passed**, 18 deselected |
| `uv run pytest -q -m docker` (dockerd nyata, image `sandbox-python:1`/`sandbox-node:1` dibangun dari `sandbox-images/`) | **18 passed**: uid 10001 + CapEff/CapBnd 0 + NoNewPrivs; rootfs EROFS (termasuk `/var/tmp` yang 1777); hanya `lo`, tanpa DNS/IP; env tanpa token/secret; fork bomb ≤ pids 64; timeout → kill; kill per task; `.git` folder dan file worktree tersembunyi; output terpotong; run `repo` read-only + artefak; DISK_LIMIT; OOM → 137; profil nyata `python.pytest`/`python.ruff`/`node.npm_test`; tidak ada container/folder artefak tersisa; container yatim dihapus saat start |
| Backend `uv run pytest -q` (PostgreSQL 16 + Redis 7) | **1205 passed** (1153 + 52 baru); pyright 0 error; lint-imports 3 kontrak dipatuhi (layer `app.workspace \| app.gitops \| app.sandbox`) |
| pip-audit | `sandbox_manager/uv.lock` dan `sandbox-images/python/requirements.txt` → no known vulnerabilities (setelah pengecualian certifi yang sama dengan backend, PYSEC-2026-4320) |
| gitleaks `protect --staged` | no leaks found |
| Mutasi (dijalankan, lalu dipulihkan) | kill setelah start dihapus → merah; `CapDrop` kosong → merah (docker); `ReadonlyRootfs` false → merah (docker, setelah probe diperkuat ke EROFS); `.git` tidak disembunyikan → 2 merah; `PidsLimit` 0 → merah; cek realpath subpath dihapus → 2 merah; skema `Bearer` tidak dicek → 2 merah; artefak tanpa `O_NOFOLLOW` → merah. `NetworkMode` saja dibuka → hijau karena `NetworkDisabled` masih menutup; keduanya dibuka → merah |

Bug yang ditemukan saat eksekusi (masing-masing dengan test regresi):
- status final ditulis sebelum container dihapus;
- kill yang datang saat container dibuat hilang, sehingga container jalan sampai timeout (ditemukan test Docker nyata);
- tmpfs `/home/sandbox` milik root, sehingga HOME tidak bisa ditulis (ditemukan test Docker nyata);
- `wait=true` lewat batas → 500;
- `/health/ready` (WP-1.1) memanggil manager tanpa token Bearer.

Deviasi kontrak: konflik #36 (mekanisme artefak ADR-033 tidak bekerja di Docker 29/runc; diganti bind folder per run) dan #37 (klien memakai polling `/logs` karena `on_log`). Keduanya perlu keputusan PO; tercatat di spec sistem pengembangan §8.

Belum dicakup: runsc hanya diuji di level spec (`test_runtime_runsc`); egress (ADR-007) hanya validasi, jaringan egress di WP-1.5; profil `node.npm_test` tanpa JUnit [Menebak].

#### WP-1.3 — review putaran 1 dan perbaikannya (24 Okt 2026)

Tiga reviewer berjalan paralel pada 0961666:
- `kk-backend-reviewer`: REQUEST CHANGES, 4 HIGH;
- `kk-silent-failure-hunter`: 21 temuan, 2 HIGH;
- `kk-security-reviewer` (AG-13 pra-review): **TIDAK DITANDATANGANI**, blocker F1 HIGH.

Perbaikan ada di 0ff8379 (sandbox manager) dan b676c04 (klien backend).

| Temuan (sumber) | Perbaikan | Test |
|---|---|---|
| Folder artefak per run tak terbatas, tak dihitung, bisa tertinggal (AG-13 F1, backend HIGH, SF F2/F12) | Folder pindah ke `<project>/.kk-runs/<run_id>` (kuota per project); dibuat dengan dir fd + `O_NOFOLLOW`; watchdog 1 dtk, > 8 MiB → kill → `DISK_LIMIT`; dihitung dalam pertumbuhan untuk semua run termasuk read-only; `disk.py` mengukur gagal-tertutup dan menghapus secara iteratif (folder terkunci dibuka dulu); sapuan saat start | `test_disk.py` (6, juga lulus sebagai uid 65534); `test_watchdog_kills_on_artifact_folder_growth`; Docker: `test_read_only_run_cannot_flood_the_artifact_folder`, `test_hostile_artifact_tree_is_removed` (folder `chmod 000` + kedalaman 1500), `test_disk_helpers_as_sandbox_uid` (uid 10001 di container) |
| Pengukuran disk buta terhadap folder tak terbaca (backend HIGH, SF F2b) | `tree_bytes` → `Unmeasurable` → `WORKSPACE_UNSAFE`/`DISK_UNMEASURABLE`; setiap entri dihitung ≥ 512 B | `test_locked_folder_is_unmeasurable` |
| Log Docker tak terbatas (backend HIGH, AG-13 F7) | `LogConfig` json-file `max-size` max(4× output, 16 MiB), 2 file | `test_container_log_is_capped`; Docker: `test_container_log_cap_is_accepted_by_docker` |
| Deadline klien menghitung antrean (backend HIGH, SF F9) | `/logs` memuat `status`; deadline mulai saat run keluar dari antrean; batas antre terpisah | `test_queue_time_is_not_run_time`, `test_queue_limit` |
| Status final saat container mungkin masih hidup (AG-13 F2, SF F3) | remove 3×; gagal → `CONTAINER_NOT_REMOVED`, folder artefak tidak disentuh; reaper 60 dtk per instance | `test_container_not_removed_is_an_error`, `test_reaper_removes_only_inactive_own_containers` |
| Registry tak pernah evict, chunk per frame, `/logs` tanpa halaman (AG-13 F3, backend MEDIUM) | eviction (1 jam / 500), gabung frame sampai terkirim, halaman ±256 KiB, `done` hanya setelah semua chunk terkirim | `test_finished_runs_are_evicted`, `test_chunks_merge_only_until_delivered`, `test_logs_are_paged` |
| Kill run antre tidak segera; satu kill gagal menghentikan yang lain (backend MEDIUM) | antre → `killed` seketika; kill per run dengan hitungan `failed`; `DriverError` → 503 | `test_kill_while_queued_is_final_at_once`, `test_one_failed_kill_does_not_stop_the_others`, `test_kill_of_unreachable_container_is_503` |
| Artefak ditolak tak terbedakan dari "tidak ada test" (SF F1) | profil menyatakan `artifacts: [junit]`; `artifact_status`; exit 0 tanpa laporan → `ARTIFACT_MISSING`/`ARTIFACT_REJECTED`; baca sampai EOF | `test_required_junit_missing_is_an_error`, `test_required_junit_too_large_is_rejected`, `test_missing_junit_on_a_failed_run_stays_failed` |
| OOM tampil sebagai test gagal; kode error hilang (SF F5) | `State.OOMKilled` → `OOM_KILLED`; galat Docker dicatat dengan status dan pesan; exit code timeout dipertahankan | `test_oom_is_not_a_test_failure`; Docker: `test_memory_limit` |
| Stream log putus dianggap lengkap; tail sebenarnya potongan awal (SF F4, backend LOW) | `log_incomplete`; tail = 64 KiB terakhir dalam byte; decoder inkremental per stream | `test_broken_log_stream_is_flagged`, `test_tail_is_the_last_bytes`, `test_multibyte_character_split_across_frames` |
| Konfigurasi 0/negatif = tanpa batas; socket langsung di production (backend MEDIUM, SF F6) | semua batas > 0 dan finite; `DOCKER_HOST` default proxy, `unix://` ditolak di production; uid selain 0/10001 ditolak di production; `SANDBOX_TIMEOUT_SECONDS` dipakai | `test_bad_settings_refused` (19 kasus), `test_docker_socket_refused_in_production`, `test_process_user_checked_in_production`, `test_profile_without_timeout_uses_the_setting` |
| Klien menerima record tak koheren; run yatim saat batal; tanpa idempotensi (SF F8/F9, backend MEDIUM) | cek `run_id`, `succeeded ⇒ exit 0`, `failed ⇒ exit ≠ 0`; kill saat batal atau `on_log` gagal; `client_request_id` | `test_incoherent_records_are_not_trusted` (7), `test_cancelled_caller_kills_the_run`, `test_failing_on_log_kills_the_run`, `test_client_request_id_returns_the_same_run`, `test_retry_with_client_request_id` |
| Readiness hijau padahal tak bisa menjalankan run; penyebab tak dicatat (SF F7, backend MEDIUM) | `/healthz` memuat `images`; klien mensyaratkan Docker + semua image, menolak driver fake di production, mencatat alasan | `test_health` (8), `test_fake_driver_allowed_outside_production` |
| Parser JUnit: `<skipped>` menutupi `<error>`; encoding jahat (SF F10, backend MEDIUM) | status terburuk per kasus, error tingkat suite, `inconsistent`, `cases_truncated` dengan kasus gagal di depan; encoding → `JUnitError`; coverage `lines-valid=0` → `None` | `test_worst_outcome_of_a_case_counts`, `test_suite_level_errors_count`, `test_claims_beyond_the_cases_are_flagged`, `test_failing_cases_survive_truncation`, `test_hostile_encoding_declarations`, `test_coverage_of_nothing_is_not_full_coverage` |
| JUnit dapat dipalsukan project (SF F11, AG-13 catatan) | didokumentasikan: laporan = klaim, exit code = bukti; mitigasi di WP-4.x | docstring `junit.py`, spec keputusan #15 |
| Token di `repr`, `/openapi.json` terbuka, `BASE_IMAGE` tak terikat digest, fallback 0777 (AG-13 F5/F6/F9/F8) | `field(repr=False)`, `openapi_url=None`, `FROM ${BASE_REPO}@sha256:…`, uid dicek di production | `test_token_is_not_in_repr`, `test_openapi_is_not_served` |
| `FakeSandboxClient` sukses diam-diam (SF F18) | default `error`/`FAKE_NOT_PROGRAMMED`; fixture junit berisi testcase | `test_unprogrammed_fake_never_succeeds` |

Bukti setelah perbaikan:
- sandbox_manager `uv run pytest -q` → **146 passed, 1 skipped** (skip hanya saat root; test yang sama lulus sebagai uid 65534);
- `-m docker` lokal → **22 passed**; CI `sandbox-isolation` (root) → **22 passed**;
- backend `uv run pytest -q` → **1231 passed**; pyright 0; lint-imports 3 kontrak dipatuhi;
- pip-audit bersih; gitleaks bersih.

Konflik dokumen baru: #38 (API_CONTRACTS §10 tertinggal: field tambahan dan semantik `wait=true`). Tidak dikerjakan: F4 AG-13 (sapuan global saat start) dipertahankan dengan asumsi satu manager per daemon, terdokumentasi di spec.

#### WP-1.3 — review keamanan putaran 2 (24 Okt 2026)

`kk-security-reviewer` pada diff perbaikan (9711b56..b676c04): **TIDAK DITANDATANGANI**.
- F1–F9 putaran 1 tertutup, atau tertutup sebagian dengan sisa yang terdokumentasi.
- Blocker baru: N1 HIGH.

| Temuan | Perbaikan | Test |
|---|---|---|
| N1 HIGH: pohon artefak lebih dalam dari PATH_MAX (≈ 2000 level lewat `chdir`) tidak bisa dihapus, juga oleh sapuan start; disk bocor ≈ 316 MiB per run | `remove_tree` berbasis descriptor folder: isi sub-folder diangkat ke atas dengan `rename` antar-descriptor (nama acak), folder dibuka (`chmod`) sebelum diangkat; tanpa path panjang. Gagal hapus → `ARTIFACTS_NOT_REMOVED` | `test_tree_deeper_than_path_max_is_removed`, `test_name_clashes_do_not_stop_removal`, `test_artifact_folder_not_removed_is_reported`; Docker: `test_artifact_tree_deeper_than_path_max_is_removed`, `test_disk_helpers_as_sandbox_uid` (uid 10001: kedalaman 2100 + folder terdalam terkunci) |
| N2 MEDIUM: `client_request_id` mengembalikan run milik task/args/mode lain | fingerprint lengkap request tervalidasi; beda → `IDEMPOTENCY_CONFLICT` | `test_client_request_id_returns_the_same_run` (5 varian) |
| N3 LOW: batas 8 MiB tidak dicek setelah run | `tree_bytes(artifacts) > 8 MiB` setelah run → `DISK_LIMIT` | `test_artifact_folder_over_cap_after_run` |
| N4 LOW: rotasi log Docker membuang entri tanpa flag | batas dinaikkan ke max(8 × output, 64 MiB); sisa risiko dicatat di spec keputusan #18 | `test_hardened_hostconfig`, `test_container_log_is_capped`; Docker: `test_container_log_cap_is_accepted_by_docker` |
| N5 LOW: reaper memakai snapshot run aktif yang basi | run aktif dibaca setelah listing | `test_reaper_reads_active_runs_after_listing` |
| F4 (sisa): sapuan start global | usulan ADR, konflik #39 | – |

Bukti:
- sandbox_manager `uv run pytest -q` → **151 passed, 1 skipped**;
- test disk sebagai uid 65534 → **8 passed**;
- `-m docker` lokal (root) → **23 passed**;
- ruff dan pyright bersih.

Verifikasi AG-13 atas N1–N5 dilakukan di sesi sign-off formal (rencana lanjutan U4). PR #3 tetap draft sampai sign-off itu ada.

### WP-1.5a (🔒) — compose produksi, image service, role DB runtime (FR-136–137, FR-149, AC-20)

Spec: `docs/superpowers/specs/2026-10-25-wp-1.5a-compose-design.md`. Plan: `docs/superpowers/plans/2026-10-25-wp-1.5a-compose.md`. PR [YosiaGalih/IDEE-Application#4](https://github.com/YosiaGalih/IDEE-Application/pull/4).

| Pemeriksaan | Hasil aktual |
|---|---|
| `python3 -m unittest discover -s infra/tests` | **23 OK** (kebijakan compose 18, `prepare-workspace.sh` 5; 1 skip bila bukan root) |
| Mutasi compose (14) | merah semua: port di api, sandbox-manager di edge, worker di exec, `INFO=1`, `EXEC=1`, socket rw, socket di sandbox-manager, kunci API ke semua backend, runtime sebagai owner, edge tidak internal, path workspace beda, image tanpa digest, worker tanpa pids |
| `docker compose -f infra/compose.yml --env-file infra/tests/ci.env up -d --wait` (container cloud) | 10 service healthy, migrate `Exited (0)` |
| `KK_ENV_FILE=infra/tests/ci.env scripts/healthcheck.sh` | live 200, ready 200 (db, redis, sandbox_manager, migrations ok), `/` 200 lewat Caddy; header CSP/HSTS/XFO ada |
| Probe socket-proxy dari network `exec` | `_ping`, `version`, `containers/json`, `images/json` 200; `info`, `volumes`, `networks`, `events`, `POST exec/x/start` 403 |
| Backend `uv run pytest -q` | **1243 passed, 1 skipped** (13 test role runtime; yang di-skip butuh koneksi superuser dan berjalan di CI); pyright 0; lint-imports 3 kontrak dipatuhi |
| `caddy validate` | Valid configuration |
| CI `clean-install` di runner GitHub ([run 40171760603](https://github.com/YosiaGalih/IDEE-Application/actions/runs/40171760603/job/121104016297), commit fcbdcb6) | `compose up --build --wait` sukses; `healthcheck.sh`: semua container healthy, migrate exit 0, live/ready/`/` 200 lewat Caddy |

Temuan saat menjalankan stack (masing-masing diperbaiki):
- API menolak start sebagai superuser (audit guard WP-1.1b) → role runtime `kodekantor_app` + `grant-runtime-role`;
- socket-proxy mati tanpa IPv6;
- biner caddy ber-file-capability tidak bisa exec sebagai uid 101;
- path jadwal beat;
- parsing status di `healthcheck.sh`;
- CI `infra-config` merah di runner: Compose v2 membuang `create_host_path: false` saat render (v5 membuang default `true`) → test membaca flag dari teks sumber; dua mutasi `create_host_path: true` merah.

Konflik dokumen baru: #40–#43.

#### Review AG-13 (`kk-security-reviewer`) @ de47716 — **SIGNED OFF** [Kemungkinan Besar]

Tanpa CRITICAL/HIGH. Ancaman T3, T5, T8, T10 diuji dengan test dan probe live (proxy, network, Caddy, scan kebocoran, gitleaks, pip-audit). Temuan dan penutupannya:

| Temuan | Penutupan | Bukti |
|---|---|---|
| M1 uv 0.11.32 `PYSEC-2026-4321` (build image dan CI) | Pengecualian **EX-01** di `DECISIONS.md` (menunggu persetujuan PO), kedaluwarsa 2026-11-03; langkah "Build tool audit" di `infra-config` mengabaikannya hanya sampai tanggal itu | simulasi tanggal: 2026-11-03 → exit 0, 2026-11-04 → exit 1 |
| M2 fungsi bisa dieksekusi PUBLIC; guard hanya cek owner; deny-list append-only | `grant_runtime_role` mencabut EXECUTE fungsi `public` dari PUBLIC (juga default privileges global milik owner); guard gagal pada keanggotaan role owner dan pada fungsi SECURITY DEFINER yang bisa dieksekusi; `APPEND_ONLY_TABLES` dicocokkan test dengan trigger `<table>_no_mutation` | 5 test baru; 5 mutan merah (satu butuh superuser, dijalankan lokal dengan superuser sementara); live: runtime role tidak bisa EXECUTE kedua fungsi trigger, trigger tetap jalan |
| L2 password role runtime di argv psql dan log server | `\getenv` + `log_statement=none` + `log_min_error_statement=panic` di sesi init | re-run gagal: password muncul di 0 baris log (skrip lama: 1) |
| L3 secret berlebih ke migrate/scheduler | placeholder non-rahasia (DEPLOYMENT §7); `SECRET_KEY` hanya api dan worker | test kebijakan diperketat, 3 mutan merah; `docker inspect` live |
| L4 `make workspace` bisa chown path apa pun | `scripts/prepare-workspace.sh` (dipakai `make workspace` dan CI): hanya path absolut polos tanpa `.`/`..`; path yang ada harus folder milik 10001 | 5 test, 4 mutan merah; `/srv` ditolak dan tidak berubah |
| L5 checkout menyimpan kredensial; konteks build memuat `.git`/`.env` | `persist-credentials: false`; `.dockerignore` allowlist | konteks build 129 berkas, tanpa `.git`/`.env`/cache; kedua image ter-build |
| L1 `--forwarded-allow-ips "*"` | **belum**: butuh subnet `edge` tetap (konfigurasi operator); lewat Caddy aman (XFF ditimpa) | utang di bawah |

Konflik dokumen dari review: #44 (jaringan token sandbox-manager); spec WP-1.5a diperbarui (image `web`, `pull_policy`, `clean-install`).

Utang terbuka (repo belum punya issue; issue WP dibangkitkan dari `wbs_data.py`, jadi dicatat di sini):
- ~~L1: subnet `edge` tetap + `--forwarded-allow-ips=<subnet>` + test kebijakan~~ → ditutup di WP-1.5b.
- M2 jangka menengah: role owner non-superuser untuk `migrate`.
- Trivy dan Semgrep belum pernah berjalan (unduhan DB/ruleset diblokir proxy cloud); wajib di job security-scan sebelum G1 (SECURITY_MODEL §11).
- ~~hadolint, shellcheck, actionlint~~ → WP-1.5b.

### WP-1.5b (🔒) — egress-proxy, linter CI, IP klien hanya dari Caddy (FR-136–137, FR-149, AC-20)

Spec: `docs/superpowers/specs/2026-10-30-wp-1.5b-egress-lint-design.md`. Plan: `docs/superpowers/plans/2026-10-30-wp-1.5b-egress-lint.md`.

| Pemeriksaan | Hasil aktual |
|---|---|
| `python3 -m unittest discover -s infra/tests` | **35 OK** (kebijakan compose 25, `healthcheck.sh` 5, `prepare-workspace.sh` 5; dirender dengan profil `egress` dan tanpa profil) |
| Mutasi compose/konfigurasi (10) | merah semua: proxy juga di `app`, `kk-egress` tanpa `name`, `kk-egress` tidak internal, proxy tanpa profil, api percaya `*`, image percaya `*`, entri allowlist tanpa jangkar, `ConnectPort 80` tambahan, `Upstream`, caddy tanpa IP tetap |
| Mutasi `healthcheck.sh` | tanpa penjaga egress → merah |
| `tinyproxy.conf` + `allowlist` di tinyproxy 1.11.1 (harness Ubuntu sekali pakai; repo apk Alpine diblokir proxy cloud) | `egress_probe.py` 12/12: tiga registry membuka tunnel; `github.com`, `evilpypi.org`, `pypi.org.evil.com`, IP mentah, port 80/22, HTTP polos → 403; tanpa DNS dan rute langsung; 10 penolakan tercatat di log |
| Probe terhadap proxy yang salah konfigurasi | `FilterDefaultDeny No` → 7 cek gagal; `ConnectPort 80` tambahan tidak tertangkap probe (filter URL tetap menolak), tertangkap test kebijakan |
| Linter lokal (image sama dengan CI) | hadolint 2.14.0, shellcheck 0.11.0, actionlint 1.7.12: bersih; mutan `RUN cd`, `ls $x`, `${{ github.event.pull_request.title }}` di `run` → merah |
| Stack `ci.env` (tanpa profil egress) | healthy; `xff_probe.sh` PASS: XFF palsu dari `web` → kunci `10.231.231.9` (IP web); lewat Caddy → `172.21.0.1` (klien yang dilihat Caddy), bukan IP Caddy |
| Mutan `FORWARDED_ALLOW_IPS="*"` | `xff_probe.sh` FAIL: `198.51.100.9` dipercaya |

Temuan saat menjalankan:
- IP tetap caddy diambil container lain (`Address already in use`), lalu diperbaiki dengan `ip_range` dinamis di luar IP caddy, dan test kebijakan ditambah.
- `xff_probe.sh` versi awal hanya menghapus satu kunci karena `docker compose exec` menelan stdin loop; sekarang dihapus dengan satu perintah di container redis.

Konflik dokumen baru: #45–#49.

CI di runner GitHub:
- Run pertama gagal di build karena versi tebakan `tinyproxy=1.11.2-r1` (alpine 3.24 memuat `1.11.3-r0`). Versi lalu dipin ke 1.11.3-r0.
- Run berikutnya, [job clean-install 123976143238](https://github.com/YosiaGalih/IDEE-Application/actions/runs/41029693176/job/123976143238) (fd6a06e, image alpine asli, `COMPOSE_PROFILES=egress`):
  - 11 service healthy; live/ready/`/` 200;
  - `egress_probe.py --strict-tls` 12/12 (TLS asli ke tiga registry; 403 untuk sisanya; 5 penolakan tercatat);
  - `xff_probe.sh` PASS (kunci `10.231.231.9` dan `172.20.0.1`).

#### Review AG-13 (`kk-security-reviewer`) @ 4f037b1/8c8a7c1 + delta fd6a06e — **SIGNED OFF** [Kemungkinan Besar]

Tanpa CRITICAL/HIGH. Penutupan L1 WP-1.5a terbukti live: XFF palsu dari web dan worker, XFF berganda, `Forwarded`, `X-Real-IP`, dan h2 lewat Caddy semuanya diabaikan. Probe adversarial 24 kasus terhadap tinyproxy 1.11.1/1.11.3 ditolak semua. Trivy: alpine 3.24.3 dan tinyproxy 1.11.3-r0 0 temuan; kontrol 1.11.1 → CVE-2022-40468, CVE-2023-49606. gitleaks bersih.

Syarat sign-off: (1) `clean-install` dengan profil `egress` hijau di head PR, termasuk kedua probe; (2) M1 dan M2 dicatat sebagai item terbuka.

| Temuan | Penutupan | Bukti |
|---|---|---|
| M1 container di `kk-egress` menjangkau host lewat gateway bridge | `inhibit_ipv4` + `enable_ipv6: false` pada `kk-egress`; test kebijakan; `egress_probe.py --host-port` + listener runner di CI (kontrol dari bridge default) | lokal: tanpa opsi → `CONNECTED hello-from-host`; dengan opsi → refused; probe pada mutan → FAIL |
| M2 allowlist CONNECT bukan penghalang eksfiltrasi (SNI/CDN multi-tenant, npm bisa ditulis) | **terbuka**, syarat sebelum profil `egress-allowed` pertama / G4: spec "Risiko sisa", konflik #49 | – |
| L1 penolakan port dan tunnel yang dibuka tidak tercatat | `LogLevel Connect` | 10 target yang diminta tercatat di log (stack lokal) |
| L2 compose mengadopsi `kk-egress` asing | `healthcheck.sh` memeriksa internal, label project, dan `inhibit_ipv4` | network asing ditanam → healthcheck exit 1 dengan ketiga alasan; 3 subtest |
| L3 mematikan egress tidak menghentikan proxy | peringatan di `healthcheck.sh`; `make egress-off` | live: proxy dan `kk-egress` hilang, stack 10 service healthy |
| L4 celah probe | cek DNS eksplisit, cek listener host, kunci jalur Caddy = gateway network `public` | stack lokal dengan profil `egress` (image pengganti tinyproxy Ubuntu, konfigurasi sama): semua PASS |
| L5 tinyproxy menghadapi kode tidak tepercaya | keputusan PO di konflik #45; `egress-proxy` masuk daftar Trivy (#48) | Trivy 1.11.3-r0: 0 |
| L6 URL ditolak dicatat apa adanya (userinfo) | didokumentasikan di `tinyproxy.conf` dan spec: log proxy tidak diteruskan tanpa redaksi | – |

Utang terbuka:
- M2: syarat G4, lihat di atas.
- Keputusan produk proxy: #45.
- Trivy/Semgrep di security-scan sebelum G1.

### WP-1.5c (🔒) — backup, restore, drill restore (NFR-10, PRD §7.5/§8.1, AC-20; T9)

Spec: `docs/superpowers/specs/2026-10-31-wp-1.5c-backup-restore-design.md`. Plan: `docs/superpowers/plans/2026-10-31-wp-1.5c-backup-restore.md`.

| Pemeriksaan | Hasil aktual |
|---|---|
| `python3 -m unittest discover -s infra/tests` | OK, 1 skip sebagai root (pesan non-root). `test_backup_restore.py` 16 test; sebagai non-root 2 test workspace di-skip (butuh root) |
| Mutan unit (5) | merah semua: backup gagal tertinggal, retensi tanpa jangkar akhir, pengecualian project menjangkau lebih dalam, restore tanpa cek checksum, konfirmasi setelah service berhenti |
| `infra/tests/restore_drill.sh` di stack `ci.env` | PASS: backup (berkas, mode 0700/0600, `SHA256SUMS`, counts = DB, pengecualian); setelah dirusak lalu di-restore, DB dan setiap file sama dengan saat backup (mode, owner, mtime, sha256), `git fsck` bersih, `ops.restore` tercatat, `pre-restore` berisi keadaan rusak; backup yang diubah satu byte ditolak dan api tetap berjalan. Restore 36 dtk |
| Mutan drill (3) | tanpa ACL database → api unhealthy, restore gagal; ekstrak di atas workspace lama → jumlah entri tidak cocok; tanpa cek checksum → backup palsu di-restore, drill FAIL |

Temuan saat menjalankan:
- `--exclude='./*/uploads'` di tar juga mencocokkan `repo/uploads` milik pengguna, karena `*` mencocokkan `/` → diperbaiki dengan `--no-wildcards-match-slash`.
- Format tar GNU hanya menyimpan mtime per detik → diganti format pax.
- Ekstraksi sebagai uid 10001 gagal bila folder induk tidak bisa dijangkau 10001, padahal workspace lama sudah dipindah → sekarang dicek sebelum apa pun disentuh.

Konflik dokumen baru: #50–#55. RUNBOOK §7 diselaraskan.

CI di runner GitHub, [job clean-install 124445841969](https://github.com/YosiaGalih/IDEE-Application/actions/runs/41170047303/job/124445841969) (43a4ef6, profil `egress`): drill `all checks passed`, restore 35 dtk.

#### Review AG-13 (`kk-security-reviewer`) @ 43a4ef6 — **SIGNED OFF** [Kemungkinan Besar]

Tanpa CRITICAL/HIGH. Yang terbukti saat review:
- 14 arsip jahat (path absolut, `..`, symlink/hardlink keluar, device) tidak bisa menulis di luar workspace saat diekstrak sebagai 10001.
- Interpolasi SQL `ops.restore` aman.
- 0 secret di 113.296 sampel argv selama drill nyata.

| Temuan | Penutupan | Bukti |
|---|---|---|
| M1 `pg_restore` sebagai superuser; `SHA256SUMS` hanya integritas | sesudah load, role harus tepat `kodekantor:true,kodekantor_app:false`; RUNBOOK dan header skrip menyatakan keaslian datang dari alat off-site; risiko sisa → konflik #55 | test dump yang menambah role/superuser ditolak; mutan tanpa cek → merah |
| M2 DB di-drop sebelum dump terbukti | pre-flight `pg_restore --list` sebelum service berhenti; DB lama di-rename `kodekantor_pre_restore_<utc>` (bukan DROP); trap mencetak langkah kembali | test load gagal → DB lama tersimpan + instruksi; mutan DROP → merah; drill memeriksa DB lama berisi keadaan rusak. **Live:** cek role yang salah di drill menghentikan restore dan mencetak instruksi rollback yang benar |
| M3 arsip melonggarkan mode root / setuid | `chmod 0750` root + buang bit setuid/setgid setelah ekstraksi; RUNBOOK: mount `nosuid,nodev` | test root 0777 + file 4755 → 0750 / 0755; mutan → merah |
| M4 nama file ber-newline mematahkan hitungan | hitung entri dengan `find -printf . \| wc -c` | test nama `two\nlines.txt` lulus; mutan → merah |
| M5 backup live gagal bila file berubah | exit 1 tar diterima, `workspace_consistent: false` + peringatan; exit ≥ 2 tetap gagal; RUNBOOK: alert umur backup > 26 jam | 2 test (status 1 / 2); mutan → merah |
| M6 workspace sebagai mount point; ruang disk | mount point: pohon lama ke `<path>/.pre-restore-<UTC>` (0700, dikecualikan backup); cek folder asli milik 10001 dan ruang untuk salinan kedua sebelum apa pun berhenti | test tmpfs mount point + test ruang kurang; mutan → merah |
| L1 kunci setelah verifikasi / dilewati | `mkdir` + `flock` paling awal | test kunci dipegang → ditolak tanpa panggilan docker |
| L2 folder backup bisa ditulis pihak lain / symlink | wajib milik root, tanpa tulis g/o, file biasa | test 0777 dan symlink ditolak |
| L3 quiesce tanpa sandbox-manager / restart diam | sandbox-manager ikut dihentikan; gagal start dilaporkan | test quiesce |
| L4 pemilik `BACKUP_DIR`, symlink `.lock` | wajib milik user yang menjalankan, tanpa symlink | test folder milik 65534 ditolak |
| L5 symlink keluar workspace bertahan | sudah dimitigasi `sandbox_manager/validation.py` (subpath tidak boleh melintasi symlink); konsumen lain (gitops) wajib memakai cek yang sama | catatan |
| L6 `KK_IMAGE_TAG` tidak divalidasi | divalidasi pola `[A-Za-z0-9._-]` | test setting tidak aman |

Bukti setelah perbaikan:
- `test_backup_restore.py` 28 test: OK sebagai root (1 skip), dan sebagai non-root (5 skip, butuh root).
- 6 mutan baru merah.
- Drill lokal PASS: restore 34 dtk, DB lama tersimpan.

Utang: scanner (gitleaks, semgrep, trivy) belum pernah dijalankan atas diff ini; gate security-scan sebelum G1.

### WP-1.5d (🔒) — Semgrep dan Trivy di `security-scan` (SECURITY_MODEL §11, T8; prasyarat G1)

Spec: `docs/superpowers/specs/2026-10-31-wp-1.5d-security-scan-design.md`. Plan: `docs/superpowers/plans/2026-10-31-wp-1.5d-security-scan.md`.

| Pemeriksaan | Hasil aktual |
|---|---|
| `python3 -m unittest discover -s infra/tests` | OK (1 skip). `test_scan_gate.py`: 30 test (gate Trivy/Semgrep dengan JSON sintetis, daftar image dari compose, kebijakan repo) |
| Mutan gate (16) | merah semua: CRITICAL tanpa perbaikan lolos, EOSL diabaikan, laporan hilang, laporan tanpa OS, laporan liar, CVE exception tidak terpakai, `pkg_path` tidak terpakai, exception berlaku untuk image lain, tanggal DECISIONS tidak dicek, batas 92 hari, kedaluwarsa, file penanda Semgrep, ERROR Semgrep lolos, error Semgrep lolos, daftar image kosong |
| Mutan kebijakan repo (2) | `postgres.user` bukan `70:70` selama EX-04 ada → merah; tanggal EX-03 di DECISIONS berbeda dari TOML → merah |
| Trivy lokal (DB 31 Okt) | 9 dari 10 image; egress-proxy tidak bisa dibangun di container ini (mirror apk diblokir) dan gate memblokir laporan yang hilang itu |
| Semgrep lokal | ruleset registry tidak bisa diunduh (semgrep.dev diblokir proxy); semantik `nosemgrep` diuji dengan rule lokal pada semgrep 1.180.0: ID lengkap dan bagian terakhirnya dikenali, prefix tidak; kontrol tanpa komentar → ditandai |
| `sandbox-isolation` (CI) | hijau dengan base sandbox-node baru (node 22 trixie) |

CI di runner GitHub, [job security-scan 124457098515](https://github.com/YosiaGalih/IDEE-Application/actions/runs/41173808138/job/124457098515) (86b85f8):
- **Semgrep.** 199 rule, 186 file. Hasilnya 1 ERROR, yang dicatat sebagai false positive EX-05 (`sqlalchemy.text` pada GRANT/REVOKE dengan nama role tervalidasi), dan 6 WARNING `chmod` yang disengaja.
- **Trivy.** `scan: 10 images`, semuanya punya laporan.
  - Debian 13: 43–44 HIGH tanpa perbaikan per image, 175 baris "allowed EX-02".
  - 55 baris "excepted" (EX-03, EX-04).
  - egress-proxy: Alpine 3.24.3, 0 temuan.
  - `gate: PASS (0 blocking)`.

Temuan saat menjalankan:
- Perintah literal SECURITY_MODEL §11 merah permanen pada setiap image Debian → konflik #56, exception EX-02.
- Tag nginx-unprivileged `1.29-alpine` tidak lagi diperbarui upstream (47 temuan berperbaikan) → pin `1.30-alpine`.
- Image Node bookworm membawa CRITICAL zlib `will_not_fix` → base `22-trixie-slim`.
- `nosemgrep` dengan prefix ID rule registry tidak berlaku (ID registry mengulang bagian terakhirnya) → ID lengkap.
- Image pihak ketiga terbaru (31 Okt) masih membawa temuan yang hanya bisa diperbaiki upstream → konflik #57, EX-03 (30 hari) dan EX-04.

Konflik dokumen baru: #56, #57. DECISIONS: EX-02..EX-05 (menunggu persetujuan PO). RUNBOOK §12.1: prosedur exception bulanan dan saat merah.

#### Review silent-failure (`kk-silent-failure-hunter`) @ 86b85f8

3 HIGH, 9 MEDIUM, dan 7 LOW, semuanya direproduksi dengan JSON sintetis. Ditutup di aef5e62:

| Temuan | Penutupan | Bukti |
|---|---|---|
| H1 laporan basi menutupi scan yang gagal | skrip menghapus `report-*.json` lama; dua laporan untuk satu image memblokir | test + mutan; uji lokal dengan `report-99.json` yang ditanam: terhapus, egress-proxy yang gagal tetap memblokir |
| H2 error Semgrep level `warn`/tanpa level lolos | semua error memblokir; `--timeout 30` | test 4 bentuk error; mutan |
| H3 severity tak terduga dibuang | memblokir sebagai "unexpected severity" | test `critical`/`UNKNOWN`/kosong; mutan |
| M1 laporan tanpa paket lolos | wajib ada hasil `os-pkgs` (Trivy selalu menulisnya, termasuk redis dengan 0 temuan) | test; mutan |
| M2 umur DB tidak dicek | `trivy version --format json` → blok bila > 2 hari; tanggal dicetak | test basi/tidak terbaca; CI: `trivy DB updated 2026-10-31T01:14:32` |
| M3 `--quiet` menyembunyikan penyebab | tanpa `--quiet`; `::error::` dengan exit code | uji lokal |
| M4 prefix image | cocok persis (digest boleh) | test `caddy:20`/`caddy:2-debug`; mutan |
| M5 baris DECISIONS tertutup diterima; status persetujuan diabaikan | sel kedaluwarsa harus tanggal polos (baris tertutup ditolak); status "menunggu persetujuan PO" dicetak di setiap baris yang dikecualikan. Persetujuan itu sendiri keputusan PO | test EX-01 tertutup; mutan |
| M6 severity Semgrep fail-open | blok kecuali WARNING/INFO | test 5 nilai; mutan |
| M7 cakupan Semgrep menyusut | `--expect` dan `--min-files` wajib | test; mutan |
| M8 CVE mencakup paket lain | `vulns` wajib disertai `pkgs` (go-jose v3 caddy pindah ke EX-02) | test; mutan |
| M9 `nosemgrep` longgar | wajib ID rule lengkap dan EX terbuka yang menyebut file itu; dicek juga di `security-scan` | test; mutan |
| L1 concurrency menjatuhkan run tertunda | grup sendiri per run untuk main/nightly/manual | actionlint |
| L2 nightly merah tanpa alert | tidak diubah: GitHub mengirim email kegagalan scheduled run ke pengubah cron terakhir; langkah "buka issue" butuh `issues: write` | catatan |
| L3 `.semgrepignore` tanpa jangkar | `/docs/`, `/…/tests/` | test daftar terkunci |
| L4 service tanpa image | ditolak | test; mutan |
| L5 spec drift | spec diperbarui | – |
| L6 tanggal lokal di test | `today_utc()` | – |
| L7 Alpine 3.21 EOL 1 Nov | `eosl = true` EX-06 sampai 2026-11-30, konflik #58 | test exception EOSL; CI: "EX-06 … not needed today" |

#### Review AG-13 (`kk-security-reviewer`) @ aef5e62 — **SIGNED OFF** [Kemungkinan Besar]

Tidak ada CRITICAL/HIGH. Yang terverifikasi:
- **Justifikasi:** caddy (curl/brotli tidak dipakai), gosu tidak dieksekusi pada `user: "70:70"`, socket-proxy, dan EX-05 bertahan.
- **Probe silent-green:** 7 probe lolos di 86b85f8 dan ditolak semua di aef5e62.
- **Scanner lain:** gitleaks bersih (89 commit); pip-audit bersih; `-m docker` 23 passed dengan base node trixie.

| Temuan | Penutupan | Bukti |
|---|---|---|
| M1 `# nosem` / `NOSEMGREP` lolos dari test; `.semgrepignore` bisa membuang file diam-diam | test mencari `(?i)nosem` dan mewajibkan `# nosemgrep: <ID lengkap> (EX-nn)`; isi `.semgrepignore` dikunci test; `--min-files 180` | mutan `# nosem`, `NOSEMGREP`, tanpa EX, dan `/backend/app/` di `.semgrepignore` → merah |
| M2 CVE-2026-78669 (HTTP/2 DoS) caddy dapat dipicu di :443 publik; teks EX-03 menyesatkan | teks EX-03 per CVE; **item terbuka: syarat sebelum deploy publik (WP-7.1/G7)**, yaitu caddy dibangun ulang (Go ≥ 1.26.10, x/net 0.60.0) atau `protocols h1 h3` sementara; RUNBOOK §12.1 langkah 7 | DECISIONS EX-03, TOML |
| L brotli di nginx juga dari freetype; npm akan butuh network | teks EX-03; pemicu evaluasi ulang di RUNBOOK §12.1 | – |
| L docker.sock + cache persisten di skrip scan | RUNBOOK §12.1 langkah 8 dan header skrip: hanya CI/mesin pengembang; konflik #59 (bunyi `infra.md`, alternatif `docker save` + `--input`) | – |
| L checkout tanpa `persist-credentials: false` | ditambahkan | actionlint |
| L daftar image hanya profil `egress` | skrip merender semua profil (`config --profiles`) | shellcheck |
| L EX-02 sebagai kelas | usul baseline per image → konflik #59/#56 | – |
| L test EX-04 membaca teks mentah | memakai `services.postgres.user` dari config yang dirender | test |
| L dua digest lebih muda dari aturan umur | konflik #59 | – |
| L semgrep tanpa hash lock; ruleset registry tidak dipin | diterima untuk Phase 1: `exclude-newer` membatasi versi; jumlah rule tercetak di log (199) | catatan |

Item terbuka sebelum G1/G7:
- PO memutuskan EX-02..EX-06 dan konflik #56–#59.
- CVE-2026-78669 caddy ditutup sebelum deploy publik.
- EX-03 kedaluwarsa 2026-11-30.

Review delta AG-13 @ 3977424: **SIGNED OFF**. M1 tertutup di kode. M2 menjadi syarat tertulis sebelum deploy publik. Dua LOW baru dari delta itu ditutup di commit berikutnya, persis seperti usul reviewer:

| Temuan | Penutupan | Bukti |
|---|---|---|
| `config --profiles` lewat process substitution: kegagalannya tertelan, egress-proxy bisa tidak di-scan (regresi commit 3977424) | assignment biasa (`profile_list=$(…)`), sehingga `set -e` menghentikan skrip | stub `docker` yang menggagalkan `config --profiles` → skrip berhenti dengan exit 3 |
| `:include .gitignore` mengeluarkan file ter-track dari SAST | dihapus; Semgrep hanya men-scan file yang di-track git; daftar terkunci test diperbarui | test `.semgrepignore` |

LOW yang tetap terbuka, tidak memblokir:
- cache Trivy di host persisten (didokumentasikan; runner GitHub sekali pakai);
- semgrep dan ruleset registry tidak dipin hash.

### WP-1.4a — fondasi frontend: scaffold, token, UI kit, klien API, SSE, i18n, image `web` (FR-149, PRD v2.2 §4/§8.1)

Spec: `docs/superpowers/specs/2026-10-31-wp-1.4a-frontend-scaffold-design.md`. Plan: `docs/superpowers/plans/2026-10-31-wp-1.4a-frontend-scaffold.md`.

| Pemeriksaan | Hasil aktual |
|---|---|
| `npm ci --no-audit --ignore-scripts` dari nol | 473 paket |
| `format:check`, `lint`, `typecheck` | bersih |
| `lint:guards` | kelima fixture (impor lintas fitur via alias dan relatif, `new WebSocket`, teks literal, `dangerouslySetInnerHTML`) ditolak aturannya; mutan "aturan dimatikan" → skrip gagal |
| `npm test` | 80 test: klien API 25, auth 5, parser SSE 7, stream + hook 12, i18n 2, UI 23, route 6 |
| Mutan SSE | watchdog tanpa `reader.cancel()` → test "fetch yang tidak mengakhiri body saat abort" merah |
| `npx vite build` | JS 440 kB (139 kB gzip), font Inter lokal |
| `npm audit --omit=dev` | 0 setelah zod 4.6.7 (GHSA-mrhx-c7xc-m3w5, HIGH). Dev: 12 moderate, semuanya minimatch lewat ESLint; belum ada perbaikan non-breaking |
| Image `kodekantor/web:dev` | build lokal; dijalankan read-only, `cap_drop ALL`, uid 101: `/healthz` 200, route SPA → app shell `no-cache`, `/assets/*` `immutable`, aset hilang → 404, header Server tanpa versi |
| Stack lokal lewat Caddy + Chromium | `https://localhost/` 200 dengan CSP penuh; 0 pelanggaran CSP / error konsol; font dimuat dari origin sendiri; navigasi, ganti bahasa ke `en`, dan 404 bekerja |
| `python3 -m unittest discover -s infra/tests` | OK (1 skip); compose `web` = image lokal `kodekantor/web` dengan `pull_policy: never` |

Temuan saat menjalankan:
- **npm 10.9.4 crash pada graf peer vitest.** Lockfile ditulis npm 11.21.0. msw 3 membuat `npm ci` npm 10 menolak lockfile, sehingga msw tetap 2.15.
- **MSW 3 mengganti `onUnhandledRequest` menjadi `onUnhandledFrame`.** Typecheck menangkapnya. Sebelumnya opsi itu diam-diam diabaikan: test tidak gagal pada request yang tidak ditangani.
- **Item terbuka untuk WP-1.6 (G1), bug dari WP-1.5a:** `scheduler` menjadi **unhealthy setelah 10 menit**.
  - Penyebab: healthcheck memakai mtime `/tmp/celerybeat-schedule`, tetapi beat (celery 5.6.3, `dbm.gnu`) tidak memperbarui mtime file itu walau terus mengirim task.
  - Terlihat di stack lokal: mtime 05:09, status unhealthy dengan 82 kegagalan beruntun.
  - CI `clean-install` tidak menangkapnya karena selesai sebelum 10 menit.

Konflik dokumen baru: #60–#62. CLAUDE.md bagian "Perintah": frontend.

#### Review WP-1.4a @ 87d3aba: `kk-frontend-reviewer` (BLOCK, 4 HIGH), `kk-silent-failure-hunter` (2 HIGH, 7 MEDIUM, 9 LOW), AG-13 `kk-security-reviewer` (**SIGNED OFF** dengan syarat 1 MEDIUM, 4 LOW)

| Temuan | Penutupan | Bukti |
|---|---|---|
| H (dua review) `useTaskEvents` menyimpan event task lama saat `taskId` berganti | state dikunci per `taskId` (adjust-during-render) + `lastSeqRef` direset | test A→B; mutan → merah |
| H (dua review) celah `seq` diterima dan resume melompatinya | frame di atas `lastSeq + 1` tidak dikirim; putus lalu sambung dari `lastSeq` (replay DB). Backend: `seq = tasks.event_seq + 1` dalam transaksi, jadi tanpa lubang | test 1, 3 → `after_seq=1`, hasil `[1,2,3]`; mutan → merah |
| H error stream dibuang; "disconnected" menyesatkan setelah 401/403/404 | status `failed` + `error` (kode dari envelope) + `uxState` + `reconnect()`; fatal 400/401/403/404/410/422 | test 6 status fatal, kode `CAPABILITY_DISABLED`, `retry()` |
| H tanpa `errorElement`: stack trace React Router tampil | `RouteErrorPage` (StateView + muat ulang, `requestId`) di root dan layout | test komponen melempar; mutan → merah |
| M backoff tidak naik (handshake mereset hitungan) | reset hanya setelah frame pertama | test jarak waktu membesar; test 200-lalu-tutup → `disconnected`; mutan → merah |
| M `onEvent` atau handler frame melempar → event hilang / dianggap error jaringan | event disimpan dulu; error handler dicatat sebagai frame invalid; stream berjalan terus | 2 test; 2 mutan → merah |
| M offline → query berhenti diam (`paused`) | `networkMode: "always"` | konfigurasi |
| M `uxStateForError` hanya per kode | fallback status 401/403/404/429/502/503/504 (juga untuk `bad_response`) | 9 baris test; mutan → merah |
| M (dua review) + AG-13 MEDIUM: penjaga path tembus `%2e%2e`, `.%2E`, `\`; SSE tanpa penjaga | `apiUrl` menolak `..`/`%2e`/`\`, memeriksa origin dan prefiks, dipakai juga oleh SSE; `apiPath` meng-encode segmen | 8 varian ditolak; path SSE → `failed` tanpa request; 2 mutan → merah |
| M timeout/abort saat baca body jadi `bad_response` | diklasifikasikan `timeout`/`aborted` | kode |
| M `Idempotency-Key` hilang saat retry | `ApiError.idempotencyKey` | test |
| M `FormData` di-JSON-kan | dikirim multipart | test; mutan → merah |
| M mutasi publik setelah logout gagal `csrf_missing` | satu GET `/auth/me` mengambil cookie pra-sesi | test bootstrap; mutan → merah |
| M cache tidak dibersihkan saat logout; tanpa 401 global | `useLogout` (`queryClient.clear()`); `onUnauthenticated` → `/login` | kode |
| M kontras fokus sidebar 2.0:1; danger gelap 2.0:1 | `--color-focus-on-dark` di `.on-dark`; `--color-on-danger` | token |
| M `Alert`/`Badge` hanya warna; tanpa `<h1>`/judul/fokus | ikon per tone; `<h1>` + `useDocumentTitle`; fokus ke `main` saat navigasi | test heading + judul |
| M fixture auth menyimpang (`project.read`) | `project:read`; nama test diperbaiki | test |
| M template literal lolos lint i18n | `no-restricted-syntax` untuk template literal anak JSX | fixture `lint:guards` |
| L (AG-13 + silent-failure) varian lint (eval, `createElement`, `innerHTML`, `insertAdjacentHTML`, `globalThis.WebSocket`, `EventSource`, `localStorage`, `fetch`) | aturan ditambah; 13 fixture `lint:guards` | `lint:guards` 13/13 |
| L (AG-13) EX-03 untuk image yang kita bangun sendiri | `apk del curl` + `brotli-libs>=1.2.1-r0` di Dockerfile; entri EX-03 `kodekantor/web` dihapus (gate memblokir entri yang tak terpakai, jadi CI membuktikannya) | CI `security-scan` |
| L (AG-13) undici 7.30.1 tidak tercatat | dicatat di tabel pengecualian umur spec | spec |
| L `immutable` pada 404 `/assets/` | `always` dihapus untuk lokasi itu | config |
| L test di luar `__tests__` tidak dijalankan | include `src/**/*.{test,spec}.{ts,tsx}` | vite.config |
| L direktori fixture tertinggal | `.gitignore` + `rmdir` di skrip | skrip |
| L `z.uuid()` menolak id non-RFC; `EmptySchema.strict()` | `z.guid()`; `z.object({})` | test id non-RFC |

Bukti setelah perbaikan: format, lint, `lint:guards` (13/13), dan typecheck bersih; **114 test**; 15 mutan baru semuanya merah; `infra/tests` OK.

Ditunda ke WP-1.4b:
- primitif `CostLabel`/`AiBadge`/`ApprovalDialog`;
- kunci i18n bertipe dan `jsx-a11y`;
- `lazy()` per route;
- respons blob/text;
- skema payload per tipe;
- stream berhenti pada status terminal task;
- batas event di memori;
- matriks browser.

Review delta @ 31aff5b:
- `kk-frontend-reviewer`: **BLOCK dicabut (APPROVE)**. Keempat HIGH diverifikasi tertutup langsung: ganti task, celah seq `[1,2,3,4]` lewat replay, 403 `capability_disabled` tanpa retry, error boundary. Badai backoff turun dari 37 ke 6 koneksi per 400 ms.
- AG-13: **SIGNED OFF**, syarat 1 terpenuhi: CI `security-scan` @ 31aff5b menunjukkan `kodekantor/web:dev: alpine 3.24.2, 1 results, 0 HIGH/CRITICAL findings` dan `gate: PASS`. Perbaikan brotli/curl terbukti, dan EX-03 untuk `web` tidak diperlukan lagi.

Temuan sisa dari kedua review delta, ditutup di commit berikutnya:

| Temuan | Penutupan | Bukti |
|---|---|---|
| AG-13 MEDIUM sisa: tab/LF/CR pada path mentah dibuang parser, sehingga `.\t.` menjadi `..` | `apiUrl` menolak karakter kontrol **dan** setiap path yang ditulis ulang parser (`url.pathname` harus sama dengan `API_BASE + path`) | test `.\t.`, `\n`, `\r`, spasi; query string tetap jalan; `apiPath(".\t.")` → `.%09.` |
| AG-13 LOW: `window.fetch`/`globalThis.fetch` lolos lint | selector `MemberExpression` fetch/XMLHttpRequest di luar `src/api` | fixture ke-14 `lint:guards` |
| frontend M-low: stream idle yang sehat (hanya ping) menumpuk kegagalan; duplikat replay mereset hitungan | koneksi yang hidup ≥ `healthyAfterMs` (15 dtk) dianggap sehat; hanya frame **baru** yang mereset | 2 test; 2 mutan → merah |
| frontend LOW: dua mutasi pra-sesi sekaligus → dua GET → dua cookie berbeda | satu GET bersama (promise in-flight) | test 3 mutasi → 1 GET; mutan → merah |
| frontend LOW: aksi "Masuk" memuat ulang halaman; halaman error tanpa `<h1>`; teks disconnected menjanjikan sambung otomatis | aksi `unauthenticated` → `/login`; `StateView titleAs="h1"`; teks "Periksa jaringan Anda, lalu coba lagi" | test heading; mutan → merah |
| LOW: komentar entri docker-socket-proxy ikut terhapus | dikembalikan | TOML |

Tetap ditunda ke 1.4b:
- `onUnauthenticated` yang sadar route publik dan `?next=`. Ini harus aman dari open redirect.
- Stream berhenti pada status terminal, dan batas event di memori. Keduanya **sebelum layar task dirilis**.
- Item 1.4b lain di tabel sebelumnya.

Bukti setelah perbaikan: lint, `lint:guards` (14/14), typecheck, dan format bersih; **122 test**; 4 mutan baru merah.

### WP-1.4b (🔒 sesi) — layar auth, penjaga sesi, menu pengguna (FR-001–006, AC-01 bagian UI, PRD v2.2 §4 layar 1)

Spec: `docs/superpowers/specs/2026-10-31-wp-1.4b-auth-screens-design.md`. Plan: `docs/superpowers/plans/2026-10-31-wp-1.4b-auth-screens.md`. Cakupan: konflik #63 (layar dashboard/projects/agents/approvals ikut WP backend-nya).

| Pemeriksaan | Hasil aktual |
|---|---|
| `format:check`, `lint` (+ `jsx-a11y` recommended), `typecheck` (kunci i18n bertipe) | bersih |
| `lint:guards` | 14/14 aturan kontrak menolak pelanggarannya |
| `npm test` | **243 test** di 16 file (sebelumnya 122): `safeNext` 36, `zodResolver` 3, login 25, penjaga sesi + 401 global 11, menu + ganti password 13, lupa/reset 13, `useLogout` 3, sesi 4, klien API (+`Retry-After`, bootstrap CSRF) |
| Mutan | putaran 1: 29 mutan, 5 selamat → 3 test ditambah, 2 kode tak berguna dihapus (penjaga `isPending`, `isFetching`); putaran 2 (perbaikan review): 20 mutan + 3 mutan konfigurasi nginx/Caddy; semuanya merah |
| `npx vite build` | JS 635 kB (200 kB gzip), naik dari 441 kB (138 kB gzip): zod 85 kB pertama kali masuk bundle (layar pertama yang memanggil API; zod diwajibkan `frontend.md`), react-hook-form 31 kB, Radix Dialog ±25 kB. Peringatan Vite >500 kB dibiarkan terlihat; pemecahan per route di WP yang membawa Monaco |
| `npm audit --omit=dev --audit-level=high` | 0. Dev: 13 moderate (minimatch lewat ESLint; `jsx-a11y` menambah satu dependen) |
| `python3 -m unittest discover -s infra/tests` | 111 OK (1 skip), termasuk `test_reset_token_hygiene.py` (5) |
| Backend nyata + Vite + Chromium (Playwright), DB `kodekantor_live`, owner `admin@localhost` lewat `create-owner` | `/projects?tab=tasks` tanpa sesi → `/login?next=…`; password salah → pesan generik, fokus ke ringkasan; validasi tanpa request; login → kembali ke `next`; cookie `kk_session` HttpOnly + `kk_csrf`, SameSite=Lax; ganti password 403 lalu sukses; keluar → cookie habis; Back setelah keluar → login lagi; lupa → pesan generik; tautan reset dari log dev → URL menjadi `/reset-password` (REPLACE), 11 karakter ditolak lokal, reset → `/login` dengan pesan → login dengan password baru; tautan bekas → "tidak valid"; **API dimatikan → Keluar: tetap di app dengan "Gagal keluar: sesi masih aktif", cookie sesi masih ada; API hidup → coba lagi → `/login`, cookie habis** |
| nginx `web` (digest dipin) + Caddyfile asli di container | konfigurasi lama: token muncul 2× di access log (request line + Referer aset) → baru: 0×, juga untuk `/RESET-PASSWORD/…`; `Referrer-Policy: no-referrer` di `/reset-password*`, `same-origin` di path lain, header keamanan lain tetap; `caddy validate` → Valid |

Temuan saat menjalankan:
- **Open redirect di draf `safeNext`:** `"/..//evil.test"` lolos pemeriksaan awal dan menjadi `//evil.test` setelah diurai. Tertangkap test merah sebelum commit.
- **Email reset tidak ada di produksi** (konflik #64): teks tidak lagi menjanjikan pengiriman.
- **Validasi lokal lebih ketat dari server akan mengunci owner:** `z.email()` menolak `admin@localhost`; aturan disamakan dengan backend (`@`, ≤ 320). Panjang password dihitung per code point seperti Python.
- **Bug backend di luar cakupan [Pasti]:** `RedactingFilter` (`backend/app/core/logging.py:41`) mengosongkan `record.args`, sedangkan `AccessFormatter` uvicorn membongkarnya, sehingga setiap baris access log menjadi traceback "--- Logging error ---" (terlihat di uvicorn lokal dengan CMD yang sama dengan image). Test `tests/unit/test_errors.py:192` tidak menangkapnya karena memakai pesan tanpa args. Dicatat di HANDOFF untuk WP-1.6.

#### Review WP-1.4b @ f7f21fa/250b716: `kk-frontend-reviewer` (WARN, 4 SHOULD, 5 NIT), `kk-silent-failure-hunter` (2 HIGH, 3 MEDIUM, 8 LOW), AG-13 `kk-security-reviewer` (**SIGNED OFF dengan syarat**: 3 MEDIUM, 3 LOW)

| Temuan | Penutupan | Bukti |
|---|---|---|
| AG-13 M + frontend S + silent L1: password tertinggal di MutationCache 5 menit | `gcTime: 0` pada mutasi login, reset, ganti password | test cache mutasi kosong setelah login dan setelah dialog ditutup; 2 mutan → merah |
| AG-13 M + frontend S + silent H2: logout gagal diam-diam berakhir di `/login` saat sesi masih hidup | tetap di app dengan pesan dan coba lagi; cache tetap; 401 → `/login` polos; `useLogout` membersihkan hanya bila sesi berakhir | 3 kasus (500, `CSRF_FAILED`, jaringan) + 401 + 3 test hook; Chromium dengan API mati; 3 mutan → merah |
| AG-13 M: token reset di access log nginx dan Referer aset same-origin | nginx: `log_format kk_redacted` tanpa Referer, path reset disamarkan (tanpa beda huruf); Caddy: `no-referrer` untuk `/reset-password*`, header global menjadi default `?Referrer-Policy` | container: 2× → 0×; `infra/tests/test_reset_token_hygiene.py`; 3 mutan konfigurasi → merah. **Syarat AG-13 yang masih terbuka:** token pindah ke fragment (`#token`) sebelum jalur pengiriman tautan mana pun (email atau admin/CLI, konflik #64) di-merge |
| frontend S + silent H1: teks masih menjanjikan email | subjudul, tombol, pesan (nada info), `noToken` ditulis ulang | test teks; Chromium |
| frontend S + silent M1: setiap 403 ganti password = "kata sandi salah" (juga `CSRF_FAILED`) | `describeError` memilih teks dari `code`; `FORBIDDEN` → "salah atau dikunci"; reset 400 hanya `BAD_REQUEST`; 409 hanya `CONFLICT` | test `CSRF_FAILED`, `PATH_VIOLATION`; 3 mutan → merah |
| silent M2: tanpa jawaban pada reset/ganti → ulangan menyesatkan | badan pesan "hasil belum pasti: kata sandi mungkin sudah berubah" | 2 test; mutan → merah |
| silent M3: login 200 tanpa cookie tersimpan → kembali ke form kosong tanpa kata | `/auth/me` sesudah login; 401 → "browser tidak menyimpan sesi"; sukses mengisi cache | test; mutan → merah |
| AG-13 L + frontend NIT + silent L7: `/LOGIN`, `/%6Cogin`, `/RESET-PASSWORD/x` lolos `isPublicPath` | decode + huruf kecil; gagal decode = publik | 7 kasus baru; 2 mutan → merah |
| silent L2: kunci error tak dikenal tersembunyi | `KEYS: Record<AuthErrorKey, true>` (kunci baru tanpa entri = typecheck error); `console.error` untuk pesan bukan kunci | test unit; mutan → merah |
| silent L3: bootstrap CSRF menelan error jaringan | kegagalan GET bootstrap → `network`/`timeout` (layar "terputus"), bukan `csrf_missing` | test; mutan → merah |
| silent L4: 429 dari gateway kehilangan `Retry-After` | `retryAfterSeconds` juga pada `bad_response`; teks 429 dari status | test halaman 429 HTML |
| silent L5: sesi habis tanpa penjelasan | pemberitahuan `sessionExpired` (handler 401 global; `/auth/me` `SESSION_EXPIRED`), tidak untuk kunjungan pertama | 3 test; 2 mutan → merah |
| silent L8: pemberitahuan muncul lagi saat muat ulang/Back | dibaca sekali, lalu state entri riwayat dihapus | test; mutan → merah |
| frontend NIT: `zodResolver` membuat kunci datar | `set`/`get` React Hook Form; isu objek → `root` | test bersarang; mutan → merah |
| frontend NIT: fokus hilang setelah sukses lupa password | fokus ke pesan | test; mutan → merah |
| frontend NIT: "1 seconds"; header meluap | kunci plural `rateLimited_one/_other`; nama `truncate` | typecheck; screenshot |
| AG-13 L: "tidak tersimpan di riwayat" | spec: hanya riwayat sesi tab; riwayat global = risiko sisa yang diterima | spec |
| AG-13 L (info): 13 moderate dev | dipantau | — |

Tidak ditutup (alasan):
- **silent L4 sebagian:** halaman 401 HTML dari proxy pada login tampil sebagai "sesi berakhir". Hanya terjadi pada gateway yang salah konfigurasi.
- **silent L6:** 403/404 dari `/auth/me` tanpa tombol aksi, karena `StateView` hanya memberi aksi untuk state yang bisa dipulihkan. Juga hanya pada salah konfigurasi.
- Hitung mundur `Retry-After` dan "ganti email" setelah sukses lupa password: kosmetik.

Review delta AG-13 @ db1872a (`frontend/` dan `infra/` identik dengan 2c0e7b5): **SIGNED OFF** 🔒. Syarat merge dari review pertama terpenuhi.
- **Diverifikasi dengan probe sendiri:**
  - MutationCache kosong begitu app shell terpasang.
  - Logout:
    - 503, `CSRF_FAILED`, atau jaringan putus → tetap di app, alert tampil, cache dipertahankan;
    - 401 atau 200 → `/login`, cache dikosongkan.
  - nginx dan Caddy dengan digest dipin:
    - `/reset-password/<t>`, `/RESET-PASSWORD/<t>`, slash di akhir, dan query → `[redacted]`;
    - `no-referrer` hanya di path reset;
    - CSP dan XFO tetap terpasang.
  - Fuzz diferensial `isPublicPath` terhadap `matchRoutes`: 132.240 varian, 0 bypass.
- **CI @ db1872a:** 9/9 hijau.
  - gitleaks: no leaks found. Fingerprint fixture token sintetis ditambahkan ke `.gitleaksignore`.
  - Semgrep: 272 file, 6 WARNING. Semuanya kode backend/sandbox lama.
  - Trivy: `kodekantor/web:dev` 0 HIGH/CRITICAL; `gate: PASS`.
- **LOW baru:** masking memakai `$request_uri` mentah, jadi tautan yang ditulis ulang (`/%72eset-password/<t>`, `//reset-password/<t>`) tercatat apa adanya. `$uri` tidak bisa dipakai karena `try_files` mengubahnya menjadi `/index.html` sebelum log ditulis. Batas ini kini didokumentasikan di `test_reset_token_hygiene.py`. Server hanya menerbitkan bentuk kanonik. Penutup tuntasnya adalah syarat fragment di bawah.
- **INFO:** mutation reset kini juga punya test cache kosong; mutan `gcTime` reset → merah.

Syarat AG-13 yang terbawa:
- token reset dipindah ke fragment (`/reset-password#<token>`) sebelum jalur pengiriman tautan mana pun (email atau admin/CLI, konflik #64). Ini juga menutup LOW masking nginx dan kebocoran lewat perantara milik operator (CDN/WAF/proxy);
- stream berhenti pada status terminal task dan batas event di memori (dari WP-1.4a), sebelum layar task dirilis.


### WP-2.1a — projects core: create/list/read/update/archive, otorisasi berscope project (FR-012–014, FR-017, FR-018, FR-022, AC-01, AC-02 bagian create)

Spec: `docs/superpowers/specs/2026-11-02-wp-2.1-platform-services-design.md` (pembagian 2.1a–2.1e dan rancangan 2.1a). Plan: `docs/superpowers/plans/2026-11-02-wp-2.1a-projects-core.md`. Cakupan dan penundaan: konflik #65 (`git_https` ditolak sampai egress G4; WP-2.1b–e menyusul).

| Pemeriksaan | Hasil aktual |
|---|---|
| Backend `ruff check .`, `ruff format --check .`, `pyright`, `lint-imports` | bersih; 0 error; 3 kontrak dipertahankan |
| Backend `pytest -q -p no:randomly` (PostgreSQL 16 + Redis 7 lokal) | **1318 passed, 1 skipped** (sebelumnya 1292). Urutan terbalik (`tests/security/test_cross_project.py` lalu `tests/integration/test_projects.py`) → 71 passed |
| Mutan backend (perbaikan review) | 8 mutan: `commit_attempted=False`, kategori tersembunyi hanya `Cc`, rate limit selalu lolos, audit settings tanpa nilai, `sync_state` tanpa masalah repo, `open_tasks` memakai `TERMINAL`, route `/stack` tanpa `require_project_permission` → semuanya merah. Pola `q` di route dilepas → selamat, karena service juga menolak karakter kontrol (pertahanan berlapis, disengaja) |
| Frontend `format:check`, `lint`, `lint:guards`, `typecheck`, `vite build` | bersih; guard menolak pelanggarannya |
| Frontend `vitest run` | **278 test** di 18 file (sebelumnya 243) |
| CI @ bed63ac (sebelum perbaikan review) | 9/9 hijau. `clean-install`: "project smoke: created … from python-basic, first commit e48331a…". Trivy: image backend 50 HIGH tanpa fix (5 baru dari dependensi git: `libcurl3t64-gnutls`, `perl`, `perl-modules`, `libperl`), lolos lewat EX-02 (menunggu PO); `gate: PASS`. Semgrep: 284 file, 6 WARNING lama |
| Backend nyata + Vite + Chromium, DB `kodekantor_live` | create blank dan template, daftar, cari, arsip/aktifkan, `git log` di workspace cocok; user lain melihat daftar kosong dan 404 di URL project |
| CI @ cd34fbc (setelah perbaikan review) | **9/9 hijau.** `clean-install`: smoke yang diperketat → "project smoke: created 6feed4a1-… from python-basic, first commit 030927e4…" (commit di volume = jawaban API, project ada di daftar); restore drill memulihkan repo hasil API, `git fsck` bersih. `security-scan`: `kodekantor/backend:dev` debian 13.7, 50 HIGH, semuanya tanpa fix (perl/libcurl dari git, util-linux, ncurses, systemd, sqlite), lolos lewat EX-02 (menunggu PO), `gate: PASS (0 blocking)`; Semgrep 285 file, 6 WARNING lama; gitleaks "no leaks found"; `npm audit` 0 |

#### Review WP-2.1a @ 0ac5f13: `kk-backend-reviewer` (**BLOCK**: 2 BLOCK, 8 SHOULD, 9 NIT), `kk-frontend-reviewer` (3 SHOULD, 6 NIT), `kk-silent-failure-hunter` (1 HIGH, 7 MEDIUM, 9 LOW), AG-13 `kk-security-reviewer` (**NOT SIGNED OFF**, tanpa temuan pemblokir: 9 LOW; menunggu bukti T8 di CI dan delta review)

| Temuan | Penutupan | Bukti |
|---|---|---|
| backend B1 + silent M7: `open_tasks` menghitung task `completed`/`failed` | `services/task_stats.py`: open = semua status kecuali `completed, failed, cancelled, rejected`. Spec diperbarui ("non-terminal" ≠ `TERMINAL` di `workflow.states`) | `test_open_tasks_counts_only_unfinished_tasks` (satu task per status → 9); mutan `TERMINAL` → merah |
| backend B2 + silent M2 + AG-13 LOW (cleanup): invarian all-or-nothing pecah di 3 jalur | pembersihan sebagai task yang di-shield. Bila `COMMIT` sendiri gagal, sesi baru memutuskan apakah folder disimpan. Bila tidak, `rmtree` dengan `onexc` yang mencatat log. `folder_may_exist` diset sebelum `mkdir`. `close()` sesi yang melempar tetap diikuti pembersihan | 3 test: commit sampai lalu melempar → baris + folder tetap; `close()` melempar → folder hilang, 0 baris; cancel di tengah git → 0 baris, 0 folder. Mutan `commit_attempted=False` → merah |
| backend S1 + AG-13 LOW: `ProjectAccess` tidak dibuat | `api/deps.py`: `require_project_permission(perm)` (404 di luar scope, 403 tanpa izin) di setiap route `{project_id}`; service tetap memeriksa ulang; `current_actor` membawa IP klien | `test_every_project_route_has_the_project_door` menelusuri router, termasuk route tersembunyi (saran AG-13); mutan route tanpa pintu → merah |
| backend S2 + AG-13 LOW (DoS) + silent L6: koneksi DB dan advisory lock dipegang selama git; satu user bisa memperlambat semua | `CreateGate` per app: satu create per owner, 4 per proses, yang menunggu tanpa koneksi. 20 create/user/10 menit (429 + `Retry-After`, Redis mati → 503). `lock_timeout` 10 s → 429. Git pada GET/PATCH/arsip setelah sesi ditutup/commit | `test_creates_are_rate_limited_per_user`; mutan → merah |
| backend S3 + AG-13 (catatan): daftar tanpa pagination | `page`, `page_size` (≤ 200, default 50), `meta {page, page_size, total}`; frontend: `?page=` di URL, navigasi halaman, halaman di luar jangkauan pindah ke halaman terakhir; `meta` tidak valid → error | `test_list_is_paginated`; 3 test layar (pindah halaman, filter → halaman 1, `meta` hilang) |
| backend S4: `q=%00` → 500 | pola `Query` + cek service → 422 | `test_search_refuses_control_characters` |
| backend S5: `list_templates()` blocking di event loop | katalog dibaca sekali saat startup (`load_templates` di lifespan, `to_thread`), lalu cache | review kode; suite |
| backend S6: celah test | 401 di semua route (dengan pasangan CSRF valid), `CSRF_FAILED` di POST/PATCH/arsip, replay `Idempotency-Key` → satu project, invarian di atas | `test_cross_project.py` +12 kasus, `test_projects.py` +12 test |
| backend S7 + AG-13 T8: belum ada bukti image dengan git | CI `clean-install` + Trivy @ bed63ac (tabel atas): 5 HIGH baru tanpa fix dari perl/libcurl, dalam cakupan EX-02 | log CI |
| backend S8 + AG-13 LOW (audit) + silent M4: audit settings tanpa nilai, tanpa IP; create gagal dan `git_https` ditolak tanpa jejak | `project.update` mencatat `{fields, settings:{key: nilai}}` hanya bila berubah. Semua event project membawa `ip`. Create gagal → log `project_create_failed` (tahap, alasan) + audit `result=error`; `git_https` → audit `result=denied` | assert audit di test PATCH, create, dan `git_https`; mutan → merah |
| silent H1 + backend N4: repo hilang/rusak tampil sehat | `repository.sync_state="error"`, `error=<kode>` (`repository_missing/_unreadable/_unsafe/_without_commit`), log level error, `repository_unsafe` diaudit; daftar mengecek folder; badge "Masalah repository" di layar | `test_a_missing_repository_is_reported_not_hidden` (GET, daftar, PATCH); test layar; mutan → merah |
| silent M1 + backend N5: create/update yang sudah commit bisa menjawab 500 | respons dibangun dari data yang sudah dimuat. `updated_at` dimuat di dalam transaksi; git setelah commit tidak pernah melempar | test PATCH dengan repo hilang → 200 |
| silent M3: kegagalan git → 409 disimpan idempotency 24 jam | 500 `GIT_ERROR` (kontrak §1 mengizinkan) | test diperbarui |
| silent M5/M6 + frontend S: hasil tak pasti, daftar basi, kunci idempotency | aturan satu key per body; key disimpan hanya selama hasil belum pasti (jaringan, 2xx tanpa envelope, halaman gateway 502/503/504, 409 `CONFLICT`); daftar di-invalidate `onSettled` tanpa ditunggu | test layar |
| AG-13 LOW: bidi/zero-width/C1 di nama project | Unicode `Cc/Cf/Zl/Zp` ditolak di service, route, dan skema frontend; author commit tanpa karakter itu | 3 kasus 422, test `_author`, test form; mutan → merah |
| AG-13 LOW + backend N2: lock sebelum keputusan izin | izin diputuskan dulu, baru `FOR NO KEY UPDATE` | review kode; matriks 404/403 |
| AG-13 LOW + backend N8: smoke script | password lewat stdin (`--data-binary @-`), id divalidasi UUID sebelum masuk `sh -c`, menolak `APP_DOMAIN` selain `localhost`, `fail` ke stderr, `last_commit` dibandingkan dengan `git log` di volume, project dicek di daftar | `bash -n`; dijalankan dengan domain lain → menolak; CI `clean-install` |
| AG-13 LOW: test bergantung urutan | query audit difilter `resource_id` | urutan terbalik → 71 passed |
| backend N1: author hanya tanda baca | jatuh ke bagian lokal email, lalu "KodeKantor user" | `test_author_is_what_git_accepts_and_a_reader_sees` |
| backend N3: spec `CONFLICT` vs kode `INVALID_TRANSITION` | spec diperbarui ke `INVALID_TRANSITION` | spec |
| backend N6 + silent L1: PATCH no-op diaudit; null dibuang diam-diam | `settings: null` dan kunci `null` → 422; audit hanya bila berubah | test PATCH |
| frontend 3 SHOULD + 6 NIT | sinkron kotak cari dengan URL, loading bukan "kosong", pengumuman arsip + fokus, teks error arsip per kode, ringkasan error field dari server, teks tanpa template, path terpusat (`lib/paths.ts`), panjang per code point | test layar per butir |

Temuan saat menjalankan:
- **Semgrep memblokir perbaikan saya sendiri** (CI @ 37c34f1): `text(f"SET LOCAL lock_timeout = …")` (`avoid-sqlalchemy-text`). Nilainya konstanta modul, jadi tidak bisa diinjeksi, tetapi gate-nya benar. Diganti dengan `set_config('lock_timeout', :timeout, true)` ber-bind (cd34fbc). Test baru menahan advisory lock owner dari koneksi lain: hasilnya 429 dalam batas waktu. Mutan dengan timeout mati → gagal dalam 15 s, tidak menggantung.

Tidak ditutup (alasan):
- **AG-13 LOW, role global di project yang diberi grant** (admin global + `readonly` di project X → bisa menulis X): perilaku persis API_CONTRACTS §2. **Keputusan PO:** biarkan, atau batasi role global dengan grant project. `test_a_global_role_counts_inside_a_project_it_was_granted` mengunci perilaku sekarang sampai PO memutuskan.
- **backend N7:** `repo_path` diturunkan dari id, bukan dari `workspace_ref`. Untuk tier S hasilnya sama; tier M (workspace store) harus membacanya.
- **backend N9:** route tanpa `response_model` (pola repo yang sama dengan `auth.py`).
- **silent L3 sebagian, L8, L9:** "Belum terdeteksi" pada stack kosong, arsip tanpa peringatan task berjalan, slug generik untuk nama non-Latin. Bersifat kosmetik atau informasional; arsip vs task berjalan diatur WP-3.1.
- **AG-13 [Menebak]:** cancel saat `to_thread(materialize)` dapat membiarkan thread salin masih menulis ketika `rmtree` berjalan. Kegagalan hapus di-log per path; penyapu folder yatim menyusul (catatan di bawah).

#### Delta review WP-2.1a: `kk-backend-reviewer` @ 37c34f1 (**WARN**: B1, B2, S1–S8, N1, N2, N6 CLOSED; 1 SHOULD, 6 NIT), AG-13 @ cd34fbc (**SIGNED OFF 🔒**, 2 LOW terbuka)

| Temuan | Penutupan | Bukti |
|---|---|---|
| backend SHOULD: sifat `_settle` (cancel kedua) dan `CreateGate` tidak dites; test cancel sekali juga lolos tanpa shield | `test_a_second_cancel_does_not_stop_the_cleanup`, `tests/unit/test_create_gate.py` (batas proses, satu per owner, cancel acak 100 putaran, holder dibatalkan), test lifespan | mutan `_settle` tanpa task/shield → merah; mutan tanpa drain → merah |
| backend NIT: cleanup yang crash mengganti error asli (juga `CancelledError`) | `_settle` menangkap `Exception`, mencatat `project_create_cleanup_crashed` lewat done-callback, dan mengembalikan False (error asli tetap) | `test_a_crashing_cleanup_never_replaces_the_create_error` |
| backend NIT: cleanup tidak ditunggu saat shutdown | `drain_cleanups()` di lifespan sebelum `aclose` (30 s; sisa di-log) | test lifespan: shutdown menunggu cleanup |
| backend NIT: COMMIT yang ternyata berhasil tetap 500 → retry membuat project kedua, audit success + error | baris dicek dulu. Bila ada → log warning `project_create_commit_reply_lost`, jawab 201 dengan project yang sudah dibangun sebelum COMMIT, tanpa audit error | `test_a_commit_whose_reply_was_lost_answers_with_the_project` (201, `last_commit` = HEAD, audit hanya `success`) |
| backend NIT: f-string di `text()` | sudah ditutup di cd34fbc (Semgrep) | CI |
| backend NIT: dua definisi status "selesai" | `workflow.states.FINISHED` (publik) dipakai `task_stats` | suite |
| backend NIT kecil (`total` bisa selisih satu di READ COMMITTED; `limiter=None` mematikan batas untuk pemanggil non-HTTP; test memakai nama privat) | dibiarkan: perilaku pagination offset yang biasa; `None` disengaja dan dikomentari | — |
| AG-13 LOW: CVE dari git di image backend bergantung pada EX-02 yang teksnya tidak menyebut curl/perl | baris EX-02 di DECISIONS ditambah analisis keterjangkauan untuk libcurl dan perl (tanpa operasi remote, `api` tanpa egress, tanpa perl). Dievaluasi ulang saat `git_https` | DECISIONS EX-02. **Bila PO menolak EX-02, bagian T8 sign-off gugur** |
| AG-13 LOW: role global di project yang diberi grant | keputusan PO (lihat "Tidak ditutup") | test mengunci |

- **Hasil lokal setelah putaran ini:** backend `pytest -q -p no:randomly` → **1325 passed, 1 skipped**; urutan terbalik (security → integration → unit gate) → 78 passed; ruff, pyright, dan lint-imports bersih.
- **Sign-off AG-13** berlaku untuk cd34fbc. Commit putaran ini mengubah `services/projects.py` dan `main.py`, jadi delta review AG-13 diminta lagi.
- **Delta AG-13 @ acdd4b6: SIGNED OFF 🔒.**
  - CI acdd4b6 9/9 hijau. Backend CI "1326 passed"; smoke "created 906e7ca4-… from python-basic"; Trivy `gate: PASS`, backend 50 HIGH tanpa fix (EX-02), 0 CRITICAL.
  - Ekspor bersih dengan DB sendiri: 1325 passed, 1 skipped; urutan terbalik 90 passed.
  - LOW baru: teks EX-02 keliru menyebut `worker` tanpa egress (`worker` ada di `outbound`) dan hanya menyebut `protocol.allow=never` (adapter juga memasang `protocol.https.allow=always`). Teks sudah dikoreksi. Mitigasinya tetap berlaku, karena tidak ada perintah remote dan allowlist config menolak kunci promisor/partial clone/submodule/insteadOf (diuji AG-13). Perbaikan khusus dokumen tidak butuh delta review.
  - Sign-off ini hanya untuk acdd4b6. Commit berikutnya ke `services/projects.py`, `api/deps.py`, `routes/projects.py`, `main.py`, atau `backend/Dockerfile` butuh delta review lagi.

AG-13, catatan di luar WP ini:
- Di Python 3.13, `tests/unit/test_paths.py::test_deep_symlink_chain_is_a_violation` gagal (DID NOT RAISE `PathViolation`). CI memin `UV_PYTHON=3.12`, sedangkan `.claude/rules/backend.md` menyebut "CI juga 3.13" (konflik #66). `backend/` tidak punya `.python-version`.
- `_audit_unsafe` menulis audit di setiap GET untuk repo yang dirusak, dan setiap `GET /projects/{id}` menjalankan git tanpa rate limit. Keduanya belum terjangkau, karena belum ada yang menulis `.git`. Ditinjau ulang saat sandbox mendapat akses repo.

Catatan untuk WP berikutnya (dari review, belum diubah):
- 2.1b/`git_https`: ekstrak `reserve_slug` dari create. Sanitasi `RepositoryOut.error` bila berasal dari remote.
- 2.1c: kunci per repo untuk commit/PUT. Kebijakan status untuk project `archived` dan `deleting_pending_approval` (PATCH masih jalan saat menunggu approval hapus; WP-3.1 harus membuat rename menggantikan approval `project_delete`). Simpan `sync_state=error` secara persisten. Siapkan penyapu folder yatim.
- Hapus project harus menghapus workspace. `stack` tidak pernah diperbarui setelah create.
- Sandbox: `.git` ada di dalam `repo/`. Mount `repo/` ke sandbox harus read-only atau tidak ada. `.kk/` belum di-exclude dari git (`commit_all` memakai `add -A`), bertentangan dengan SECURITY_MODEL §4.

### WP-2.1b (🔒 arsip) — project dari arsip: unggah streaming, job import di worker (FR-015, AC-02, T2, T4, T9, T10)

Spec: `docs/superpowers/specs/2026-11-02-wp-2.1b-archive-import-design.md`. Plan: `docs/superpowers/plans/2026-11-02-wp-2.1b-archive-import.md`. Konflik baru: #67 (sumber `upload`, alasan 409, kode `error`), #68 (HTTP 408 untuk unggahan macet/putus).

| Pemeriksaan | Hasil aktual |
|---|---|
| Backend `ruff check .`, `ruff format --check .`, `pyright`, `lint-imports` | bersih; 0 error; 3 kontrak dipertahankan |
| Backend `pytest -q` (PostgreSQL 16 + Redis 7 lokal) | putaran review: **1402 passed, 1 skipped**; urutan terbalik (`test_archive_import_http` → `test_cross_project` → `test_project_imports` → `test_celery_app`) → 115 passed. Putaran delta: **1415 passed, 1 skipped** |
| Mutan backend (putaran review) | 13 mutan: tanpa `flock`, tanpa sapu, `_is_ready` dimatikan, tanpa `keep_alive` di `finish_import`, tanpa pengembalian `repo/` saat commit gagal, `_abort` walau retry, rate limit sebelum cek status, tanpa batas boundary, tanpa perpanjangan lock saat streaming, tanpa `ClientDisconnect`, tanpa idle timeout → semuanya merah. Dua selamat dengan alasan: cek `lexists(repo)` sebelum publikasi (rename ke folder berisi tetap gagal `ENOTEMPTY`; klaim "tidak menghapus `repo/` asing" tetap terbukti) dan `keep_alive` di route pada test lock-hilang (`finish_import` juga menangkapnya; test perpanjangan lock ditambahkan dan membunuh mutan itu) |
| Frontend `format:check`, `lint`, `lint:guards`, `typecheck`, `vite build` | bersih |
| Frontend `vitest run` | **313 test** di 21 file (sebelumnya 278 di WP-2.1a) |
| CI @ fc52a8f (sebelum putaran review) | 9/9 hijau. `clean-install`: "project smoke: imported 4bdb1cb3-… from smoke.zip through the worker" (lewat Caddy, job worker sungguhan); restore drill semua PASS. `security-scan`: Semgrep 297 file, 6 temuan lama, `gate: PASS (0 blocking)`; `kodekantor/backend:dev` 50 HIGH tanpa fix (EX-02); pip-audit "No known vulnerabilities found"; `npm audit` 0; gitleaks "no leaks found" |
| CI @ 6e4a06e (putaran review) | **9/9 hijau.** `backend-test` "1403 passed"; `frontend` "Tests 313 passed (313)". `clean-install`: "project smoke: imported e626aa45-… from smoke.zip through the worker", restore drill semua PASS. `security-scan`: Semgrep 299 file, 6 temuan lama, `gate: PASS (0 blocking)`; `kodekantor/backend:dev` 50 HIGH tanpa fix, lolos lewat EX-02 yang **masih menunggu persetujuan PO**; pip-audit "No known vulnerabilities found"; `npm audit` 0; gitleaks "no leaks found" |
| Mutan putaran delta | 14 mutan, semuanya merah: claim tanpa row lock, tanpa `_take_back`, sapu tanpa cek penanda, tanpa `_keep` setelah ekstraksi, tanpa `_keep` sebelum publikasi, `_complete` dan `_settle_failure` tanpa `FOR NO KEY UPDATE`, `abort_import` tanpa shield, tanpa `_abort` saat `acquire` melempar, `_TRANSIENT` tanpa `ConnectionError`, tanpa audit job mati, penanda tidak dihapus setelah commit masuk, `rmtree` pada symlink, tanpa batas 30 menit |
| Backend nyata + Vite + Chromium | zip valid → `repo/` dengan commit "Import from archive kalkulator-main.zip", author pengunggah, folder pembungkus di-strip; zip berisi `.git` → alasan `git_dir` tampil dengan saran `git archive`; unggah ulang → workspace |

#### Review WP-2.1b @ fc52a8f: `kk-backend-reviewer` (WARN: 5 SHOULD, 6 NIT), `kk-frontend-reviewer` (**BLOCK**: 1 BLOCK, 6 SHOULD, 7 NIT), `kk-silent-failure-hunter` (8 MEDIUM, 10 LOW), AG-13 `kk-security-reviewer` (**SIGNED OFF 🔒** @ fc52a8f: 1 MEDIUM, 3 LOW, 3 INFO)

| Temuan | Penutupan | Bukti |
|---|---|---|
| AG-13 MEDIUM (T9) + silent B4/B6 + backend S3: worker yang mati setelah `repo/` dipublikasikan mengunci project selamanya; `.part`, staging, dan folder kerja tidak pernah disapu | **publikasi terakhir:** ekstraksi, git, dan deteksi stack di `.import-<job_id>`; rename ke `repo/` di dalam transaksi `ready`. **Sapu** di `begin_import` saat lock dipegang dan project belum `ready`: isi `uploads/`, `.import-*`, `..import-*`, `.repo.importing-*`, `repo/` tanpa commit. Gagal menyapu → 409 `cleanup_failed` | `test_a_new_upload_clears_what_an_interrupted_import_left` (skenario AG-13 + job lama terlambat → `skipped`); `test_a_sweep_that_cannot_clear_refuses_the_upload`; mutan tanpa sapu → merah |
| backend S1: dua salinan satu job merusak import yang berhasil | `flock` eksklusif pada arsip per run. Salinan kedua → `skipped` tanpa menyentuh apa pun; kernel melepasnya saat proses mati, jadi redelivery setelah OOM tetap berjalan (kunci Redis ber-TTL akan memblokirnya, karena itu tidak dipakai) | `test_two_runs_of_one_job_at_once_finish_it_once` (`["ready","skipped"]`, satu audit success); mutan tanpa `flock` → merah |
| backend S2: `rmtree` atas `repo/` berdasarkan dugaan | job hanya menghapus yang dinamai `job_id`-nya. `repo/` yang sudah ada → `import_failed`, tidak disentuh | `test_the_job_never_removes_a_repo_folder_it_did_not_publish`, `test_a_killed_runs_leftovers_go_and_the_job_runs_again` |
| silent B1 + B5 + B13: Redis/DB error → `skipped` dan arsip dibuang; `mark_failed` menelan kegagalan; tanpa batas waktu | `ImportRetry` untuk hasil tak pasti (Redis/DB tidak menjawab, kegagalan tak tertulis, commit tak pasti): arsip dan lock dipertahankan, Celery `autoretry_for` 5× backoff 5–120 s, `time_limit` 40 menit (< TTL lock 45 menit) | `test_when_redis_cannot_answer_the_job_is_retried_with_its_archive`, `test_when_a_failure_cannot_be_recorded_the_job_is_retried`, `test_a_commit_that_fails_takes_the_repository_back_and_retries`; `tests/unit/test_celery_app.py::test_import_job_is_registered_with_retries_and_a_time_limit` |
| silent B2 + AG-13 LOW + backend NIT1: lock tidak pernah diperpanjang atau diperiksa; tanpa idle timeout | `import_lock.refresh` (compare-and-expire). Diperpanjang tiap 60 s selama streaming, di `finish_import` di bawah lock baris (hilang → 409 `import_expired`), saat job mulai, setelah ekstraksi, dan sebelum publikasi. Idle 60 s → 408 `upload_stalled`. Job yang lock-nya kedaluwarsa tanpa pengganti → `error = import_expired` + audit | `test_a_slow_upload_keeps_its_lock_while_it_streams`, `test_an_upload_whose_lock_expired_is_refused_when_it_finishes`, `test_an_upload_that_loses_its_lock_midway_is_refused`, `test_an_upload_that_stalls_is_408_and_the_key_stays_free`, `test_a_job_whose_lock_expired_with_nobody_after_it_fails_visibly` |
| silent B7 + AG-13 LOW (T10): jejak audit berhenti di `import_requested` | kegagalan ditulis bersama audit `project.import result=error` dalam satu transaksi (enqueue gagal `import_not_started`, semua kegagalan job); job yang disalip → audit `import_superseded` | assert audit di `test_rejects_over_http` (26 kasus), enqueue gagal, job basi, lock kedaluwarsa |
| silent B8: jawaban commit hilang → `repo/` dihapus padahal `ready` | status dibaca ulang; `ready` → `repo/` dipertahankan; tidak pasti → `ImportRetry` | `test_a_commit_whose_reply_is_lost_keeps_the_repository`; mutan → merah |
| silent B9: lock tertinggal bila `acquire` melempar setelah SET | `_abort` (compare-and-delete) di jalur error `acquire` | review kode |
| silent B10: thread broker menggantung | `broker_transport_options` socket timeout 5 s / connect 2 s | test unit |
| silent B11 + backend NIT5: `ClientDisconnect` jadi traceback ERROR; penolakan tanpa log; arsip hilang tak terbedakan | `ClientDisconnect` → 408 `client_disconnected` (tidak disimpan idempotency) + log info; penolakan 409 di-log `project_import_refused`; `project_import_archive_missing` terpisah → `import_failed` | `test_a_real_disconnect_mid_upload_leaves_nothing_and_frees_the_key` (ASGI mentah, `http.disconnect`), `test_a_missing_archive_with_the_lock_held_fails_visibly` |
| backend S4: boundary panjang → 500 | `_boundary` menolak > 70 karakter (RFC 2046) → 422 sebelum lock | `test_a_boundary_longer_than_70_is_422_before_the_lock`; mutan → merah |
| backend S5 + AG-13 LOW (T4): celah test | stream idempotency (409 panjang beda, 413 panjang terdeklarasi tanpa membaca body), 413 HTTP (sink dan batas body total), body potongan 7 byte, rate limit 429/503, tar.gz dengan pembungkus lewat HTTP, registrasi task Celery | 8 test baru di `test_project_imports.py` + test unit |
| AG-13 LOW + backend NIT4: batas header multipart dari default library; floor `>=0.0.9` | `max_header_count=8`, `max_header_size=4224` eksplisit; `python-multipart>=0.0.32` | `pyproject.toml`, `uv.lock` |
| backend NIT2: rate limit terpakai sebelum cek status | urutan: status → rate → lock → status lagi | `test_the_upload_rate_limit_counts_only_uploads_that_could_be_taken` |
| backend NIT3: drift spec dan docstring | spec WP-2.1b ditulis ulang (argumen `filename`, alasan 409 baru, sapu, publikasi terakhir, retry, 408); docstring idempotency menyebut mode stream | spec, `core/idempotency.py` |
| backend NIT6: `_stats` hanya melihat `sync_state` | `_awaiting_import`: provider `upload` dan belum `ready` (detail dan daftar) | suite |
| frontend BLOCK: key idempotency terikat objek `File` | key per project + nama/ukuran/`lastModified`; "Coba lagi" mengirim ulang file yang dipegang tanpa memilih ulang | test file baru dengan identitas sama → key sama; file lain → key baru |
| frontend 6 SHOULD + silent F1–F5 | cache detail diisi dari repository 202 (tidak ada kegagalan lama sesudah 202); input kosong = tidak ada file terkirim; layar unggah ulang menampilkan alasan gagal terakhir, import yang berjalan tanpa form, project arsip; progressbar diuji; polling sampai `ready`/`error` termasuk state lain; fokus dan satu pengumuman; teks 408, `import_expired`, `cleanup_failed` | 35 test layar baru (278 → 313) |
| frontend 7 NIT | "lambat" setelah 5 menit, aksi unggah hanya untuk project aktif, daftar di-poll saat ada baris `importing`, `accept` dari `ARCHIVE_SUFFIXES`, "200 MiB", `navigate(..., {replace:true})`, judul dokumen layar impor | test layar |

Tidak ditutup (alasan):
- **silent B3:** Redis error saat membaca daftar/detail → log error, tanpa `import_incomplete`. Redis mati juga mematikan login dan unggah, jadi "unknown" tidak menyesatkan lebih lama dari gangguannya.
- **silent B12 / AG-13 INFO:** key sama + panjang sama + file berbeda → 202 pertama diputar ulang (sha256 di jawaban menyebut file yang dimaksud). Disengaja (Goal 7), tidak lintas sesi.
- **AG-13 INFO:** `user_id` di pesan antrean tidak dicocokkan dengan pelaku `import_requested`; otoritas bertumpu pada Redis privat. Diterima untuk tier S.
- **frontend NIT:** belum ada tombol batal unggahan (XHR tetap jalan bila halaman ditinggal). Server menyapu sisanya; diangkat lagi bila ada keluhan.
- **`flock` per host:** klaim run hanya berlaku bila semua worker satu node (tier S). Tier M/L dengan worker di banyak node butuh klaim lintas host.

#### Delta review WP-2.1b @ 6e4a06e: `kk-backend-reviewer` (WARN: S1–S5, NIT1–6 CLOSED dengan catatan; 3 SHOULD, 5 NIT baru), AG-13 (**SIGNED OFF 🔒** @ 6e4a06e: 4 LOW, 5 INFO)

| Temuan | Penutupan | Bukti |
|---|---|---|
| AG-13 LOW (T9/T2): bila key Redis lenyap antara pemeriksaan lock terakhir job dan commit-nya, sapu unggahan baru menghapus `repo/` yang baru dipublikasikan (direproduksi AG-13) | pemeriksaan ulang dan penyingkiran `repo/` di `begin_import` memakai row lock project yang dipegang job dari `_keep` sampai commit `ready` | `test_an_upload_racing_a_publish_waits_for_its_commit` (probe AG-13 dijadikan test: unggahan menunggu, lalu 409, `repo/` utuh); mutan tanpa row lock → merah |
| backend SHOULD-1: hasil commit tak pasti → retry gagal `import_failed` karena menemukan `repo/` miliknya sendiri | penanda `.import-<job_id>.published` ditulis sebelum rename; retry dengan penanda + project masih menunggu → `repo/` diambil kembali dan import diulang; commit yang ternyata masuk → retry `skipped`, penanda dihapus | `test_a_commit_with_an_unknown_outcome_is_taken_back_by_the_retry`, `test_a_commit_with_an_unknown_outcome_that_landed_is_left_alone` |
| backend SHOULD-3: sapu menghapus `repo/` berdasarkan status DB saja (jebakan WP-2.1c) | hanya `repo/` berpenanda yang disingkirkan; `repo/` lain → 409 `repository_not_empty`, utuh | `test_the_job_never_removes_a_repo_folder_it_did_not_publish` (kini juga unggah ulang → 409); mutan tanpa cek penanda → merah |
| backend SHOULD-2: 13 guard tanpa test | test untuk lock hilang setelah ekstraksi (git tidak jalan), disalip sebelum publikasi, row lock `_complete` dan `_settle_failure`, shield `abort_import`, `_abort` saat `acquire` melempar, `ConnectionRefusedError` → retry | 7 test baru; mutan masing-masing → merah |
| AG-13 LOW (T10): akhir import tanpa audit (time limit, cancel, retry yang tak terantre) | sapu menulis `project.import result=error reason=import_incomplete` untuk setiap job mati yang ditemukan (arsip atau folder kerja) | assert audit di `test_a_new_upload_clears_what_an_interrupted_import_left`; mutan → merah |
| AG-13 LOW (T4) + backend NIT-A: tanpa batas waktu total unggahan | 30 menit (sama dengan klien web) → 408 `upload_too_slow` | `test_an_upload_that_never_ends_is_408`; mutan → merah |
| AG-13 LOW: sifat utama sapu tanpa test regresi | project `ready` → 409 tanpa menyapu; symlink di `uploads/`, folder kerja, dan `repo/` hanya di-unlink | `test_a_ready_project_refuses_an_upload_and_nothing_is_swept`, `test_the_sweep_never_follows_a_link`; mutan `rmtree` pada symlink → merah |
| backend NIT-B: retry karena Redis mati menumpang broker yang sama | didokumentasikan (spec, docstring task): retry yang tak terantre berakhir `import_incomplete`, lalu sapu + audit pada unggahan berikutnya; komentar backoff dikoreksi (jitter acak) | spec |
| backend NIT-C: fd klaim ditutup terakhir di `finally` | `os.close` di `finally` terluar | review kode |
| backend NIT-D, NIT-E: drift spec; 202 vs §3 | spec diperbarui (alasan 409 lengkap, penanda, row lock, 30 menit); konflik #67 mencatat bentuk 202 | spec, §8 |

Tidak ditutup:
- **AG-13 INFO I2:** run terlambat dari job yang disalip bisa menulis `import_superseded` lebih dari sekali, dan sapu menulis `import_incomplete` untuk arsip job yang belum jalan (antrean > 45 menit). Duplikat jejak, bukan jejak yang hilang.
- **AG-13 INFO I3:** job yang dibunuh tepat setelah commit `ready` (tanpa redelivery) meninggalkan arsip ≤ 200 MiB di project `ready`, karena sapu tidak berjalan untuk project `ready`. Penyapu folder yatim WP-2.1c harus mencakup `uploads/` project `ready`.
- **AG-13 INFO I4:** error `_claim` selain `BlockingIOError` (ELOOP, EACCES) tidak bisa dipicu user; berakhir `import_incomplete`.
- **backend NIT6:** `_awaiting_import` setara dengan pemeriksaan lama selama blank/template selalu `ready`; tidak ada test yang membedakan.

#### Delta AG-13 @ 9cb4223: **SIGNED OFF 🔒** (1 MEDIUM laten, 3 LOW, 2 INFO); CI @ 9cb4223 9/9 hijau

- **CI 9cb4223:**
  - `backend-test` "1416 passed"; `frontend` "Tests 313 passed (313)".
  - `clean-install`: "project smoke: imported f159a8e3-… from smoke.zip through the worker", restore drill semua PASS.
  - `security-scan`: Semgrep 299 file, 6 WARNING lama (`insecure-file-permissions`), `gate: PASS (0 blocking)`.
  - Image backend 50 HIGH tanpa fix, lolos lewat EX-02 (menunggu PO); pip-audit, `npm audit`, dan gitleaks bersih.

| Temuan | Penutupan | Bukti |
|---|---|---|
| MEDIUM (T9, laten sampai WP-2.1c): penanda basi di project `ready` (commit masuk, hasil tak pasti, retry tak pernah jalan) mengizinkan sapu menghapus repo nyata begitu `sync_state = error` disimpan (probe P3b AG-13) | penanda hanya berlaku untuk job tanpa audit `project.import result=success` (ditulis di transaksi `ready` yang sama, append-only) | `test_a_committed_jobs_stale_marker_never_sweeps_its_repository` (P3b jadi test: 409, HEAD utuh); mutan → merah |
| LOW (T9): `_take_back` dan `_is_ready` membaca tanpa row lock; commit run 1 yang masih berjalan lalu masuk meninggalkan `ready` tanpa `repo/` (probe P4) | `_take_back` di bawah row lock project, cek ulang `_waiting`, `_keep`, baru rename. `_is_ready` me-rollback sesi gagal lalu membaca dengan `FOR SHARE` (≤ 30 s) | `test_taking_back_waits_for_a_commit_still_settling` (P4 jadi test); mutan `_take_back` tanpa row lock → merah. `FOR SHARE` di `_is_ready`: hanya review kode |
| LOW (T10): dua hasil bertentangan untuk satu job; penanda tertinggal saat rename gagal | rename yang gagal menghapus penanda; sapu melewati job yang sudah punya event `project.import` | `test_a_job_with_an_outcome_is_not_given_a_second_one`; 2 mutan → merah |
| LOW: mutan cabang `.archive` di `_dead_jobs` dan cabang `uploads/` symlink selamat | test untuk keduanya | `test_a_job_whose_retries_ran_out_gets_its_outcome_from_the_next_upload`, `test_an_uploads_folder_that_is_a_link_is_replaced_not_followed`; mutan → merah |

- **Lokal setelah putaran ini:** `pytest -q` → **1420 passed, 1 skipped**; ruff, pyright, dan lint-imports bersih.
- **Tidak ditutup:**
  - INFO M11 (`lexists` vs `exists` untuk `repo` symlink menggantung): akibatnya fail-safe (409/`import_failed`).
  - INFO: audit dari sapu bersifat best-effort; bila DB gagal, hasilnya hanya tercatat di log `project_import_audit_failed`.

#### Delta AG-13 @ b3b1906: **SIGNED OFF 🔒** (4 LOW, tanpa MEDIUM ke atas); CI @ b3b1906 9/9 hijau

- **CI b3b1906:**
  - `backend-test` "1421 passed"; `frontend` "Tests 313 passed (313)".
  - `clean-install`: "project smoke: imported 9bd7c132-… from smoke.zip through the worker", restore drill semua PASS.
  - `security-scan`: Semgrep 299 file, 6 WARNING lama, `gate: PASS (0 blocking)`.
  - Image backend 50 HIGH tanpa fix, lolos lewat EX-02 (menunggu PO); pip-audit, `npm audit`, dan gitleaks bersih.
- AG-13 tidak menemukan deadlock: setiap transaksi mengunci baris `projects` sebelum `repositories`. `_is_ready` juga tidak menunggu sesinya sendiri: rollback lebih dulu, batas waktu ≈ 32 s.

| Temuan | Penutupan | Bukti |
|---|---|---|
| F1 (regresi delta sebelumnya): cancel yang tiba setelah thread rename selesai menghapus penanda `repo/` yang sudah terbit → project macet 409, job tanpa hasil | penanda dihapus hanya bila rename melempar `OSError` | `test_a_cancel_after_the_publish_keeps_the_marker_for_the_sweep` (unggahan berikutnya 202 + `import_incomplete`); mutan `BaseException` → merah |
| F2 (laten sampai WP-2.1c): pembacaan ulang memutuskan dari `sync_state` | `_is_ready` menunggu dengan `FOR SHARE`, lalu memutuskan dari event `project.import` success milik job ini | `test_a_landed_commit_is_kept_even_if_the_state_changed_before_the_read_back`; mutan → merah |
| F3: `_take_back` yang mendapati commit sudah masuk meninggalkan penanda basi | penanda dihapus bila status `ready` | assert tambahan di `test_taking_back_waits_for_a_commit_still_settling`; mutan → merah |
| F4: job yang key-nya lenyap mendapat `import_incomplete` dari sapu, lalu `import_superseded` | audit `import_superseded` dilewati bila job sudah punya event `project.import` | `test_a_job_overtaken_after_the_sweep_gave_it_an_outcome_gets_no_second_one`; mutan → merah |

- **Lokal:** `pytest -q` → **1423 passed, 1 skipped**; ruff, pyright, dan lint-imports bersih.
- **Syarat masuk WP lain** (diminta AG-13, mengikat):
  - **WP-2.1c** (atau siapa pun yang menulis `repositories.sync_state` selain import): perlindungan `repo/` bertumpu pada event `project.import result=success` per job. Penulis status baru tidak boleh membuat `repo/` tanpa event itu terlihat sebagai publikasi yang gagal.
  - **WP retensi audit** (purge 365 hari, tracker §WP-1.1): event `project.import` success harus tetap ada selama project hidup, atau penanda basi dibersihkan dulu. Alternatifnya, saksi dipindah ke kolom tahan lama (mis. `repositories.import_job_id`, butuh migrasi).
- **Tidak ditutup (INFO AG-13):**
  - Mutan yang selamat untuk guard yang gagal dengan aman: `_claim_folder` menganggap semua hasil sebagai commit, `_take_back` tanpa `_keep`, tanpa timeout baca ulang, sapu tetap mengaudit saat hasil tidak terbaca. (Mutan tanpa `FOR SHARE` **tidak** gagal dengan aman; ditutup di delta c7222ee di bawah.)
  - Penantian row lock tanpa `lock_timeout`, sama dengan `_complete` dan `_settle_failure`; dibatasi `time_limit` 40 menit.

#### Delta AG-13 @ c7222ee: **SIGNED OFF 🔒** (F1–F4 tertutup; 1 LOW, 3 INFO); CI @ c7222ee 9/9 hijau

- **CI c7222ee:**
  - `backend-test` "1424 passed"; `frontend` "Tests 313 passed (313)".
  - `clean-install`: "project smoke: imported de03baaf-… from smoke.zip through the worker", restore drill dan egress probe lolos.
  - `security-scan`: Semgrep 299 file, 6 WARNING lama, `gate: PASS (0 blocking)`.
  - Image backend 50 HIGH tanpa fix, lolos lewat EX-02 (menunggu PO); pip-audit, `npm audit`, dan gitleaks bersih.
- AG-13 memastikan `FOR SHARE` di `_is_ready` berada pada baris yang dikunci commit `ready` yang masih berjalan. `audit.write` mem-flush UPDATE `repositories` sebelum COMMIT, dan isolasinya READ COMMITTED.

| Temuan | Penutupan | Bukti |
|---|---|---|
| LOW (T9): `FOR SHARE` di `_is_ready` tanpa test; tracker keliru menyebut mutannya gagal dengan aman (tanpa `FOR SHARE`: `ready` dengan event success tetapi tanpa `repo/`) | probe AG-13 dijadikan test; test menutup sesi pemegang lock di `finally`, jadi mutan gagal tanpa menggantung; baris tracker dikoreksi | `test_the_read_back_waits_for_a_commit_still_settling[commit_lands, commit_rolls_back]`, `test_a_reply_lost_while_the_commit_settles_keeps_the_repository`; mutan tanpa `FOR SHARE` → 3 merah |

- **Lokal:** `pytest -q` → **1426 passed, 1 skipped**; ruff, pyright, dan lint-imports bersih. Putaran ini hanya mengubah test dan dokumen; kode di bawah sign-off c7222ee tidak berubah.
- **Syarat masuk WP-2.1c (tambahan AG-13, INFO-3):** hanya `_complete` yang boleh membawa project upload dari `importing` ke `ready`.
- **Tidak ditutup:**
  - INFO-1: mutan `_has_outcome` fail-closed tidak terdeteksi test. Kebijakannya "duplikat lebih baik daripada hasil hilang".
  - INFO-2: job yang disalip dan sapu unggahan baru yang membaca bersamaan masih bisa menghasilkan dua hasil (duplikat, bukan hilang).


### WP-2.1c (🔒 path/git) — API workspace dan git (FR-019, FR-028, FR-029, FR-031, FR-032, FR-113, FR-115, FR-117, FR-118; AC-03/AC-09 bagian API)

Spec: `docs/superpowers/specs/2026-11-02-wp-2.1c-workspace-git-api-design.md`. Plan: `docs/superpowers/plans/2026-11-02-wp-2.1c-workspace-git-api.md`. Hanya backend; layar IDE tetap WP-2.2.

| Pemeriksaan | Hasil aktual |
|---|---|
| Backend `ruff check .`, `ruff format --check .`, `pyright`, `lint-imports` | bersih; 0 error; 3 kontrak dipertahankan |
| Backend `pytest -q` (PostgreSQL 16 + Redis 7 lokal) | implementasi: **1540 passed, 1 skipped**; setelah putaran review: **1568 passed, 1 skipped**; setelah delta AG-13: **1580 passed, 1 skipped**; setelah delta AG-13 kedua: **1585 passed, 1 skipped** |
| Mutan | implementasi: 6 (Task 3) + 3 (Task 5; mutan "tanpa kunci" selamat dari test balapan, lalu dibunuh test baru `test_a_commit_waits_for_a_write_in_progress`). Putaran review: 13 mutan, semuanya merah. Delta AG-13: 13 mutan, semuanya merah. Delta AG-13 kedua: 6 mutan, semuanya merah |
| Syarat masuk AG-13 dari WP-2.1b | dipenuhi (konfirmasi AG-13 @ 6cabb4f): tidak ada penulis `sync_state` baru, tidak ada yang menghapus `repo/` |
| CI @ 6cabb4f (implementasi) | 9/9 hijau |
| CI @ 2bab00c (putaran review) | 9/9 hijau |
| CI @ 3e5f1c7 (delta AG-13 kedua, head kode) | 9/9 hijau |
| CI @ b733ecc (delta AG-13) | 9/9 hijau (`backend-lint`, `backend-types`, `backend-test`, `frontend`, `sandbox-test`, `sandbox-isolation`, `infra-config`, `security-scan`, `clean-install`) |

#### Review WP-2.1c @ 6cabb4f: `kk-backend-reviewer` (**BLOCK**: 1 BLOCK, 6 SHOULD, 7 NIT), `kk-silent-failure-hunter` (1 HIGH, 6 MEDIUM, 8 LOW), AG-13 (**SIGNED OFF 🔒** @ 6cabb4f: 4 LOW, 8 INFO)

| Temuan | Penutupan | Bukti |
|---|---|---|
| backend BLOCK + silent F1 (HIGH) + AG-13 F1: commit gagal meninggalkan index ter-stage; commit `paths` berikutnya membawa file yang tidak dipilih | `GitAdapter.commit` mengembalikan index ke HEAD sebelum `add` dan setelah kegagalan apa pun (`restore --staged`/`rm --cached`, tanpa `reset`; guard FR-118 tetap); pesan kosong ditolak | `test_a_stale_staged_file_never_rides_a_paths_commit`, `test_a_failed_commit_leaves_nothing_staged`, `test_a_paths_commit_holds_only_its_paths_after_a_failure`, `test_a_failed_add_leaves_nothing_for_the_next_commit` (P11 AG-13); mutan → merah |
| silent F4 + AG-13 I3: git yang dibunuh timeout meninggalkan `index.lock`, semua commit berikutnya gagal | adapter menghapus `index.lock` setelah ia sendiri membunuh git (di bawah kunci workspace); log error. @ 2bab00c baru sebagian (hanya timeout, di luar reset awal); lengkap di delta AG-13 (L1, di bawah) | `test_a_timeout_leaves_no_index_lock`; mutan → merah |
| silent F5 + backend S6 + silent L5: `.kk/...` yang dipilih hilang diam-diam; status/diff menampilkan `.kk` yang tidak bisa di-commit | 422 `path_excluded`; `/.kk/` di `info/exclude`; service menyaring `.kk` dari status dan diff | `test_selected_kk_paths_are_refused`, `test_status_and_diff_hide_kk`, `test_kk_is_ignored_by_status`, `test_the_first_commit_never_stages_kk` (cabang repo tanpa commit, M4) |
| silent F3: 409 sementara (busy, timeout git) disimpan idempotency 24 jam | jawaban dengan `Retry-After` tidak disimpan; `WorkspaceBusy` dan `GitError("timeout")` membawa `Retry-After` | `test_a_busy_workspace_answer_is_not_kept_for_the_key`; mutan → merah |
| silent F6 + backend S5 + silent L7: `exclusive()` memarkir thread executor selama menunggu; cancel lambat | `flock` non-blocking dipoll dari event loop (`asyncio.sleep`); pembukaan file kunci dipakai bersama `_locked` | `test_exclusive_waiters_do_not_park_threads` (40 penunggu, `to_thread` lain tetap < 1 s), `test_exclusive_cancel_is_prompt_and_leaks_nothing`, `test_exclusive_gives_up_with_busy_and_stays_usable`, `test_exclusive_releases_when_the_body_fails` (M15/M16) |
| silent F7 + L8: `open_repo` menyamarkan status | `error` → `repository_error` + kode; baris hilang → 500 + log; `.git` hilang atau symlink → `repository_missing` + log error; status non-arsip → `project_not_active` | `test_a_failed_import_is_reported_as_an_error`, `test_a_symlinked_git_dir_is_a_missing_repository`; mutan → merah |
| silent F2 + backend NIT: audit sukses bisa hilang | penulisan audit di-shield (tahan cancel; @ 2bab00c jendela antara commit dan audit masih terbuka, ditutup di delta AG-13 M1); `PatchRollbackFailed` diaudit `result=error` + path; `git.commit` mencatat file yang benar-benar di-commit (`diff-tree`) | `test_a_patch_that_cannot_be_rolled_back_is_on_the_record`, `test_commit_files_lists_what_the_commit_holds`, ekspektasi audit commit |
| backend S1 + AG-13 F2: branch `kk` memblokir `kk/task-*`; `refs/heads/x` membuat ref aneh | `kk`, `kk/...`, `refs/...`, `HEAD` → 422 | `test_reserved_branch_names`; mutan → merah |
| backend S2 + silent L2 + AG-13 I7: `POST /files` pada file yang ada → `VERSION_CONFLICT` | dipetakan ke `CONFLICT` (file atau folder) | `test_post_on_an_existing_file_is_a_conflict` |
| backend S3: tree terpotong di 500, bukan `MAX_TREE_ENTRIES` | `max_entries=fs.MAX_TREE_ENTRIES` | `test_tree_lists_more_than_500_entries` (600 entri); mutan → merah |
| backend S4 + AG-13 F4: celah test | arsip untuk `git/branch`/`git/commit`, prasyarat tulis pada upload belum siap, field tak dikenal → 422, path T2 lewat body/patch/tree (P4) | `test_git_writes_on_an_archived_project_are_refused`, `test_writes_need_a_ready_repository`, `test_unknown_body_fields_are_refused`, `test_paths_in_bodies_never_leave_the_repository` |
| silent L1 + AG-13 F3: `paths` raksasa → `OSError E2BIG` → 500 | maks 500 path, 128 KiB total, `min_length=1` → 422 | `test_too_many_path_bytes_are_422` |
| backend NIT: `?ref=` dan `?path=` kosong | berarti root/main | `test_empty_ref_and_tree_path_mean_the_root` |
| backend NIT: `from_ref` diterima selain alias `from`; test idempotency di file git | hanya alias `from`; test dipindah ke `test_workspace_api.py` | review kode |

Tidak ditutup (alasan):
- **silent L3:** `commit()` mengembalikan `None` bila `current_commit` gagal setelah commit sukses (kemungkinan sangat kecil; butuh `HEAD` rusak).
- **silent L4:** HEAD rusak menjadi `log: []`/diff terhadap pohon kosong. Kode WP-1.2, baru terjangkau lewat HTTP; `status` sudah gagal keras.
- **Penunggu kunci tulis (`_write_file`) masih memarkir thread** sampai `LOCK_WAIT_S`. Desain WP-1.2; berdampak hanya bila ≥ ukuran pool penyimpanan bersamaan di satu project. Tindak lanjut: pindahkan tulis ke pola `exclusive()`.
- **backend NIT (Lead):** batas body 10 MiB hanya untuk request ber-`Idempotency-Key`; PUT 40 MiB tanpa key dibaca penuh sebelum 413. Usulan: batas di middleware untuk semua mutasi, atau di Caddy.
- **backend NIT / AG-13 I6 (Lead):** nama test di TEST_STRATEGY §AC-03 dan SECURITY_MODEL T9 tidak sama dengan test yang ada; dua file test security baru belum terdaftar.
- **AG-13 I2:** `git/diff` meng-hash file untracked ke `/tmp` di setiap request (reader bisa memicu). Ikut WP rate limit/kuota.
- **AG-13 I4:** `.kk/` di `repo/` bisa ditulis user lewat `PUT`. WP yang membaca `.kk/junit.xml` dari mount `repo/` wajib mengosongkannya dulu.
- **AG-13 I5:** commit tanpa `paths` ikut men-stage `.env`/kunci yang ditolak `USER_WRITE` (sama dengan commit import). Diputuskan sebelum push remote (FR-119/120).
- **Penyapu folder yatim** (project terhapus, sisa `uploads/` di project `ready`, INFO I3 WP-2.1b): menghapus data adalah T9, butuh desain sendiri; tindak lanjut terpisah.
- **Perubahan `commit_all` ke import/template:** `.kk/` dari arsip kini tidak ter-commit (file tetap di disk). Dikonfirmasi AG-13 (delta @ 2bab00c, I-c); `sub/.kk/` bersarang tetap ter-commit, sesuai desain (pola di-anchor ke root).

#### Delta AG-13 @ 2bab00c: **SIGNED OFF 🔒** (1 MEDIUM, 2 LOW, 5 INFO); semua MEDIUM/LOW dan dua INFO ditutup

| Temuan | Penutupan | Bukti |
|---|---|---|
| **M1 (MEDIUM, T10, regresi):** commit sudah di git tetapi tanpa audit `git.commit` dan klien mendapat 409. Penyebabnya `commit_files` melewati batas output 16 MiB atau timeout, `git commit` dihentikan setelah ref ditulis, atau request dibatalkan di antara commit dan audit | (1) `_record_commit`: kegagalan daftar file dicatat `files: null` + `files_error`, event tetap ditulis, request 201; (2) `GitAdapter.commit`: bila langkah commit gagal tetapi HEAD maju, sha baru dikembalikan (log warning `git_commit_landed_despite_error`); (3) setiap tulis service (simpan, buat, hapus, patch, branch, commit) beserta audit-nya berjalan sebagai satu task yang tidak berhenti bila request dibatalkan (`_to_the_end`); commit mengambil kunci workspace di dalam task itu | `tests/security/test_workspace_audit.py`: `test_a_commit_whose_file_list_is_too_large_is_still_audited` (`max_output` 128 nyata), `test_a_commit_git_reported_as_stopped_is_still_audited`, `test_a_commit_cancelled_after_it_landed_is_still_audited`, `test_a_save_cancelled_after_it_reached_the_disk_is_still_audited`; `test_a_commit_that_landed_is_returned_though_git_was_stopped`; `test_a_cancelled_commit_keeps_the_lock_until_git_ends`; mutan (tanpa tangkap, tanpa shield, kunci di luar task, simpan tanpa `_to_the_end`, `_landed` selalu `None`) → merah |
| **L1 (LOW, T9):** `index.lock` yatim setelah reset awal kena timeout, setelah output melewati batas, atau setelah cancel | reset awal dipindah ke dalam `try`; `_killed_git` (timeout, `output_too_large`, `CancelledError`) memicu penghapusan lock, juga di reset setelah kegagalan; cancel langsung naik tanpa menjalankan git lagi | `test_every_kill_leaves_no_index_lock[restore-timeout]`, `[add-output_too_large]`, `test_a_cancelled_commit_leaves_no_index_lock`; 4 mutan → merah |
| **L2 (LOW):** `exclusive()` membocorkan fd file kunci bila di-cancel saat file dibuka di thread | pembukaan di-shield; saat cancel, callback menutup fd yang dikembalikan thread | `test_exclusive_cancel_while_opening_the_lock_file_leaks_no_fd` (3 cancel, jumlah fd `/proc/self/fd` sama); mutan → merah |
| **I-a:** task audit yang di-shield tanpa referensi kuat; exception-nya hilang setelah cancel | `_RUNNING` memegang task sampai selesai; kegagalan task yang tidak lagi ditunggu → log error `workspace_write_failed_after_cancel` | `test_a_write_that_fails_after_the_request_was_cancelled_is_logged`; mutan → merah |
| **I-d:** reset index repo tanpa commit (`rm --cached -r`) ditolak bila isi ter-stage berbeda dari file dan HEAD | `read-tree --empty` | `test_an_unborn_index_that_differs_from_the_file_is_reset`; mutan → merah |

#### Delta AG-13 @ b733ecc: **SIGNED OFF 🔒** (2 LOW, 5 INFO); kelima temuan delta sebelumnya dikonfirmasi tertutup (12 test baru merah terhadap kode 2bab00c), kedua LOW ditutup

| Temuan | Penutupan | Bukti |
|---|---|---|
| **LOW: `_landed` menganggap setiap HEAD yang maju sebagai commit ini** (R-04, laten: belum ada pemanggil yang melanggar aturan satu penulis). Probe: merge penulis lain dikembalikan sebagai commit user, `mine.txt` tidak ter-commit di mana pun | HEAD baru hanya diterima bila parent = HEAD sebelumnya (tanpa parent untuk commit pertama), email author sama, dan pesan sama (whitespace dinormalisasi); selain itu error asli + log error `git_head_moved_by_another_writer` | `test_a_head_moved_by_another_writer_is_not_taken_as_this_commit[another_author / another_message / same_identity_other_parent]`, satu kasus per bukti; 4 mutan → merah |
| **LOW: `_RUNNING` tidak dikuras saat shutdown; log tanpa konteks** (T10; nyata bila `--timeout-graceful-shutdown` dipasang) | `drain_writes(30 s)` dipanggil lifespan setelah `drain_cleanups`, sebelum `dependencies.aclose()`; task diberi nama `<aksi> <project_id>` dan nama itu ikut di setiap log task yang tidak lagi ditunggu | `test_shutdown_waits_for_writes_still_running`, `test_the_app_drains_writes_at_shutdown`; 2 mutan → merah |

INFO delta kedua: I-2 (penumpukan tulis), I-3 (TOCTOU otorisasi), dan I-5 (aman menghapus `index.lock` saat cancel, untuk semua pemanggil sekarang) tidak membutuhkan perubahan. I-1 dan I-4 masuk "Tidak ditutup" di bawah.

Tidak ditutup dari delta kedua (alasan):
- **I-1:** idempotency membebaskan key saat request di-cancel walau tulisnya tetap berjalan; retry dengan key yang sama dijalankan lagi. Efek ganda tetap dicegah `expected_sha256`, `AlreadyExists`, `branch_exists`, `nothing_to_commit`; commit tanpa `paths` bisa membawa perubahan yang muncul belakangan. Jalur cancel ini tidak terpicu oleh disconnect di uvicorn [Kemungkinan Besar, AG-13].
- **I-4:** bila `rev-parse`/`log` di `_landed` sendiri gagal tepat setelah `git commit` yang sudah menulis ref dihentikan, hasilnya 409 tanpa audit (dua kegagalan berurutan).

#### Delta AG-13 @ 3e5f1c7: **SIGNED OFF 🔒** (0 CRITICAL/HIGH/MEDIUM/LOW, 4 INFO baru); kedua LOW @ b733ecc dikonfirmasi tertutup

Bukti AG-13:
- probe merge asing kini ditolak (`git_head_moved_by_another_writer`, error asli naik);
- matriks HEAD asing ditolak semua: merge, orphan, root commit, `.mailmap`;
- commit sendiri tetap diterima untuk spasi, CRLF, baris `#`, NBSP, dan pesan 5000 karakter;
- urutan lifespan asli: `drain_writes` lalu `aclose`;
- 5 test baru merah terhadap b733ecc;
- suite penuh: 1585 passed, 1 skipped.

| INFO | Keputusan |
|---|---|
| **I-8:** urutan `drain_writes` sebelum `aclose()` tidak dikunci test (mutan "drain setelah aclose" selamat) | **ditutup** (hanya test): `test_the_app_drains_writes_at_shutdown` mencatat urutan `["drain_writes", "aclose"]`; mutan itu kini merah |
| **I-6:** `_landed` tidak bisa membedakan commit asing dengan email, pesan, dan parent yang sama | tidak ditutup: butuh dua pelanggaran sekaligus (aturan satu penulis dan identitas+pesan identik). **Syarat masuk** WP pemanggil `merge_branch`/commit worktree pertama: tambahkan bukti keempat "index sama dengan tree commit" (`diff --cached --quiet <sha>`) bersama pemanggil itu |
| **I-7:** git membuang karakter "crud" di ujung email (`;`, `,`, `\`, kutip), sehingga commit sendiri yang mendarat ditolak → 409 tanpa audit | tidak ditutup: arahnya aman (bukan sukses palsu) dan butuh dua kondisi langka (email semacam itu dan git dihentikan tepat setelah ref ditulis). Usulan (Lead): perketat validasi email user (`services/users.py` hanya memeriksa `@`), atau bandingkan email lewat `git var GIT_AUTHOR_IDENT` |
| **I-9:** grace drain (30 s + 30 s) lebih panjang dari `stop_grace_period` default Docker (10 s); sinyal kedua melewati lifespan | risiko sisa, tidak ditutup di WP ini (infra). Usulan (Lead): `stop_grace_period` service `api` ≥ grace drain di `infra/compose.yml`; penutupan penuh butuh outbox audit |

Dibawa ke WP berikutnya (AG-13 I-b, syarat masuk): penghapusan `index.lock` dan reset index mengandaikan satu penulis per index. Pemanggil baru `GitAdapter.commit` di worktree task dan `merge_branch` di `repo/` (WP-3.x, merge queue) **wajib** memegang `Workspace(root).exclusive()`. I-e (I2, I5, I6) tetap di daftar "Tidak ditutup" di atas; I4 [Kemungkinan Besar] sudah dimitigasi desain sandbox (artefak di mount terpisah, `repo/` read-only), dikonfirmasi saat pembaca evidence dibuat.

### WP-2.1d (🔒 path/git) — indeks repository dan pencarian (FR-020, FR-021, FR-023; AC-03 bagian "mencari")

Spec: `docs/superpowers/specs/2026-11-04-wp-2.1d-index-search-design.md`. Plan: `docs/superpowers/plans/2026-11-04-wp-2.1d-index-search.md`. Konflik #69 (parameter tambahan, `sha256` null, `indexing` tidak dipakai). Hanya backend; layar pencarian IDE tetap WP-2.2.

| Pemeriksaan | Hasil aktual |
|---|---|
| Backend `ruff check .`, `ruff format --check .`, `pyright`, `lint-imports` | bersih; 0 error; 3 kontrak dipertahankan |
| Backend `pytest -q` (PostgreSQL 16 + Redis 7 lokal) | implementasi @ 7484e90: **1710 passed, 1 skipped** |
| Migrasi 0005 | `upgrade head → downgrade -1 → upgrade head` lulus (alembic API, DB uji); `compare_metadata` model ↔ skema: 0 perbedaan |
| Bukti T2 git grep | probe git 2.43: symlink file/folder ke luar repo (ter-track maupun untracked) tidak diikuti; `test_symlinks_out_of_the_repository_are_not_searched`, `test_git_dir_is_never_searched` |
| Pola simbol ERE ↔ klasifikasi Python | `test_symbol_patterns_find_every_language_through_git`: 32 contoh definisi di 7 bahasa ditemukan lewat `git grep -o` sungguhan dan diklasifikasikan sama |
| Mutan | 18 mutan pada guard (`-e`, filter policy, glob, escape LIKE, urutan simbol, filter kind, batas hasil, rate limit, kunci job, pelepasan kunci, reuse, shortcut unchanged, batas file, pemicu create/import, `index_soon`, bahasa di `classify`): semua merah. Mutan "tanpa filter glob" sempat selamat; test teks diperkuat (glob `*.md`) lalu merah |
| Syarat masuk AG-13 WP-2.1b/2.1c | tidak ada penulis `sync_state`/`error` baru (`test_index_never_writes_repository_state`); job indeks tidak menulis index git (grep pada object database, `GIT_OPTIONAL_LOCKS=0` untuk working tree) |

| CI @ 48c2ca6 dan sebelumnya | semua job hijau kecuali `security-scan`: Trivy memblokir `kodekantor/web:dev` karena `libexpat 2.9.0-r0 → 2.10.0-r0` (CVE-2026-113351, CVE-2026-117610, CVE-2026-118370). `main` juga merah karena sebab yang sama (run 46bf6cf dan run terjadwal 3 Nov); bukan dari PR ini. Usulan patch satu baris di `frontend/Dockerfile` ada di komentar PR #13. **Keputusan PO (4 Nov): patch masuk PR #13**, karena PR terpisah butuh branch kedua. `libexpat>=2.10.0-r0` dinaikkan di tahap runtime `web`, mengikuti pola brotli-libs WP-1.4a; EX-03 tetap tidak berlaku untuk `web`. hadolint v2.14.0 lokal: exit 0. Bukti bahwa paket terpasang dan Trivy lulus datang dari CI, karena proxy sesi menolak `dl-cdn.alpinelinux.org` |
| CI @ f25bb4e (hanya docs) | `sandbox-isolation` merah sekali: `test_memory_limit` → `('failed', 137, None)`, padahal hijau di 48c2ca6 dengan kode sandbox identik. Bukan dari PR ini; dugaan [Menebak]: `docker_driver.py` membaca `State.OOMKilled` sekali tepat setelah exit, sedangkan event OOM bisa datang belakangan. Usulan patch dan re-run sekali: komentar PR #13 |

#### Review WP-2.1d @ 7484e90: `kk-backend-reviewer` (**APPROVE**: 0 BLOCK, 5 SHOULD, 6 NIT), `kk-silent-failure-hunter` (2 HIGH, 4 MEDIUM, 4 LOW), AG-13 (**NOT SIGNED OFF**: 2 MEDIUM, 3 LOW, 4 INFO)

Penutupan di 84b5ff4 (gitops), 21bdf1a (job indeks), 48c2ca6 (pencarian). Lokal @ 48c2ca6: **1737 passed, 1 skipped**; ruff, pyright, lint-imports bersih; migrasi 0005 bolak-balik lulus, drift 0. 16 mutan pada guard baru semuanya merah; mutan drain L2 merah 2 dari 3 run (hang aslinya tidak deterministik, sekitar 1 dari 8 panggilan pada batas 4 MiB).

| Temuan | Penutupan | Bukti |
|---|---|---|
| AG-13 M1 (T4): regex ERE dari user tanpa batas memori, thread, konkurensi (`((a{1,100}){1,100}){1,100}` → 3 GB RSS; `(a*)\1*b` → 39 s CPU) | regex mode menolak backreference dan `{m,n}` (422 `regex_unsupported`); `--threads=1`; satu pencarian teks per user, dua per proses (429 + `Retry-After`) | `test_regex_features_that_explode_are_refused[*]`, `test_an_escaped_brace_is_a_plain_character`, `test_text_searches_run_one_at_a_time_per_user`; mutan → merah |
| AG-13 M2 (T4): parse + saring 4 MiB menahan event loop 0,6–1,0 s | parse grep di thread (adapter), penyaringan di thread (service), batas output 1 MiB | `test_a_large_search_output_never_blocks_the_loop` (ticker, batas output 8 MiB di test), `test_grep_parses_off_the_event_loop` (16 MiB); mutan parse → jeda 2,08 s, merah |
| AG-13 L1: test bukti T4 hampa | ditulis ulang: jeda antar-tick, jalur timeout lewat HTTP (409 + `Retry-After`), output besar | dua test di atas, `test_a_text_search_past_its_timeout_is_409_and_never_blocks_the_loop` |
| AG-13 L2: setelah output dipotong, `wait()` menunggu sampai timeout (transport stdout di-pause) | `_kill` menguras stdout sebelum `wait()` | `test_a_cut_output_returns_promptly_every_time` (16 panggilan, batas 4 MiB); probe 24 panggilan tanpa hang |
| AG-13 L3: cari simbol tanpa rate limit | 120/menit per user | `test_symbol_searches_are_rate_limited` |
| AG-13 I4: kredensial DB uji di plan | diganti rujukan ke CLAUDE.md | dokumen |
| silent H1: HEAD tidak terbaca → indeks dikosongkan, audit sukses | `head_commit` ketat (`show-ref --exists`); branch terindeks tanpa commit → error; indeks lama dan `last_indexed_at` utuh | `test_head_commit_is_none_only_for_an_unborn_branch`, `test_an_unreadable_head_keeps_the_index_and_is_an_error`, `test_an_unreadable_head_is_an_error_even_before_the_first_index`; mutan → merah |
| silent H2: indeks terpotong tampak lengkap dan tidak pernah dibangun ulang | `repositories.index_truncated`; tidak pernah `unchanged` di atas indeks parsial; `meta.index_truncated` | `test_a_truncated_index_is_flagged_and_rebuilt`, `test_symbol_search_says_when_the_index_is_partial`; 2 mutan → merah |
| silent M1: SET kunci yang balasannya hilang menggantung 30 menit | peminta melepas kunci miliknya pada setiap `BaseException` | `test_a_lock_set_whose_answer_was_lost_is_freed` |
| silent M2 + backend S3: `time_limit` keras tanpa audit, kunci hantu | tenggat 15 menit di dalam run (`asyncio.timeout`): audit `time_limit`, kunci dilepas | `test_a_job_past_its_deadline_is_audited_and_frees_the_lock` |
| silent M4: hit di path non-UTF-8 hilang tanpa tanda | `meta.skipped` | `test_text_search_reports_paths_it_could_not_name` |
| silent L3: `index_soon` tanpa jejak penyebab | `exc_info` untuk kegagalan non-`AppError`; kegagalan git `AppError` kini juga dicatat di log | review kode |
| backend S1: `-i` dan `.` tidak berlaku untuk non-ASCII (`LC_ALL=C`) | grep memakai `LC_ALL=C.UTF-8` | `test_grep_ignores_case_beyond_ascii`; mutan → merah |
| backend S2: 202 dengan `status: completed` | `status: "accepted"` | assert di `test_post_index_is_202_and_reuses_a_running_job` |
| backend S4: permintaan yang di-reuse tidak menjamin commit terbaru terindeks | putaran tambahan lewat Lua (`reuse`/`begin_round`/`finish`), maks 3 | `test_a_request_while_the_job_runs_gets_another_round`; mutan → merah |
| backend S5: alias tipe Go hilang | aturan Go menerima `type X =` | sampel `type Alias =` di unit dan test git |
| backend N1: `sha256` `String(64)` | `CHAR(64)` | drift 0 |
| backend N2: kolom byte dipakai sebagai indeks karakter | dikonversi di parser | `test_grep_column_counts_characters` |
| backend N3: TAB ditolak | pola `q` hanya menolak `\0 \n \r` | `test_a_tab_is_a_valid_query_character` |
| backend N4: dua statement tanpa snapshot; `truncated` palsu tepat di 5000 | `REPEATABLE READ`; ambil `SYMBOL_CANDIDATES + 1` | `test_symbol_truncated_only_when_more_exist` |
| backend N5 (sebagian): memori parse, konkurensi | `max_matches` (2 × `MAX_SYMBOLS`) untuk job indeks; konkurensi seperti AG-13 M1 | review kode |
| backend N6 (sebagian): test kegagalan di tengah swap dan timeout API | ditambah | `test_a_failure_inside_the_swap_keeps_the_old_index`, test timeout di atas |

Tidak ditutup (alasan):
- **AG-13 M1 butir 4 (batas memori proses git, prlimit/setrlimit):** saringan regex dan `--threads=1` menjadi batasnya. Usulan: `prlimit` dievaluasi bersama pencarian di worktree task (WP-3.1).
- **silent M3:** task Celery mengembalikan `"error"` sebagai sukses. Ini sama dengan job import; tidak ada result backend, dan PostgreSQL (audit) serta log error yang menjadi catatan.
- **silent L1:** "skipped" tanpa audit, karena `audit_events.result` hanya `success`/`denied`/`error`; log warning tetap ada.
- **silent L2, L4:** kegagalan audit error hanya di log (`logger.exception`); audit memuat nama kelas, penyebab lengkap ada di log; `job_id` belum menjadi correlation id.
- **backend N5:** create yang meminta indeks bisa tertahan sampai `SEND_TIMEOUT_S` (10 s) bila broker menggantung (publish ke broker yang mati gagal dalam ±2 s).
- **backend N6:** `regex`/`kind` diabaikan pada mode yang tidak relevan; `_replace` tidak memeriksa `project.status`; daftar test di TEST_STRATEGY (Lead).
- **AG-13 I3:** git yatim bila worker di-SIGKILL `time_limit`; tenggat 15 menit membuat jalur itu jarang.

**Syarat masuk WP berikutnya (AG-13, mengikat):**
- **WP-3.x (tool agent `repo.search_text`/`repo.search_symbol`, `AGENT_READ`):** `Budget` total per pencarian untuk `.agentignore` yang tidak tepercaya (200 pola `**/x/**/*.y` ≈ 70 s CPU untuk 226 ribu match); `AGENT_READ_LIMIT` berlaku untuk preview; preview dan nama simbol dibungkus sebagai untrusted dan diredaksi sebelum ke model (T1/T5).
- **WP-3.1 (pencarian di worktree task):** git 2.43 memeriksa folder induk lalu membuka file berdasarkan path (TOCTOU bila sandbox menulis worktree bersamaan): cari hanya saat sandbox task berhenti, atau jalankan pencarian di dalam sandbox.
- **WP-3.1 (AG-13 D1 dan D3, keputusan PO 4 Nov):**
  - Git pencarian mendapat batas memori keras, misalnya RLIMIT_AS sekitar 512 MiB lewat `prlimit`, dibuktikan di image backend. Alternatifnya, pencarian dijalankan di sandbox dengan limit memori sendiri.
  - Timeout mode regex ditinjau ulang, karena memori tumbuh sekitar 70 MB/s dan dua slot bisa dipegang satu pengguna.

#### Delta AG-13 @ 48c2ca6 (f25bb4e hanya docs): **SIGNED OFF 🔒** (0 CRITICAL/HIGH/MEDIUM; 2 LOW, 5 INFO baru)

AG-13 menyatakan M1, M2, L1, L2, L3, dan I4 tertutup, dengan bukti berikut:
- **M1, regex:** HTTP probe 422 untuk pola yang meledak dan untuk 6 upaya bypass lewat escape.
- **M1, CPU dalam kuota 1 CPU:** loop tetap 95/96 tick/s saat 1 git jalan (sebelumnya 26), dan 84 tick/s saat 2 git (p95 27 ms).
- **M2:** jeda loop 12–83 ms pada batas 1 MiB (sebelumnya 620–1001 ms).
- **L2:** 12/12 run `truncated`, tanpa satu pun tunggu ≥ 1 s.

Pemeriksaan AG-13 di DB `kodekantor_test_ag13`: **1737 passed, 1 skipped**. ruff, pyright, dan lint-imports bersih. Migrasi 0005 bolak-balik lulus. Syarat masuk WP-2.1b/2.1c tetap utuh.

Penutupan di bawah dilakukan di commit kode setelah f25bb4e. Lokal: lihat baris bukti di bawah tabel.

| Temuan | Penutupan | Bukti |
|---|---|---|
| D2 LOW (T10): permintaan yang masuk di putaran terakhir (`MAX_ROUNDS`) dijawab `reused`, tetapi tidak ada putaran yang melayaninya (`again` tertinggal, kunci dilepas) | bila `finish` meminta putaran lagi di `MAX_ROUNDS`: kunci dilepas lalu `index_soon` mengirim job baru; worker kini membawa `CeleryJobQueue` | `test_a_request_in_the_last_round_is_handed_to_a_new_job`; mutan tanpa hand-over → merah |
| D4 INFO: `--threads=1` tidak dikunci test | argv git yang sebenarnya diperiksa lewat HTTP, untuk mode teks dan regex | `test_a_text_search_runs_git_on_one_thread`; mutan `threads=None` → merah |

Tidak ditutup (alasan):
- **D1 LOW (T4), memori DFA glibc.** Regex tanpa `{` dan tanpa backreference masih bisa membuat cache state 0,4–0,73 GB per git dalam 10 s. Dua slot per proses bisa melewati limit api 1536M.
  - Menurut probe AG-13, OOM killer cgroup membunuh git (proses terbesar) dan api tetap hidup [Kemungkinan Besar untuk uvicorn nyata]. Jadi yang gagal adalah pencarian si peminta sendiri.
  - Batas keras (RLIMIT_AS sekitar 512 MiB lewat `prlimit` untuk git pencarian) mengubah cara adapter memulai proses dan harus dibuktikan di image. Ini dijadwalkan bersama syarat masuk WP-3.1.
  - Opsi termurah bila PO ingin ditutup sekarang: `MAX_TEXT_SEARCHES = 1`, tetapi itu memperparah D3.
  - **Keputusan PO (4 Nov): ditunda ke WP-3.1**, sesuai rekomendasi; menjadi syarat masuk WP-3.1 di bawah.
- **D3 INFO:** dua pembaca dengan pola 10 s dapat memegang kedua slot, sehingga user lain mendapat 429 untuk pencarian teks. Ini DoS tingkat fitur; tindak lanjutnya bersama D1, karena timeout regex yang lebih pendek meredakan keduanya.
- **D5 INFO:** test regresi L2 bersifat probabilistik (mutan merah 5/6 run), karena hang aslinya memang tidak deterministik.
- **D6 INFO:**
  - Tenggat yang jatuh tepat saat `commit` bisa menghasilkan audit success disusul audit error `time_limit`. Ini duplikat, bukan celah [Menebak, tidak direproduksi].
  - Drain di `_kill` tanpa batas waktu, tetapi hanya menunggu EOF seperti `wait()` sebelumnya.
  - I3 (git yatim) praktis tertutup, karena tenggat 15 menit lebih pendek dari `time_limit` 20 menit.
- **D7 INFO:** cancel melepas slot saat parse di thread masih berjalan. Jalur ini tidak terpicu oleh disconnect di uvicorn.
- **Catatan versi:** `show-ref --exists` butuh git ≥ 2.43; image memakai git Debian trixie [Kemungkinan Besar 2.47]. Pada git yang lebih lama, branch unborn gagal tertutup sebagai `head_unreadable`.

### WP-2.1e (🔒 scope lintas project) — dashboard (FR-007–011; AC-01, AC-16)

Spec: `docs/superpowers/specs/2026-11-04-wp-2.1e-dashboard-design.md`. Plan: `docs/superpowers/plans/2026-11-04-wp-2.1e-dashboard.md`. Konflik #70: `failed_queue`, `project_name`, `meta.unavailable`, `usage.period`, status approval dari `tasks.status`. Backend `GET /dashboard` dan layar `/` ada dalam satu PR (konflik #63).

| Pemeriksaan | Hasil aktual |
|---|---|
| Backend `ruff check .`, `ruff format --check .`, `pyright`, `lint-imports` | bersih; 0 error; 3 kontrak dipertahankan |
| Backend `pytest -q` (PostgreSQL 16 + Redis 7 lokal) @ 19b8e9e | **1753 passed, 1 skipped** (+14 test baru) |
| Frontend `format:check`, `lint`, `lint:guards`, `typecheck`, `npm test`, `vite build` @ 16dd334 | bersih; **333 passed**; build sukses |
| Mutan scope (AC-01) | buang syarat `deleted` dari `visible_projects_filter` → 2 test merah; buang syarat grant → 3 test merah |
| Mutan snapshot | buang `postgresql_readonly` → `test_the_dashboard_reads_in_a_read_only_snapshot` merah. Snapshot tidak bocor ke sesi berikutnya pada pool satu koneksi (`test_the_read_only_snapshot_stays_in_its_session`) |
| Live check (uvicorn + DB uji `kodekantor_test_rev`) | login 200 → create project 201 → task digerakkan ke `failed` lewat `transition` → `GET /dashboard` 200, `Cache-Control: no-store`, `metrics.failed_tasks = 1`, `failed_queue` = task itu dengan `status_reason "tests failed"`, `usage.cost_status = "unavailable"`, `meta = {unavailable: [agent_activity, usage], failed_queue_total: 1}`; tanpa sesi → 401 |
| Layar (Playwright, Vite + API lokal) | 1440 px dan 820 px sesuai mockup sejauh datanya ada. 390 px: dashboard tidak menambah scroll horizontal (32 px, sama dengan `/projects`; sumbernya shell WP-1.4a yang sidebar-nya selalu `w-60`) |

Temuan di luar cakupan: shell aplikasi (`components/layout/Sidebar.tsx`, `w-60` di semua lebar) membuat setiap layar hanya punya ±150 px di ponsel 390 px. Usulan: sidebar yang bisa dilipat di bawah breakpoint `md` (WP-1.4 lanjutan).

#### Review WP-2.1e @ 16dd334/b2a7e02

Hasil awal:
- `kk-backend-reviewer`: **APPROVE** (0 BLOCK, 2 SHOULD, 4 NIT).
- `kk-frontend-reviewer`: **APPROVE with changes** (0 BLOCK, 3 SHOULD, 4 NIT).
- `kk-silent-failure-hunter`: 2 HIGH, 4 MEDIUM, 6 LOW.
- AG-13: **SIGNED OFF 🔒 @ b2a7e02** (0 CRITICAL–LOW, 6 INFO). 11 mutan scope/snapshot yang valid semuanya merah; probe HTTP: `recent_projects` = `GET /projects?page_size=5`; probe XSS bersih; 200 ribu task → 8 statement, 121 ms.

| Temuan | Penutupan | Bukti |
|---|---|---|
| silent H1 + frontend SHOULD 1: angka usage bisa tampil tanpa label | biaya hanya tampil bersama statusnya (`estimasi`/`sebagian`/`aktual`) dan sebagai mata uang; token yang terhitung tampil sebagai angka; biaya yang statusnya `unavailable` selalu "tidak tersedia" | `shows recorded usage with how it was obtained…`, `never prints a cost whose status says it is unknown` |
| silent H2 + frontend SHOULD 2: `meta.unavailable` dibaca lalu diabaikan | aktivitas agent dan usage mengikuti `meta.unavailable`. `AgentRunSummary` divalidasi. Jawaban yang menyebut bagian tidak tersedia tetapi tetap mengirim datanya ditolak (`bad_response`) | `lists agent runs once they are recorded…`; `refuses an answer that contradicts itself` ×3; mutan `isUnavailable={true}` → merah |
| silent M1: project dengan repository rusak tampil hijau "Aktif" | badge status dari `project.status`; badge repository bermasalah atau sedang diimpor | `shows a project whose repository has a problem as such` |
| silent M2 + frontend NIT: filter mengklaim "tidak ada yang cocok" untuk antrean yang belum dimuat | label "…yang ditampilkan"; bila ada item yang belum dimuat, teks menyebut jumlah yang ditampilkan dan jumlah sisanya | `never says nothing matches about queue items it did not load` |
| silent M3: `waiting_approval` turunan dari status | label metrik "Task menunggu persetujuan"; tetap dicatat di #70 sampai tabel approval ada (WP-3.1) | teks UI |
| silent M4 + frontend NIT: undangan project pertama menyembunyikan antrean | undangan hanya bila semua metrik 0, antrean kosong, dan tidak ada daftar | `keeps the attention queue when the only project is archived` |
| silent L1: `active or 0` | `scalar_one()` | review kode |
| backend SHOULD 1: `recent_projects` dari sesi lain | dibaca di snapshot yang sama; pemeriksaan disk (`project_views`, diekstrak dari `list_projects`) dijalankan sesudahnya | `test_counts_and_lists_come_from_one_snapshot` (project diarsipkan dan task ditambah di tengah baca → tetap konsisten); `test_recent_projects_are_the_first_page_of_the_project_list` |
| backend SHOULD 2: test snapshot hanya dua query, tanpa jalur error | test perilaku di atas, plus `test_a_failed_read_leaves_the_pooled_connection_clean` | mutan `READ COMMITTED` → 2 test merah |
| backend NIT 1: tie `updated_at` jatuh ke UUID acak | urut `updated_at desc, created_at desc, id` | `test_ties_in_updated_at_order_by_creation` |
| frontend SHOULD 3: assertion lemah | nilai metrik berbeda per kartu, dicek persis per label; 403 tanpa tombol ulang; filter tanpa beda huruf besar/kecil dan lewat slug | `DashboardPage.test.tsx` (17 test) |
| AG-13 I1: dashboard mengandaikan setiap role punya `task:read` | test invarian yang merah bila ada role tanpa `task:read` | `test_every_role_that_sees_a_project_may_read_its_tasks` |
| AG-13 I6: probe konten berbahaya belum menjadi test | menjadi test | `renders titles, names and reasons as text, never as markup` |

Tidak ditutup (alasan):
- **backend NIT 2** (route mengimpor `_respond`, `EnvDep`, `ProjectOut` dari `routes/projects.py`): pola yang sama sudah dipakai `routes/repository.py`. Memindahkannya ke modul bersama lebih baik dikerjakan sekali untuk semua route.
- **backend NIT 3–4, silent L2:** antrean berisi `waiting_approval` sesuai FR-010. `current_period` memakai jam saat itu; selisihnya hanya di detik pergantian bulan.
- **silent L3:** `agent_activity` tetap berupa daftar sesuai kontrak; layar dan klien memakai `meta.unavailable`.
- **silent L5** (tanpa `statement_timeout` khusus): error tetap diteruskan dan layar menampilkan state error. Batas waktu ikut konfigurasi DB.
- **silent L6** (status yang tidak dikenal menggagalkan dashboard): sengaja ketat; status di luar kontrak adalah bug yang harus terlihat.
- **AG-13 I3:** belum ada index `tasks(project_id, updated_at)`; dipertimbangkan saat volume task naik (WP-3.1).
- **AG-13 I4, I5:** pemiliknya Lead (bukti T6 di SECURITY_MODEL/TEST_STRATEGY, batas org untuk tier L).

**Syarat masuk WP berikutnya (AG-13, mengikat):**
- **WP-3.1 dan setiap perubahan RBAC (I1):** role tanpa `task:read` harus disertai filter izin per project di dashboard. Test invarian di atas memaksa keputusan itu.
- **WP-3.1 (I2):** putuskan apakah `tasks.title` diredaksi saat ditulis. `status_reason` sudah diredaksi, `title` belum; judul buatan agent bisa memuat secret.

**Delta AG-13 @ e109e6e (kode dcfd06d): SIGNED OFF 🔒** (0 CRITICAL–LOW, 1 INFO baru).
- **Probe P4 (HTTP):** project terbaru di dashboard sama persis (JSON) dengan `GET /projects?page_size=5` untuk owner, user ber-grant, dan role global. Kasus yang dicoba: project deleted/archived/`deleting_pending_approval` yang di-grant, project aktif tanpa grant, tie `updated_at`, dan project ke-6 yang terpotong limit.
- **Mutan D1–D8:** semuanya merah, termasuk kebocoran pool yang hanya terjadi di jalur gagal (`test_a_failed_read_leaves_the_pooled_connection_clean`) dan pembacaan di luar snapshot (`test_counts_and_lists_come_from_one_snapshot`).
- **Biaya:** 7 statement per dashboard (sebelumnya 8), 141 ms pada 200 ribu task.
- **CI security-scan @ afbcfbc:** gitleaks, pip-audit, npm audit, Semgrep, dan Trivy semuanya lulus.

- **DI1 INFO (syarat masuk, mengikat):** `project_views` (publik, `services/projects.py`) membangun view tanpa menyaring visibilitas. Setiap pemanggil baru wajib membaca barisnya di bawah `visible_projects_filter`. Kedua pemanggil sekarang sudah begitu [Pasti]. Pertahanan berlapis (membuang baris dengan izin kosong) ditunda ke perubahan berikutnya di file itu, karena perubahan apa pun di sana memerlukan delta review lagi.

### WP-2.2a — layar IDE: explorer, editor multi-tab, simpan dengan cek versi, panel cari (FR-026, FR-027, FR-029, FR-030, FR-032, FR-020/021 layar; AC-03)

Spec: `docs/superpowers/specs/2026-11-04-wp-2.2-ide-design.md`. Plan: `docs/superpowers/plans/2026-11-04-wp-2.2a-ide-editor.md`. Konflik #71: chat pindah ke WP-3.2, terminal ke WP-4.1, simpan eksplisit (bukan autosave). WP ini tidak bertanda 🔒 (tidak ada perubahan backend); isi repo diperlakukan sebagai data tidak tepercaya.

| Pemeriksaan | Hasil aktual |
|---|---|
| Frontend `format:check`, `lint`, `lint:guards`, `typecheck` @ da30a94 | bersih |
| Frontend `npm test` @ da30a94 | **400 passed** (29 file; +55 test baru: klien workspace 7, reducer tab 12, bahasa Monaco 6, `CodeEditor` dengan Monaco palsu 3, editor gagal dimuat 1, layar workspace 26; route map diperbarui untuk layar workspace yang nyata) |
| `npx vite build` @ da30a94 | sukses. `WorkspacePage` 38,1 kB (gzip 10,8 kB); Monaco di chunk sendiri (`CodeEditor` 1,25 MB, `editor.api` 2,7 MB); 5 worker sebagai file terpisah (`editor`, `css`, `html`, `json`, `ts`). Chunk `index` 718,7 kB vs 709,1 kB di `main` (0 referensi Monaco) |
| `npm audit --omit=dev --audit-level=high` | 0 vulnerabilities |
| Live check @ ff29eca dan diulang @ da30a94 (build produksi lewat `vite preview` + uvicorn + DB uji `kodekantor_test_rev`; CSP Caddyfile disuntikkan ke dokumen) | buat file → ketik di Monaco → Ctrl+S → isi server sama; token sintaks tampil; 0 link aktif (`links: false`). Tab B menyimpan lebih dulu, tab A menyimpan → dialog konflik, server tetap berisi versi B. Diff Monaco tampil di dialog. "Timpa" memakai sha yang baru dibaca → server berisi versi A. Cari teks → hit → editor ke baris 2. Worker `editor.worker` berjalan dari origin sendiri. Console: hanya 409 dari konflik (sengaja); 0 pelanggaran CSP |
| Lebar 390 px | sebelum perbaikan scroll horizontal 426 px; setelah panel ditumpuk di bawah `lg`: 32 px (46 px dengan editor terbuka). Sisanya dari shell (sidebar `w-60` tetap, konten ±150 px), temuan WP-2.1e yang sama |

Temuan live check yang ditutup di WP ini:
- **Import worker Monaco tidak ter-resolve** (`monaco-editor/esm/vs/...?worker`; `exports` paket memetakan `./*` ke `./esm/vs/*.js`). `typecheck` tidak menangkapnya karena `vite/client` mendeklarasikan `*?worker`. Sekarang memakai subpath yang diekspor (`monaco-editor/editor/editor.worker`, `monaco-editor/language/<x>/<x>.worker`); `vite build` membuktikannya.
- **Monaco ada di chunk route**, sehingga navigasi ke workspace menunggu beberapa MB. Editor dan diff sekarang `React.lazy` (`lazyEditor.tsx`): explorer, tab, dan panel cari tampil lebih dulu.
- **Ctrl+S tepat sesudah ketikan mengirim teks sebelum ketikan itu.** Handler membaca tab dari ref yang baru diperbarui sesudah render. Ref sekarang menjalankan reducer murni yang sama saat dispatch. Test regresi `saves the text on screen when Ctrl+S lands before the last keystroke has rendered` merah sebelum perbaikan (`x = 1\n` terkirim, seharusnya `x = 1\n!`).
- **Ukuran di explorer basi sesudah simpan** (file baru tetap "0 byte"). Simpan sekarang membaca ulang folder induk; test memeriksa folder dibaca dua kali.
- **Pelanggaran CSP `script-src eval` di setiap pemuatan halaman**, sudah ada sejak WP-1.4a: Zod v4 mencoba `new Function` saat schema dibuat. `z.config({ jitless: true })` di `src/lib/zodConfig.ts` diimpor pertama oleh `main.tsx`. Parsing tidak berubah karena Zod memang jatuh ke jalur tanpa JIT.
- **Peringatan React Router `HydrateFallback`** saat halaman dibuka langsung di URL workspace: route lazy diberi `hydrateFallbackElement` (state loading).

Pengecualian dependensi: `monaco-editor` 0.57.0 mem-pin `dompurify` 3.4.15 yang punya advisory critical (GHSA-p98j-92pf-mc4p dan empat lainnya). `overrides` npm mem-pin `dompurify` 3.4.17. Versi ini dirilis 12 Okt 2026: lewat tanggal `exclude-newer` 2026-10-10, tetapi umurnya sudah lebih dari dua minggu. Preseden: pengecualian umur per paket certifi (backend) dan EX-01. Override dicabut saat Monaco versi berikutnya mem-pin `dompurify` ≥ 3.4.17.

#### Review WP-2.2a @ ff29eca

Hasil awal:
- `kk-frontend-reviewer`: 0 BLOCK, 10 SHOULD, 6 NIT. Verdict: tahan merge sampai S1, S2, S4, S5, dan S7 ditutup.
- `kk-silent-failure-hunter`: 3 HIGH, 8 MEDIUM, 8 LOW.

Penutupan dibagi dalam dua commit:
- c74f1bd: simpan, konflik, siklus hidup halaman, Monaco.
- da30a94: explorer dan pencarian.

Setiap perbaikan yang punya test regresi dibuktikan dengan mutan: perbaikannya dibalik, lalu test itu dipastikan merah. Total 11 mutan, semuanya merah.
- M1–M5: tulis ganda, error refresh, `key`, folder leluhur, versi server non-teks.
- S4: model ditimpa `value`.
- C1–C5: folder kosong vs terpotong, penanda Git basi, "tidak ada hasil", kirim ulang pencarian, sebab error folder.

| Temuan | Penutupan | Bukti |
|---|---|---|
| frontend S1 + silent M1: "Timpa" bisa dua kali (PUT kedua konflik dengan PUT pertama), "Muat versi server" saat simpan masih berjalan | `write` menolak tab yang sedang `saving`; tombol dialog nonaktif selama simpan | `writes once when Overwrite is pressed twice…` (2 PUT, bukan 3) |
| frontend S2: gagal timpa tersembunyi di balik modal | dialog menampilkan alasan gagal dan ID permintaan | test yang sama |
| silent H2: versi server biner/terlalu besar tampil sebagai teks kosong, bisa dimuat ke editor lalu ditimpa | state `notText`: tidak ada diff dan tidak ada muat ulang; "Timpa" tetap tersedia dengan penjelasan | `never offers to load a server version that is not text…` |
| silent M2: semua gagal simpan menjadi "gagal" generik | `SaveError {code, requestId}`: `unknown_outcome` (jawaban tidak sampai, mungkin tersimpan), alasan repository (`project_archived` …), `forbidden`, `not_found`, `rate_limited` | `says when a save may have been written, and why the server refused one` |
| frontend S4 + silent M8: efek sinkron menimpa ketikan yang belum dirender | `setValue` hanya untuk versi baru (`openId:revision`, naik saat buka/muat ulang); di antaranya Monaco sumber kebenaran | `CodeEditor.test.tsx` (Monaco palsu): ketikan "abc" tetap saat render membawa "ab" |
| frontend S5: jawaban simpan yang terlambat menimpa tab yang dibuka ulang | setiap jawaban membawa `openId`; jawaban untuk pembukaan lama diabaikan | `ignores a late answer when the tab was closed and the file opened again` |
| frontend S7 + silent M7: tab project A terbawa ke project B | `<Workspace key={projectId}>` | `starts empty in another project's workspace…` (project B sudah di cache) |
| silent H1: refresh project gagal melepas workspace dan teks yang belum disimpan | halaman error hanya bila belum ada data; setelah itu banner + coba lagi. Repository yang berhenti siap saat tab terbuka: banner, dan simpan dinonaktifkan | `keeps the open tabs and their unsaved text when the project cannot be read again` |
| silent H3: chunk Monaco gagal → halaman error route | loader sendiri + error boundary lokal: alert, isi file tetap terbaca, tombol muat ulang halaman. Bagian "teks hilang" tidak dapat terjadi: edit butuh editor yang sudah dimuat, dan modulnya lalu di-cache untuk semua editor dan diff [Kemungkinan Besar] | `lazyEditor.test.tsx` |
| frontend S3 + silent L6: `revealLine` ikut pindah tab; hit yang sama tidak bisa diklik ulang | permintaan `{path, line, nonce}`, diterapkan sekali dan hanya di file-nya; buka dari explorer menghapus permintaan lama | `CodeEditor.test.tsx` |
| frontend S6 + silent M5: folder baru di path bersarang tidak muncul | invalidasi semua folder leluhur | `reads every folder above a new path again…` |
| frontend S8 + silent M4/M6/L5: error explorer, buka file, dan baca versi server generik tanpa ulang | `workspaceErrorText`: alasan repository atau state layar (izin ditolak, tidak ditemukan …), ID permintaan, tombol coba lagi. Refresh gagal mempertahankan entri yang sudah terbaca. Penanda Git disembunyikan bila status tidak bisa dibaca ulang | `says why the tree could not be read…`, `drops Git markers it can no longer confirm`, `says why a file could not be opened` |
| silent M3: "kosong"/"tidak ada hasil" untuk jawaban terpotong | hanya untuk jawaban utuh (tidak terpotong, tanpa file dilewati, indeks lengkap, mode simbol dengan indeks) | `never calls a cut-off folder with no entries empty`, `says no results only for a whole answer…` |
| frontend N3 + silent L6: kirim ulang pencarian sama memakai cache; kueri kosong diam | percobaan masuk kunci query; tombol cari nonaktif tanpa teks | test pencarian yang sama |
| frontend S9: model bocor saat keluar workspace; akhir baris campuran berubah diam-diam | `disposeProjectModels` saat unmount; tab memberi catatan bila CRLF dan LF bercampur | `CodeEditor.test.tsx`, test reducer `notes a file whose line endings are mixed…` |
| frontend S10: `role=tab` di dalam `div` bersama tombol tutup | file terbuka menjadi daftar tombol dengan `aria-current`; tab panel kanan memakai `aria-controls`, panel berlabel, dan tombol panah | test layar memakai peran baru |
| frontend N2 (bagian sha basi) + N5 + silent L1/L2: hapus/buat tanpa sebab yang jelas | hapus: peringatan perubahan yang belum disimpan, `VERSION_CONFLICT` → "file berubah di server". Buat: 409 tanpa alasan → "sudah ada, atau permintaan yang sama masih diproses" (backend `AlreadyExists` tidak punya `reason`). Keduanya menyebut hasil tidak pasti bila tidak ada jawaban, dengan ID permintaan; explorer dibaca ulang juga sesudah gagal | `warns that deleting a file drops its unsaved text…` |
| frontend N4: tidak ada test untuk edit saat `saving`/`conflict` | test reducer | `keeps the status while saving or in conflict…` |
| silent L7: sha di jawaban PUT tidak divalidasi seketat GET | satu `Sha256Schema` untuk GET, PUT, dan detail 409 | review kode |

Tidak ditutup (alasan):
- **frontend N1** (Ctrl+S saat simpan berjalan diabaikan): status tetap jujur. Sesudah jawaban datang, tab menunjukkan "Belum disimpan" bila ada ketikan baru. Antrean simpan menambah state tanpa mencegah klaim palsu.
- **frontend N2** (hapus file yang tidak dibuka memakai sha yang baru dibaca): pengguna mengonfirmasi lewat nama dan tidak pernah melihat isinya. Sha hanya menjaga jeda antara baca dan hapus. File yang terbuka memakai sha tab.
- **frontend N3** (kunci hit `path:line` bisa bentrok): tidak terjadi. `git grep -n` memberi satu record per baris (kolom = kecocokan pertama, `adapter.py`); hit simbol membawa nama simbol.
- **frontend N5** (fallback hanya di muat pertama): pada navigasi di dalam aplikasi React Router menahan layar sebelumnya sampai chunk 38 kB selesai dimuat.
- **frontend S10** (explorer tanpa `role=tree`): daftar bersarang dengan tombol `aria-expanded` adalah pola disclosure yang valid. `role=tree` mewajibkan model keyboard penuh dan tidak dikerjakan setengah jalan.
- **silent L3** (`write` diam bila tidak boleh menulis): tombol Simpan dan Ulang tidak tampil tanpa izin. Editor hanya-baca memberi catatan. Status project atau repository yang berubah tampil di banner.
- **silent L4** (buang perubahan saat simpan berjalan): yang sedang dikirim adalah teks yang diminta disimpan. Yang dibuang hanya ketikan sesudahnya, dan dialog mengatakan begitu.
- **silent L8** (`disposeModel` no-op sebelum Monaco dimuat): benar menurut invarian. Invarian ditulis di `lazyEditor.tsx`.

Usulan untuk backend (pemilik WP-2.1c, belum dikerjakan): `AlreadyExists` (`POST /files` untuk path yang sudah ada) adalah 409 `CONFLICT` tanpa `details.reason`. Bentuknya sama dengan 409 dari idempotency store ("permintaan dengan key ini masih berjalan"), sehingga UI hanya bisa menyebut keduanya. `details: [{reason: "path_exists"}]` akan membuatnya tegas tanpa mengubah status code.


### WP-2.2b — panel git di workspace: perubahan, diff, commit, branch, log (FR-113, FR-115 bagian layar; FR-118; AC-09 bagian diff)

Spec: `docs/superpowers/specs/2026-11-05-wp-2.2b-git-panel-design.md`. Plan: `docs/superpowers/plans/2026-11-05-wp-2.2b-git-panel.md`. Hanya frontend; API dari WP-2.1c. Tidak bertanda 🔒.

Keputusan Lead:
- Kolom kiri berganti antara Explorer dan Git. Kedua tampilan tetap ter-mount (`hidden`). Branch dan log baru dibaca setelah tampilan Git pertama kali dibuka.
- Diff ditampilkan di dialog lebar sebagai baris unified dengan nomor baris. Monaco tidak dipakai karena API memberi hunk, bukan isi file utuh.
- Commit selalu dengan `paths` eksplisit, tidak pernah `null`. File tercentang saat pertama kali muncul di daftar; pilihan user dipertahankan selama file itu tetap terdaftar.
- Satu `Idempotency-Key` per isi permintaan. Key yang sama dipakai hanya untuk mengulang permintaan yang hasilnya tidak pasti.
- Buat branch hanya membuat ref, tanpa checkout (FR-118). Stage/unstage, discard, dan checkout menunggu v2.1 M26.

| Pemeriksaan | Hasil aktual |
|---|---|
| Frontend `format:check`, `lint`, `lint:guards`, `typecheck` @ c5daed0 | bersih |
| Frontend `npm test` @ c5daed0 | **442 passed** (33 file; +42 test baru: klien git 6, pilihan commit 6, tampilan diff 7, panel git 21, toggle workspace 2) |
| `npx vite build` @ c5daed0 | sukses; `WorkspacePage` 61,6 kB (gzip 15,8 kB); Monaco tetap di chunk sendiri |
| `npm audit --omit=dev --audit-level=high` | 0 vulnerabilities |
| Mutan K1–K8 | semuanya merah: commit semua file terdaftar, key baru setiap kali, tanpa cek nama cadangan, tampilan tersembunyi tidak di-mount, tab belum tersimpan tidak diteruskan, diff terpotong disebut kosong, log tanpa batas, `nothing_to_commit` sebagai gagal |
| Live check @ ec63f8e, diulang @ c5daed0 (build produksi lewat `vite preview` + uvicorn + DB uji `kodekantor_test_rev`; CSP Caddyfile disuntikkan ke dokumen) | README.md diedit lalu disimpan; file baru dibuat. Tombol Git: "Git, 9 perubahan". Diff README.md di dialog memuat baris baru. Commit 1 dari 9 file → "Commit aab37b0 dibuat." Log (UI dan API) memuat commit itu. README.md keluar dari daftar perubahan; file baru tetap belum di-commit. Branch `live-…` dibuat di aab37b0 dan working tree tetap di `main`. `kk/curang` ditolak di UI tanpa request. Console: 0 masalah, 0 pelanggaran CSP |

CI `security-scan` merah sejak b22f1c5, commit yang hanya berisi docs. Penyebabnya advisory baru, bukan diff WP ini: CVE-2026-109518 pada `apt`/`libapt-pkg7.0` 3.0.3 di image Debian `backend`, `sandbox-manager`, `sandbox-node`, dan `sandbox-python`. Perbaikannya 3.0.4 dan sudah ada di arsip. `main` memakai image yang sama.

Perbaikan dimasukkan ke PR ini (3d448e9): setiap image meng-upgrade kedua paket di langkah `RUN` yang sudah ada, tanpa pin revisi (DL3008), seperti `git` di image backend. Image tidak dapat dibangun di sini karena proxy memblokir arsip Debian, jadi CI yang membuktikannya. Komentar di PR #16 mencatat hal yang sama.

#### Review WP-2.2b @ ec63f8e

Hasil awal:
- `kk-frontend-reviewer`: WARN (0 BLOCK, 3 SHOULD, 6 NIT).
- `kk-silent-failure-hunter`: 0 HIGH, 4 MEDIUM, 2 LOW-MEDIUM, 6 LOW.

Penutupan di c5daed0. Setiap perbaikan dibuktikan dengan mutan: perbaikannya dibalik, lalu test-nya dipastikan merah. Mutan R1–R11 semuanya merah. R9 sempat lolos karena test-nya memakai QueryClient baru; test itu ditulis ulang dengan satu client, lalu merah.

| Temuan | Penutupan | Bukti |
|---|---|---|
| frontend S1 + silent SF2: hasil commit hilang bila commit itu mengambil perubahan terakhir (form unmount saat `clean`) | form commit tetap ter-mount; saat bersih hanya hasilnya yang tampil | `keeps the commit's answer when the commit took the last change` (R1) |
| frontend S2 + silent SF1/SF7: key yang disimpan setelah hasil tidak pasti bisa memutar ulang commit lama ("Commit <sha lama> dibuat" untuk edit baru) | key hanya dipakai ulang untuk isi yang sama terhadap HEAD dan daftar perubahan yang sama (branch: daftar branch yang sama). Teks hasil tidak pasti menyebut syarat itu | `never reuses a kept key once the repository moved on` (R2), `retries an unknown commit with the same key…` |
| silent SF3: file yang muncul saat user melihat daftar langsung tercentang, sehingga bisa ikut commit tanpa terlihat | file yang muncul saat tampilan terlihat tidak tercentang dan disebut namanya. Yang muncul saat tersembunyi tercentang. Keputusan Lead 5 di spec direvisi | test pilihan commit (6); `commits only the files that are listed and ticked` (R3) |
| frontend S3: lebih dari 500 path → error generik | tombol nonaktif disertai teks batas; 422 dan 400 `BAD_REQUEST` pada commit punya teks sendiri dengan ID permintaan | `refuses more files than one commit may take…` (R4), `says the server refused the commit's input…` (R5) |
| silent SF6 + SF9: setiap 422 branch disebut "nama ditolak"; teks berhasil dengan branch aktif kosong | penolakan dibedakan: nama (400 `branch`, 422 pada name) atau titik awal (400 `ref`, 409 `unknown_ref`, 422 pada from). Nama di atas 255 karakter ditolak tanpa request. Teks tanpa branch aktif bila branch-nya tidak diketahui | `tells a refused starting point from a refused name` (R6), `does not name a current branch it does not know` (R7) |
| silent SF4 + SF5: error status tidak terlihat di tombol Git; data basi tampil sebagai terkini; status tidak dibaca ulang saat tampilan dibuka | tombol Git: "Git, status tidak dapat dibaca" + ikon. Branch, log, dan diff menyebut "mungkin sudah tidak terbaru". Membuka tampilan Git membaca ulang status | `keeps the explorer when git status cannot be read…` (R11), `reads the status again each time the view is opened` (R9) |
| silent SF8: "muat lebih banyak" gagal menghapus log; tombol hilang saat memuat | daftar pendek yang sudah terbaca tetap tampil bersama teks basi; "Memuat commit lain…" tampil selama memuat | `keeps the commits it read when loading more fails…` (R8) |
| silent SF12: file tanpa hunk tampil tanpa keterangan | "Tidak ada perubahan isi yang dapat ditampilkan" | `says when a file changed without content to show` (R10) |
| frontend NIT: header kolom isi memakai judul dialog; kunci hunk bisa bentrok | kunci `diff.content`; kunci hunk `${index}:${header}` | review kode |

Tidak ditutup (alasan):
- **silent SF10** (gagal mengambil token CSRF dianggap "hasil tidak pasti"): terlalu hati-hati, tidak menyesatkan ke arah berbahaya. Mengulang memakai key yang sama dan aman.
- **silent SF11** (`void handleSubmit`): `catch` hanya memanggil fungsi teks murni. Bila fungsi itu melempar error, `finally` tetap mengembalikan tombol.
- **silent SF8 bagian "tepat 20/50/100/200 commit"**: API tidak memberi total, jadi daftar yang pas di batas tidak bisa dibedakan dari daftar yang terpotong. Teks batas hanya muncul di 200.
- **frontend NIT** (`step` log tidak di-reset, label tombol Git, `from` basi, deskripsi dialog): perilakunya benar dan sudah diberi komentar. Daftar branch dibaca ulang setiap kali branch dibuat. Live check: 0 peringatan Radix.
- **Live check, kosmetik:** tombol "Pilih semua/Kosongkan" terbungkus ke baris baru di kolom 16 rem. Fungsinya tidak terganggu.


### Bukti gate G2 — Exit Phase 2 (keputusan PO)

Kriteria WBS: "User dapat membuka project dan view/edit file dengan uji otorisasi". Bukti yang diminta: "Test cross-project + demo". Bagian ini menyiapkan bukti. **Keputusan G2 ada di tangan PO** (CLAUDE.md: agent menyiapkan bukti dan berhenti di gate). Mandat PO "jalankan P2, P3 dan P4" mengizinkan P3 dimulai sebelum keputusan ini.

Isi Phase 2 yang sudah di `main` (d3f4440):

| WP | PR | Catatan |
|---|---|---|
| WP-2.1a projects core | #10 | otorisasi berscope project |
| WP-2.1b import arsip 🔒 | #11 | AG-13 signed off (tracker WP-2.1b) |
| WP-2.1c API workspace dan git 🔒 | #12 | AG-13 signed off (tracker WP-2.1c) |
| WP-2.1d indeks dan pencarian 🔒 | #13 | AG-13 signed off + delta |
| WP-2.1e dashboard 🔒 | #14 | AG-13 signed off @ b2a7e02 + delta e109e6e |
| WP-2.2a layar IDE (explorer, editor, simpan dengan cek versi, cari) | #15 | review frontend + silent-failure ditutup |
| WP-2.2b panel git | #16 | review frontend + silent-failure ditutup |

| Pemeriksaan | Hasil aktual |
|---|---|
| Test cross-project (`backend/tests/security/test_cross_project.py`) | **117 test**, matriks setiap route `/projects/{id}`: user lain → 404, reader berscope bisa membaca tetapi tidak menulis, project terhapus → 404 bahkan untuk owner, tanpa sesi → 401, write tanpa CSRF ditolak, role global dihitung hanya di project yang di-grant. Bersama test scope/path/input terkait (dashboard, path workspace, input git, input search): **159 test**. Seluruh `tests/security`: **322 test** |
| Backend `pytest -q` @ d3f4440 (PostgreSQL 16 + Redis 7 lokal) | **1758 passed, 1 skipped** (5 menit 53 detik) |
| Frontend `npm test` @ d3f4440 | **442 passed** (33 file); layar P2 (`features/workspace`, `features/projects`, route map): 160 |
| CI `main` @ d3f4440 (merge PR #16) | 9/9 hijau pada head PR yang sama (4bdab34), termasuk `security-scan` |

Demo otorisasi (HTTP nyata ke uvicorn + DB uji `kodekantor_test_rev`; cookie sesi, CSRF, `Idempotency-Key`). Tiga pengguna dipakai: owner project, `intruder` tanpa grant, dan `reader` dengan role `readonly` berscope project. Keduanya dibuat lewat jalur yang sama dengan helper test.

| Pengguna | `GET /projects` memuat project | `GET /projects/{id}` | `GET /tree` | `GET /files/README.md` | `PUT /files/README.md` | `GET /git/status` | `POST /git/commit` |
|---|---|---|---|---|---|---|---|
| owner | ya | 200 | 200 | 200 | 200 | 200 | 201 |
| intruder (tanpa grant) | tidak | 404 | 404 | 404 | 404 | 404 | 404 |
| reader (readonly di project) | ya | 200 | 200 | 200 | 403 FORBIDDEN | 200 | 403 FORBIDDEN |
| tanpa sesi | – | 401 | – | 401 | – | – | – |

Sesudah demo, isi README.md hanya memuat edit owner. Edit intruder dan reader tidak ada, dan commit terbaru (8adb929) adalah milik owner.

Demo layar (Playwright atas build produksi lewat `vite preview`, CSP Caddyfile disuntikkan; tracker WP-2.2a dan WP-2.2b):
- buka project → explorer → buka file di Monaco → edit → Ctrl+S → isi server sama;
- dua tab menyimpan berurutan → dialog konflik, tidak menimpa diam-diam → diff → timpa dengan sha yang baru dibaca;
- cari → hit membuka file di barisnya;
- panel git: diff, commit 1 file dari daftar, log, buat branch;
- console tanpa pelanggaran CSP.

Hal terbuka yang relevan untuk keputusan G2:
- G0 dan G1 belum diputuskan PO. Bukti G1 (WP-1.6) belum disiapkan.
- U4: sign-off formal AG-13 untuk WP-1.2 dan WP-1.3 dari sesi terpisah masih utang.
- Shell aplikasi belum responsif di ponsel (sidebar selalu `w-60`; tracker WP-2.1e).
- Usulan backend `details.reason` untuk "path sudah ada" (tracker WP-2.2a).
- Konflik #71: WP-SEC-01 bergantung pada WP-INT-03/05, yang berada di luar mandat. Perlu keputusan sebelum P4.

**Status G2: bukti siap, menunggu keputusan PO.**

### WP-3.1a (🔒 key dan jalur prompt) — port LLM, adapter Anthropic, retry, ScriptedProvider, tarif (FR-129, FR-130, FR-134, FR-056 bagian LLM, FR-133 data per percobaan; AC-15 dan AC-16 sebagian)

Spec: `docs/superpowers/specs/2026-11-05-wp-3.1-agentic-core-design.md` (pembagian WP-3.1 dan rancangan 3.1a). SHA di bagian ini adalah SHA sesudah rebase ke `main` 42008ca (isi identik: `git diff` antara ujung lama dan baru kosong). Review AG-13 berjalan pada SHA sebelum rebase: 3e81ddb = 1f18202, 81b3341 = 8948d33, 17ef409 = 9fd0d19. Plan: `docs/superpowers/plans/2026-11-05-wp-3.1a-llm-port.md`. Konflik: #72. Belum ada tabel, endpoint, atau layar; ledger usage ada di 3.1f.

Keputusan Lead:
- WP-3.1 dibagi menjadi 3.1a–3.1f. Kode baru langsung mengikuti ADR-021..035. Status baris WP-INT tidak diubah; bagian yang terpenuhi dicatat per sub-WP.
- Satu `create_message` = satu percobaan. `create_with_retry` mengulang hanya `rate_limited`/`overloaded`/`transient`/`timeout` (maks 4 ulangan, full jitter, `retry-after` ≤ 60 dtk) dan melaporkan setiap percobaan (`AttemptRecord`), termasuk yang gagal dan yang di-cancel.
- SDK resmi `anthropic` 1.13.0 (rilis 9 Okt, sebelum batas `exclude-newer`). SDK ini memakai `httpx2`, sehingga test memakai `httpx2.MockTransport`, bukan `respx` (#72).
- Tabel tarif `backend/config/pricing.yaml` versi 2026-11-05 dari halaman harga resmi: hanya claude-fable-5-1, claude-opus-5-5, claude-sonnet-5-5, claude-haiku-5-5 (ID API yang tercantum resmi), termasuk tingkat prompt > 100.000 token untuk Haiku 5.5. Model lain → `unavailable`. `verify_before_production: true`.
- Estimasi biaya eksak (tanpa pembulatan); presisi simpan di ledger diputuskan 3.1f.

| Pemeriksaan | Hasil aktual |
|---|---|
| `ruff check`, `ruff format --check`, `pyright` @ 9fd0d19 | bersih; pyright 0 error |
| `lint-imports` @ 9fd0d19 | 3 kept, 0 broken. Mutan `import httpx2` dan `from app.workspace import fs` di `app/llm/retry.py` → 2 kontrak BROKEN |
| Test LLM @ 4e64313 | [Pasti] **186 test baru** (adapter 70, base 24, retry 24, tarif `test_pricing_usage.py` 24, scripted 23, contract 8, factory 6, security `test_llm_secrets.py` 6, penjaga import SDK di `test_no_host_exec.py` 1) + 7 di `test_config.py`. File yang diubah di 4e64313 (hanya test) dijalankan ulang: `33 passed` |
| Suite backend penuh @ 9fd0d19 (Python 3.12, PG16 + Redis 7; dijalankan sendirian 05:23:56–05:29:29 UTC) | [Pasti] `1947 passed, 1 skipped in 330.15s` (`main` @ d3f4440: 1758 passed). Kode `app/` tidak berubah sesudahnya; 4e64313 hanya memindah/menambah test |
| Kebocoran prompt di log DEBUG SDK | [Pasti] `test_debug_logging_leaks_no_prompt_or_key`: dengan penjaga dimatikan, test gagal dengan `assert 'PROMPT-MARKER-7f3a9c' not in '{"event": "...'` ("Request options"); dengan penjaga lulus. `test_anthropic_log_cannot_reopen_debug` (interpreter baru, `ANTHROPIC_LOG=debug`): SDK sendiri → `DEBUG`; logging dulu atau SDK dulu → `WARNING` |
| Mutan putaran review (R1–R7, S1–S7, T1–T2, U1–U2; skrip mutasi di scratchpad, satu perubahan per run lalu dipulihkan) | [Pasti] output skrip: setiap baris `<mutan>: RED`, tidak ada `SURVIVED`. Mutan: base URL kosong diteruskan, https tanpa host diterima, stream bocor saat cancel pemanggil, cancel pemanggil tertelan saat penutupan, teks di-replay saat retry, percobaan cancel tidak tercatat, cancel kalah dari balasan selesai, sleep rusak dianggap jeda, harga 0 diterima, redirect diikuti, string vendor tanpa batas, request id tanpa batas, prompt di repr, base URL http di produksi, key tidak di-strip, scripted menyimpan prompt, adapter tidak memasang ulang level logger SDK, `configure_logging` tidak memasang level |

Catatan: suite penuh pertama di worktree berjalan di Python 3.13 (uv memilihnya karena `backend` tanpa `.python-version`) dan `test_deep_symlink_chain_is_a_violation` gagal, sama dengan konflik #66. Venv dibangun ulang di 3.12, versi CI dan produksi.

#### Review WP-3.1a

Hasil awal @ 5ad441b:
- `kk-backend-reviewer`: 0 blocker, 3 should, beberapa nit.
- `kk-silent-failure-hunter`: 3 HIGH, 4 MEDIUM, 6 LOW.
- `kk-security-reviewer` (AG-13) @ 1f18202: **SIGNED OFF WITH CONDITIONS**, 0 CRITICAL/HIGH, 2 MEDIUM, 7 LOW.

| Temuan | Penutupan | Bukti |
|---|---|---|
| backend S1 + silent H2: cancel task pemanggil meninggalkan task stream yang terus berjalan dan ditagih | stream ditutup lalu `CancelledError` diteruskan | `test_outer_cancel_closes_the_stream_and_propagates` (R1) |
| backend S2 + silent H1: `suppress(BaseException)` menelan cancel pemanggil selama penutupan, lalu retry melihat "timeout" | penutupan memakai `asyncio.wait`; cancel pemanggil diteruskan | `test_outer_cancel_during_teardown_is_not_swallowed` (R2) |
| silent H3: percobaan yang dipotong cancel pemanggil tidak tercatat | dicatat `cancelled`, usage `None` (biaya tidak diketahui, bukan 0) | `test_outer_cancel_is_recorded_and_propagates` (R4) |
| backend S3 + silent M1: retry mengirim ulang teks yang sudah ter-stream | tanpa `on_restart`, percobaan yang sudah mengirim teks tidak diulang; dengan `on_restart`, konsumen diberi tahu sebelum percobaan baru | `test_text_sent_then_failure_*` (R3) |
| silent M2 + L3, backend nit: error SDK/bentuk event tak terduga lolos mentah atau kehilangan usage | dipetakan ke `malformed` dengan usage; error `on_text_delta` milik pemanggil diteruskan apa adanya | `test_unexpected_event_shape_is_malformed`, `test_text_handler_failure_propagates_unchanged` |
| silent L2: cancel dan balasan selesai bersamaan → adapter berhasil, scripted gagal | cancel menang di kedua provider | `test_cancel_set_on_the_last_delta_wins_over_the_finished_reply` (R5) |
| backend nit: `sleep` yang gagal dianggap jeda | diteruskan | `test_a_failing_sleep_is_not_mistaken_for_a_pause` (R6) |
| silent M3: biaya kecil dibulatkan ke 0.000000 berlabel `estimated` | estimasi eksak | `test_estimate_is_exact` |
| silent M4: `partial` mudah terlupa | `partial` wajib dinyatakan | `test_partial_must_be_stated` |
| backend nit + silent L1: harga "0" diterima; `Usage` negatif | harga harus > 0; hitungan negatif ditolak | `test_load_rejects` (R7), `test_usage_rejects_negative_counts` |
| AG-13 M1: klien bawaan SDK mengikuti redirect; 307 ke origin lain membawa `X-Api-Key` dan prompt | klien adapter `follow_redirects=False`; 3xx → `bad_request` "redirect"; seam test menjadi `transport` | `test_a_redirect_is_not_followed` (S1) |
| AG-13 L1: base URL http diterima di produksi | produksi wajib https | `test_production_rejects_unsafe_settings[ANTHROPIC_BASE_URL]` (S5) |
| AG-13 L2: key dengan spasi/newline → literal redaksi beda dengan key yang dikirim | `Settings` men-strip key; kosong = tidak ada | `test_api_key_is_stripped_so_the_redactor_hides_what_is_sent` (S6) |
| AG-13 L4: string vendor tanpa batas | tipe/stop reason `^[A-Za-z0-9_.:-]{1,64}$`, request id `^[A-Za-z0-9_-]{1,128}$` | `test_vendor_error_type_is_bounded`, `test_odd_request_ids_are_dropped` (S2, S3) |
| AG-13 L5: teks spec menyebut `httpx`/`httpcore`; handler belakangan | spec diselaraskan; test semua handler root membawa filter | `test_every_root_handler_drops_vendor_debug` |
| AG-13 L6: `ScriptedProvider.requests` tumbuh tanpa batas | perekaman opt-in | `test_requests_are_not_kept_unless_asked` (S7) |
| AG-13 L7: `.dockerignore` membuka seluruh `backend/config/` | hanya `backend/config/pricing.yaml` | [Kemungkinan Besar] pola sama dengan `!backend/pyproject.toml` yang sudah terbukti; dockerd tidak berjalan di sini, jadi build image di CI (`clean-install`) yang membuktikan |
| AG-13 I1: repr `LLMRequest` memuat prompt | `system`/`messages` tanpa repr | `test_request_repr_hides_the_prompt` (S4) |
| AG-13 L8 (review delta): `ANTHROPIC_BASE_URL=""` dari compose diteruskan ke SDK, sehingga setiap panggilan gagal 5× `transient`; `https:gw.internal` tanpa host diterima | nilai kosong = tidak di-set (default SDK); produksi wajib https dengan host | `test_blank_base_url_means_the_default`, `test_blank_base_url_reaches_the_default_host`, `test_production_rejects_unsafe_settings` (T1, T2) |

Tidak ditutup di 3.1a (alasan dan pemilik; juga di spec bagian "Syarat yang diwariskan"):
- **AG-13 M2:** usage percobaan parsial adalah batas bawah (provider mengirim hitungan output di akhir stream). Didokumentasikan; BudgetGuard 3.1f wajib memperhitungkannya dan test stream macet ada di 3.1f.
- **AG-13 L3:** `CancelToken` tidak thread-safe. Pemiliknya sub-WP yang menyambungkan sumber cancel (3.1d/3.1f).
- **AG-13 I2–I4:** decode nama tool (3.1d), `verify_before_production` ditegakkan (3.1e/3.1f), CA dan variabel env SDK (3.1e).
- **AG-13 C3:** test ujung-ke-ujung `test_secret_redaction.py` (3.1f).
- **silent L4:** balasan `end_turn` tanpa konten dikembalikan apa adanya; runtime (3.1f) yang memberi nudge.
- **silent L5:** naskah scripted yang habis mengulang giliran terakhir; batas iterasi runtime menghentikan loop.
- **silent L6:** kegagalan `on_attempt` diteruskan (keras, tidak diam); keputusan nasib respons berbayar saat ledger gagal ada di 3.1f.
- **backend nit:** `timeout_s` adalah batas total satu percobaan; 3.1f memilihnya sesuai `max_tokens`.

#### `/code-review` (sumbu standar + sumbu spec) @ 946bc06

| Temuan | Penutupan |
|---|---|
| standar (keras): `test_pricing.py` menyimpang dari kontrak lokasi TEST_STRATEGY (`test_pricing_usage.py::test_estimated_vs_unavailable`) | file diganti nama dan test itu ditambah (4e64313) |
| standar (keras): `tests/contract/` tidak ada di tabel lapisan TEST_STRATEGY §2 | ARCHITECTURE §13.4 menyebut `tests/contract/test_llm_provider.py`; dilaporkan di #72 dengan usulan baris baru di §2 |
| standar: penjaga "hanya adapter mengimpor SDK" bukan di `test_no_host_exec.py` (TEST_STRATEGY §3) | dipindah (4e64313) |
| standar: bukti tracker tanpa output / label | baris bukti diberi output dan label `[Pasti]`/`[Kemungkinan Besar]` |
| spec (a2): test log tidak benar-benar menyetel `ANTHROPIC_LOG` | `test_anthropic_log_cannot_reopen_debug` di interpreter baru; mutan U1 (adapter tidak memasang ulang) dan U2 (`configure_logging` tidak memasang) merah |
| spec (a1): Review Focus 5 "file tarif rusak menolak start" belum ada pemakainya | ditambahkan ke syarat warisan (3.1f) |
| spec (b3, b4, c5–c7): pemetaan error stream, `retry-after` untuk semua status, tipe tak dikenal → `transient`, aturan nama tool, waktu parse input tool | teks spec diselaraskan dengan kode yang sudah diputuskan saat review; plan Global Constraints diberi catatan revisi |

Tidak diubah (smell, penilaian): duplikasi hitung giliran `assistant` (scripted dan `generic`) dan hitung `duration_ms`; encoding nama tool terbagi antara port (validasi panjang) dan adapter (ADR-023 menaruh encoding di adapter); `AttemptRecord` posisional di `retry._report`; `_Block.kind` berupa `str`; kunci `metadata` bertipe string. Mengubahnya menyentuh `app/llm` tanpa perubahan perilaku dan butuh review delta AG-13 lagi; kandidat dirapikan saat 3.1f menyentuh retry dan scripted.

**Sign-off AG-13:** SIGNED OFF WITH CONDITIONS @ 1f18202, lalu delta **SIGNED OFF WITH CONDITIONS @ 8948d33** (M1, L1, L2, L4, L6, L7, I1 diterima ditutup; L5 diterima; M2 tetap terbuka untuk 3.1f; temuan baru L8 ditutup di 9fd0d19, yang hanya menyentuh `app/core/config.py` dan test-nya). Syarat warisan ada di spec bagian "Syarat yang diwariskan".

AG-13 C8: gitleaks, semgrep, dan trivy tidak dijalankan lokal (tidak terpasang / proxy 403); bukti dari job CI `security-scan` di PR. C10: commit sesudah 8948d33 yang menyentuh `app/llm/**`, `app/core/logging.py`, `app/core/cancel.py`, dependensi, Dockerfile, atau `.dockerignore` butuh review delta AG-13.

Pelajaran proses (AG-13 D4): `tests/security/*` selalu memigrasi ulang dan me-reset DB uji bersama (`tests/security/conftest.py`, fixture autouse). Reviewer yang menjalankan test itu bersamaan dengan suite penuh merusak hasil suite (run @ 8948d33: 4 error `relation "users" does not exist` dan 1 kegagalan turunan). Suite penuh dijalankan ulang tanpa proses lain; reviewer paralel hanya memakai `--noconftest` atau DB yang tidak terjangkau.

### WP-3.1b (🔒 registry dan image) — registry agent, katalog, status, catatan run (FR-041–046 sisi baca; FR-047 ditunda)

Spec: `docs/superpowers/specs/2026-11-05-wp-3.1b-agent-registry-design.md`. Plan: `docs/superpowers/plans/2026-11-05-wp-3.1b-agent-registry.md`. Konflik: #72 butir 3.1b. Branch dimulai dari ujung WP-3.1a (c986f0f, PR #18), lalu di-rebase ke `main` 7ef43f7 sesudah PR #18 di-merge (isi identik: `git diff` ujung lama vs baru kosong). SHA di bagian ini adalah SHA **sebelum** rebase, tempat test dan review dijalankan. Pemetaan lama → baru: 9eb08f0 → e6837f4, 8f05dc7 → 62fe627, b546379 → 2247970, 8b79de6 → 1ce2dcc, 43a0328 → fbb73c9, 57f00d8 → 3faad20, 355e32c → 31f9720, 69a29b6 → c99be29, b4756bf → 430938e, 6086f66 → d068b7e, a5b93e5 → 593d60a, 530c32a → d03b30c.

Keputusan Lead (rinci di spec; yang berubah sesudah review ditandai):
- `agents/registry.v2.yaml` disalin ke `/app/agents/registry.yaml` di image; loader membaca skema 2. Dev di luar image dan test menyetel `AGENT_REGISTRY_PATH` ke file repo.
- Loader runtime menegakkan aturan keamanan dan struktur; validator CI tetap memegang kesetiaan teks dokumen dan jumlah 53 id. **Sesudah review:** izin yang dipin per agent (termasuk `git` untuk agent read-only) juga ditegakkan saat start; kunci YAML ganda, list berupa set, dan digit non-ASCII ditolak.
- Status `planned | disabled | not_ready | ready` + `status_reasons`. Semua agent aktif `not_ready` di 3.1b. **Sesudah review:** agent tool-mode menunggu workflow engine (AGENT_CATALOG §4.3).
- Sinkron di bawah `pg_advisory_xact_lock`; id yang hilang pensiun, tidak dihapus. **Sesudah review:** baris dibandingkan per kolom; slug unik hanya di antara agent aktif (index parsial) dan baris yang berganti slug keluar dari himpunan aktif dulu; audit menyebut id, versi, dan hash yang berubah, plus `version_not_bumped`.
- `GET /agents` tanpa paginasi dengan `meta.counts`; `GET /agents/{id}` datar (API §6) dengan run dan statistik hanya dari project yang terlihat. **Sesudah review:** agent pensiun → 404; `success_rate` hanya atas run yang selesai.

| Pemeriksaan | Hasil aktual |
|---|---|
| `ruff check`, `ruff format --check`, `pyright`, `lint-imports` @ 6086f66 | bersih; `187 files already formatted`; pyright `0 errors`; `Contracts: 3 kept, 0 broken` |
| `validate_registry.py agents/registry.v2.yaml` @ 6086f66 | `OK: 53 agents (41 specialists + ORCH + 11 K2) — schema_version 2` |
| Test baru backend | [Pasti] 117: `test_registry_loader.py` 43 (termasuk 29 mutan yang wajib ditolak loader **dan** validator CI), `test_agent_readiness.py` 8, `test_tool_catalog.py` 4, `test_policy.py` 5, `test_agent_tables.py` 18, `test_agent_sync.py` 13, `test_agents_api.py` 25, `tests/security/test_agents_scope.py` 1 |
| Suite backend penuh @ 355e32c (sebelum review; Python 3.12, PG16 + Redis 7, sendirian) | [Pasti] `2032 passed, 1 skipped in 421.69s` |
| Suite backend penuh @ b4756bf (sesudah putaran review pertama, sendirian 09:03:16–09:10:11 UTC) | [Pasti] `2058 passed, 1 skipped in 410.92s`; test C0 AG-13 dengan `-v`: `53 passed`, termasuk `test_runs_and_stats_only_from_visible_projects`, `test_concurrent_syncs`, `test_missing_id_is_retired_not_deleted`, `test_api_refuses_to_start_with_an_invalid_registry`, `test_requires_sign_in`, `test_no_enabled_agent_is_ready` (semua `PASSED`) |
| Suite backend penuh @ a5b93e5 (final; backend sama dengan 6086f66; sendirian 09:19:35–09:26:30 UTC) | [Pasti] `2068 passed, 1 skipped in 412.09s`; lalu `-v` atas `test_agents_scope.py`, `test_agent_sync.py`, `test_agents_api.py`, `test_agent_tables.py`, `test_policy.py`: `62 passed`, termasuk setiap test yang disebut C0 kedua review AG-13 (`test_a_retired_slug_can_be_taken_in_the_same_sync`, `test_two_agents_can_swap_slugs`, `test_a_hand_edited_row_is_restored`, `test_the_audit_names_what_changed`, `test_a_change_without_a_version_bump_is_flagged`, `test_concurrent_syncs`, `test_no_row_can_grant_approvals[permissions0/1]`, `test_slugs_are_unique_among_live_agents_only`, `test_models_match_the_migration`, `test_migration_round_trip`, `test_success_rate_counts_finished_runs_only`, `test_a_retired_agent_is_not_found`, `test_bad_filters_are_422` ×7, `test_runs_and_stats_only_from_visible_projects`, `test_reviewer_profile_read_only`, `test_r4_never_registered`: semua `PASSED`); pyright `0 errors`; lint-imports `3 kept, 0 broken` |
| Frontend @ a5b93e5: `format:check`, `lint`, `lint:guards`, `typecheck`, `npm test`, `vite build` | [Pasti] semua lulus; `Tests  469 passed (469)` (27 test layar agent) |
| Mutan (satu perubahan per run lalu dipulihkan; skrip di scratchpad) | [Pasti] setiap baris `RED`, tidak ada `SURVIVED`: B1–B5, M1–M3, Y1–Y3, A1–A2 (implementasi); F1–F7 (frontend review); K1–K12 + K2' (backend review); C1–C6 (code review + AG-13 delta); G1–G5 (frontend code review) |

CI PR #19 @ 1bd02bc: `security-scan` merah karena CVE-2026-85091 (zlib 1.3.2-r0 → 1.3.2-r1, terbit 6 Nov) di `kodekantor/web` dan `tecnativa/docker-socket-proxy`; `main` @ 7ef43f7 merah dengan dua temuan yang sama, jadi bukan dari WP ini. Perbaikan di-port ke PR ini: zlib dinaikkan di Dockerfile web (nginx me-link zlib), dan socket-proxy (digest upstream terbaru belum membawa perbaikan) masuk entri EX-03-nya (DECISIONS).

Catatan proses: migrasi 0006 belum ada di `main`, jadi diubah di tempat dua kali (index slug parsial + CHECK `approval_grant`, lalu CHECK `contract_status`). DB uji bersama di-reset manual ke 0005 (`DROP TABLE agent_runs, agent_profiles` + `alembic_version`) sebelum test berikutnya; CI selalu mulai dari DB kosong.

#### Review WP-3.1b

Hasil awal @ 355e32c:
- `kk-backend-reviewer`: 0 blocker, 2 should, 4 nit.
- `kk-frontend-reviewer`: 0 blocker, 4 should, beberapa nit.
- `kk-silent-failure-hunter`: 0 HIGH, 4 MEDIUM, 6 LOW.
- `kk-security-reviewer` (AG-13): **SIGNED OFF WITH CONDITIONS**, 0 CRITICAL/HIGH, 1 MEDIUM, 3 LOW, 9 INFO.

| Temuan | Penutupan | Bukti |
|---|---|---|
| backend S1 + silent L3: id baru yang memakai slug agent pensiun (atau tukar slug) membuat start gagal dengan `IntegrityError` | slug unik di antara baris aktif saja; baris yang berganti slug keluar dari himpunan aktif sebelum ditulis | `test_a_retired_slug_can_be_taken_in_the_same_sync`, `test_two_agents_can_swap_slugs`, `test_slugs_are_unique_among_live_agents_only` (K6, K12) |
| backend S2 + silent L1: `approval_required` dihitung sebagai run selesai | `FINISHED_RUN_STATUSES` = succeeded/failed/cancelled/budget_exceeded; satu query `GROUP BY status` (backend N3) | `test_success_rate_counts_finished_runs_only` (K8) |
| silent M2 + AG-13 L1: agent tool-mode bisa `ready` tanpa runtime | semua agent non-model menunggu `workflow_engine` | `test_no_agent_is_ready_while_no_runtime_exists`, `test_tool_agent_waits_for_the_engine_and_its_tools` (K2, K2') |
| AG-13 M1 (C1): izin yang dipin hanya dicek CI | `PINNED_PERMISSIONS` di loader, tabel sama dengan validator | `test_pinned_permissions_match_the_ci_validator`, 6 mutan pin (K1) |
| silent M1 + AG-13 I1: kunci YAML ganda memakai nilai terakhir | `SafeLoader` turunan yang menolak duplikat, di loader dan validator CI | `test_duplicate_keys_are_refused` (K3) |
| AG-13 I3: `tools` berupa `!!set`, id dengan digit Unicode | field list wajib list YAML; pola id `[0-9]`; label masalah hanya id ASCII | mutan "tools given as a set", "agent id with a non-ASCII digit" (K4, K5) |
| silent L4 + AG-13 L2: baris yang diubah langsung di DB bertahan | sinkron membandingkan semua kolom; CHECK `approval_grant = 'deny'` di tabel | `test_a_hand_edited_row_is_restored`, `test_no_row_can_grant_approvals` (K7) |
| silent M3 + AG-13 L3: audit sinkron hanya berisi jumlah | metadata menyebut id inserted/retired dan versi + hash updated | `test_the_audit_names_what_changed` (K10) |
| silent M4: isi berubah tanpa kenaikan versi diam-diam | `version_not_bumped` di audit + log WARNING; tidak menolak start (rollback image tetap mungkin) | `test_a_change_without_a_version_bump_is_flagged` (K11) |
| backend N1 + silent L2 + AG-13 I6: detail agent pensiun tampil `disabled` | 404, sama dengan daftar yang menyembunyikannya | `test_a_retired_agent_is_not_found` (K9) |
| backend N2 + AG-13 I5: tabel enum/registry tanpa test paritas | `test_enums_match_the_tables`, `test_registry_tables_match_the_ci_validator` | — |
| backend N4: 422 tanpa cek envelope; run di project `deleted` belum diuji | envelope `VALIDATION_ERROR` tanpa echo input; run project terhapus tidak dihitung | `test_bad_filters_are_422`, `test_runs_and_stats_only_from_visible_projects` |
| AG-13 I8: `test_r4_never_registered` belum ada | `tests/unit/test_policy.py` (lokasi SECURITY_MODEL T7) | `test_r4_never_registered`, `test_r3_tools_are_not_live_and_have_owners` |
| frontend S1: test error tidak membuktikan request id dan retry | request id `r-err-0001` diperiksa; retry memanggil lagi | (F1, F6) |
| frontend S3: detail tanpa h1 saat error/404 | `titleAs="h1"` | (F2) |
| frontend S4: state loading dan 403 tidak diuji | test loading (`aria-busy`) dan 403 tanpa tombol coba lagi di kedua layar | — |
| frontend nit: statistik tanpa nama, subtitle tanpa plural dan tanpa agent nonaktif, kunci i18n tak terpakai | `aria-label`, `subtitle_one/_other` dengan `disabled`, kunci dihapus | (F5, F7) |
| silent L5/L6: pernyataan approval untuk katalog kosong; jumlah chip tidak dicek | tanpa pernyataan bila kosong; klien menolak jumlah yang tidak sama dengan baris | (F3, F4) |

Tidak diubah (dengan alasan):
- frontend S2: enum ketat (`z.enum`) membuat satu nilai tak dikenal menggagalkan layar. Dipertahankan: frontend dan backend dirilis berbarengan dari satu repo, dan gagal tertutup tidak pernah menampilkan "siap" palsu.
- silent L1 (sisa): run `running` yang macet karena worker mati tidak masuk penyebut; penandaan run basi milik sweep 3.1f.
- AG-13 I2 (validator CI crash `TypeError` untuk nilai izin unhashable): tetap gagal tertutup (exit ≠ 0).
- AG-13 I7 (`git.push`/`deploy.staging` tanpa peta pemilik R3): tool-nya `disabled` dan agent planned tidak aktif; pemiliknya ditetapkan saat tool dibangun.
- AG-13 I9 (`pg_advisory_xact_lock` tanpa timeout): soal ketersediaan saja; dicatat untuk RUNBOOK bila `seed-agents` macet.

#### Review delta AG-13 @ b4756bf

**SIGNED OFF WITH CONDITIONS @ b4756bf**: kesembilan klaim b4756bf terbukti, tanpa regresi, 0 CRITICAL/HIGH. Temuan baru ditutup di 6086f66:

| Temuan | Penutupan | Bukti |
|---|---|---|
| M-1 (C5): `git` tidak dipin; reviewer dan user proxy bisa diberi `branch_commit` + `git.commit_task` | `git` dipin untuk A01–A07, C16, D22, D23, D26, E29, F33 di loader dan validator CI | `test_a_reviewer_given_write_or_commit_is_refused`, mutan "user proxy given commit" (C2, C3) |
| L-1: nama test melebihi buktinya | diganti `test_a_tool_agent_without_tools_still_waits_for_the_engine` | — |
| L-2: pola nama R4 terlalu sempit | daftar eksplisit prefix/nama/fragmen R4 dari SECURITY_MODEL §3 dan T19 | `test_r4_never_registered` |
| L-3: `phase` menerima digit Unicode | pola `^P[0-9]{1,2}$` | mutan "phase with a non-ASCII digit" (C5) |

#### `/code-review` (sumbu standar + sumbu spec) @ b4756bf

| Temuan | Penutupan |
|---|---|
| standar + spec (c1): detail bersarang `{agent, recent_runs, stats}`, API §6 menulis `AgentProfile + {recent_runs, stats}` | respons datar di backend dan klien (6086f66, a5b93e5) |
| standar: `contract_status` tanpa CHECK (backend.md, ADR-018) | `ck_agent_profiles_contract_status` |
| standar: status run dan badge "belum tersedia" hanya teks (frontend.md) | `RunStatusBadge` dan ikon pada badge tool (G1, G5) |
| standar: lokasi test AC-10 dan readiness | `test_policy.py::test_reviewer_profile_read_only`; readiness pindah ke `test_agent_readiness.py` |
| spec (a2, a3): filter grup tidak ada; `tool_quota` dan `contract_status` tidak tampil | filter grup; kuota tool; kontrak agent planned diberi label "direncanakan" (G2–G4, C6) |
| spec (c2): `q` menerima karakter kontrol C1 | ditolak (C4) |
| spec (c3): pesan masalah menggemakan nama kunci apa adanya | hanya kunci berbentuk identifier pendek; selain itu `<key>` (C1) |
| spec (a1, d): path registry dev, drift spec/plan/spec induk, `agents/README.md` usang | `docs/CONFIGURATION.md`, `agents/README.md`, spec 3.1b, plan, spec WP-3.1, konflik #72 diselaraskan |
| standar: tidak ada `response_model` | tidak diubah: pola seluruh route yang ada (`_respond` + `JSONResponse`); mengubahnya lintas modul di luar WP ini |
| smell (penilaian) | `STATUSES` dari `get_args`, pola id dipakai bersama, helper durasi. Tidak diubah: `provider_ready` (seam untuk 3.1e), `_Facts`/`RunSummaryOut` (lapisan service ↔ API), pemisahan sinkron/baca di `services/agents.py` (kandidat dipecah saat FR-047) |

**Sign-off AG-13:** SIGNED OFF WITH CONDITIONS @ 355e32c, delta SIGNED OFF WITH CONDITIONS @ b4756bf. Status syarat:
- **C0** (bukti test): suite penuh @ b4756bf dan @ a5b93e5 di atas, dengan test bernama dalam output `-v`.
- **C1, C2, C5:** tertutup (b4756bf, 6086f66).
- **C3** (sebagian terbuka, WP-3.1d): ToolGateway dan AgentRuntime membaca allowlist dan izin dari `AgentRegistry` yang divalidasi di memori, bukan dari baris `agent_profiles` (role runtime boleh UPDATE tabel itu di antara dua sinkron).
- **C4** (WP-3.1f): penulis `agent_runs.input/output/error` lewat `Redactor`.
- **I-1** (catatan untuk FR-047): kolom override admin tidak boleh masuk `_values` sinkron, kalau tidak kill switch admin batal di setiap restart.

### WP-3.1c1 (🔒 approval R3 dan hapus project) — approval, `DELETE /projects/{id}`, handler, sweep, purge (FR-018, FR-063, FR-067, FR-147 bagian; AC-13, AC-19 bagian)

Spec: `docs/superpowers/specs/2026-11-05-wp-3.1c-approvals-design.md` (3.1c dibagi: 3.1c1 backend, 3.1c2 layar `/approvals`). Plan: `docs/superpowers/plans/2026-11-05-wp-3.1c1-approvals.md`. Konflik: #72 butir 3.1c. Branch ditumpuk di atas WP-3.1b (530c32a), lalu di-rebase ke `main` fe35621 sesudah PR #19 di-merge. Isi identik kecuali perbaikan zlib yang ikut masuk dari `main` (1bf1e83: `frontend/Dockerfile`, `scan-exceptions.toml`, DECISIONS, tracker). SHA di bagian ini adalah SHA **sebelum** rebase, tempat test dan review dijalankan. Pemetaan lama → baru: abce56e → 2fc2ee2, 25d94ec → f582415, 46b5278 → 9dfdda0, 2eb7b88 → f5e3ce7, 94dc289 → 22e9bbd, 45f6ccc → 9aac390, fe847f6 → 294dbea, 08c6af2 → c9e0c4d, afe69ec → 388a8f1, 830eea7 → d7705d9, e601616 → 60c633f, 941f628 → 1314f0d, d8ca0be → 7fbb757.

Keputusan Lead (rinci di spec "Keputusan Lead"):
- Kedaluwarsa menurut API §11.1 (ADR-034); `waive_criterion` tidak pernah dibuat; jawaban DELETE `{approval, project}` (§11 #14).
- Hash: `sha256(canonical_json({action_type, target: {project_id, task_id}, payload}))`, JSON kanonik tanpa float.
- Hapus dari `active` atau `archived`; rename saat menunggu → supersede + approval baru; tolak/kedaluwarsa → status sebelumnya; disetujui → task terbuka dibatalkan, `deleted`, purge 7 hari (berkas, grant, baris).
- Keputusan: `approval:decide` + izin per jenis (`project:delete`); owner tunggal boleh memutus permintaannya sendiri (`four_eyes` P1).
- Handler ADR-024: dijalankan inline sesudah commit keputusan dan oleh sweep worker (60 dtk); retry 30 dtk / 2 mnt / 10 mnt / 1 jam, maksimal 5.

| Pemeriksaan | Hasil aktual |
|---|---|
| Test baru | [Pasti] 73 fungsi test (lebih banyak kasus dengan parametrize): `test_approval_hash.py` 6, `test_approval_tables.py` 7, `test_approval_store.py` 8, `test_approval_handlers.py` 10, `test_project_delete.py` 18, `test_approvals_api.py` 15, `test_platform_jobs_approvals.py` 2, `tests/security/test_approvals.py` 5 (nama dari TEST_STRATEGY AC-13), `test_cross_project.py` +1 (+ DELETE di matriks), `test_celery_app.py` +1 |
| Suite backend penuh @ fe847f6 → 08c6af2 (sebelum review, sendirian) | [Pasti] `4 failed, 2154 passed, 1 skipped`: tiga helper test masih menulis `status='deleted'` tanpa `deleted_at` (CHECK baru) dan penjaga status-writer menolak `.status` di modul yang mengimpor `Task`. Diperbaiki di afe69ec |
| Suite backend penuh @ afe69ec | [Pasti] `2 failed, 2173 passed, 1 skipped`: `test_git_adapter.py::test_grep_parses_off_the_event_loop` dan `test_search_inputs.py::test_a_large_search_output_never_blocks_the_loop` (test waktu event loop) gagal saat reviewer AG-13 menjalankan probe bersamaan; dijalankan ulang sendirian 3× → `2 passed` setiap kali. Test C0 dengan `-v`: `264 passed, 1 skipped` |
| Suite backend penuh @ 830eea7 (final; sendirian 10:38:43–10:46:12 UTC) | [Pasti] `2175 passed, 1 skipped in 445.25s`; lalu `-v` atas 15 file test approval/hapus/scope/migrasi/audit/role: `289 passed, 1 skipped`, termasuk setiap test yang disebut C0 kedua review AG-13 (mis. `test_payload_hash_mismatch_409`, `test_replay_consumed_rejected`, `test_expired_rejected`, `test_superseded_on_payload_change`, `test_agent_cannot_decide`, `test_approvals_of_other_projects_do_not_exist`, `test_a_project_renamed_behind_the_approval_is_not_deleted`, `test_purge_failure_is_recorded_and_others_continue`, `test_a_decision_waits_for_a_concurrent_change`, `test_backoff_steps` ×4, `test_bad_decision_bodies_are_422` ×6, `test_migration_round_trip`: semua `PASSED`); ruff, format, pyright `0 errors`, lint-imports `3 kept, 0 broken` |
| Suite backend penuh @ e601616 (sesudah `/code-review`; sendirian 11:03:11–11:10:25 UTC) | [Pasti] `2183 passed, 1 skipped in 430.24s` (+8 dari 830eea7: test code-review). Test fallback `test_a_corrupt_previous_status_restores_to_archived` (commit sesudahnya) dijalankan terpisah: `1 passed`. `-v` atas 10 file approval/hapus/scope: `232 passed`, termasuk 5 test AC-13 TEST_STRATEGY, 3 test di `tests/security/test_project_delete_security.py`, dan setiap test baru code-review: semua `PASSED`. ruff, format (206 file), pyright `0 errors`, lint-imports `3 kept, 0 broken` |
| Mutan (satu perubahan per run, dipulihkan; skrip scratchpad) | [Pasti] X1–X24 semua `RED` (X6 "keputusan tanpa row lock" awalnya `SURVIVED`: test konkuren tidak memaksa interleaving; diganti test deterministik yang menahan lock di transaksi lain dan membuktikan penantian lewat `pg_stat_activity`, lalu `RED`). Mutan: konsumsi tanpa hash/tanpa kedaluwarsa, rename tanpa supersede, keputusan tanpa cek hash/izin per jenis/lock, daftar tanpa filter scope, kegagalan handler dilempar, tanpa backoff, task tidak dibatalkan, tolak tidak memulihkan, purge terlalu cepat/mengikuti symlink/berhenti di kegagalan pertama/tanpa cek root, `waive_criterion` bisa dibuat, keputusan kedaluwarsa diterima, float di JSON kanonik, hash eksekusi dari baris approval, catatan tidak divalidasi, superseded ditimpa, dispatch melempar, give-up dua kali, DELETE macet dijawab "accepted" |

Catatan proses:
- Migrasi 0007 belum di `main`, jadi diubah di tempat (backfill `deleted_at`); DB uji bersama di-reset manual ke 0006 sebelum test berikutnya.
- Test pra-ada yang bergantung urutan: `tests/unit/test_celery_app.py` sebelum `tests/integration/test_recovery.py::test_failed_recoveries_fail_the_celery_job` membuat yang kedua gagal (app Celery dengan `task_eager_propagates`). Urutan suite (integration dulu) lulus; sama di base. Di luar WP ini.

#### Review WP-3.1c1

Hasil awal @ 08c6af2:
- `kk-backend-reviewer`: 0 blocker, 3 should, beberapa nit.
- `kk-silent-failure-hunter`: 0 HIGH, 4 MEDIUM, 9 LOW.
- `kk-security-reviewer` (AG-13): **SIGNED OFF WITH CONDITIONS**, 0 CRITICAL/HIGH, 2 MEDIUM, 7 LOW, 8 INFO.

| Temuan | Penutupan (afe69ec, 830eea7) | Bukti |
|---|---|---|
| AG-13 MEDIUM-1 (C1): handler mengonsumsi dengan hash barisnya sendiri | hash aksi dihitung dari project yang dikunci sekarang; tidak cocok → gagal terlihat, tidak menghapus | `test_a_project_renamed_behind_the_approval_is_not_deleted`, `test_tampered_payload_is_not_consumed` (X17) |
| AG-13 MEDIUM-2 (C2) + backend S2 + silent M1: satu kegagalan purge memblokir semua | per project: log error, audit `project.purge_failed`, ke belakang antrean, lanjut; root bukan direktori → berhenti | `test_purge_failure_is_recorded_and_others_continue`, `test_purge_refuses_a_missing_workspace_root` (X18, X20) |
| backend S1: handler mengunci project `FOR UPDATE` penuh | `FOR NO KEY UPDATE` seperti `authorize` | — |
| backend S3 + AG-13 I5: `_record` menimpa `not_required` | superseded/`not_required` dan `succeeded` tidak ditimpa | `test_superseded_while_running_stays_not_required` (X21) |
| silent M2: approved tanpa project menunggu tercatat sukses | dilempar → gagal terlihat | `test_approved_without_a_pending_project_fails_visibly` |
| silent M3: DELETE ulang sesudah handler menyerah menjawab "accepted" | 409 `delete_failed`; give-up dicatat log error | `test_repeat_delete_after_a_failed_deletion_is_409` (X24) |
| silent M4: `dispatch` bisa melempar | try luar; kegagalan mencatat dilog, sweep mengulang | `test_dispatch_never_raises_when_recording_fails` (X22) |
| silent L1: give-up bisa dua kali | `== MAX_ATTEMPTS` | `test_gives_up_after_five` (X23) |
| silent L5 + backend nit: backoff di Python, baris menunggu menyesakkan batch | backoff di SQL (`_due_clause`) | `test_backoff_steps` ×4 (X9) |
| silent L6: `handler_error` bisa membawa parameter SQL | hanya baris pertama, diredaksi | — |
| AG-13 LOW-1, silent L8: guard folder tidak berguna; keadaan folder tak tercatat | guard dihapus; root dicek; audit `workspace: removed|absent|symlink` | `test_purge_refuses_a_missing_workspace_root` |
| AG-13 LOW-2: lock sebelum cek scope | scope dulu, lalu `FOR UPDATE` + `populate_existing` | `test_get_out_of_scope_is_404` |
| AG-13 LOW-3: jam dibaca sebelum menunggu lock | `decide` membaca jam sesudah lock; sweep: jam per dispatch | — |
| AG-13 LOW-4: renewal diaudit atas nama peminta lama | aktor = yang me-rename; `requested_by` dan `renewed_from` di metadata | `test_renew_supersedes_and_keeps_requester` |
| AG-13 LOW-6: catatan dengan NUL/kontrol → 500 | 422; baris baru dan tab tetap | `test_bad_decision_bodies_are_422`, `test_a_note_keeps_line_breaks` (X19) |
| AG-13 LOW-7: bukti konkurensi/404 lemah | test balapan rename vs keputusan; 404 sama dengan id acak; test lock deterministik | `test_rename_racing_a_decision_never_deletes_the_renamed_project`, `test_a_decision_waits_for_a_concurrent_change` (X6) |
| backend nit: penulisan status keputusan di luar store | `approval_store.decide` | — |
| backend nit: migrasi gagal bila ada baris `deleted` | backfill `deleted_at = now()` sebelum CHECK (AG-13 INFO-1: tetap 7 hari) | `test_migration_round_trip` |
| penjaga status-writer: `.status` di modul yang mengimpor `Task` | pembatalan task dipindah ke `services/project_tasks.py` | `test_only_states_module_writes_task_status` |

#### Review delta AG-13 @ afe69ec

**SIGNED OFF** (delta), bersyarat C0. Tidak ada CRITICAL/HIGH/MEDIUM. Ditutup di 830eea7: LOW-C (RUNBOOK §10.7: jangan pernah mengubah payload/hash/status approval dengan tangan; prosedur hash tidak cocok, `delete_failed`, `purge_failed`, root hilang), LOW-D (penantian lock dibuktikan lewat `pg_stat_activity`), INFO-1 (backfill `now()`).

Syarat yang tersisa:
- **C0:** output suite penuh @ 830eea7 dan @ e601616 di atas, dengan test bernama dalam output `-v`.
- **C3 (WP-3.1d):** kontrak import-linter/penjaga AST agar hanya `services/approvals.py` memanggil `approval_store.decide` dan hanya `approval_store` menulis `Approval.status`; `decide` menjadi UPDATE bersyarat yang memeriksa prasyaratnya sendiri (AG-13 LOW-5, LOW-B).
- **WP-3.1d:** jam konsumsi handler dibaca sesudah lock (`clock_timestamp()` atau `now` sesudah `_locked`) (LOW-A); `create` hanya untuk jenis yang punya handler (LOW-E); ToolGateway/AgentRuntime membaca registry yang divalidasi (syarat 3.1b C3).
- **WP pembuat task (3.2):** pembuatan task mengunci project (`authorize(lock=True)`) dan menolak project yang tidak `active` (AG-13 I3/INFO-3, WP-INT-04).
- **Diterima:** owner tunggal memutus permintaannya sendiri (§11.1; `four_eyes` P1); replay atas hapus yang sudah dijalankan menjawab 404 (approval ikut tak terlihat); `is_dir()` tidak membuktikan volume ter-mount (audit `workspace: absent` beruntun menandainya).

#### `/code-review` (sumbu standar + sumbu spec) @ 830eea7

Sumbu spec: 12 temuan (2 kurang, 2 tidak diminta, 2 salah, 6 drift dokumen). Sumbu standar: 3 pelanggaran keras, sisanya penilaian. Ditutup di e601616 (kode) dan commit dokumen sesudahnya.

| Temuan | Penutupan | Bukti |
|---|---|---|
| spec (a1): `create` menerima jenis tanpa handler (Goal 3, Non-goals) | `REQUESTABLE = {project_delete}`; jenis lain → `ValueError` (sekaligus AG-13 LOW-E) | `test_only_action_types_with_a_handler_can_be_requested` (mutan R2 `RED`) |
| spec (c5): `delete_failed` sesudah kegagalan pertama, padahal sweep masih mengulang | hanya sesudah `handler_attempts >= MAX_ATTEMPTS` (cocok RUNBOOK §10.7) | `test_a_first_failure_is_not_yet_delete_failed` (R1 `RED`) |
| spec (c6): `approval.consumed` diaudit pada project | diaudit pada approval (`resource_type="approval"`), aktor `system:approval_handlers` | `test_consumed_is_audited_on_the_approval` (R4 `RED`) |
| spec (b3): sweep mengulang `consumed` di luar spec dan di luar predikat index | dipertahankan (pemulihan crash, jalur idempotent); spec Goal 4 diperbarui; predikat `ix_approvals_handler_due` mencakup `consumed` (migrasi 0007 diubah di tempat, belum di `main`) | `test_migration_round_trip`; `pg_indexes` sesudah upgrade |
| spec (b4): fallback `archived` tidak disebut | dipertahankan, ditulis di spec Goal 5; test ditambah | `test_a_corrupt_previous_status_restores_to_archived` |
| spec (a2): ukuran workspace tidak ada di `summary` | tidak dihitung di 3.1c1 (walk folder di jalur request); Keputusan Lead 10 dan #72 diperbarui; diisi bila layar 3.1c2 membutuhkannya | — |
| spec (d7–d12): drift spec/plan | Goal 2 (`approval_store.py`), Goal 6 (§8), Goal 8 (test integrasi), Keputusan 12 dan Konflik (izin di service, route hanya sesi), Keputusan 14 (`not_required` juga untuk superseded); plan diberi bagian "Penyimpangan sesudah eksekusi" | — |
| standar (1): test regresi keamanan C1/C2 di `tests/integration` (backend.md, TEST_STRATEGY §1.5) | dipindah ke `tests/security/test_project_delete_security.py` | 3 test, nama tetap |
| standar (2): `/approvals` tanpa test 401, CSRF, paging (TEST_STRATEGY §3 `app/api`) | ditambah | `test_approvals_need_a_session`, `test_a_decision_needs_the_csrf_token`, `test_approvals_are_paged` |
| standar (3): `expires_at` NULL diperlakukan tiga cara (ARCHITECTURE §10: NULL = tidak kedaluwarsa) | `consume` dan handler kini sama dengan `can_decide`/`decide` | `test_an_approval_without_expiry_never_expires` (R3 `RED`) |
| standar (duplikasi): cek izin keputusan dua kali; `PAGE_SIZE_MAX` ganda; `_plain_text` meniru `has_hidden_characters` dengan himpunan lebih kecil (U+2028/U+2029 lolos) | `may_decide`; `projects.PAGE_SIZE_MAX`; catatan memakai `has_hidden_characters` (baris baru dan tab tetap boleh) | `test_bad_decision_bodies_are_422` + kasus U+2028 (merah dulu, lalu hijau) |
| standar (shotgun, nama, switch): literal `"project_delete"` di 4 tempat; `committed_view`, `_write`, `_audit`; `getattr(handler, path)` | `approval_store.PROJECT_DELETE` dipakai di semua tempat; `commit_and_view`, `_audit_event`, `audit_event`; peta metode eksplisit yang diperiksa pyright | pyright `0 errors` |
| standar (nit): docstring `ApprovalOut` "API §6"; RUNBOOK §10.7 sesudah `---` | §8; `---` dipindah ke akhir §10 | — |
| penilaian, tidak diubah | CHECK `ck_projects_deleted_at` tanpa `NOT VALID`/`VALIDATE`: tabel `projects` kecil (satu baris per project) dan migrasi di-backfill lebih dulu. `_now()` di 4 modul: satu baris, tanpa modul bersama yang cocok di lapisan ini. `audit_project`: pembungkus publik agar `_audit` tetap privat. `sessions` + `audit` berpasangan: worker tidak punya `ProjectEnv`. Status sebagai `str`: mengikuti CHECK + enum tuple di seluruh model. Dua aktor sistem (`system:approval_handlers` untuk event `approval.*`, `approval:<id>` untuk event project dan pembatalan task): yang kedua menunjuk approval mana yang menghapus project. `dict[str, object]` di helper test | — |

Mutan code-review (satu perubahan per run, dipulihkan; skrip scratchpad): R1 `delete_failed` pada kegagalan pertama, R2 semua jenis bisa diminta, R3 `expires_at` NULL tidak pernah bisa dikonsumsi, R4 `approval.consumed` diaudit pada project, R5 fallback membuka project sebagai `active`: semua `RED`.

### WP-3.1c2 (layar persetujuan dan hapus project) — `/approvals`, badge tertunda, aksi "Hapus" di `/projects` (FR-063, FR-067 layar; AC-13 layar)

Spec: `docs/superpowers/specs/2026-11-05-wp-3.1c-approvals-design.md` ("Goals 3.1c2", "Keputusan Lead 3.1c2"). Plan: `docs/superpowers/plans/2026-11-05-wp-3.1c2-approvals-screen.md`. Branch ditumpuk di atas WP-3.1c1 (d8ca0be), lalu di-rebase ke `main` 1dbce29 sesudah PR #20 di-merge. Isi identik kecuali yang ikut masuk dari `main` lewat 3.1b/3.1c1 (perbaikan zlib 1bf1e83 dan baris pemetaan SHA). SHA di bagian ini adalah SHA **sebelum** rebase, tempat test dan review dijalankan. Pemetaan lama → baru: 4294c1f → 5a699f7, 3bf02fb → 012e5c0, 15da926 → 18de1a2, 803160b → 81202e6, a297c87 → 2f7420f, 384e697 → ee59d19, 5d4f6c0 → 3da211d, 0a30d9b → 34eee30, 65c44c3 → 8786609, db0ebc7 → 6211702, ff435b1 → 8af3e7b, c061427 → 10764dc.

Keputusan Lead (rinci di spec):
- `project_name` ditambahkan pada respons `Approval` (dilaporkan di #72).
- Tertunda dikelompokkan per project (satu halaman 200, bila lebih ada teks "menampilkan n dari m").
- Kartu: payload sebagai teks JSON, hash pendek + lengkap di dialog, risiko sebagai teks.
- Dialog keputusan: mengirim `payload_hash` milik approval yang ditampilkan. "Dihapus" hanya diklaim bila status `consumed` dan handler berhasil.
- Riwayat: filter status, 20 per halaman.
- Badge: polling 30 detik, disembunyikan bila 0 atau gagal.
- "Hapus" di baris `/projects` dengan konfirmasi.

| Pemeriksaan | Hasil aktual |
|---|---|
| Frontend `format:check`, `lint`, `lint:guards`, `typecheck` @ ff435b1 | bersih |
| Frontend `npm test` @ ff435b1 | [Pasti] `535 passed` (40 file). Sebelum WP: 477. Test baru: klien approval 5, badge 4, aktivitas pengguna 3, teks keputusan 22, layar persetujuan 26, hapus project di `/projects` 5. Fixture shell `pendingApprovals()` di 13 file test |
| `npx vite build`, `npm audit --omit=dev --audit-level=high` | sukses; 0 vulnerabilities |
| Backend (`project_name`) @ 3bf02fb | ruff/format/pyright `0 errors`/lint-imports `3 kept`; `test_approvals_api.py` + `tests/security/test_approvals.py` + `test_cross_project.py` + `test_project_delete.py`: `177 passed` (sendirian) |
| Mutan frontend (satu per run, dipulihkan) | badge tidak menautkan, "Hapus" tanpa cek `project:delete`, klik ganda hapus, klik ganda keputusan: semua `RED`. Mutan klik ganda hapus awalnya `SURVIVED` (jawaban server datang sebelum klik kedua); test diperbaiki dengan menahan jawaban, lalu `RED` |
| Live check @ 384e697, diulang @ 5d4f6c0 (build produksi lewat `vite preview` + uvicorn + DB `kodekantor_test_rev` dimigrasi ke 0007; CSP Caddyfile disuntikkan) | [Pasti] Alur: dua permintaan hapus dari `/projects` → badge "2" (nama tautan "Persetujuan, 2 tertunda") → "Tertunda (2)" per project. Project bernama `<b>Hapus</b> …` tampil sebagai teks (0 elemen `<b>`). Tolak dengan catatan dua baris → project kembali `active`. Setujui → dialog menampilkan hash 64 karakter → "Project … dihapus." → `GET /projects/{id}` 404. Riwayat menampilkan penolakan dengan catatannya. 0 pelanggaran CSP; satu-satunya error konsol adalah 404 dari probe skrip itu sendiri |
| Lebar 390 px | 32 px scroll horizontal dari shell (sidebar `w-60` tetap; di luar cakupan, HANDOFF) |

Temuan live check yang ditutup di WP ini:
- **Ringkasan berbahasa Inggris di UI Indonesia.** `summary` server untuk `project_delete` adalah konstanta Inggris. Kartu dan dialog kini menyusun ringkasan dari payload (yang diikat hash) dalam bahasa layar. Jenis aksi yang belum dikenal tetap memakai `summary` server dan nama jenis mentah (5d4f6c0, test `shows an action type it does not know as it is`).
- **Teks panjang keluar dari kotak `Alert` di 390 px.** Badan `Alert` kini `min-w-0 break-words` (komponen bersama).
- **`Intl.DateTimeFormat` dengan `dateStyle` + `timeZoneName` melempar `TypeError`** (seluruh layar jatuh ke halaman galat). Ditemukan oleh test layar sebelum commit. Kini `timeStyle: "long"`, yang sudah memuat zona waktu.

Catatan:
- Approval milik project yang sudah dihapus ikut hilang dari riwayat, karena project dan approval-nya tidak terlihat lagi (keputusan 3.1c1). Jejaknya tetap ada di audit (`approval.decided`, `approval.consumed`, `project.deleted`). Dilaporkan di #72.
- Jumlah kunci i18n yang bertipe melewati ±600. `useTranslation()["t"]` dengan union kunci (`ArchiveImport.uploadErrorText`) membuat tsc gagal ("excessively deep"). Fungsi itu kini memakai `TFunction` i18next seperti `importText.ts`. Pola yang sama dipakai di modul teks baru.

#### Review WP-3.1c2 @ 5d4f6c0

Hasil awal:
- `kk-backend-reviewer` (delta `project_name`): APPROVE, 0 blocker/should, 3 nit.
- `kk-frontend-reviewer`: 0 blocker, 3 should, 4 nit.
- `kk-silent-failure-hunter`: 0 HIGH, 1 MEDIUM, 9 LOW.
- `kk-security-reviewer` (AG-13): **SIGNED OFF WITH CONDITIONS**, 0 CRITICAL/HIGH, 1 MEDIUM, 2 LOW, 7 INFO.

| Temuan | Penutupan (0a30d9b, 65c44c3) | Bukti |
|---|---|---|
| AG-13 M1: badge polling 30 dtk menahan sesi melewati idle timeout (setiap GET memajukan `last_seen_at`) | polling hanya selama ada input dalam 10 menit (`src/lib/userActivity.ts`); sekali baca susulan saat pengguna kembali | `userActivity.test.ts` (3), `Sidebar.test.tsx::polls only while the page is in use` (mutan K2 `RED`) |
| AG-13 L1: karakter bidi/zero-width di payload tampil apa adanya | `revealHidden` di payload dan ringkasan (`\uXXXX`); baris baru dan tab tetap | `shows hidden characters in a payload as escapes` (K3 `RED`); ringkasan diuji sesudah delta AG-13 (L3, ff435b1) |
| AG-13 L2: belum ada test bahwa hash tetap terikat saat daftar berubah di bawah dialog | test ditambah | `decides on the approval it was opened with, even when the list changes under it` |
| frontend S1 + silent MEDIUM + AG-13 I7: dialog bisa ditutup saat permintaan berjalan, hasil hilang | Batal nonaktif, Escape/klik luar diabaikan selama mengirim (dua dialog) | `stays open while the decision is in flight`, `keeps the delete dialog open while the request is in flight` (K1, K6 `RED`) |
| frontend S2: test 403/404/422 keputusan, 403 daftar, fokus | ditambah | `explains %s on a decision` ×3, `shows the permission state when the list itself is refused`, fokus h1 diperiksa |
| frontend S3 + silent L10: polling gagal mengganti kartu dengan galat | kartu tetap; banner "gagal dimuat ulang" + coba lagi | `keeps the cards and says the list is stale when a later read fails` (K4 `RED`) |
| silent L2/L3 + frontend nit: hasil non-hapus dan status tak terduga diklaim berhasil/berjalan | setiap status dipetakan; selain itu "hasil belum jelas, muat ulang" | `approvalText.test.ts` (11 kasus hasil; K5 `RED`) |
| silent L4: alasan 409 tak dikenal → "sudah diputuskan" | "tidak dapat diputuskan sekarang, muat ulang" | `approvalText.test.ts` |
| silent L5: semua 422 → "catatan tidak valid" | hanya bila `loc` berakhir `note`; selain itu teks galat umum | `approvalText.test.ts` |
| silent L8: label halaman riwayat memakai halaman filter baru dengan meta lama | memakai `meta.page` | [Kemungkinan Besar] tanpa test khusus; test paging riwayat tetap lulus (65c44c3) |
| frontend nit: `reasonOf` ganda | `errorReason` di `lib/describeError.ts` | `approvalText.test.ts` (alasan 409 lewat `errorReason`), test hapus `delete_failed` |
| backend nit: tidak ada test bahwa approval project terhapus hilang dari riwayat | assertion di `test_approve_deletes_and_the_project_is_gone` | `1 passed` (0a30d9b) |
| backend nit: rujukan #72 | #72 butir 3.1c2 | `docs/superpowers/specs/2026-10-24-development-system-design.md` §8 #72 (0a30d9b) |
| AG-13 I4: spec menyebut keputusan tanpa Idempotency-Key | teks spec diperbaiki (klien selalu mengirim key; keamanan dari 409) | spec Keputusan Lead 3.1c2 #4 (db0ebc7) |
| Diterima, tidak diubah | silent L6: tombol tetap nonaktif sesudah hasil tak diketahui (mengirim ulang hanya bisa 409/404; teks menyuruh muat ulang). silent L7: 404 sesudah keputusan bila project di-purge di antara commit dan baca (purge 7 hari; FK CASCADE). silent L9: badge disembunyikan saat galat (Keputusan Lead 6; layar `/approvals` menampilkan galatnya). frontend nit: riwayat `all` tanpa polling (dimuat ulang lewat invalidasi dan fokus). frontend nit: pengumuman hasil memakai pola `/projects` (fokus h1 + `role=status`). AG-13 I2: "7 hari" di teks i18n menduplikasi `PURGE_AFTER`. AG-13 I5: `requested_by` tampil sebagai `user:<uuid>`; nama tampilan butuh lookup user di backend → WP berikutnya. AG-13 I6: polling memuat semua baris tertunda di Python (tier S, baris kedaluwarsa) | — |

Mutan putaran review (satu per run, dipulihkan): K1 dialog keputusan bisa ditutup saat mengirim, K2 badge polling saat idle, K3 karakter tersembunyi tidak diungkap, K4 galat muat ulang mengganti kartu, K5 status tak dikenal diklaim "berjalan", K6 dialog hapus bisa ditutup saat mengirim: semua `RED`.

**Sign-off AG-13:** SIGNED OFF WITH CONDITIONS @ 5d4f6c0. Status syarat:
- **C1:** CI hijau di head PR untuk `test_approvals_api.py` (termasuk assertion `project_name`). Bukti lokal: `177 passed` @ 3bf02fb dan `1 passed` @ 0a30d9b. CI menyusul saat PR dibuka.
- **C2 (M1):** ditutup di WP ini (65c44c3) dengan test.
- **C3 (L1):** ditutup di WP ini (65c44c3), sebelum jenis aksi lain dapat diminta.
- **C4 (L2):** test ditambah (65c44c3).

#### Delta AG-13 @ db0ebc7

**SIGNED OFF WITH CONDITIONS** (delta). C2 dan C4 terpenuhi; C3 terpenuhi untuk payload. Tidak ada CRITICAL/HIGH/MEDIUM baru. Ditutup di ff435b1:
- **L3:** escape ringkasan tidak diuji. Kini diuji di kedua jalur `summaryText` (nama dari payload, `summary` server).
- **INFO:** karakter di luar BMP ditulis ambigu (`\ue0041`). Kini ditulis `\u{e0041}`.
- **INFO:** `pointermove` sintetis browser di bawah kursor diam bisa membuat halaman dianggap dipakai. `pointermove` tidak lagi dihitung sebagai aktivitas.
- Tetap terbuka: **C1**, CI hijau di head PR.

#### `/code-review` (sumbu standar + sumbu spec) @ db0ebc7

| Temuan | Penutupan (ff435b1 kecuali disebut) | Bukti |
|---|---|---|
| spec (c1): filter riwayat "Tertunda" mengirim `status=pending`, yang di server hanya berisi yang dapat diputuskan, sehingga permintaan yang terlihat di "Semua" tersembunyi | filter riwayat tanpa `pending`; spec Lead 5 diperbarui | `does not offer 'pending' as a history filter` (N1 `RED`) |
| spec (c2): panjang catatan dihitung dalam unit UTF-16, server menghitung karakter | `[...note].length` | `counts the note in characters` (N2 `RED`) |
| spec (a1): nama project, `requested_by`, catatan tidak lewat `revealHidden` | lewat `revealHidden` di grup, dialog, hasil, riwayat | `shows hidden characters in a project name…` (N3 `RED`) |
| spec (a2): Lead 5 "menunggu siapa" | teks spec diperbaiki: riwayat menunjukkan bahwa permintaan masih menunggu, bukan siapa pemutusnya | — (dokumen) |
| spec drift: Lead 3 (ringkasan), Lead 8 (fixture), plan Task 1/2/5, Review Focus 1 (dialog tetap terbuka pada 409) | spec diperbarui; plan diberi bagian "Penyimpangan sesudah eksekusi" | — (dokumen) |
| standar (keras, frontend.md): handler `submit` | `handleConfirm` di dua dialog | lint/typecheck |
| standar (frontend.md): boolean `sending`, `ran`, `decidedYes`, `failedBefore`; props `ProjectGroup` tanpa `type` | `isSending`, `hasRun`, `isApproved`, `hasFailedBefore`; `ProjectGroupProps` | lint/typecheck |
| smell: Repeated Switches di `decisionOutcome` | peta `RESULT_TEXTS` per jenis aksi | `approvalText.test.ts` (11 kasus hasil) |
| smell: union nada badge ditulis ulang; nama misterius (`deleteRequested`, `when`, `own`); ekspor tak terpakai | `VariantProps<typeof badgeVariants>`; `requestedDeleteName`, `dateTimeFormat`, `screenError`; ekspor dihapus | typecheck |
| Diterima, tidak diubah | `details` dibaca manual (`errorReason`, `isNoteError`): pola yang ada (`hasReason`, `conflictReason`). Penjaga kirim ganda di dua dialog tidak diangkat jadi hook: dua pemakai, empat baris. Invalidasi `onSettled` ganda di dua mutasi: dua baris. `useRequestProjectDelete` di `useApprovals.ts`: menghindari impor melingkar (plan, Penyimpangan). `requestError` dan `decisionError` mirip tetapi alasan dan teksnya berbeda per layar. Trio `(approval, project, permissions)` di backend. Slot `Badge` di Sidebar. Listener global `userActivity` (singleton modul, sengaja). `components/` memanggil hook `src/api` (frontend.md hanya melarang fitur mengimpor fitur) | — |

Mutan putaran code-review (satu per run, dipulihkan): N1 riwayat menawarkan `pending`, N2 catatan dihitung UTF-16, N3 nama project tidak diungkap, N4 karakter di luar BMP ambigu: semua `RED`.

**Status sign-off AG-13 WP-3.1c2:** SIGNED OFF WITH CONDITIONS (5d4f6c0, delta db0ebc7). C2, C3, C4, dan L3 ditutup. Satu-satunya syarat terbuka adalah **C1**, CI hijau di head PR (`test_approvals_api.py` dengan assertion `project_name`).

**C1 terpenuhi (7 Nov 2026).** [Pasti] Check run PR #21 di head 68db3db (`get_check_runs`): 9 dari 9 `success` (backend-lint, backend-types, backend-test, frontend, security-scan, sandbox-test, sandbox-isolation, infra-config, clean-install; selesai 13:10–13:16 UTC 6 Nov). `backend-test` menjalankan suite penuh termasuk `tests/integration/test_approvals_api.py` dengan assertion `project_name`. PR #21 di-merge PO ke `main` (2137385) pada 6 Nov 14:20 UTC. **Status sign-off AG-13 WP-3.1c2: SIGNED OFF**, tanpa syarat terbuka.


### WP-3.1d1 (🔒 ToolGateway dan approval R3) — gateway inti, `tool_calls`, approval `tool_r3` (FR-059–062, FR-064, FR-066, FR-067; AC-06, AC-13 bagian tool; T1, T5, T7, T10)

Spec: `docs/superpowers/specs/2026-11-07-wp-3.1d-tool-gateway-design.md` (WP-3.1d dibagi: 3.1d1 gateway + `tool_calls` + `tool_r3`, 3.1d2 builtin + pembungkus). Plan: `docs/superpowers/plans/2026-11-07-wp-3.1d1-tool-gateway.md`. Konflik: #72 butir 3.1d. Branch `claude/tender-maxwell-wbmsrg` (branch sesi ini) dari `main` 2137385 sesudah PR #21 di-merge.

Keputusan Lead (rinci di spec "Keputusan Lead 3.1d1"):
- Gateway memakai sesi sendiri; klaim `running` di-commit sebelum handler; `ToolContext` tanpa `db`, dengan `grant` (registry tervalidasi) dan `offered`.
- Status `tool_calls` + `running`/`cancelled`; idempotensi hanya untuk tool `side_effect`; replay tidak menjalankan handler lagi.
- Batas konteks: 64 KB per `tool_result`, 256 KB file yang tidak dikirim, 60 KB paket konteks per request (tiga ukuran berbeda).
- Audit `tool.denied` (setiap penolakan) dan `tool.executed` (R1+); input tidak valid = `error` tanpa audit; event `tool.call_started/finished` disimpan.
- Kuota diperiksa sebelum approval; project tidak `active` / task selesai → `denied`.
- `tool_r3`: satu terbuka per task, dikonsumsi gateway saat tool dijalankan, handler hanya memindahkan task (resume ke `draft` bila diparkir dari `draft`, selain itu `queued`; tolak/kedaluwarsa → `failed`).
- Penulis status approval dijaga trigger DB `approvals_status_guard` (pola `tasks_status_guard`) + penjaga AST pemanggil `decide`.

Bagian WP-INT yang terpenuhi oleh 3.1d1 (bukti untuk keputusan PO atas #71; status baris WP-INT tidak diubah): ToolPorts untuk approval R3 (ADR-022), jam handler sesudah lock (ADR-024), matriks §11.1 untuk `tool_r3` (ADR-034).

Temuan saat implementasi (sebelum review):
- **`core/redaction.py` kuadratik** pada deretan huruf panjang: pola kredensial URL mencoba skema dari setiap posisi (64 KB `a` = 2,8 dtk, 1 MB ± 12 mnt [Menebak, ekstrapolasi kuadratik]). Gateway meredaksi output handler sebelum dipotong, jadi output tool bisa memblokir event loop worker (T4). Diperbaiki: skema ≤ 32 karakter (1 MB = 64 ms), plus jendela redaksi 256 K karakter di gateway. Versi pertama perbaikan ini (d26ec35) juga memakai lookbehind dan membuat regresi redaksi (AG-13 HIGH, lihat review); lookbehind dihapus di 5b5b28a.
- **NUL** di input/output membuat baris `tool_calls` tidak bisa ditulis (PostgreSQL menolak `\x00`), sehingga hasil menjadi "tidak diketahui". NUL diganti U+FFFD.
- **Replay** membaca baris sesudah `rollback()` (objek kedaluwarsa) → `MissingGreenlet`. Ditemukan test, diperbaiki sebelum commit.
- Mutan G7 (potong sebelum redaksi) awalnya `SURVIVED`: test pertama tidak menaruh secret di garis potong. Test diganti 16 offset di sekitar garis potong.

#### Review WP-3.1d1 @ 622d199

Hasil awal (reviewer tidak menjalankan test DB; DB uji dipakai suite penuh Lead):
- `kk-backend-reviewer`: **BLOCK**, 1 blocker (B1), 5 should, 4 nit.
- `kk-silent-failure-hunter`: 0 HIGH, 5 MEDIUM, 7 LOW.
- `kk-security-reviewer` (AG-13): **NOT SIGNED OFF**, 1 HIGH, 4 LOW, 5 INFO. Syarat warisan dinyatakan TERTUTUP: 3.1a I2/T1 dan L3, 3.1b C3 (untuk gateway; 3.1f wajib memakai `grant_for`), 3.1c1 C3 [Kemungkinan Besar, bukti trigger di test DB], LOW-A, LOW-E.

| Temuan | Penutupan (5b5b28a) | Bukti (test; mutan) |
|---|---|---|
| AG-13 HIGH: lookbehind di pola kredensial URL (d26ec35) membuat URL sesudah `+`, `-`, `.`, angka, atau > 32 huruf tidak diredaksi, termasuk baris unified diff | lookbehind dihapus; batas skema `{0,31}` saja sudah linear | `tests/security/test_url_credential_redaction.py` (9 bentuk; 7 merah sebelum perbaikan); G31 |
| AG-13 INFO 1: `ruff format --check` gagal di 0008 | diformat | `227 files already formatted` |
| backend B1 + silent M2: input bersarang dalam (`RecursionError` di `redact_obj`), surrogate tunggal (`UnicodeEncodeError` di hash), NUL di payload R3 (jsonb) → `execute` melempar tanpa baris | input dinormalisasi sekali (NUL → U+FFFD, surrogate → `?`, maksimal 32 tingkat); lebih dalam = `invalid_input` dengan baris | `test_a_deeply_nested_input_is_recorded_as_invalid`, `..._to_a_refused_tool_still_leaves_a_denial`, `test_lone_surrogates_never_break_the_record`, `test_nul_in_an_r3_input_still_asks_for_an_approval`; G32, G33 |
| silent M1: `_record` gagal sesudah handler jalan → baris tetap `running`, tanpa jejak | baris ditandai `error`/`record_failed`, kegagalan diteruskan; pencatatan hasil di-shield | `test_a_failed_record_leaves_an_error_not_a_running_row`; G36 |
| backend S1 + silent M5: token sudah cancel → handler tetap mulai, approval R3 terkonsumsi | dicek sebelum approval dan klaim → `cancelled` tanpa handler | `test_a_cancelled_run_starts_no_handler`, `test_a_cancelled_run_consumes_no_approval`; G34 |
| backend S2 + silent M4: `_stop` menelan cancel pemanggil dan menunggu handler tanpa batas | `asyncio.wait({handler}, timeout=STOP_GRACE_S)` (5 dtk) | `test_a_caller_cancelled_while_the_handler_stops_stays_cancelled`, `test_a_handler_that_ignores_cancellation_cannot_hold_the_call`; G35 |
| backend S3 + silent L4: semua `ValueError` dari port → `input_not_canonical` | hanya `R3InputNotCanonical` | `test_an_approval_store_failure_is_not_reported_as_a_bad_input`; G38 |
| backend S4: DATA_MODEL belum mencatat 0008 | catatan realisasi `tool_calls` dan `approvals` | `docs/DATA_MODEL.md` |
| backend S5 + silent M3: baris `running` yatim | replay menutupnya `error`/`outcome_unknown` + audit + event; sweep umum untuk baris yatim tanpa replay = syarat 3.1f (recovery) | `test_replaying_a_running_row_closes_it_as_outcome_unknown`; G37 |
| silent L1: cancel di antara commit klaim dan handler | klaim + handler dalam satu `try`; cancel sesudah klaim selalu dicatat `cancelled` (shielded) | `test_a_cancelled_caller_still_records_the_call` |
| silent L2: teks replay | "still running or was interrupted"; ringkasan terpotong diberi penanda | `test_replaying_a_running_row_closes_it_as_outcome_unknown` |
| silent L3 + AG-13 LOW (b): tool R1+ tanpa `side_effect` bisa jalan dua kali | `register` menolak | `test_risky_tools_must_be_side_effects` ×3; G39 |
| silent L6: log tanpa korelasi; redaksi `exc_info` | `correlation_id`/`task_id` di log gateway; [Pasti] `format_exc_info` berjalan sebelum `_redact` di structlog | review kode `app/core/logging.py` |
| silent L7: waiter token gagal dianggap cancel | hanya `ctx.cancel.cancelled` = cancel; selain itu `error`/`internal` + log | review kode |
| AG-13 LOW: awalan secret di tepi jendela redaksi | 4096 karakter terakhir jendela yang terpotong dibuang | `test_a_secret_cut_at_the_window_edge_never_reaches_the_model`; G40 |
| AG-13 LOW: payload R3 menyimpan secret | input R3 yang berubah oleh redaksi → `secret_in_input` | `test_an_r3_input_carrying_a_secret_is_refused`; G42 |
| AG-13 LOW (a): R3 tanpa `agent_run_id` tidak terikat agent | R3 wajib dari agent run → `r3_needs_agent_run` | `test_an_r3_call_outside_an_agent_run_is_refused`; G41 |
| AG-13 LOW: trigger hanya menjaga `status` | trigger juga membekukan `project_id`, `task_id`, `action_type`, `risk_level`, `payload`, `payload_hash`, `requested_by`, `created_at` sesudah insert | `test_what_was_approved_never_changes` ×5; G43 |
| AG-13 INFO 5: field `exclude=True` tidak ikut hash R3 | `register` menolak model input R3 dengan field `exclude` | `test_an_r3_input_model_cannot_exclude_fields`; G44 |
| backend N1: penanda menutupi flush liar | bukan bug: `begin_nested()` melakukan autoflush sebelum savepoint, jadi tulisan liar ditolak trigger | `test_a_stray_status_change_is_not_flushed_under_the_marker` (lulus tanpa perubahan kode) |
| backend N2–N4 | hash atas input ternormalisasi (tanpa `default=repr`); status replay lewat himpunan `ToolStatus`; komentar `consumed` di handler `tool_r3` | — |
| Diterima / dibawa | silent L5 + AG-13 INFO 2: gateway tidak memarkir task dan `approval_required` tidak dihitung kuota → engine (3.2) memarkir dan runtime (3.1f) menghentikan run pada `approval_required`; handler `tool_r3` yang `gave_up` meninggalkan task menunggu → engine/RUNBOOK. AG-13 INFO 3: replay tidak menulis baris baru (docstring diperbaiki). AG-13 INFO 4: trigger adalah pengaman tambahan; batas sebenarnya tidak adanya tool approval (R4 ditolak `register`) | spec "Syarat warisan → pemilik" |

#### `/code-review` (sumbu standar + sumbu spec) @ 5b5b28a

Sumbu standar: 1 pelanggaran keras, 2 keras-ringan, 1 lunak, smell. Sumbu spec: 2 kurang, 1 salah, 4 tidak diminta (alasan keamanan), drift dokumen. Ditutup di c0c805c.

| Temuan | Penutupan | Bukti |
|---|---|---|
| standar (keras, backend.md "test regresi di `tests/security/`"): regresi AG-13 LOW dan L3 ada di `integration`/`unit` | dipindah: `tests/security/test_approval_guard.py` (trigger + isi beku), `test_cancel_token.py`, `test_tool_gateway_security.py` (R3 tanpa run, R3 berisi secret, tepi jendela) | 239 passed (daftar file di bagian bukti) |
| standar (keras-ringan, delivery-roster aturan 2 "perubahan kontrak memerlukan ADR") | **ADR-070 (Proposed)** di DECISIONS | — (dokumen) |
| standar (keras-ringan): deviasi §4.2 yang belum dilaporkan (`ToolSpec.capability`/`write_paths`, `ToolOutput.artifacts`, `tool_defs_for(grant)`, `raw_input: object`) | spec "Konflik", #72, ADR-070 | — (dokumen) |
| standar (lunak, TEST_STRATEGY §2 `test_policy.py` "matriks permission profile × tool"): 13 baris pilihan | matriks penuh: setiap tool katalog × setiap prasyaratnya (+ R2 `sandbox`) | `test_every_catalog_precondition_is_enforced` (semua kasus `PASSED`) |
| spec (a1, Goal 5 "agent di metadata audit"): `approval.requested` tanpa agent | `create(..., metadata={"agent_id"})` | `test_the_request_audit_names_the_agent` |
| spec (a2, Goal 8 "hanya `app.llm.base`"): kontrak berupa daftar enam modul | `forbidden_modules = ["app.llm"]` + `ignore_imports = ["app.tools.** -> app.llm.base"]` | mutan impor `app.llm.pricing` dan modul baru `app.llm.newmod` dari tools → kontrak BROKEN |
| spec (c1, step 5 "yang sampai ke handler"): kuota menghitung `invalid_input` dan batal sebelum mulai | baris itu diberi `error_code` `invalid_input`/`not_started` dan dikecualikan | `test_calls_that_never_started_do_not_use_the_quota` |
| spec (b): perilaku tambahan dari review (kode tolak baru, pembekuan isi approval, `MAX_INPUT_DEPTH`, `STOP_GRACE_S`, `record_failed`, replay menutup baris `running`) | dipertahankan (alasan keamanan); dicatat di spec "Konflik", #72, ADR-070 | — (dokumen) |
| spec drift: urutan replay/kuota, `ports` di `ToolContext`, kalimat regex di tracker, catatan DATA_MODEL insert, daftar mutan | spec Goal 1–3 dan Keputusan 2 diselaraskan; tracker dan DATA_MODEL dikoreksi; daftar mutan di bawah | — (dokumen) |
| smell: konstanta mati `_R3_REQUESTER`; teks "outcome unknown" ganda; status `str` dengan `type: ignore`; `RISK_LEVEL = 3`; seam test mengetik ulang penanda; `ToolStatus` vs enum tanpa test | dihapus/dibagi/diketik (`ToolStatus`), `RiskLevel.R3`, konstanta model, `test_tool_statuses_match_the_table` | pyright `0 errors` |
| Tidak diubah (penilaian) | Data Clumps `(session, ctx, row, …, started)` dan ukuran `gateway.py` (~800 baris): dipecah bila 3.1d2 menambah builtin dan port. Predikat kedaluwarsa di `consume`/`decide`/`authorize`: dua di SQL, satu di Python sesudah lock, sengaja. `now` tak terpakai di handler `tool_r3`: bagian protokol `ApprovalHandler`. `test_r4_never_registered` vs `test_r4_lists_are_one_source`: yang pertama menguji katalog, yang kedua daftar R4 | — |

Mutan (satu perubahan per run, dipulihkan; skrip di scratchpad, dijalankan di git worktree terpisah supaya reviewer tidak membaca kode termutasi). Semua `RED`:
- G1 tanpa cek `offered`, G2 tanpa allowlist, G3 prasyarat dilewati, G4 path tulis tidak dicek, G6 baris `running` dianggap selesai, G7 potong sebelum redaksi, G8 timeout dilaporkan `ok`, G9 project non-aktif boleh, G10 kuota diabaikan, G11 R3 tanpa approval, G12 approval hash lain dikonsumsi, G13 `decide` tanpa hash, G14 trigger menerima penulis lain, G15 jam handler sebelum lock, G16 cancel lintas thread tanpa `call_soon_threadsafe`, G17 task belum diparkir dianggap sukses, G18 pesan exception digemakan, G19 input tidak diredaksi, G20 resume selalu `queued`, G21 jenis tanpa handler bisa diminta, G22 penolakan tanpa audit, G23 penanda tidak di-reset, G24 R1 tanpa audit, G25 task selesai boleh, G26 NUL dipertahankan, G27 pencatatan gagal mengganti cancel, G28 pola URL kuadratik, G29 tanpa jendela redaksi, G30 `tool_use_id` dipakai ulang di-replay, G31 lookbehind URL kembali (AG-13 HIGH), G32 tanpa batas kedalaman input, G33 surrogate dipertahankan, G34 run batal tetap memulai handler, G35 stop tanpa grace, G36 pencatatan gagal meninggalkan `running`, G37 replay tidak menutup `running`, G38 semua `ValueError` = `input_not_canonical`, G39 R1 tanpa side effect terdaftar, G40 tanpa pemangkasan tepi jendela, G41 R3 tanpa agent run, G42 secret di input R3, G43 isi approval bisa diubah, G44 model R3 dengan field `exclude`.
- Putaran pertama (sebelum review): G7 `SURVIVED` (test pertama tidak menaruh secret di garis potong; test diganti), G29 `SURVIVED` (redaksi linear memberi hasil sama; test kini mengukur panjang teks yang diredaksi). Keduanya `RED` sesudah test diperbaiki.

#### Delta AG-13 @ c0c805c

**SIGNED OFF WITH CONDITIONS** (delta). HIGH tertutup (skrip pembanding AG-13 di HEAD: tidak ada `LEAK`; redaksi 262.144 karakter 0,034–0,053 s). LOW tepi jendela, secret di input R3, R3 tanpa run, `register` side effect, field `exclude`, dan trigger isi approval tertutup (trigger [Kemungkinan Besar]: test DB dijalankan Lead, bukan AG-13). Tidak ada CRITICAL/HIGH baru.
- **LOW baru (C2):** kode `ToolError` handler bisa memakai `invalid_input`/`not_started` dan keluar dari hitungan kuota. **Ditutup di WP ini (c52ca30)**, tidak dibawa: kode handler yang bentrok ditulis `handler_<code>`; test `tests/security/test_tool_gateway_security.py::test_a_handler_cannot_take_its_call_out_of_the_quota`; mutan G47 merah.
- **INFO:** replay menutup baris `running` milik panggilan yang masih hidup bila runtime menjalankan `tool_use_id` yang sama bersamaan (aman untuk T7, bukti T10 keliru) → syarat C3 untuk 3.1f.
- Ikut berubah karena trigger baru: `tests/security/test_project_delete_security.py::test_tampered_payload_is_not_consumed` (3.1c1) kini membuktikan dua lapis: database menolak edit payload, dan bila pemilik tabel mematikan trigger dalam satu transaksi, handler tetap menolak karena hash dihitung ulang dari project. Assertion lama dipertahankan.

| Pemeriksaan @ c52ca30 | Hasil aktual |
|---|---|
| Suite backend penuh (sendirian, 02:38:47–02:43:35 UTC 7 Nov) | [Pasti] `1 failed, 2508 passed in 284.89s`. Satu-satunya kegagalan `tests/unit/test_paths.py::test_deep_symlink_chain_is_a_violation` juga gagal di `main` 2137385 pada container ini (baseline: `1 failed, 1652 passed` dengan `-x`, lalu suite penuh `2183 passed` + kegagalan yang sama), jadi tidak terkait WP ini; di CI `backend-test` PR #21 lulus |
| `-v` atas 14 file DB (syarat C1 AG-13): `tests/security/test_approval_guard.py`, `test_cancel_token.py`, `test_tool_gateway_security.py`, `test_url_credential_redaction.py`, `test_project_delete_security.py`, `tests/integration/test_tool_tables.py`, `test_tool_gateway.py`, `test_tool_r3.py`, `test_gateway_denials.py`, `test_approval_store.py`, `test_approval_tables.py`, `test_project_delete.py`, `test_approval_handlers.py`, `test_approvals_api.py` | [Pasti] `243 passed in 32.13s`, 243 baris `PASSED`, termasuk `test_denied_tool_recorded_and_audited` (AC-06), `test_migration_round_trip` (0008), `test_what_was_approved_never_changes` ×5, `test_url_credentials_are_redacted_whatever_precedes_them` ×9, `test_tampered_payload_is_not_consumed`, `test_a_person_decides_a_tool_r3_through_the_api`, `test_cancel_from_another_thread_wakes_the_waiter` |
| `ruff check .`, `ruff format --check .`, `pyright`, `lint-imports` | [Pasti] `All checks passed!`, `229 files already formatted`, `0 errors`, `Contracts: 5 kept, 0 broken` |
| Mutan G1–G48 (worktree terpisah) | [Pasti] semua `RED` (G5, G45–G48 di batch tambahan @ c52ca30) |
| CI PR #22 (head akhir 3e1839a, sesudah perbaikan CI gitleaks/Trivy/format) | [Pasti] `get_check_runs`: 9 dari 9 `success` (backend-lint, backend-types, backend-test, frontend, security-scan, sandbox-test, sandbox-isolation, infra-config, clean-install; 02:48:53–02:55:45 UTC 7 Nov). PR #22 di-merge PO ke `main` (710d495) pada 02:55:45 UTC 7 Nov |

**Status sign-off AG-13 WP-3.1d1:** SIGNED OFF WITH CONDITIONS (review @ 622d199 NOT SIGNED OFF → delta @ c0c805c). Syarat:
- **C1:** suite penuh hijau di head dan dikutip (di atas), dan CI hijau di PR #22. **Terpenuhi (7 Nov 2026):** 9/9 `success` di 3e1839a (baris CI di atas).
- **C2:** ditutup di c52ca30.
- **C3 (3.1f):** AgentRuntime memakai `grant_for`; satu `tool_use_id` tidak pernah dieksekusi bersamaan dan lease task dipegang selama run; run berhenti pada `approval_required`; test ujung-ke-ujung `test_prompt_injection.py` dan `test_secret_redaction.py`.

Syarat yang dibawa ke WP berikutnya (juga di spec "Syarat warisan → pemilik"):
- **3.1d2:** builtin R0/R1 + pembungkus; WP-1.2 (`git.diff` disaring `AGENT_READ`, `*.env`), WP-2.1c (I-b `exclusive()` untuk `git.commit_task`, I-6 index = tree), WP-2.1d (Budget `.agentignore`, `AGENT_READ_LIMIT` preview, redaksi preview/simbol, TOCTOU worktree, D1/D3 memori git); port handler yang butuh domain; pemecahan `gateway.py` bila builtin menambah tanggung jawab.
- **3.1f:** C3 AG-13 di atas; recovery menandai baris `tool_calls` yang macet `running` tanpa replay; runtime tidak memegang lock baris task selama `execute`; resume `tool_r3` melanjutkan `agent_run` yang sama.
- **3.2 (engine):** memarkir task di `waiting_approval` hanya bila approval masih `pending`; handler `tool_r3` yang `gave_up` (task tetap menunggu) ditangani engine/RUNBOOK.
- **Sebelum tool R3 pertama dihidupkan (P2):** tinjau ulang `secret_in_input` dan aturan field `exclude` bersama tool nyata.

**Status sign-off AG-13 WP-3.1d1 (7 Nov 2026):** C1 dan C2 tertutup. Yang tersisa hanya **C3**, yang memang milik WP-3.1f (AgentRuntime), bukan syarat merge 3.1d1.

### Keputusan PO 7 Nov 2026 — perbaikan akar EX-03, ADR-070, konflik #66/#67/#68/#71 (PR #23)

PO menyetujui rekomendasi Lead atas semua butir yang menunggu keputusan, dan meminta langsung dijalankan.

| Keputusan | Dikerjakan | Bukti |
|---|---|---|
| EX-03 caddy: bangun ulang dengan Go ≥ 1.26.10 dan x/net ≥ 0.62.0 sebelum 2026-11-30 | `infra/caddy/Dockerfile` + `infra/caddy/build/` (entry point resmi + modul standar; Caddy 2.11.7, Go 1.26.10, x/net 0.62.0, go-jose v4 4.1.6; `-mod=readonly`, build dengan `GOPROXY=off`; versi pertama memakai Caddy 2.11.9 dan diturunkan setelah review AG-13 M1, lihat di bawah); runtime alpine 3.24 digest egress-proxy; compose `kodekantor/caddy`; infra-config memvalidasi Caddyfile dengan image ini; entri EX-03 caddy dihapus | Lokal (2.11.9, sebelum M1): `caddy version` → `v2.11.9`, `build-info` → `go1.26.10`, `golang.org/x/net v0.62.0`; `Valid configuration`; container hardened (read-only, cap_drop ALL + NET_BIND_SERVICE, no-new-privileges) melayani TLS di :443 dan `:2019/config/`. Trivy (DB 7 Nov) + `scan_gate.py`: 0 temuan OS, 1 HIGH tanpa perbaikan (`go-jose/v3` CVE-2026-116587, EX-02), `gate: PASS (0 blocking)`. CI @ f933ba9 `security-scan` `gate: PASS (0 blocking)` tanpa entri EX-03 caddy [Pasti] |
| EX-03 docker-socket-proxy: image sendiri | `infra/socket-proxy/Dockerfile`: digest tecnativa v0.5.0 yang sama + `libcrypto3/libssl3 ≥ 3.5.8-r0`, `pcre2 ≥ 10.49-r0`, `zlib ≥ 1.3.2-r1`, `musl/musl-utils ≥ 1.2.6-r3`; HAProxy, template, entrypoint dan flag ADR-026 tidak berubah; entri EX-03 dihapus | Trivy lokal atas image upstream (DB 7 Nov): 9 temuan, semuanya di 6 paket yang dinaikkan. Build lokal tidak bisa (dl-cdn.alpinelinux.org 403 dari proxy sandbox). CI @ f933ba9: `kodekantor/socket-proxy:dev: alpine 3.24.1, 1 results, 0 HIGH/CRITICAL findings`; `clean-install` hijau (sandbox-manager sehat lewat proxy, healthcheck lewat Caddy, restore drill) [Pasti] |
| ADR-070 Accepted; "R3 hanya dari agent run" ditinjau di WP-9.0 | DECISIONS ADR-070 status + catatan WP-9.0 (approval diikat ke `job_id`); ARCHITECTURE §4.2 (kontrak `AgentGrant`/`ToolContext`/`ToolSpec`/`ToolOutput`/`ToolResult`/`ToolGateway`) dan §6.1; SECURITY_MODEL §3 urutan cek; DATA_MODEL baris `tool_calls` | Kontrak §4.2 dicocokkan dengan `backend/app/tools/base.py` dan `gateway.py` (`grant_for` di `app/agents/grants.py`) |
| #66: pin Python 3.12 | `backend/.python-version` = 3.12; `.claude/rules/backend.md` tanpa "CI juga 3.13" | `uv sync --locked` → `Python 3.12.3`; `tests/unit/test_paths.py` → `201 passed` (di 3.13 `test_deep_symlink_chain_is_a_violation` gagal) |
| #67/#68: usulan kontrak WP-2.1b | API_CONTRACTS §3: sumber `{type:"upload"}`, bentuk 202 `/imports` = §11 #14, alasan 409, kode `repository.error`; §1: baris 408 `BAD_REQUEST` + `details[0].reason` | Dicocokkan dengan kode: `app/api/routes/projects.py` (`Literal["upload"]`), `app/api/routes/project_imports.py` (`_stopped` 408, data 202), `app/services/project_imports.py` (`_conflict`, kode error), `app/core/idempotency.py` (408 tidak disimpan) |
| #71: WP-INT-03 sebagian terpenuhi; WP-INT-05 diverifikasi sebelum P4 | Dicatat di spec §8 #71 | WP-INT-03: transaksi handler approval ADR-024 (WP-3.1c1, `app/services/approval_handlers.py`) dan ToolPorts ADR-022 + kontrak import-linter (WP-3.1d1). WP-INT-05 (ADR-030): `pytest tests/unit/test_redaction.py tests/security/test_url_credential_redaction.py` → `88 passed`; 20 kasus khusus ADR-030 (5 header termasuk `X-Api-Key`, 10 `key=value`/`key: value` huruf kecil termasuk `.netrc`, 5 negatif termasuk `token_count = 3`) `PASSED` [Pasti]. Status baris WP-INT di WBS tidak diubah agent |
| CI sandbox-isolation merah di bcc2398 (hanya dokumen): `test_memory_limit` → `('failed', 137, None)`, intermiten sejak PR #22 | Akar masalah: moby v28 `daemon/monitor.go` menyetel `OOMKilled` dari `EventOOM` yang terpisah dari `EventExit`; bila exit tiba lebih dulu, `wait` sudah kembali dan inspect pertama melihat `false`, sehingga OOM dilaporkan sebagai kode yang gagal (prinsip #1). `docker_driver._late_oom`: exit 137 (SIGKILL) diperiksa ulang tiap 0,1 detik sampai 2 detik; exit lain tetap satu inspect | Test merah dulu dengan gejala yang sama (`assert ('failed', 137, None) == ('error', 137, 'OOM_KILLED')`), lalu hijau: `test_an_oom_recorded_after_the_exit_is_still_an_oom`, `test_a_sigkill_without_an_oom_stays_the_code_s_own_exit` (SIGKILL sendiri tetap `failed`, jendela terbatas), `test_an_ordinary_exit_is_inspected_once`. `sandbox_manager`: ruff, format, pyright bersih; `154 passed, 1 skipped`. dockerd lokal cgroup v1, jadi race cgroup v2 hanya terbukti lewat CI |

Tetap terbuka (bukan bagian keputusan ini): cakupan scan #57; EX-02, EX-04, EX-05, EX-06 masih menunggu persetujuan PO; EX-03 tersisa hanya npm `kodekantor/sandbox-node` (2026-11-30).


#### Review AG-13 PR #23 @ ef377bd (infra/compose, sandbox 🔒)

`kk-security-reviewer`: **SIGNED OFF WITH CONDITIONS**. 0 CRITICAL/HIGH, 2 MEDIUM, 3 LOW, 8 INFO. CI @ ef377bd 9/9 `success` (backend-test `2509 passed`, sandbox-isolation `23 passed`, security-scan `gate: PASS (0 blocking)`).

| Temuan | Penutupan | Bukti |
|---|---|---|
| M1 (syarat sebelum merge): Caddy 2.11.9 (rilis 4 Nov) dan `x509roots/fallback` (30 Okt) melanggar aturan umur dua minggu; 2.11.9 tidak diperlukan untuk menutup CVE | `go.mod` dibangun ulang dari nol: Caddy **2.11.7** (3 Okt) + `x/net` 0.62.0 + go-jose v4 4.1.6; `main.go` sama dengan entry point resmi v2.11.7 (termasuk `time/tzdata`, INFO I3). **Pengecualian umur: `golang.org/x/net` v0.62.0** (rilis 27 Okt 2026, 11 hari): perbaikan CVE-2026-78669 (DoS HTTP/2 di :443 publik) dan CVE-2026-78661; tidak ada versi perbaikan yang lebih tua; integritas lewat `go.sum` + `-mod=readonly` + build `GOPROXY=off`; ditinjau ulang 2026-11-10 (umur dua minggu tercapai) | Cek `.info` proxy.golang.org untuk 164 modul `go.mod`: satu-satunya yang lebih muda dari 2026-10-24 adalah `golang.org/x/net v0.62.0`. Build lokal: `caddy version` → `v2.11.7`; `build-info` → `go1.26.10`, `golang.org/x/net v0.62.0`, `go-jose/v4 v4.1.6`; Caddyfile `Valid configuration` |
| M2: belum ada bukti runtime bahwa socket-proxy turunan masih menegakkan ADR-026 (3) | `infra/tests/socket_proxy_probe.py` dijalankan di clean-install dari container sandbox-manager: 4 endpoint yang dibutuhkan → 200, 12 endpoint lain (`/info`, `/volumes`, `/networks`, `/events`, `/system/df`, `/secrets`, `/plugins`, `POST /build`, `POST /exec/<id>/start`, `/swarm/init`, `/volumes/create`, `/networks/create`) → 403. `test_socket_proxy_image_changes_packages_only`: Dockerfile socket-proxy hanya ARG/FROM/RUN (ENV/CMD/USER/COPY akan mengubah default `ALLOW_*`/`SOCKET_PATH` upstream) | Probe lokal terhadap image upstream dengan 26 flag compose → semua sesuai, exit 0; mutan `INFO=1` → `GET /info answered 200, expected 403`, exit 1. Guard statis: mutan `ENV ALLOW_START=1` → `FAILED`. actionlint, shellcheck exit 0. Bukti untuk image turunan: CI clean-install |
| L1: komentar "seri rilis yang sama (zlib 1.3)" salah (CI memasang zlib 1.4-r0), versi `>=` mengambang | Komentar Dockerfile dikoreksi (HAProxy tidak me-link zlib; apk memasang revisi terbaru cabang v3.24); RUNBOOK §12.1 menjelaskan akibatnya bagi image di host | – |
| L2: tidak bocornya `build_ca` di socket-proxy hanya terbukti lewat konstruksi | Dibawa: job CI yang membangun semua `kodekantor/*` dengan CA dummy lalu memeriksa fingerprint-nya tidak ada di `/etc/ssl/certs` (pemilik: WP infra berikutnya, sebelum G7) | – |
| L3: `_late_oom` menganggap inspect non-200 sebagai "bukan OOM" | Bila tidak ada satu pun inspect yang menjawab, exit 137 berakhir `error/DOCKER_ERROR`, bukan `failed` | `test_a_sigkill_whose_state_cannot_be_read_is_not_the_code_s_failure` merah dulu (`('failed', 137, None) == ('error', 137, 'DOCKER_ERROR')`), lalu hijau; `sandbox_manager` `155 passed, 1 skipped`, ruff/format/pyright bersih |
| INFO I2: kalimat SECURITY_MODEL §3 | `invalid_tool_use_id` disebut; "setiap penolakan → `tool.denied`" dibatasi ke penolakan kebijakan (input tak valid = `error` tanpa audit); BudgetGuard ditandai rencana WP-3.1f | – |
| INFO I5: build Go tanpa jaringan | `RUN GOPROXY=off go build` | build lokal lulus |
| INFO I1, I4, I6, I7, I8 | Tidak ada tindakan; I8 (dua pytest pada DB uji yang sama saling mencemari) juga dialami Lead: worktree WP-3.1d2 kini memakai DB `kodekantor_test_wt` dan Redis index 14 | – |

#### Delta AG-13 @ 0cc6045 dan PR lanjutan

**Fakta merge [Pasti]:** PR #23 di-merge PO di head ef377bd (merge commit f9a9584, 07:31:45 UTC 7 Nov), sesudah CI 9/9 hijau tetapi **sebelum** syarat M1 ditutup. Akibatnya `main` sempat memuat Caddy 2.11.9 tanpa pengecualian umur tertulis. Commit 0cc6045 di-push ke branch sesudah merge, sehingga tidak memicu CI (semua workflow hanya `pull_request` dan `push` ke `main`). Branch dimulai ulang dari `main` f9a9584; commit itu di-rebase (5db3aca) dan dibawa PR lanjutan.

`kk-security-reviewer` (delta): **SIGNED OFF WITH CONDITIONS** untuk isi 0cc6045. M1, M2, L1, L3 ditutup isinya; L2 dibawa. Syarat: PR baru dengan CI 9/9 hijau, termasuk langkah clean-install "Socket proxy allowlist" (4×200, 12×403 terhadap `kodekantor/socket-proxy`; **gagal = sign-off batal**), infra-config membangun caddy dengan `GOPROXY=off`, dan security-scan `gate: PASS` untuk image 2.11.7; lalu merge segera.

| Temuan delta | Penutupan | Bukti |
|---|---|---|
| L4: Caddy 2.11.7 membawa kembali chi v5.3.2 (CVE-2026-114437 MEDIUM, spoofing IP di `ClientIPFromXFF`, kemungkinan besar tidak terjangkau) | `github.com/go-chi/chi/v5` v5.4.0 (rilis 2026-10-12, lolos aturan umur); `go mod tidy` tidak mengubah modul lain | Trivy lokal (DB 7 Nov) semua severity atas image baru: chi tidak ada lagi; sisa zlib CVE-2026-4738 MEDIUM (base, dipakai apk-tools), go-jose v3 1 HIGH tanpa fix (EX-02) + 2 MEDIUM, GO-2026-5932 UNKNOWN |
| L5: kalimat `invalid_tool_use_id` di SECURITY_MODEL §3 salah urutan | "Untuk tool side effect … sesudah validasi skema dan sebelum cek path; tool tanpa side effect menyimpannya sebagai null" | dicocokkan dengan `gateway.py` `execute` (cek `spec.side_effect and use_id is None` sesudah `model_validate`, sebelum `_path_refusal`) |
| INFO: `x/sync` juga naik lewat MVS | disebut di komentar `infra/caddy/Dockerfile` | – |
| INFO: `EXEC=0` tidak memblokir `POST /containers/<id>/exec` (hanya `/exec/*`); kontrol T3 yang sebenarnya adalah network `exec` + HostConfig buatan manager | Dibawa: catatan di ADR-026/SECURITY_MODEL bersama L2 | probe reviewer terhadap image upstream |
| P2: tidak ada CI untuk commit sesudah merge | PR lanjutan | – |

Catatan suite lokal (bukan temuan review): `tests/security/test_search_inputs.py::test_a_large_search_output_never_blocks_the_loop` (ambang jeda event loop 0,5 dtk) gagal 2 kali di suite penuh lokal pada Python 3.12, setiap kali bersamaan dengan build Go/Docker, Trivy, atau subagent. Lulus sendiri 3/3, lulus di bawah 8 proses CPU penuh 3/3, lulus di `tests/security` (397 passed), lulus sesudah semua test integrasi (885 passed), dan lulus di CI (2509 passed). Hipotesis CPU, waktu fork, dan GC diuji dan gugur; akar pastinya belum terbukti [Kemungkinan Besar: gangguan I/O atau memori dari pekerjaan paralel]. Suite penuh diulang saat mesin idle sebelum PR lanjutan dinyatakan selesai.

**Syarat delta terpenuhi (7 Nov 2026), PR #24 @ d80a4e2.** [Pasti] `get_check_runs`: 9 dari 9 `success` (08:00:24–08:06:47 UTC). Log clean-install, langkah "Socket proxy allowlist" terhadap `kodekantor/socket-proxy` yang dibangun CI: `allow GET /_ping: 200`, `/version: 200`, `/containers/json: 200`, `/images/json: 200`; `deny` 403 untuk `/info`, `/volumes`, `/networks`, `/events`, `/system/df`, `/secrets`, `/plugins`, `POST /build`, `POST /exec/0123456789ab/start`, `POST /swarm/init`, `POST /volumes/create`, `POST /networks/create`. infra-config (build caddy dengan `GOPROXY=off`, validasi Caddyfile) dan security-scan (gate) `success`. **Status sign-off AG-13 PR #23 + #24: SIGNED OFF**; dibawa ke WP infra berikutnya (sebelum G7): L2 dan catatan exec-create ADR-026.

### WP-3.1d2a (🔒 builtin R0 dan pembungkus konten tak tepercaya) — `repo.*`, `repo.search_text`, `git.status/diff/log`, `security.scan_secrets`, `<untrusted_content>` (FR-059–062 bagian builtin; T1, T2, T5; syarat warisan WP-1.2, WP-2.1c sebagian, WP-2.1d)

Spec: `docs/superpowers/specs/2026-11-07-wp-3.1d-tool-gateway-design.md` (Goals 3.1d2a, Keputusan Lead 3.1d2 #1–#9). Plan: `docs/superpowers/plans/2026-11-07-wp-3.1d2a-builtins.md`. 3.1d2b (`code.*`, `git.commit_task`, `repo.search_symbol`) menyusul.

**Keterbatasan nyata:** belum ada kode yang membuat worktree task (`create_worktree` tanpa pemanggil, `Task.base_commit` tidak ditulis). Builtin ini diuji dengan worktree fixture dan baru dipakai produk setelah runtime/engine (3.1f/3.2).

**Bukti (worktree `wp-3.1d2`; kode backend identik dengan branch PR, `git diff wp-3.1d2 pr-3.1d2a -- backend` kosong):**

```text
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 246 files already formatted · 0 errors · Contracts: 5 kept, 0 broken
$ uv run pytest -q -p no:cacheprovider          # suite penuh, sendirian, DB kodekantor_test_wt
1 failed, 2663 passed in 430.97s (0:07:10)        # @ ea81b2a (backend = branch PR)
  (yang gagal: tests/security/test_search_inputs.py::test_a_large_search_output_never_blocks_the_loop,
   ambang jeda event loop 0,5 dtk; selalu gagal di container lokal ini, lulus di CI, lihat catatan PR #23)
```

- Test baru per bagian:
  - integrasi: `tests/integration/test_builtin_{repo,search,git,security}.py`;
  - keamanan: `tests/security/test_builtin_policy.py`, `test_builtin_limits.py`, `test_hostile_output_text.py`, `test_tool_gateway_security.py` (pembungkus);
  - unit: `test_untrusted.py`, `test_redaction.py` (`find`), `test_builtin_common.py`, `test_paths.py` (`*.env`), `test_workspace_fs.py`;
  - integrasi lain: `test_git_adapter.py` (`prlimit`, `changed_paths`).
- Mutan (skrip satu mutasi per run, lalu dipulihkan; 15 berkas test builtin/keamanan/unit), [Pasti]:
  - B1–B15 dari plan, B16–B23 dari review. Hasil: B1–B6 dan B8–B21 merah.
  - **B7** (Budget `tree()` per folder) awalnya **bertahan** karena tidak ada test yang membuktikan Budget dibagi antar folder. Ditutup dengan `test_one_tree_call_shares_one_budget_across_folders`, lalu B7 merah.
  - **B22** awalnya "bertahan" karena `test_workspace_fs.py` belum masuk daftar skrip. Diulang dengan daftar yang benar: merah.
  - **B23** (indeks scratch kehilangan mtime) merah.
  - Penyimpangan: plan meminta B1–B15 sebelum review; bukti tersimpannya baru dibuat sesudah review. Mutan `repo.*` di Task 5 sempat dijalankan, tetapi keluarannya tidak disimpan.
- **Kegagalan senyap yang ditemukan dari test flaky (bukan dari review):** `git.diff` menyalin index ke scratch dengan `shutil.copyfile`, sehingga mtime-nya berubah.
  - Akibatnya git tidak lagi menganggap entri yang ditulis pada detik yang sama dengan index sebagai *racily clean*, dan berhenti meng-hash edit berukuran sama yang dibuat tepat sesudah checkout. Keluarannya `[no text diff]` untuk perubahan nyata.
  - Repro deterministik merah 3/3 dengan kode lama; perbaikan `shutil.copy2` hijau 3/3 (mutan B23).
- `docker build --check -f backend/Dockerfile .` → bersih; image gagal dibangun tanpa `prlimit`.

**Review:**

| Review | Hasil | Penutupan |
|---|---|---|
| `kk-backend-reviewer` @ d4ca32b | **BLOCK**: 2 HIGH (Dockerfile kehilangan `\` sesudah `find`; `scan_secrets` CPU di event loop), 4 MEDIUM, 4 LOW, NIT | e473937, ffdf37a, 4e22f74, a44cea0. MEDIUM `*.env` untuk tulis user diterima: SECURITY_MODEL §13 + ADR-071. MEDIUM `.agentignore` di-parse per operasi berkas: utang performa, di bawah |
| `kk-backend-reviewer` delta @ 1cc8a4c | **APPROVE WITH NITS**, tanpa HIGH/MEDIUM baru | NIT ringkasan scan (jumlah berkas dipindai juga saat ada temuan) ditutup; `_cut_line` meredaksi ≤ 256 KiB di event loop (milidetik, linear) dan `below_a_non_folder` dipanggil dua kali: diterima |
| `kk-silent-failure-hunter` @ d4ca32b | 1 HIGH (nama non-UTF-8 dibuang diam-diam), 6 MEDIUM, 5 LOW | ffdf37a, 4e22f74 (`NameList.skipped`; "no secrets"/"no matches" hanya untuk yang benar-benar diperiksa; nomor baris `\n` saja; penanda potong/akhir berkas; folder yang tidak dibuka). M2 (literal secret tidak dicari `scan_secrets`) dan L4 (dedup per baris+aturan) diterima sebagai desain: literal = oracle |
| `kk-silent-failure-hunter` delta @ 5f89bb5 | **N0 HIGH**: `neutralise` ReDoS (400 karakter invisible = 9 dtk di event loop), diperkenalkan oleh perbaikan LOW-2 saya; N1–N5 LOW | c98b343 (satu kelas celah terbatas, 6 input jahat < 0,2 dtk); N1/N2/N3/N5 c98b343; N4 (folder yang hilang saat listing tampak kosong) di commit "vanishes mid-listing" |
| AG-13 @ d4ca32b | **NOT SIGNED OFF**: HIGH-1 (`git.diff`: pathspec literal `config` juga cocok `config/**`, isi tersembunyi bocor saat folder diganti berkas; PoC), HIGH-2 (Policy tanpa Budget per panggilan, sinkron di event loop: ±58 dtk); MEDIUM-1..4; LOW-1..6 | ffdf37a (nama tanpa staging, staging berkas persis, keanggotaan persis; satu Budget per panggilan di thread), 4e22f74 (JWT linear), e473937 (Dockerfile), 0544051 (`STAGE_MAX_BYTES`), a44cea0 (LOW-2/3/4). LOW-5 (newline/`:` di nama memalsukan baris) diterima dengan syarat S9 |
| AG-13 delta @ c98b343 | **SIGNED OFF 🔒 DENGAN SYARAT**: semua HIGH/MEDIUM tertutup (diverifikasi ulang dengan PoC: `diff_prefix2`, `diff_reverse`, `stall` 20 000 nama → jeda loop ≤ 0,1 dtk, `bench` JWT 17 dtk → 0,03 dtk); LOW-D1..D4 baru; INFO-D5..D7 | 1cc8a4c: D1/D3 (path di bawah symlink/berkas = terhapus, `update-index --force-remove`), D2 (`DIFF_MAX_FILES`, `ARGV_MAX_BYTES`), D4 (baris raksasa diredaksi sebelum dipotong, token di tepi potongan dibuang) |
| `/code-review` @ 1cc8a4c (Standards + Spec) | Standards: 3 pelanggaran keras (test regresi keamanan di luar `tests/security/`; tracker belum ada; ARCHITECTURE §4.2 tanpa `ToolOutput.untrusted`), 1 konflik (`*.env` tanpa ADR), smell. Spec: **HIGH** lookbehind JWT (MEDIUM-2) melewatkan JWT sesudah `-`, yaitu setiap baris diff yang dihapus; sisi base `git.diff` tidak dicek ukurannya; `.kk/` tidak dihitung; D3 tanpa pemilik; konflik `scan_secrets` vs Review Focus 1 tidak dilaporkan; celah bukti Review Focus 1/2/4/5 | b912bde (JWT: satu `-` yang tidak didahului karakter token juga awal token; tetap linear), 0d47703 (`blob_sizes` sisi base; `.kk/` dihitung; `git.log` SHA penuh; test dipindah ke `tests/security/`; bukti baru Review Focus 1/2/4/5; `StrictInput`, `LINE_PATTERN`, `is_secret_name`), docs (ADR-071, ARCHITECTURE §4.2/§7, konflik di spec, pemilik D3/TOCTOU). Smell yang tidak dikerjakan: helper `run` per berkas test, `IMPLEMENTED` manual (dijaga test kesamaan), argumen `exact_files`, `.kk` di tiga lapisan (3.1d2b menyatukan di `SANDBOX_OUTPUT_DIR`), slot pencarian agent terpisah dari user (sesuai Goal 5) |
| AG-13 delta 2 (c98b343 → N4) | **Sign-off tetap berlaku**, tanpa regresi. Lookbehind JWT baru linear: 10 input jahat 256 K karakter ≤ 0,047 dtk. `force-remove`: parent dibaca `lstat` dari yang paling dangkal dan symlink tidak diikuti; folder↔berkas dan repo bersarang `no leak`. `blob_sizes`: argv ≤ 2000 nama / 256 KiB, nama persis; 19 000 berkas `ok 0.6s` (sebelumnya E2BIG). `_cut_line`: posisi potong digeser ±12 dengan tiga jenis secret, tanpa fragmen. N4 hanya representasi | INFO: JWT sesudah `x-`/`--` tidak diredaksi (dicatat di spec, konflik #72); teks ADR-071 butir 2 diselaraskan dengan urutan kode (kontrol dibuang → redaksi → escape); literal terkonfigurasi bisa tersisa sebagian bila 4096 karakter sebelum potongan tanpa karakter batas (sangat kecil) |

**Status sign-off AG-13 WP-3.1d2a: SIGNED OFF 🔒 dengan syarat** (delta @ c98b343, dikonfirmasi delta 2). Syarat: (1) bagian tracker ini di PR yang sama — dipenuhi di sini; (2) LOW-D1/D2/D4 — **terpenuhi** (1cc8a4c), celah JWT `x-`/`--` dicatat; (3) hand-off S9 — dicatat di "Syarat yang dibawa". Merge setelah CI 9/9 hijau di PR ini.

**Penyimpangan proses (dicatat, bukan disembunyikan):**
- Test `repo.*` (Task 5) ditulis sesudah kode, bukan TDD; kompensasinya mutan per perilaku kunci (semua merah, satu selamat diperkuat fixture-nya).
- Dua run suite lokal tercemar karena saya menjalankan test lain pada DB uji yang sama; sejak itu worktree memakai `kodekantor_test_wt` dan setiap reviewer DB sendiri (`rv1`–`rv3`), dan suite dijalankan sendirian.
- Perbaikan LOW-2 (tag tiruan) memperkenalkan ReDoS (HIGH) yang ditemukan delta review; test kinerja untuk input patologis kini wajib untuk setiap regex baru di jalur keluaran model.

**Syarat yang dibawa:**
- **S9 (gate scan secret, hand-off AG-13 INFO-D5 dan LOW-5):** `scan_secrets` dengan `not checked`/`not scanned` > 0 dianggap belum lulus; temuan disimpan terstruktur (`path`, `line`, `rule`), tidak diurai dari teks keluaran.
- **D3 (WP-2.1d, INFO):** timeout regex pencarian **user** (dua pembaca memegang kedua slot); tidak disentuh 3.1d2a karena agent punya slot sendiri. Pemilik: tindak lanjut pencarian user bersama PO.
- **3.1d2b:** `git.commit_task` memegang `TaskWorkspace.exclusive()` (WP-2.1c I-b) dan bukti keempat `_landed` (I-6); path yang ditolak AGENT_READ dan `.kk/` tidak di-stage; `repo.search_symbol` lewat `ToolPorts`.
- **3.1f/3.2:** membuat worktree task + `base_commit`/`branch_name`; satu panggilan tool per task pada satu waktu (TOCTOU, Keputusan Lead 3.1d2 #5); `test_prompt_injection.py` dan `test_secret_redaction.py` ujung-ke-ujung.
- **WP `tests.run` (R2):** kode sandbox bisa menyalin berkas tersembunyi ke nama terlihat (SECURITY_MODEL §13).
- **Utang performa (backend M4, diterima):** `.agentignore` dibaca ulang per operasi berkas; dibatasi `MAX_FILES`/`MAX_SCAN_BYTES`.

### WP-3.1d2b (🔒 tulis worktree, commit git, port DB) — `code.write_file`, `code.apply_patch`, `code.delete_file`, `git.commit_task`, `repo.search_symbol` (FR-059–062 bagian builtin; T2, T5; syarat warisan WP-2.1c I-b dan I-6)

Spec: `docs/superpowers/specs/2026-11-07-wp-3.1d-tool-gateway-design.md` (Goals 3.1d2b, Keputusan Lead 3.1d2b #1–#7, Review Focus 3.1d2b). Plan: `docs/superpowers/plans/2026-11-07-wp-3.1d2b-write-builtins.md`.

**Syarat WP-3.1d2a yang dicatat di sini [Pasti]:** PR #25 CI 9/9 `success` di 547d489 (backend-lint, backend-types, backend-test, sandbox-test, sandbox-isolation, frontend, infra-config, clean-install, security-scan). Run pertama di 8f98fbd merah di `security-scan`: gitleaks `jwt` menandai token contoh publik jwt.io pada empat baris test. Ditutup dengan fingerprint di `.gitleaksignore` dan fixture yang dirakit dengan `+`. PR #25 di-merge PO (merge commit 96fdf75, 7 Nov 2026 12:23 UTC); tree `main` sesudah merge identik dengan head PR yang diuji.

**Keterbatasan nyata:** sama dengan 3.1d2a. Belum ada kode yang membuat worktree task, jadi builtin ini diuji dengan worktree fixture dan baru dipakai produk setelah runtime/engine (3.1f/3.2).

**Bukti:**

```text
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports   # @ b77f949
All checks passed! · 254 files already formatted · 0 errors · Contracts: 5 kept, 0 broken
$ uv run pytest -q -p no:cacheprovider          # suite penuh, sendirian, DB kodekantor_test_wt2
2735 passed in 364.50s (0:06:04)
```

- Test per bagian:
  - integrasi: `tests/integration/test_builtin_code.py`, `test_builtin_commit.py` (lock selama staging + commit, nama non-UTF-8 dan yang tidak sempat dicek, berkas diganti folder), `test_builtin_symbols.py`;
  - keamanan simbol: `tests/security/test_builtin_symbols_policy.py` (hit tersembunyi tanpa jejak, folder symlink tidak diikuti, setiap jawaban terbungkus dan teredaksi);
  - keamanan tulis/commit: `tests/security/test_builtin_writes.py` (path terlindung tidak pernah dibuat, diubah, atau dihapus, juga lewat patch; patch `test_only` yang menyentuh `src/` ditolak utuh; commit tidak pernah membawa yang ditolak AGENT_READ atau AGENT_WRITE, termasuk workflow yang ditanam atau dihapus dan `.agentignore` yang dikosongkan; folder `.github` atau folder lain yang diganti berkas ditolak; repo bersarang dan submodule tracked tidak pernah di-commit);
  - adapter: `tests/integration/test_git_adapter.py` (commit berkas persis, 18 000 nama lewat stdin, perubahan di luar berkas → ditolak dan index kembali ke HEAD, bukti keempat `_landed` dengan tree lain, bukti yang tidak terbaca, stdin yang tidak dibaca git, timeout saat stdin masih ditulis);
  - unit: `tests/unit/test_paths.py` (`.kk/` AGENT_WRITE), `tests/unit/test_tool_catalog.py` (`implemented` = terdaftar).
- Mutan C1–C16 (plan + review) merah satu per satu pada kode akhir; skrip dan keluarannya tersimpan [Pasti]:
  - **C6a** (cek awalan `kk/task-` dihapus) awalnya bertahan. Test lama memakai `branch="main"` sementara worktree ada di `kk/task-…`, sehingga yang menolak adalah cek kecocokan branch. Ditutup dengan `test_a_worktree_on_a_non_task_branch_takes_no_commit`, lalu C6a merah.
  - C14 (commit mengambil nama yang ditolak AGENT_WRITE), C15 (gitlink di-commit) dan C16 (folder induk symlink diukur) ditambahkan dari review, semuanya merah.

**Penyimpangan proses:** `code.py` ditulis sesudah berkas test-nya, tetapi test belum dijalankan merah sebelum kode ada (merahnya hanya karena modul belum ada). Kompensasinya mutan C1–C4.

**Review:**

| Review | Hasil | Penutupan |
|---|---|---|
| `kk-backend-reviewer` | **APPROVE WITH NITS**, tanpa CRITICAL/HIGH | MEDIUM: diff di-parse tiga kali di event loop. Parse di handler dipindah ke thread; parse di `write_paths` tetap sinkron (kontrak gateway), diukur 53 ms untuk 200 berkas di batas 1 MiB, diterima. MEDIUM: jalur `_feed` tanpa test langsung, kini dua test. LOW: feeder yang dibatalkan kini di-await |
| `kk-silent-failure-hunter` | 3 MEDIUM, 4 LOW | M1: bukti keempat `_landed` di luar `try`, sehingga errornya menelan error asli dan melewati reset index; kini di dalam, kode keluar selain 0/1 = tidak terbukti (test merah dulu). M2: jawaban commit dari `commit_files(sha)`, bukan daftar permintaan. M3: `repo.search_symbol` menyebut bila indeks dari commit lain atau worktree kotor. L1: hit yang tidak sempat dicek dipisah dari yang tersembunyi. L3: stdin yang tidak dibaca git dicatat di log. L4: `head:` saat tidak ada yang di-commit. L2 (tidak ada baris `Repository` sama dengan belum diindeks) diterima |
| AG-13 @ 113e396/3874cc4 | **SIGNED OFF WITH CONDITIONS**, 0 CRITICAL/HIGH. MEDIUM-1: `git.commit_task` hanya menyaring AGENT_READ, sehingga workflow/action yang ditanam atau dihapus kode sandbox dan `.agentignore` yang dikosongkan ikut ter-commit. PoC: `['.agentignore', '.github/actions/setup/action.yml', '.github/workflows/ci.yml', '.github/workflows/evil.yml', 'src/a.py']`; test lama malah mengunci perilaku itu. LOW-1: jumlah hit tersembunyi di `repo.search_symbol` adalah oracle; PoC memulihkan nama simbol tersembunyi `acquire_bank_xk9` dalam 264 panggilan. LOW-2: penolakan di handler tercatat `error`, bukan `denied`. INFO-1..6 | 87ac985: nama yang ditolak AGENT_READ **atau** AGENT_WRITE tidak di-commit; hit tersembunyi tanpa jejak; tanpa `git status` per panggilan. e099492 + b77f949: ADR-072, SECURITY_MODEL §13 (hard link/salinan ke nama terlihat, LOW-2, residual `truncated`, parse `write_paths`, `.KK`) dan baris R1. LOW-2 dibawa (di bawah). INFO-2 (newline di nama memalsukan baris, tetap di dalam `<untrusted_content>`) diterima seperti LOW-5 3.1d2a |
| AG-13 delta @ 87ac985 | Syarat 1 (MEDIUM-1) dan 2 (LOW-1) **terpenuhi**: PoC write-protected meng-commit `['src/a.py']` saja; `.github` diganti berkas → `hidden_paths_affected`; PoC oracle gagal di langkah pertama; residual `truncated` (> 5000 kandidat) disetujui bila dicatat di §13. Syarat 3 menunggu dokumen dan tracker. INFO baru: setiap folder dianggap repo bersarang, sehingga berkas yang diganti folder biasa ditolak | b77f949: hanya folder berisi `.git` yang dianggap repo bersarang (`test_a_file_replaced_by_a_folder_is_an_ordinary_change`; C15 tetap merah); dokumen §13/R1 di e099492 dan b77f949; tracker ini |
| `/code-review` (Standards + Spec) | Standards: tracker belum ada; keputusan yang mengubah kontrak tanpa ADR; test Review Focus 4 bukan di `tests/security/`; smell (aturan hapus menyalin precondition, batas pesan commit disalin, `_symbol_rows` mengembalikan tuple, `.kk` di banyak tempat, label `[Menebak]`). Spec: gitlink tracked ikut ter-commit (direproduksi); fixture repo bersarang palsu (`nested/.git/HEAD` bukan repo); test lock lemah; `lstat` di `search_symbol` mengikuti symlink induk; tidak ada test redaksi nama simbol | 87ac985 dan e099492: ADR-072; test simbol di `tests/security/`; precondition `fs_scoped_write` dari katalog, `MESSAGE_MAX` adapter, `SymbolRow`, `SANDBOX_OUTPUT_DIR`; gitlink dan repo bersarang sungguhan; test tulis-saat-commit; `below_a_non_folder` di `_readable`; redaksi nama simbol. Tidak dikerjakan (penilaian): salinan cache `lstat`, argumen `commit(paths, files)`, `ToolPorts.symbols` sebagai pembawa port |

**Status sign-off AG-13 WP-3.1d2b: SIGNED OFF 🔒 dengan syarat yang terpenuhi di PR ini**: (1) MEDIUM-1 ditutup dengan test (delta @ 87ac985); (2) LOW-1 ditutup, residual `truncated` dicatat di §13; (3) LOW-2 dicatat di bawah dengan pemilik. Menurut AG-13, sign-off penuh berlaku begitu dokumen dan tracker ini masuk PR, tanpa review ulang kode.

**Syarat yang dibawa:**
- **3.1f (AG-13 3.1d2b LOW-2):** gateway mengenal penolakan kebijakan dari handler (`path_denied`, `delete_not_allowed`, `not_task_branch`) sebagai `denied` + audit `tool.denied`, sebelum agent pertama berjalan.
- **3.1f/3.2:** membuat worktree task + `base_commit`; satu panggilan tool per task (commit dan sandbox tidak bersamaan); `test_prompt_injection.py` ujung-ke-ujung memakai `code.write_file` dengan path `/etc/passwd` (fixture SECURITY_MODEL T1).
- **WP `tests.run` (R2):** laporan test di `.kk/` dibaca sebagai bukti hanya dari run sandbox itu sendiri (agent tidak dapat menulis `.kk/`, tetapi kode sandbox dapat).
- **Review-first:** diff task, termasuk berkas di atas `AGENT_READ_LIMIT` yang ikut commit, ditinjau manusia sebelum apply (SECURITY_MODEL §13).


### WP-3.1e1 (🔒 pengaturan provider, readiness gate, kill switch) — `provider_configs`, runner sembilan check, `claude-smoke` + job worker, `/settings/providers*`, `/agents` mengikuti verdict provider, `provider_calls_enabled` (FR-045 bagian, FR-128, FR-130, FR-135, FR-158; ADR-004, ADR-011, ADR-032, ADR-053)

Spec: `docs/superpowers/specs/2026-11-08-wp-3.1e-provider-readiness-design.md` (Goals 3.1e1, Keputusan Lead 3.1e #1–#10, Review Focus 3.1e1). Plan: `docs/superpowers/plans/2026-11-08-wp-3.1e1-provider-readiness.md`. ADR-073 (Proposed).

**Syarat WP-3.1d2b yang dicatat di sini [Pasti]:** PR #26 CI 9/9 `success` di b7742c5. Run pertama di 8473a5c merah di `security-scan`: gitleaks `generic-api-key` menandai `symbol_kind=` sesudah nama simbol fixture `add_key` (entropi 3,58; bukan secret). Ditutup dengan fingerprint di `.gitleaksignore` dan fixture `add_hidden`. PR #26 di-merge PO (merge commit ee6e032, 8 Nov 2026); tree `main` sesudah merge identik dengan head PR yang diuji.

**Keterbatasan nyata:** belum ada yang memanggil predikat di runtime. `provider_ready(..., held=WorkerCredentials)` dan `provider_calls_allowed` ditegakkan oleh AgentRuntime di 3.1f. Sampai saat itu, verdict di `api` (layar, `/agents`) bersifat informatif dan tidak melihat rotasi key. Smoke dengan key sungguhan adalah gate WP-INT-07.

**Bukti:**

```text
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports   # @ 71438fb
All checks passed! · 270 files already formatted · 0 errors · Contracts: 6 kept, 0 broken
$ uv run pytest -q -p no:cacheprovider          # suite penuh, sendirian, DB kodekantor_test_wt
2858 passed in 350.49s (0:05:50)        # @ 71438fb
$ python3 -m unittest discover -s infra/tests
Ran 112 tests · OK (skipped=1)
```

- Test per bagian:
  - unit: `tests/unit/test_llm_readiness.py` (sembilan check dengan `ScriptedProvider`, provider palsu yang menggagalkan tiap check, adapter Anthropic di atas Messages API palsu termasuk timeout/cancel, provider yang mengabaikan batas waktunya, canary log, model default yang ditolak), `tests/unit/test_agent_readiness.py` (`provider_disabled`);
  - integrasi:
    - `test_provider_tables.py` (migrasi 0009, CHECK, default, round trip);
    - `test_provider_readiness.py` (rekam laporan, verdict: mode lain, model berubah, key dirotasi, key hilang, endpoint lain, laporan basi);
    - `test_claude_smoke.py` (exit code 0/1/2/3, lock bersama, job yang di-skip diaudit, run yang crash atau melewati 150 dtk tetap mencatat laporan gagal);
    - `test_settings_api.py` (empat route, 200/202/409/503/429, PATCH menolak `base_url`/key, audit, `test_provider_key_masked` untuk AC-15);
    - `test_agents_api.py` (verdict provider);
    - `test_projects.py` (kunci `provider_calls_enabled`);
  - keamanan:
    - `tests/security/test_provider_secrets.py` (key tidak pernah ada di respons/laporan/audit; tidak ada modul yang diimpor `api` membaca `anthropic_api_key`);
    - `tests/security/test_provider_controls.py` (regresi AG-13 M1, M2, L2, L3, N2).
- Mutan E1–E30 satu per satu pada kode akhir: **30/30 merah** (E1–E30). E1–E12 dari plan; E13–E30 dari review (lihat tabel). Skrip dan keluarannya tersimpan.
- **Penyimpangan proses:** test runner dan service hijau begitu modulnya ada, jadi "merah"-nya hanya karena modul belum ada. Kompensasinya mutan di atas. Perbaikan review memakai test merah dulu.
- **Flake lokal:** `tests/security/test_search_inputs.py::test_a_large_search_output_never_blocks_the_loop` (batas jeda event loop 0,5 dtk) gagal dua kali di suite penuh lokal saat tiga sampai empat reviewer menjalankan pytest bersamaan di mesin yang sama, dan lulus saat dijalankan sendirian dan di CI. Bukan kode WP ini (pencarian WP-2.1d).

**Review:**

| Review | Hasil | Penutupan |
|---|---|---|
| `kk-backend-reviewer` @ d8a1924 | **APPROVE WITH NITS**, tanpa CRITICAL/HIGH | 19313cb:<br>- M1: `base_url` disimpan tanpa user info/query, dipotong 300.<br>- M2: job yang di-skip diaudit.<br>- L3: `WorkerCredentials`.<br>- L4: `ready` §11.3.<br>- L5: rate limit dihitung sesudah lock.<br>- L6: GET menulis hanya pada baca pertama.<br>- N7: `StrictBool`.<br>- N8: hard kill ditutup batas run.<br>- N9: test policy berubah saat smoke. |
| `kk-silent-failure-hunter` @ d8a1924 | 1 HIGH, 5 MEDIUM, 4 LOW | 19313cb:<br>- run yang crash atau > 150 dtk mencatat laporan gagal;<br>- job meng-`claim` dan memperpanjang lock;<br>- `provider.smoke_skipped`;<br>- CLI exit 2;<br>- §11.3 `ready`/`report_ready`;<br>- batas waktu luar per panggilan;<br>- canary log;<br>- laporan basi `unknown`.<br>**Tidak dikerjakan (penilaian):** umur maksimum laporan. Perubahan dideteksi lewat mode, model, fingerprint, dan endpoint; error `auth` di runtime → `unknown` dibawa ke 3.1f. |
| AG-13 @ d8a1924 | **SIGNED OFF WITH CONDITIONS**, 0 CRITICAL/HIGH.<br>- M1: kredensial gateway di `base_url`.<br>- M2: kill switch bisa dinyalakan kembali oleh `project:write` (UC-10 menyebut admin).<br>- L1: lock bisa kedaluwarsa.<br>- L2: hint `key[:7]`.<br>- L3: alias dipantulkan di 422.<br>- L4: suite merah (`test_config`; urutan test). | - 19313cb: M1, L1, L4a.<br>- 5abecc0: M2 (Keputusan Lead #10), L2, L3, L4b. |
| AG-13 delta @ 5abecc0 | **SIGNED OFF WITH CONDITIONS**, 0 CRITICAL/HIGH. M1, M2, L1–L4 terpenuhi.<br>- N1 (LOW): handler 422 memantulkan kunci dict dan nama field asing di `loc`, untuk semua route.<br>- N2 (INFO): `;params`/token di path `base_url`; port tidak valid menghilangkan laporan. | - N2 ditutup: parameter path dibuang, URL diredaksi, port tidak valid → `[invalid base url]` dengan laporan tetap tercatat; test di `tests/security/test_provider_controls.py`.<br>- N1 dibawa (di bawah). |
| `/code-review` (Standards + Spec) @ 5abecc0 | Standards:<br>- test regresi keamanan tidak di `tests/security/`;<br>- lokasi AC-15 (`test_settings_api.py::test_provider_key_masked`);<br>- route tanpa schema respons;<br>- tracker;<br>- konflik 202 + polling vs SSE, CONFIGURATION non-Settings;<br>- smell (`to_dict` berulang, `get_provider` tak terpakai, nama).<br>Spec:<br>- smoke 409/429 tidak diaudit;<br>- `ready` bermakna ganda;<br>- `true` saat sudah menyala ditolak;<br>- model default salah tercatat di `api_key_valid` saja;<br>- rotasi hanya di worker (diakui ADR). | Commit ini:<br>- test dipindah;<br>- file `test_settings_api.py` + `test_provider_key_masked`;<br>- schema `ProviderOut`/`ReadinessOut`/`ReportOut`;<br>- audit `denied`;<br>- §11.3 tanpa `ready` (pakai `report_ready` + `effective`, dan `meta.effective` di jawaban 200);<br>- `true` saat menyala = tanpa perubahan;<br>- `model_accessible` menyebut model default;<br>- `ProviderVerdict.to_dict`;<br>- `get_provider` dihapus;<br>- konflik dicatat di §8 butir 72.<br>Tidak dikerjakan (penilaian): setup CLI/job yang mirip, `WorkerCredentials` sebagai argumen `record_report`, `"settings:providers"` di dua modul. |

**Status sign-off AG-13 WP-3.1e1: SIGNED OFF WITH CONDITIONS 🔒**
- (1) suite penuh dan CI hijau di head PR, termasuk gate Trivy;
- (2) butir 3.1e di konflik #72: dicatat di PR ini; ratifikasi PO atas ADR-073 #6 (pemegang kill switch) **menunggu PO**, sebelum 3.1f;
- (3) N1, N2 dilacak: N2 ditutup di PR ini, N1 dibawa.

**Gate image (bukan logika WP ini):**
- `security-scan` merah karena advisory baru sesudah PR #26: `zlib1g` di empat image Debian (diperbaiki 85b7741, terbukti di CI), `libxslt` di `kodekantor/web` (diperbaiki di Dockerfile), `krb5-libs`/`libxslt` di `postgres:16.15-alpine`.
- Digest upstream terbaru belum membawa perbaikan postgres, jadi masuk EX-03 sampai 2026-11-30, **menunggu persetujuan PO** seperti entri EX lain.

**Syarat yang dibawa:**
- **3.1f:**
  - AgentRuntime memanggil `provider_ready(row, settings, held=WorkerCredentials(key, base_url))` sebelum setiap panggilan model dan `provider_calls_allowed(project)`.
  - Kill switch mati → task `failed` `PROVIDER_DISABLED`; belum siap → `draft` dengan banner. **Digantikan #8 final** (spec induk §16.6.5, WP-3.2c2c2): pemetaan kini per pipeline. Di `draft` → task `failed` dengan kode provider huruf kecil (`provider_not_ready`/`provider_disabled`/`provider_auth`); di `running` → `interrupted` dengan `status_reason` yang sama.
  - Error `auth`/`not_found` pada panggilan nyata → readiness `unknown`.
  - `pricing_version` yang berubah sejak laporan → `unknown`.
- **3.1e2:**
  - layar `/settings/providers` memakai `effective` (bukan `report_ready`) untuk warna;
  - peringatan jelas bila `readiness_not_required`;
  - batas klien 60 dtk; jawaban 202 → "masih berjalan" dan baca `running_job_id`/`job_id`.
- **AG-13 N1:** handler 422 (`app/core/errors.py`) mengganti segmen `loc` dari kunci dict dan field asing dengan placeholder (semua route).
- **PO:** ratifikasi ADR-073, khususnya #6 (pemegang kill switch) dan EX-03 postgres.


### WP-3.1e2 (🔒 layar pengaturan provider) — `/settings/providers`, `/settings` → sub-halaman pertama yang diizinkan, item sidebar "Pengaturan" menurut izin, pernyataan data flow (FR-128 layar, FR-130 layar, FR-158 pernyataan; ADR-032, ADR-073)

Spec: `docs/superpowers/specs/2026-11-08-wp-3.1e-provider-readiness-design.md` (Goals 3.1e2). Plan: `docs/superpowers/plans/2026-11-11-wp-3.1e2-provider-settings-screen.md` (Keputusan Lead 3.1e2 #1–#6). Branch dari `main` 4fcc31f. Hanya frontend dan dokumen; tidak ada perubahan backend.

**Syarat WP-3.1e1 yang dicatat di sini [Pasti]:** PR #27 CI 9/9 `success` di dd099af (`get_check_runs`: backend-lint, backend-types, backend-test, frontend, security-scan, sandbox-test, sandbox-isolation, infra-config, clean-install; selesai 08:21–08:28 UTC 11 Nov), termasuk gate Trivy sesudah perbaikan zlib/libxslt dan EX-03 postgres. PR #27 di-merge PO (merge commit 4fcc31f, 11 Nov 2026); tree `main` sesudah merge identik dengan dd099af (`git diff --quiet`). Syarat AG-13 3.1e1 (1) terpenuhi; (2) ratifikasi ADR-073 #6 dan (3) N1 tetap terbuka (di bawah).

**Syarat 3.1e1 untuk layar ini, terpenuhi:**
- warna dan teks readiness dari `effective`, bukan `report_ready` (mutan F4);
- `readiness_not_required` tampil sebagai `role="alert"`, sekali per kartu;
- batas klien smoke 60 dtk (`SMOKE_TIMEOUT_MS`, mutan F2);
- jawaban 202 → "masih berjalan", lalu readiness dibaca ulang tiap 3 dtk sampai `job_id` = job ini (selesai) atau `running_job_id` bukan job ini lagi (berakhir tanpa laporan) (F3, F7, F9).

**Keterbatasan nyata:**
- Sakelar `enabled` tersimpan dan diaudit, tetapi baru ditegakkan AgentRuntime di 3.1f. Teks layar memakai bentuk normatif ("agent tidak boleh memanggil") dan menyebut smoke test tetap bisa dijalankan.
- Penghentian per project (`provider_calls_enabled`) saat ini hanya lewat API `PATCH /projects/{id}`; layar pengaturan project menyusul (non-goal 3.1e).
- Izin di klien hanya untuk tampilan (Keputusan Lead 3.1e2 #1); server tetap penegak (403 → state `permission_denied`, diuji).
- Lebar 390 px: shell aplikasi (sidebar `w-60` tetap) menggulung horizontal, sama seperti `/approvals` (HANDOFF, di luar cakupan).
- Bila POST smoke tidak mendapat jawaban yang dapat dibaca, layar tidak dapat membuktikan run mana yang menulis laporan berikutnya; laporan baru itu disebut "belum pasti dari smoke test Anda", bukan "selesai" (silent-failure H2). Kepastian penuh butuh id korelasi dari klien di kontrak smoke (perubahan API; tidak di WP ini).

**Bukti:**

```text
$ npm run format:check && npm run lint && npm run lint:guards && npm run typecheck   # @ 9907843
All matched files use Prettier code style! · eslint 0 warnings · lint guards: every contract rule rejects its violation · tsc 0 errors
$ npm test
Test Files  44 passed (44) · Tests  584 passed (584)        # @ 9907843; main 4fcc31f: 40 file, 535 test
$ npx vite build && npm audit --omit=dev --audit-level=high
✓ built in 3.03s · found 0 vulnerabilities
```

- Test baru (49): `src/api/__tests__/providers.test.ts` (8: schema §9/§11 #8/§11.3, 200 vs 202 lewat `status === "accepted"`, PATCH hanya `model_policy`/`enabled`), `providers.timeout.test.ts` (1: `timeoutMs` 60 000), `Sidebar.test.tsx` (+2: item "Pengaturan" tampil/tersembunyi menurut izin), `SettingsPage.test.tsx` (3: redirect ke `providers` atau `audit`, `permission_denied`), `ProvidersPage.test.tsx` (35):
  - status key + hint + ikon, pernyataan data flow, warna dari `effective`, alert `readiness_not_required`, `detail` sebagai teks (`<img onerror>` tidak menjadi elemen);
  - state loading, empty, error, 403, readiness gagal yang tetap menampilkan kartu, daftar atau readiness yang gagal dibaca ulang disebut usang, laporan yang tidak berlaku lagi ditandai;
  - alias kosong dikirim `null`, model id tidak valid ditolak di klien, pesan "tersimpan" bertahan saat form di-remount dan hilang saat diedit lagi;
  - nonaktifkan dengan konfirmasi (setuju/batal); jawaban PATCH tampil walau daftar gagal dibaca ulang;
  - smoke: 200 baru "selesai" sesudah bacaan yang memuat laporannya, 202 lalu selesai, 202 lalu berakhir tanpa laporan, bacaan lama sebelum POST tidak memutuskan, tanpa jawaban (timeout/network/halaman gateway) lalu polling, tanpa jawaban disebut "memeriksa" sampai bacaan menunjukkan run, laporan baru tanpa jawaban (atau laporan job lain sesudah 200) disebut belum pasti milik kita, tanpa jawaban dan tanpa run disebut mungkin tidak sampai, "Periksa lagi" tidak pernah mengirim POST, batas 5 menit, bacaan yang terus gagal berhenti di batas dengan teks "tidak dapat memeriksa" dan "Periksa lagi" (juga untuk run yang tidak kita mulai), run yang sudah berjalan saat halaman dibuka, tombol nonaktif sampai readiness terbaca dan selama laporan 200 dibaca, satu POST tanpa retry untuk 503/network/timeout klien 60 dtk, tiga klik dalam satu `act` = satu POST, 409 dan 429.
- Mutan F1–F34 satu per satu pada kode akhir (9907843): **34/34 merah**. F1–F8 dari plan; F9–F34 dari review:
  - F9: bacaan sebelum POST memutuskan;
  - F10: bacaan gagal tidak dihitung ke batas;
  - F11: nonaktifkan tanpa konfirmasi;
  - F12: mutasi smoke di-retry;
  - F13: run yang sudah berjalan diabaikan;
  - F14: `/settings` tidak redirect;
  - F15: daftar provider tidak dimuat ulang saat laporan tiba;
  - F16: jawaban PATCH tidak ditulis ke daftar;
  - F17: daftar usang tidak disebut;
  - F18: tanpa jawaban, laporan baru diklaim "selesai";
  - F19: 200 diklaim "selesai" sebelum bacaan;
  - F20: readiness usang tidak disebut;
  - F21: bacaan gagal disebut "tidak ada laporan";
  - F22: halaman gateway dianggap kegagalan biasa;
  - F23: "tersimpan" tetap tampil saat diedit;
  - F24: laporan yang tidak berlaku tidak ditandai;
  - F25: tanpa jawaban dan tanpa run disebut "berakhir tanpa laporan";
  - F26: penjaga klik dihapus;
  - F27: timeout klien dianggap kegagalan biasa;
  - F28: tombol aktif saat laporan 200 dibaca;
  - F29: run yang tidak kita mulai dibaca selamanya;
  - F30: tombol aktif sebelum readiness terbaca;
  - F31: smoke di-retry sesudah jawaban hilang;
  - F32: "Periksa lagi" menjalankan smoke berbayar;
  - F33: sesudah 200, laporan job lain disebut "selesai";
  - F34: tanpa jawaban disebut "masih berjalan" sebelum ada bacaan.
  Skrip dan keluarannya tersimpan di scratchpad sesi.
- **Penyimpangan proses:** commit pertama (1ba9efc) memuat layar dan test bersama; "merah"-nya tidak terekam terpisah. Kompensasinya mutan di atas. Perbaikan review memakai test merah dulu (mis. F9 awalnya `SURVIVED`; test diperkuat dengan jawaban yang ditahan, lalu ketahuan bug nyata: invalidasi yang di-`await` menunda "masih berjalan").
- **Live check @ bba12a1, diulang @ c868e08:** build produksi lewat `vite preview` + Playwright, API di-mock di level jaringan browser (`/auth/me` dengan `settings:providers`, daftar, readiness dengan laporan yang tidak berlaku lagi). Hasilnya:
  - 0 error konsol, 13 ikon status;
  - dialog "Nonaktifkan anthropic?" dengan Batal/Nonaktifkan;
  - `/settings` mendarat di `/settings/providers`;
  - penanda "Laporan ini tidak berlaku lagi" tampil.
  Di 1280 px tanpa scroll horizontal; di 390 px ada scroll horizontal dari shell (lihat keterbatasan).

**Review:**

| Review | Hasil | Penutupan |
|---|---|---|
| `kk-frontend-reviewer` @ 9bdf33d | **APPROVE WITH NITS**, 0 HIGH, 5 MEDIUM, 5 LOW, 3 NIT | 42d8c18:<br>- M1 "tersimpan" hilang saat remount: state diangkat ke `ProviderCard` di atas form ber-`key`; invalidasi tidak di-`await`; test dengan PATCH yang mengubah policy.<br>- M2 teks timeout menjanjikan hasil: tanpa jawaban → menunggu dengan `jobId: null` dan polling (`noAnswer`).<br>- M3 polling tanpa batas dan tanpa galat: batas 5 menit (`stalled`), alert `readFailed` saat menunggu.<br>- M4 landing `permission_denied` saat `/auth/me` memuat/gagal: state loading/error.<br>- M5 pernyataan data flow: lihat AG-13 M1.<br>- L6 nonaktifkan tanpa konfirmasi: `Dialog` konfirmasi (F11).<br>- L7 nada hijau pada smoke gagal: alert `info` netral.<br>- L8 level heading: readiness `h3`. Data flow sudah `<section>` berlabel (`Card` merender `section`), jadi bagian itu tidak diubah.<br>- L9 `role="alert"` ganda: `VerdictLine` dengan `hasAlert` sekali.<br>- L10 run hilang saat pindah halaman: idle + `running_job_id` → running (F13).<br>- NIT: `trim` sekali; regex model id merujuk `provider_readiness.MODEL_ID`. **Diterima:** enum `state` ketat (nilai baru dari backend → `bad_response`, sengaja). |
| AG-13 @ 9bdf33d | **SIGNED OFF WITH CONDITIONS 🔒**, 0 CRITICAL/HIGH.<br>- M1: pernyataan data flow dan bantuan sakelar melebih-lebihkan kill switch (penegakan baru 3.1f; smoke tetap jalan saat nonaktif; layar project belum ada; pemegang per project adalah `project:write`, bukan admin).<br>- L1: polling tanpa batas bila bacaan gagal.<br>- L2: teks timeout.<br>- L3: tidak ada test regresi kontrol biaya. | 42d8c18:<br>- M1: teks layar `id`/`en` menyebut yang ada (sakelar di halaman ini; per project lewat API, layar menyusul; bantuan sakelar normatif dan menyebut smoke tetap bisa dijalankan); SECURITY_MODEL §7 diperbarui; konflik #72 butir 3.1e2.<br>- L1: batas memakai `max(dataUpdatedAt, errorUpdatedAt)` (F10).<br>- L2: lihat frontend M2.<br>- L3: test satu POST tanpa retry untuk 503/network/klik ganda (F12). |
| `/code-review` Standards @ 9bdf33d | - Keras: status hanya teks + warna (frontend.md "teks + ikon"); nama handler/boolean (`submit`, `start`, `saved`, `busy`); state loading/empty/error dan readiness gagal belum diuji; tracker belum ada.<br>- Lunak: props inline.<br>- Smell: `CHECK_KEYS` disalin di fixture; UUID literal; formatter tanggal ganda; rangkaian loading/error ganda; enum status ganda; alias ditulis manual; empat peta nada; `refetchInterval` bertipe `number` tak terpakai; nama `settle`/`wrong`/`when`; `import i18n` langsung.<br>- Di luar sumbu: `me.isSuccess` vs `me.data`. | 42d8c18:<br>- Peta `LOOK` {ikon, nada} per jenis status di `providerStatus.tsx` (`data-testid="status-icon"`, diuji).<br>- `handleSubmit`, `handleStart`, `isPolicySaved`, `isStarting`; `type Props`.<br>- Test state ditambah; tracker ini.<br>- `CHECK_KEYS`/`MODEL_ALIASES` dari `api/providers.ts`; fixture ID diimpor; `useDateTimeFormat`; `QueryFallback`; satu enum; `phaseOf`, `invalidAliases`; `useTranslation`.<br>- Sidebar dan landing membaca `me.data`. |
| `/code-review` Spec @ 9bdf33d | - (a1) Task 6 plan (tracker, HANDOFF, #72) belum.<br>- (a2) header kartu tidak dimuat ulang saat laporan tiba.<br>- (c3) landing bertentangan dengan API §11 #18 (redirect) dan tafsiran `settings:*` tidak dilaporkan.<br>- (c4) pernyataan data flow (lihat AG-13 M1).<br>- (c5) alert "selesai" hijau.<br>- (c6) teks timeout.<br>- (c7) `unknown` = "Belum diuji" menyesatkan untuk laporan basi.<br>- (c8) `me.isSuccess`. | 42d8c18:<br>- (a1) tracker, HANDOFF, #72 di PR ini.<br>- (a2) daftar di-invalidate saat fase `finished` (F15).<br>- (c3) `/settings` → `<Navigate replace>` ke sub-halaman pertama yang diizinkan (F14); tafsiran dan redirect dicatat di #72.<br>- (c5) nada netral.<br>- (c6) lihat frontend M2.<br>- (c7) "Perlu diuji" / "Needs a test".<br>- (c8) `me.data`. |
| `kk-silent-failure-hunter` @ 42d8c18 | 0 CRITICAL, **2 HIGH**, 4 MEDIUM, 4 LOW.<br>- H1: PATCH yang berhasil tampil "belum diterapkan" bila daftar gagal dibaca ulang (PoC).<br>- H2: tanpa jawaban, laporan run lain diklaim "selesai".<br>- M1: readiness yang gagal dibaca ulang tetap tampil sebagai data sekarang; jalur 200 "selesai" sebelum bacaan.<br>- M2: "tidak ada laporan sesudah 5 menit" padahal bacaannya yang gagal.<br>- M3/M4: halaman gateway/2xx tanpa envelope dianggap gagal biasa.<br>- L1: "tersimpan" tetap tampil saat diedit.<br>- L2: jawaban PATCH tidak dibandingkan dengan yang dikirim.<br>- L3: Settings tersembunyi saat `/auth/me` gagal.<br>- L4: laporan basi tampil sebagai hasil. | bba12a1 (test merah dulu, mutan F16–F25):<br>- H1: jawaban PATCH ditulis ke cache daftar; peringatan daftar usang + "Baca ulang".<br>- H2: fase `unconfirmed` ("belum pasti dari smoke test Anda") dan `noRun`.<br>- M1: 200 menunggu bacaan dengan `job_id`-nya (teks "sedang dibaca"); panel menyebut bacaan usang dengan waktunya.<br>- M2: fase `unreadable` + "Periksa lagi".<br>- M3/M4: `isOutcomeUnknown`, kecuali envelope HTTP API (409/429/503 tetap jawaban).<br>- L1: dihapus saat diedit atau saat submit tidak valid.<br>- L4: penanda "tidak berlaku lagi" bila `effective.state = unknown`.<br>**Diterima, tidak diubah:** L2 (server menyimpan nilai yang lolos validasi apa adanya atau 422; kartu kini dirender dari jawaban PATCH); L3 (`RequireSession` tidak merender shell tanpa `me.data`, jadi sidebar tidak tampil sama sekali). |
| AG-13 delta @ 42d8c18 | **SIGNED OFF WITH CONDITIONS 🔒**, 0 CRITICAL/HIGH/MEDIUM. M1 dan L2 terpenuhi; L1 terpenuhi di jalur menunggu; L3 sebagian.<br>- LOW-1: jalur idle (run yang tidak kita mulai) dibaca tiap 3 dtk selamanya bila bacaan terus gagal (PoC H: 221 GET dalam 11 menit; hanya GET).<br>- LOW-2: tanpa jawaban, laporan lain bisa disebut "selesai" (`before` null bila klik sebelum readiness terbaca).<br>- LOW-3: penjaga klik dan no-retry network/timeout tanpa test regresi (mutan N1, N3, N9 lolos).<br>- LOW-4: kalimat kanonik menyebut "di halaman ini", padahal juga untuk dialog task pertama.<br>Syarat 5: perubahan sesudah 42d8c18 di-review delta sebelum merge. | c868e08 (test merah dulu kecuali test regresi LOW-3, yang dibuktikan dengan mutan F26, F27, F31):<br>- LOW-1: jalur idle berhenti bila bacaan gagal lebih lama dari batas → `unreadable` (F29).<br>- LOW-2: fase `unconfirmed` (bba12a1) + tombol nonaktif sampai readiness terbaca (F30).<br>- LOW-3: tiga klik dalam satu `act`; hitung POST sesudah 1,1 dtk; timeout klien lewat spy `AbortSignal.timeout`.<br>- LOW-4: "di Pengaturan → Provider & model"; SECURITY_MODEL §7 identik byte per byte dengan `id.json`.<br>- Ditemukan sendiri saat menutup LOW-2: di bba12a1 tombol aktif selama fase `loading` (lock server sudah lepas, klik kedua = run berbayar baru); kini nonaktif (F28). |
| AG-13 delta @ c868e08 | **SIGNED OFF WITH CONDITIONS 🔒**, 0 CRITICAL/HIGH. Syarat 5 putaran sebelumnya terpenuhi; LOW-1–LOW-4 ditutup (mutan N1, N3, N9, N11–N14 merah terhadap test repo).<br>- Teks baru didukung data klien; tidak ada jalur baru yang memicu smoke berbayar tanpa klik atau dua kali (PoC G, K, N, Q, J); `setQueryData` hanya menulis jawaban PATCH yang lolos schema (PoC M).<br>- LOW-5: tanpa jawaban, "masih berjalan di worker" tampil sebelum ada bacaan (PoC S).<br>- LOW-6: mutan N15 (200 lalu laporan job lain → "selesai") dan N23 ("Periksa lagi" → `handleStart`) lolos test repo.<br>Syarat: (1) tracker di PR yang sama; (2) LOW-5/6 diperbaiki atau dilacak; (3) 3.1f menegakkan `enabled`/`provider_calls_enabled`; (4) CI hijau; (5) perubahan `SmokeTest.tsx`/`useProviders.ts` sesudahnya di-review delta. | 9907843:<br>- LOW-5: fase `checking` ("Memeriksa readiness…") sampai bacaan menunjukkan lock dipegang (F34).<br>- LOW-6: test "Periksa lagi" menghitung POST = 1 (F32); test 200 lalu laporan job lain → `unconfirmed` (F33). |
| AG-13 delta @ 9907843 | **SIGNED OFF WITH CONDITIONS 🔒**, tanpa temuan. LOW-5 dan LOW-6 ditutup: PoC S (tanpa jawaban, semua bacaan gagal → `checking`, bukan "masih berjalan"; sesudah batas `unreadable`, 0 bacaan tambahan), PoC S2 (bacaan menunjukkan lock → `running`; laporan baru → `unconfirmed`); 19 mutan AG-13 (N1, N3, N9, N11–N16, N18–N26) merah terhadap test repo; 15 PoC putaran sebelumnya lulus. | – |

**Status sign-off AG-13 WP-3.1e2: SIGNED OFF WITH CONDITIONS 🔒** (9bdf33d; delta 42d8c18, c868e08, 9907843). M1, L1–L3, LOW-1–LOW-6 ditutup. Syarat:
- (1) tracker di PR yang sama: terpenuhi (PR #28);
- (2) 3.1f menegakkan `enabled` dan `provider_calls_enabled` sebelum jalur LLM runtime mana pun (dibawa);
- (3) CI hijau di head PR: PR #28 di a4ee0ea 9/9 `success` (backend-lint, backend-types, backend-test, frontend, security-scan, sandbox-test, sandbox-isolation, infra-config, clean-install; 10:26–10:32 UTC); head berikutnya hanya mengubah dokumen dan dicatat di PR;
- (4) perubahan `SmokeTest.tsx`/`useProviders.ts` sesudah 9907843 sebelum merge butuh delta AG-13 (tidak ada sampai commit ini).

**Syarat yang dibawa:**
- **3.1f:** AgentRuntime menegakkan `enabled` (provider) dan `provider_calls_enabled` (project) sebelum jalur LLM runtime mana pun dirilis (AG-13 3.1e2 syarat 3); sampai itu teks layar bersifat normatif. Syarat 3.1e1 untuk 3.1f tetap berlaku.
- **AG-13 3.1e1 N1:** handler 422 mengganti segmen `loc` dari kunci dict dan field asing (semua route).
- **PO:** ratifikasi ADR-073 (#6 pemegang kill switch) dan EX-03 postgres (sampai 2026-11-30).
- **Shell 390 px:** sidebar tetap menggulung horizontal di layar ponsel (sudah tercatat sejak WP-3.1c2).


### WP-3.1f1 (🔒 ledger usage, BudgetGuard, budget project) — `usage_records`, hook `before_attempt`, tarif saat worker start, `GET /usage`, `GET/PATCH /projects/{id}/budget`, usage di dashboard (FR-132 sebagian, FR-133, FR-011 usage; AC-16; T4 budget LLM, T6; ADR-074)

Spec: `docs/superpowers/specs/2026-11-11-wp-3.1f-runtime-budget-usage-design.md` (pembagian 3.1f1/3.1f2/3.1f3, Keputusan Lead 3.1f #1–#14, Review Focus 3.1f1). Plan: `docs/superpowers/plans/2026-11-11-wp-3.1f1-usage-budget.md`. ADR-074 (Proposed).

**Syarat WP-3.1e2 yang dicatat di sini [Pasti]:** PR #28 CI 9/9 `success` di 208bdee; di-merge PO 13 Nov 2026 (merge commit 3cf872a); tree `main` sesudah merge identik dengan 208bdee (`git diff --quiet`). Syarat AG-13 3.1e2 (1) tracker dan (3) CI hijau terpenuhi; (2) penegakan `enabled`/`provider_calls_enabled` dibawa ke 3.1f2.

**Jalannya PR (fakta):**
- PR #29 (draft, lalu ditandai siap dan di-merge PO 13 Nov 2026, merge commit 424f773, head a170e0a) masuk `main` **sebelum** putaran review per WP selesai: item 10 (AG-13 L3), review ulang frontend, `/code-review`, delta AG-13 untuk perbaikan, dan tracker ini belum ada saat itu. CI PR #29 di a170e0a 9/9 `success`.
- Sisa pekerjaan masuk PR lanjutan (81393ac..bf798bf di atas 424f773). Bagian ini mencatat keduanya.

**Dua merah CI di PR #29 dan akar masalahnya:**
- `security-scan`: advisory baru CVE-2026-125350 (`libxslt` 1.1.43-r3) di image upstream `postgres:16.15-alpine`, bukan kode WP ini. Digest terbaru tag 16.15 (13 Nov) masih membawa versi lama (dibaca dari `lib/apk/db/installed` layer amd64 lewat registry); `postgres:16.16-alpine@sha256:0adbf25a…` membawa `libxslt` 1.1.43-r4 dan `krb5-libs` 1.22.3-r0. Image dinaikkan (a170e0a, keputusan PO di sesi ini), entri EX-03 postgres (19 CVE) dihapus, EX-04 mengikuti nama image. Penambahan CVE ke EX-03 sempat dicoba dan ditolak classifier sebagai "CI bypass"; keputusannya diserahkan ke PO.
- `backend-test`: `test_a_large_search_output_never_blocks_the_loop` (WP-2.1d) `0.578 < 0.5`. Diukur dengan callback GC di suite penuh: ~780 ribu objek hidup di akhir suite; satu full collection di dalam pengukuran menahan GIL 0,48–0,58 dtk (0,11 dtk bila test sendirian). Perbaikan aced1fb: `_loop_gaps` membekukan heap lama selama pengukuran (jeda di dalam pengukuran 0,48 → 0,04 dtk). **Klaim awal saya bahwa test tetap diskriminatif tidak lengkap:** saya hanya menguji mutan langkah `keep`; delta AG-13 menunjukkan parse grep di loop (0,45–0,48 dtk) lolos. Ditutup di 3361c47 dengan test struktural tanpa timing (lihat AG-13 M-D1).

**Bukti (kode akhir bf798bf):**

```text
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 292 files already formatted · 0 errors · Contracts: 8 kept, 0 broken
$ f1-pytest.sh -q                       # suite backend penuh, sendirian, DB kodekantor_test_f1
3158 passed
$ npm run format:check && npm run lint && npm run lint:guards && npm run typecheck && npm test   # @ 38298b5 (frontend tidak berubah sesudahnya)
Test Files 45 passed · Tests 600 passed · vite build OK · npm audit: 0 vulnerabilities
$ python3 -m unittest discover -s infra/tests   # @ a170e0a
Ran 112 tests · OK (skipped=1)
```

- Kontrak import baru: "Budget accounting reads the ledger and prices; it never calls a provider" dan "`app.api` never imports `app.workflow`".
- Test per bagian: `tests/integration/test_usage_tables.py` (migrasi 0010, CHECK, round trip, presisi `agent_runs`), `test_usage_ledger.py` (satu baris per percobaan, idempoten, konflik isi, konteks), `tests/unit/test_llm_retry.py` (`before_attempt` sebelum setiap percobaan; cancel + ledger gagal; shield), `tests/unit/test_budget.py` + `tests/integration/test_budget_guard.py` (tabel Keputusan #6, durasi jam DB, iterasi tool, budget rusak gagal tertutup), `tests/unit/test_celery_app.py` + `tests/integration/test_worker_start.py` (bootstep tarif, worker menolak start), `tests/integration/test_usage_api.py`, `test_project_budget.py`, `test_dashboard_api.py`, `tests/security/test_usage_scope.py`, `test_usage_budget_inputs.py` (AG-13 L2/L3/C-D2), `test_search_inputs.py` (M-D1), `tests/unit/test_usage_writer_guard.py` (penulis tunggal ledger); frontend `src/lib/__tests__/money.test.ts`, `src/api/__tests__/dashboard.test.ts`, `DashboardPage.test.tsx`.
- Mutan satu per run pada kode akhir: U1–U58 (108 varian) **108/108 merah**, dijalankan ulang sesudah perbaikan 89/89; V1–V13 (perbaikan review, 29 varian) **29/29 merah** (`scratchpad/mutants_3_1f1.py`, keluaran `mutants-3.1f1.out`). Dua mutan U butuh test baru (3463de5 durasi jam DB, 1860724 PATCH budget tidak menimpa settings lain).
- **Penyimpangan proses:** bukti merah-dulu ada di laporan implementer per task, tidak terpisah per commit (commit memuat test + implementasi). Kompensasinya mutan di atas.

**Review:**

| Review | Hasil | Penutupan |
|---|---|---|
| `kk-backend-reviewer` @ 7d61b8e | **APPROVE**, 2 LOW | LOW overloaded di tengah stream dihitung 0: tidak terjadi, adapter melampirkan usage `message_start` (`test_stream_error_event_after_text`). LOW budget rusak → 500: ditutup item 10 (81393ac). |
| `kk-silent-failure-hunter` @ 7d61b8e | 0 HIGH, 3 MEDIUM, 7 LOW | M1 token `null` (9e83b5d), L1 tabel tanpa model (c878d32), L2 budget ketat (c99f333), L5 jam DB (aca599b), L6 pembulatan ke atas (8317a7f), L7 cancel + ledger (fef648e). **Diterima:** M2 (task tanpa baris = `estimated 0`: belum ada pemanggil model sebelum 0010 dan Keputusan #8 menggagalkan panggilan yang tidak tercatat), L3 (durasi sejak `started_at`, Keputusan #11). **Ke 3.1f2:** M3 (wrapper yang mewajibkan kedua hook), L4 (satu percobaan berjalan per task). |
| `kk-frontend-reviewer` @ 7d61b8e | **BLOCK** (HIGH label `partial`), 2 MEDIUM | 1ac40cf "estimasi sebagian"/"partial estimate", 8317a7f pembulatan ke atas, fea1744 zod `cost_status`↔biaya. |
| `kk-frontend-reviewer` ulang @ a170e0a | **APPROVE**, 2 LOW | Diterima: badge estimasi di samping token (token batas bawah saat `partial`), `actual` + `null` (dicadangkan, CHECK DB). |
| AG-13 @ 7d61b8e | **SIGNED OFF WITH CONDITIONS 🔒**, 0 CRITICAL/HIGH; M2 3.1a tertutup untuk percobaan yang tercatat; C10 `retry.py` diterima | L2 422 (38298b5), L3 (81393ac). Ke 3.1f2: M1 (reservasi/satu percobaan berjalan), L1 (satu konstruktor dari `LLMRequest`), L5 (iterasi tool sebelum setiap tool). Ke 3.2: L4 (salin budget efektif ke `tasks.budget_limit`). |
| AG-13 delta @ a170e0a | **SIGNED OFF WITH CONDITIONS 🔒**, 1 MEDIUM | M-D1 freeze GC membutakan guard parse grep: test struktural 3361c47 (mutan `parse`/`keep` merah, sendiri dan di suite penuh). C-D2 kasus budget rusak 0797711. C-D3 kontrak token `null` e56e8e3. L-D2 `asyncio.shield` bf798bf. |
| `/code-review` Standards @ 81393ac | Keras: test regresi AG-13 bukan di `tests/security/`; route budget mengimpor `app.workflow`; ADR belum ada; proses (merge sebelum review). Smell: `CostStatus` ganda, `Literal`, konstruktor usage dashboard, join berulang, fixture ganda. | aeb6011, 0ce2862 (+ kontrak import), e56e8e3 (ADR-074), e7d31af, 1e26aa5, 9b17c1d, ad6adcb. **Tidak dikerjakan (penilaian):** `response_model` (tidak dipakai route mana pun di repo; dicatat di #72), `LedgerRow` posisional, nama field budget sebagai string, regex ganda `money.ts`, sentinel `"<invalid>"`, jalur biaya `None` (pengaman gagal tertutup). |
| `/code-review` Spec @ 81393ac | Tujuh Goals terpenuhi. DATA_MODEL `tasks.budget_limit`; 409 `budget_invalid` belum di API; batas `BUDGET_MAX_*` juga untuk budget task; token `null` vs kontrak; cancel menelan ledger (hanya `__cause__`). | e56e8e3 (DATA_MODEL, API §3/§9/§11 #9, #72). Keputusan Lead: batas yang sama berlaku untuk budget task, 3.2 memvalidasi `budget_increase` terhadapnya. Ke 3.1f2: run yang di-cancel dengan `__cause__` ledger berakhir `failed usage_unrecorded`. |
| AG-13 delta @ bf798bf | **SIGNED OFF 🔒**, 0 CRITICAL/HIGH/MEDIUM. C-D1 (probe ulang berbasis frame pemanggil `to_thread`: mutan `parse`, `keep`, keduanya RED), C-D2 (26 kasus; PoC otorisasi: stranger/admin global 404 tanpa oracle 409, reader 409 GET + 403 PATCH, tanpa CSRF 403; mutan `stored_500`, `lenient` RED), C-D3, L-D1, L-D2 (mutan `noshield` RED) tertutup. Refactor 9b17c1d: keempat query tetap `JOIN projects`, scope tidak berubah. Suite penuh 3158 passed.<br>- N-1 (LOW): tulis ledger yang di-shield lalu gagal sesudah cancel kedua tidak menghasilkan `usage_attempt_unrecorded` (hanya log asyncio "Task exception was never retrieved").<br>- N-2 (INFO): `GET /projects` dan `/projects/{id}` mengembalikan `settings` apa adanya, termasuk `budget` rusak (perilaku lama; hanya lewat edit DB). | N-1 ke 3.1f2 (wrapper `usage_unrecorded`, ADR-074). N-2 ke WP yang menyentuh `ProjectOut` (3.2). |

**Status sign-off AG-13 WP-3.1f1: SIGNED OFF 🔒** (7d61b8e; delta a170e0a; delta bf798bf). Syarat merge PR lanjutan: CI 9/9 hijau (termasuk `security-scan`: gitleaks, semgrep) di head yang sama dengan bf798bf, ditambah commit dokumen/tracker saja; perubahan lain sesudah bf798bf butuh delta AG-13. Sign-off ini dicatat di PR yang sama.

**Syarat yang dibawa:**
- **3.1f2 (prasyarat wiring, blocking):**
  - wrapper tunggal yang mewajibkan `before_attempt` + `on_attempt`, dengan test penjaga atas setiap pemanggil `create_with_retry` (silent M3);
  - satu percobaan berjalan per task (lease dipegang selama run) dan akuntansi percobaan yang mati di tengah panggilan, atau reservasi di bawah lock (AG-13 M1, silent L4);
  - `CallBound` dan konteks ledger dari satu konstruktor berbasis `LLMRequest`, `task_id` wajib (AG-13 L1);
  - plafon iterasi tool diperiksa sebelum setiap eksekusi tool (AG-13 L5);
  - run yang di-cancel dengan kegagalan ledger sebagai penyebab berakhir `failed usage_unrecorded`;
  - syarat warisan 3.1e1/3.1e2 (gerbang provider dan kill switch), ratifikasi PO ADR-073 #6, `tests/security/test_secret_redaction.py` (3.1a C3), 3.1d1 C3 (`grant_for`), 3.1d2b LOW-2;
  - AG-13 N-1: kegagalan tulis ledger yang di-shield sesudah cancel kedua dicatat `usage_attempt_unrecorded` (atau lewat wrapper `usage_unrecorded`).
- **3.2:** setiap penulis `tasks.budget_limit` (salinan budget efektif saat task dibuat, usulan `budget_increase`) menulis lewat `dump_budget` dan divalidasi terhadap `BUDGET_MAX_*`, kalau tidak BudgetGuard gagal tertutup (AG-13 L4, `/code-review` Spec); AG-13 N-2: `ProjectOut` hanya mengekspos `SETTINGS_KEYS` dan budget yang sudah di-parse.
- **PO:** ratifikasi ADR-074; konflik baru di #72 (budget project = default, satu baris per percobaan, `usage:read_all`, smoke di luar ledger, agregasi `cost_status`, presisi, `cache_read`, token `null`, `response_model`, tag postgres di PRD).

### WP-3.1f2a (🔒 AgentRuntime) — kontrak I/O agent, prompt, runtime lewat port, gerbang provider dan kill switch per percobaan, satu jalur panggilan model, `agent_runs.error_code`, `agent.delta` teredaksi, T1/T5 tingkat agent run (FR-129, FR-130, FR-132/133 penegakan runtime, FR-059–062 loop tool; AC-06, AC-15 dan AC-16 sebagian; T1, T4, T5; ADR-075, ADR-072)

Spec: `docs/superpowers/specs/2026-11-11-wp-3.1f-runtime-budget-usage-design.md` bagian "3.1f2 — rancangan" (Keputusan Lead 3.1f #15–#48, Review Focus 3.1f2a). Plan: `docs/superpowers/plans/2026-11-13-wp-3.1f2a-agent-runtime.md` (11 task). ADR-075 (Proposed), dibangun di atas ADR-073 #6 (Proposed) atas arahan PO "lanjutkan hingga selesai". PR #31.

**Syarat WP-3.1f1 yang dicatat di sini [Pasti]:** PR #30 CI 9/9 `success` di head bbbeb3b (sesudah bf798bf hanya commit dokumen/tracker), di-merge PO 13 Nov 2026 (merge commit 5508183). Syarat sign-off AG-13 3.1f1 (CI 9/9 termasuk `security-scan`, perubahan sesudah bf798bf hanya dokumen) terpenuhi.

**Jalannya pekerjaan (fakta):**
- Task 1–11 plan (770315b..42bcb2e), dokumen kontrak (3e96b1a), putaran perbaikan review 42bcb2e (a99743c..1997a76), pembatalan Lead #36 (073e68d), dokumen (0dbc6a3), putaran perbaikan review delta + `/code-review` (512aa3e..082f104), dokumen dan tracker ini.
- **Kesalahan Lead yang dibatalkan:** di putaran perbaikan pertama saya memerintahkan kontrak menolak klaim `passed` A07 tanpa bukti (828b962). Itu bertentangan dengan USER_PROXY_ACCEPTANCE §5 V1/UPA-02, yang menaruh downgrade + audit `acceptance.evidence_rejected` di `verify_report`. Dibatalkan di 073e68d (#36). Logika yang sama diterapkan ke ref A07 yang salah format (#45, f5f7dd4).
- **`security-scan` merah di 0dbc6a3:** gitleaks `private-key` pada PEM sintetis di `backend/tests/security/test_delta_redaction.py:31` (commit b35c3c7), bukan kunci sungguhan. Perbaikan yang diusulkan: literal dibangun lewat konkatenasi dan fingerprint b35c3c7 masuk `.gitleaksignore`, mengikuti pola entri fixture yang sudah ada. Pengklasifikasi izin sesi agent menolak langkah `.gitleaksignore` sebagai "CI Bypass", jadi keputusannya di PO (komentar PR #31). Alternatif: izin force-push untuk menulis ulang b35c3c7.

**Bukti:**

```text
$ f1-pytest.sh -q          # @ 073e68d, suite backend penuh, sendirian, DB kodekantor_test_f1
3712 passed in 527.38s
$ f1-pytest.sh -q          # @ 082f104, dijalankan Lead (implementer: 3834 passed in 483s; AG-13: 3834 passed in 575.88s)
3834 passed in 548.00s
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports   # @ 082f104
All checks passed! · 327 files already formatted · 0 errors · Contracts: 10 kept, 0 broken
$ uv run python ../scripts/validate_registry.py ../agents/registry.v2.yaml   # exit 0
```

- Kontrak import baru: "The runtime ends agent runs; it never moves a task" dan larangan `api` mengimpor `app.agents.runtime`/`app.services.agent_runtime`; isolasi `app.agents.runtime` dari `sqlalchemy`, `redis`, `app.models`, `app.core.db`, `app.core.events`, `app.core.audit`, factory provider, `app.llm.readiness`, `app.llm.pricing`, `app.tools.gateway`.
- Test per bagian: `tests/unit/test_contracts.py`, `test_agent_prompts.py`, `test_agent_runtime.py`, `test_model_call_guard.py` (AST: satu pemanggil `create_with_retry`, kedua hook), `test_agent_run_writer_guard.py`; `tests/integration/test_agent_runtime.py`, `test_agent_run_writer.py`, `test_runtime_locks.py`, `test_builtin_commit.py`; `tests/security/test_runtime_gate.py`, `test_delta_redaction.py`, `test_delta_streams.py`, `test_handler_denials.py`, `test_prompt_injection.py` (T1 tingkat agent run), `test_secret_redaction.py` (T5 tingkat agent run).
- Mutan satu per run (`scratchpad/mutants_3_1f2a.py`): W1–W71 (86 varian): 83 merah di run pertama, W36a–c bertahan lalu merah sesudah test diperkuat (42bcb2e), W52 semula merah hanya karena timeout (run menggantung) dan kini gagal lewat assertion (42bcb2e); 86/86 merah; X1–X35 (33 varian; X33/X34 dibuang bersama #36) 32/33 merah, X10 bertahan dan dikonfirmasi ekuivalen oleh review delta silent-failure (tidak ada titik suspend antara cek stop terakhir dan `iteration_limit`; cek dipertahankan sebagai pertahanan berlapis); Y1–Y25 (22 varian) 22/22 merah; W/X yang targetnya pindah dijalankan ulang, semuanya merah.
- **Penyimpangan proses:** bukti merah-dulu ada di laporan implementer per item, tidak terpisah per commit. Kompensasinya mutan di atas.

**Review:**

| Review | Hasil | Penutupan |
|---|---|---|
| `kk-backend-reviewer` @ 42bcb2e | **APPROVE** dengan catatan: `interrupted` vs #35, `usage_updated` gagal membunuh run, satu beat gagal = `lease_lost`, `aclose` gagal membuang hasil, `str(exc)` di `error`, `_close` tanpa guard, kebocoran `_projects`, test heartbeat saat tool panjang | 94be138 (`worker_cancelled`, event best-effort, retry beat, `aclose` di-log, teks error tetap, `_projects`), 828b962 (test DB-nyata lease maju selama tool) |
| `kk-silent-failure-hunter` @ 42bcb2e | 0 CRITICAL, **2 HIGH** (H1 usage "0 / estimated", H2 await port tanpa batas), 5 MEDIUM (M1 lease hilang lalu `succeeded`, M2 stop dilaporkan `iteration_limit`, M3 delta meloloskan JWT/password panjang, M4 restart tanpa reset, M5 `finish` gagal → `running`), 5 LOW, A07 `passed` tanpa bukti | a99743c (H1), 6380a76 (H2, L2), 94be138 (M1, M2, M5, L1, L3), fbad3d3 (M3, M4), 828b962 (L4 `branch_mismatch`, L5). A07: lihat #36 |
| AG-13 @ 42bcb2e | **SIGNED OFF WITH CONDITIONS 🔒**, 0 CRITICAL/HIGH/MEDIUM; LOW-1 `<agent_input>` dapat ditutup isinya, LOW-2 lock baris task menahan run, LOW-3 percobaan yang mati bersama worker tidak tercatat; INFO-1..5; semua syarat warisan (gerbang + kill switch, wrapper kedua hook, LOW-2 gateway, redaksi `agent_runs`, T1/T5) tertutup kecuali akuntansi crash | LOW-1 828b962, LOW-2 6380a76 (+ 512aa3e ledger), LOW-3 → 3.1f2b, INFO-2/3/4 di SECURITY_MODEL §13, INFO-5 → 3.2 |
| `kk-silent-failure-hunter` delta @ 073e68d | 0 CRITICAL/HIGH; H1, M1–M5, L1–L5 tertutup, H2 sebagian; baru: **2 MEDIUM** (N1 tulis ledger tanpa batas, PoC 7 dtk; N2 `TimeoutError` asing dibaca `timeout`), 5 LOW (N3–N7); X10 ekuivalen | 512aa3e (N1), 0a016d0 (N2), 10cf748 (N3), aa7d66b (N4, N6). N5 → 3.1f2b recovery; N7 diterima (best-effort, di-log) |
| AG-13 delta @ 073e68d | **SIGNED OFF WITH CONDITIONS 🔒**; LOW-1 dan LOW-2 **tertutup**, C10 (`aclose` di protocol) OK, suite penuh 3712 passed; baru: **MEDIUM D-M1** (pencarian kandidat delta kuadratik/kubik di event loop: 32 KiB → 14,5 dtk), LOW D-L1 (ejaan umum password berkutip panjang bocor 768 karakter), D-I1..D-I7 | 082f104 (D-M1 cek ekor linear + langkah rilis tumbuh, test performa 64 KiB < 1 dtk; D-L1 kandidat di teks mentah, kunci dari redaktor, ejaan diparametrisasi), 62d5f7d (D-I1), 45c1de8 (D-I4), aa7d66b (D-I5), D-I2/D-I3 di ARCHITECTURE §5.3/§6.1 dan SECURITY_MODEL T4, D-I6 → 3.1f2b, D-I7 diterima (himpunan sama dengan `app/tools/untrusted.py`) |
| `/code-review` Standards @ 0dbc6a3 | Keras: §4.2 tertinggal, baris log tanpa id, tracker belum ada. Smell: teks `lease_lost` salah (Repeated Switches), kunci secret ganda, `Literal` vs `str`, komentar import-linter keliru, dll. | 45c1de8 (satu kalimat per kode, id di log close, tipe, komentar), dokumen §4.2/§6.1 dan tracker ini. Tidak dikerjakan (penilaian, spec "Tidak dikerjakan"): data clump `BudgetBreach`, nama `_port`, jam injectable, `STEPS`, duplikasi `HANDLER_DENIALS`, helper payload |
| `/code-review` Spec @ 0dbc6a3 | Tracker/HANDOFF dan butir #72 basi; `hidden_paths_affected` dan langkah rilis tanpa keputusan; tulis ledger tanpa tenggat; cakupan `reset` ≠ API §5.1; pola `EvidenceRef` A07 mengulang #36 untuk V2; teks lease; ADR-011 diukur sebelum escape | #42, #43 (keputusan), 512aa3e, 082f104 (#44), f5f7dd4 (#45), 45c1de8, 83ad404 (#46), butir #72 dan tracker ini |
| AG-13 delta @ 082f104 | **SIGNED OFF WITH CONDITIONS 🔒**, 0 CRITICAL/HIGH di range; D-M1 dan D-L1 **tertutup** (48 KiB → 0,2 dtk; fuzz 2000 run, 0 secret di payload reset/restart; 14 ejaan 0 karakter mentah), D-I1/D-I4 tertutup, LOW-1/LOW-2/C10 tetap; N1 terbatas di jalur normal dan cancel; N6 sekali per run; `bound_transaction` dan rename netral; #45 tanpa konsumen. Baru: LOW D2-L1 (reset run-wide kuadratik: 147 MiB/30 dtk CPU pada run maksimum), LOW D2-L2 (jendela kunci 128 karakter), D2-I1..I6; celah `Redactor` yang sudah ada R-1..R-3 MEDIUM, R-4..R-6 LOW | Keputusan Lead #49: **WP-3.1f2c** (pengerasan redaksi) untuk R-1..R-6, D2-L1, D2-L2, D2-I1, D2-I2, sebelum pemanggil produksi pertama; semuanya dicatat di SECURITY_MODEL §13 dengan pemilik dan tenggat. D2-I3 → syarat 3.2. D2-I4 → kelas LOW-3 (3.1f2b). D2-I5 diabaikan. D2-I6 dan D-I2/D-I3 di dokumen (63df358 dan commit ini) |

**Status sign-off AG-13 WP-3.1f2a: SIGNED OFF WITH CONDITIONS 🔒** (42bcb2e; delta 073e68d; delta 082f104). Syarat merge PR #31: CI 9/9 hijau termasuk `security-scan` (saat ini merah oleh temuan gitleaks PEM sintetis b35c3c7, menunggu keputusan PO), perubahan sesudah 082f104 hanya dokumen/tracker; perubahan kode lain butuh delta AG-13. Syarat ke depan di bawah.

**Syarat yang dibawa:**
- **3.1f2b (recovery, blocking sebelum pemanggil produksi `build_agent_runtime`):**
  - recovery `agent_runs`/`tool_calls` (`interrupted`), stale sweep, `RUNTIMES_AVAILABLE`, `agent_activity` dashboard, auth/404 → readiness `unknown`, `pricing_version` di predikat;
  - AG-13 LOW-3: catat atau tandai percobaan yang mungkin hilang saat worker mati (marker sebelum percobaan → baris `unavailable`), atau keputusan Lead tertulis yang menerimanya;
  - silent N5 / AG-13 D-I6: baris `running` yatim saat `start` ter-commit tetapi ack-nya hilang;
  - worker memperlakukan `AgentRunUnfinished` sebagai "hasil akhir tidak diketahui; baris DB adalah kebenaran" (#48).
- **WP-3.1f2c (pengerasan redaksi, sebelum pemanggil produksi pertama `build_agent_runtime`; Keputusan Lead #49):** `Redactor` R-1 (kunci camelCase), R-2 (nilai berkutip sesudah header), R-3 (PGP private key), R-4..R-6 (paling lambat sebelum WP-3.2 di-merge); delta D2-L1 (paling banyak satu reset per panggilan atau batas payload), D2-L2 (jendela dari karakter non-spasi terakhir), D2-I1 (kandidat `scheme://`, `hold ≥` literal terpanjang), D2-I2 (redaksi kandidat terbuka saat `flush`). Review AG-13 utuh atas `app/core/redaction.py`.
- **3.2:** `services/acceptance.verify_report` V1–V10 + test UPA-02 sebelum status A07 dikonsumsi (#36, #45), audit `malformed_ref` menyimpan ref dalam bentuk ter-escape atau tipe ref A07 menolak Cc/Cf (AG-13 D2-I3); AG-13 INFO-5 (`worker_id` unik per proses, `TaskWorkspace` dari baris task yang sama, penulis `AgentRunResult.output`/`pending_tool` meredaksi, transkrip resume diredaksi); transisi task dari hasil run, task `running` dengan provider belum siap → `interrupted/provider_not_ready` (#15); resume `tool_r3`; `GET /tasks/{id}/agent-runs`; penulis `tasks.title` meredaksi.
- **WP yang me-render `agent.delta` (frontend):** wajib menghormati `reset` (API §5.1).
- **PO:** keputusan temuan gitleaks (di atas); ratifikasi ADR-073 #6, ADR-074, ADR-075; butir 3.1f2 di #72.

**Sesudah merge PR #31 (fakta, 14 Nov 2026) [Pasti]:**
- PR #31 ditandai siap dan di-merge PO pada 14 Nov 2026 03:25 UTC (merge commit 6d20bd2, head b5fd6ea; tree `main` identik dengan b5fd6ea). Saat itu `security-scan` merah. Delapan job lain hijau.
- Syarat sign-off AG-13 "CI 9/9 hijau termasuk `security-scan`" **tidak terpenuhi saat merge**. Ini sama dengan preseden PR #29.
- Temuan gitleaks (PEM sintetis b35c3c7) tidak lagi memblokir. Scan push di `main` hanya mencakup rentang push, dan langkah gitleaks di run 6d20bd2 hijau. Scan PR berikutnya dimulai dari commit pertama PR itu. Literal itu tetap ada di riwayat `main`; scan riwayat penuh akan menandainya. Belum ada entri `.gitleaksignore` (keputusan PO).
- **Yang tersembunyi di balik merah gitleaks:** di setiap run PR #31, langkah sesudah gitleaks dilewati, yaitu pip-audit, npm audit, kebijakan pengecualian, Semgrep, build image, dan Trivy. Kode WP-3.1f2a masuk `main` tanpa Semgrep dan Trivy pernah berjalan atasnya.
- Di `main` 6d20bd2, gitleaks lulus lalu pip-audit gagal: `opentelemetry-api 1.45.1` CVE-2026-126360. Advisory ini baru; PR #31 tidak mengubah lockfile.
- Perbaikannya ada di PR lanjutan (`opentelemetry-api` 1.45.2 di backend, sandbox-manager, dan image sandbox Python). Run CI PR itu adalah run Semgrep/Trivy pertama atas kode WP-3.1f2a.
- Bukti lokal perbaikan @ commit ini (PostgreSQL 16 + Redis lokal):

```text
$ f1-pytest.sh -q                                   # backend, suite penuh
3834 passed in 511.13s
$ uv run ruff check . && uv run pyright && uv run lint-imports   # backend
All checks passed! · 0 errors · Contracts: 10 kept, 0 broken
$ cd sandbox_manager && uv run ruff check . && uv run pyright && uv run pytest -q
All checks passed! · 0 errors · 155 passed, 1 skipped, 23 deselected
$ uvx --exclude-newer 2026-10-10T00:00:00Z pip-audit --strict -r <export>   # backend, sandbox_manager, sandbox-images/python
No known vulnerabilities found (×3)
$ cd frontend && npm audit --omit=dev --audit-level=high
found 0 vulnerabilities
```


**Syarat sesudah PR #32 [Pasti]:** PR #32 (opentelemetry-api 1.45.2) CI 9/9 `success` di 783249e, termasuk run Semgrep dan Trivy pertama atas kode WP-3.1f2a: kesebelas langkah `security-scan` lulus. Di-merge PO 14 Nov 2026 (8251c84). Push-CI `main` di 8251c84 hijau.

### WP-3.1f2c (🔒 pengerasan redaksi) — `Redactor` R-1..R-6, sisa delta D2-L1/D2-L2/D2-I1/D2-I2, `agent.delta` reset per panggilan (T5, T4; SECURITY_MODEL §6.2; Keputusan Lead 3.1f #49)

Spec: `docs/superpowers/specs/2026-11-14-wp-3.1f2c-redaction-hardening-design.md` (Keputusan Lead 3.1f2c #1–#22, builder check). Plan: `docs/superpowers/plans/2026-11-14-wp-3.1f2c-redaction-hardening.md` (7 task). Dieksekusi dengan subagent-driven-development: implementer per task, review per task (spec + kualitas), dan putaran perbaikan. PR #33.

**Yang berubah (ringkas):**
- **Satu predikat kunci** untuk teks bebas, `redact_obj`, dan kandidat delta (`is_sensitive_key`/`SECRET_KEY_PATTERN`): camel, Pascal, akronim (`SMTPPassword`), ejaan campuran, `_privat`, `--flag`, nama env tetap.
- **Bentuk nilai:**
  - kutip tak tertutup → sampai akhir teks; escape dan triple-quote; `b''`/`r""`;
  - argv (teks dan `redact_obj`, termasuk item non-str, bytes, `--x=`/`--x:`);
  - `[REDACTED]`+pemisah; netrc satu baris;
  - header dengan bagian berkutip dan kutip parameter lintas baris; PGP;
  - kunci sesudah `\n`/`\r`/`\t` ter-escape. Ini menutup output tool yang di-`json.dumps` sebelum diredaksi.
- **Prefilter** yang tidak mengubah output.
- **`agent.delta`:**
  - `{agent_run_id, call, text, reset}`, reset per panggilan model;
  - kandidat baru;
  - `hold` ≥ literal terpanjang;
  - titik henti header lewat `Redactor.redact_with_stop`;
  - perbaikan reset penuh saat `flush` bila sebuah delta gagal dipublikasikan;
  - `delta_redactor` sebagai satu-satunya konstruktor di `app/` (test AST).

**Bukti:**

```text
$ f1-pytest.sh -q -rf                 # @ c287306, suite backend penuh (implementer; AG-13 mengulang: 5226 passed in 508.07s)
5226 passed in 500.57s
$ f1-pytest.sh tests/security/test_delta_streams.py -k every_candidate_open_at_flush   # @ 4b45b72 (test saja)
21 passed
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 332 files already formatted · 0 errors · Contracts: 10 kept, 0 broken
```

- Satu `redact()` atas 64 KiB teks biasa: 10,1 ms di main → ±2 ms. Setiap aliran patologis 64 KiB lewat `delta_redactor` < 1 dtk; yang terlambat 0,59 dtk. Test waktu memakai `tests/timing.py::best_of`.
- Mutan satu per run (`scratchpad/mutants_3_1f2c.py`, Z1–Z49 beserta varian): semua RED, kecuali Z14i (ekuivalen) dan mutan yang hanya memengaruhi waktu (Z22, Z45, Z48–Z48d; batas 1 dtk punya margin ±2×).
- **Fuzz AG-13 (tiga arah, 300 000 teks):** sekitar 317 000 secret baru tertutup terhadap main, dan 413 bentuk mundur terhadap main. Kemunduran ini adalah kompromi desain dan tercatat di SECURITY_MODEL §13 (RS-2..RS-7). Fuzz delta (`fuzz_delta`, `fuzz_struct2`) tidak menemukan kebocoran, kecuali RD-4 yang sudah ada di main.
- **Penyimpangan proses:**
  - Fixture secret di test redaksi tidak dibangun lewat konkatenasi, sehingga gitleaks menandai 5 fixture sintetis dan `security-scan` PR #33 merah (keputusan PO, lihat di bawah).
  - Aturan SDD "satu gelombang perbaikan akhir" dilanggar satu kali secara sadar (gelombang terakhir M-1/M-2, Keputusan Lead di ledger).

**Review:**

| Review | Hasil | Penutupan |
|---|---|---|
| Review per task (spec + kualitas), 6 task | Task 1–3 bersih atau 1 putaran; Task 4+5 empat putaran (kebocoran pasangan kutip header, header lintas baris, penanda tertimpa aturan berikutnya, test waktu lewat jalur cadangan); Task 6 satu putaran | Semua ditutup; keputusan di spec #16–#22 |
| `kk-backend-reviewer` @ 74bf8d4 | **APPROVE WITH NOTES**, 5 MEDIUM: impor privat di test, fuzz 23 dtk, batas waktu flaky, API publik terlalu lebar, `runtime.py` besar | Gelombang akhir: C1 file test internals, C2 fuzz 600 kasus + `KK_FUZZ_CASES`, C3 `best_of`, A7 nama privat. M5 (modul delta stream sendiri) ditunda |
| `kk-silent-failure-hunter` @ 74bf8d4 | 0 CRITICAL/HIGH; MEDIUM-1 argv `redact_obj` (non-str lolos; dipakai deteksi `secret_in_input` gateway); MEDIUM-2 delta gagal publikasi; 4 LOW | A5, A6, B1, B3; LOW-2/LOW-4 → §13 RP-4/RD-6 |
| AG-13 utuh @ 74bf8d4 | **SIGNED OFF WITH CONDITIONS**; R-1..R-6 dan D2-* **tertutup**; regresi F-1/F-2/F-3, CPU F-4, F-8 (kunci sesudah `\n` ter-escape, sudah ada sebelumnya); residual 1–16 | Gelombang akhir A1–A4, B2; F-7 koreksi dokumen |
| AG-13 delta @ 2ac73c3 | **SIGNED OFF WITH CONDITIONS**; F-2/F-3/F-8 tertutup; MEDIUM M-1 (F-1 satu baris), MEDIUM M-2 (CPU dari gelombang akhir) | Gelombang terakhir f551be9 (M-1, sama dengan prototipe AG-13), c2e08e1 (M-2), c287306 (L-2) |
| `/code-review` Standards @ c287306 | Tidak ada pelanggaran keras; kontrak belum menyebut perbaikan `flush` (`mark_lost`); smell (Feature Envy `open_candidate` atas internal redaksi, ukuran modul, fallback `redact_with_stop=None`, tuple tanpa nama) | API §5.1 diperbarui; smell → tindak lanjut modul delta stream |
| `/code-review` Spec @ c287306 | Residual yang sudah diputuskan; selisih dokumen (`_KNOWN_SECRET_NAMES`, batas payload, ADR-075 #7); test kandidat-saat-`flush` belum ada | Dokumen dirapikan; 4b45b72 (test saja) |
| AG-13 delta @ c287306 | **SIGNED OFF WITH CONDITIONS**, 0 CRITICAL/HIGH/MEDIUM terbuka; M-1, M-2, L-2 **tertutup**; LOW M-1r (sisa F-1 dengan karakter awal non-kata), INFO L-2r, stand-in M-2, mutan waktu; 4b45b72 diverifikasi 21/21 terhadap c287306 | §13 RS-7, RP-3, RD-4, RD-9 di PR ini |

**Status sign-off AG-13 WP-3.1f2c: SIGNED OFF WITH CONDITIONS 🔒** (74bf8d4 utuh; delta 2ac73c3; delta c287306). Syarat merge:
1. baris §13 di PR ini (terpenuhi);
2. tracker ini (terpenuhi);
3. CI 9/9 hijau di head final.

`security-scan` merah karena 5 fixture sintetis yang ditandai gitleaks. Keputusannya di PO (komentar PR #33): (a) fingerprint di `.gitleaksignore` per fingerprint, bukan mematikan rule; (b) izin menulis ulang riwayat branch; (c) merge merah. Selama merah, pip-audit, Semgrep, dan Trivy dilewati. Sesudah 4b45b72 hanya ada commit dokumen dan tracker.

**Syarat yang dibawa:**
- **Kandidat WP lexer (Approach B):** pemicunya sudah terpenuhi, karena famili R-5/R-6 muncul lagi. Diputuskan ulang di gate WP-3.2 dengan angka fuzz tiga arah, atau segera bila famili regresi baru ditemukan (§13 RS-2..RS-7, RP-2, RD-5).
- **Sebelum ada literal multi-baris di proses runtime** (mis. PEM GitHub App): RD-4.
- **WP `tests.run` (R2):** RP-1. Output sandbox dinormalisasi (ANSI, escape lain) sebelum diredaksi.
- **WP-3.2:** RD-2 (UI memuat ulang dari `agent_runs`) dan RD-6.
- **Tindak lanjut kode:**
  - pindahkan delta stream ke `app/agents/delta_stream.py`;
  - `redact_with_stop` wajib;
  - tuple bernama;
  - pecah file test besar.
- **Test flaky di luar WP:** `tests/integration/test_git_adapter.py::test_grep_parses_off_the_event_loop` (0,55 dtk > 0,5 dtk di bawah beban; WP-2.1d) dua kali terlihat gagal-lalu-lulus.
- **Konvensi:** setiap plan memuat aturan "fixture secret dibangun lewat konkatenasi" di Global Constraints.
- **PO:**
  - keputusan gitleaks PR #33;
  - ratifikasi ADR-073 #6, ADR-074, ADR-075;
  - butir 3.1f2/3.1f2c di #72;
  - perluasan `redact_obj` (#14, #15, #17) dan kontrak `agent.delta.call` (#9) sebagai perubahan kontrak sebelum ada konsumen.

**Sesudah merge PR #33 (fakta, 15 Nov 2026) [Pasti]:**
- PO menandai PR #33 siap dan me-merge-nya pada 15 Nov 2026 00:50 UTC: merge commit 5baf4d5, head 36d93e4. Saat itu `security-scan` merah oleh gitleaks, jadi ini pilihan (c).
  - Syarat AG-13 #3 ("CI 9/9 hijau di head final") tidak terpenuhi saat merge. Preseden yang sama: PR #29 dan #31.
  - Lima fixture sintetis tetap ada di riwayat `main`, dan belum ada entri `.gitleaksignore`.
- Push-CI `main` 5baf4d5 menjalankan Semgrep untuk pertama kali atas kode WP-3.1f2c (run `security` 43660165595).
  - gitleaks, pip-audit, npm audit, dan kebijakan pengecualian lulus.
  - Semgrep gagal dengan 2 temuan blocking, sehingga build image dan Trivy dilewati:
    1. `generic.secrets.security.detected-pgp-private-key-block` di `backend/app/core/redaction.py:226`. Penyebabnya komentar yang memuat baris armour PGP lengkap.
    2. `Syntax error` di `backend/app/agents/runtime.py:804` (`` `def` was unexpected ``). Artinya Semgrep tidak menganalisis modul itu sama sekali.
- Akar masalah temuan (2), direproduksi lokal [Pasti]:
  - Alat: semgrep 1.180.0 (versi dan `--exclude-newer` sama dengan CI) dan rule dari repo publik `semgrep-rules`. Registry `semgrep.dev` diblokir proxy container.
  - Konversi tree-sitter Python di Semgrep 1.180 gagal (`Common.Impossible`) pada raw f-string yang punya teks di sekitar field, misalnya `rf"(?:{X})\Z"`. Pemicunya bergantung konteks: potongan seperti itu sendirian, ditambah class dengan `async def`, lolos (AG-13). Di modul ini, masing-masing dari kedua pola sudah cukup memicu galat.
  - Semgrep lalu memakai parser lama (pfff). Parser ini menolak `async def` di dalam class, dan galatnya dilaporkan di baris yang tidak terkait.
  - WP-3.1f2c menambah dua `rf"…"` di `runtime.py` (`_URL_SCHEME`, `_KEY_BEFORE_QUOTE`).
  - Prefiks `fr"…"` lolos parser, tetapi `ruff format` 0.17 menulisnya kembali menjadi `rf"…"`/`Rf"…"`, dan keduanya gagal.
- Perbaikan (PR lanjutan dari `main` 5baf4d5):
  - Komentar di `redaction.py` ditulis ulang tanpa baris armour.
  - Kedua pola di `runtime.py` dibangun tanpa raw f-string: `_URL_SCHEME` lewat konkatenasi, `_KEY_BEFORE_QUOTE` lewat `r"""…<SECRET_KEY>…""".replace("<SECRET_KEY>", SECRET_KEY_PATTERN)`. Alasannya dicatat di komentar kode.
  - Hasil kompilasi kedua pola identik dengan `main`: `pattern` sama byte per byte, `flags` sama; ketujuh `re.Pattern` tingkat modul identik. Perilaku tidak berubah.
- Keputusan Lead (perbaikan Semgrep):
  - **Hanya `runtime.py` yang diubah.**
    - Empat modul lain juga memakai `rf"…"`: `core/redaction.py`, `tools/untrusted.py`, `workspace/index.py`, dan `sandbox_manager/validation.py`. Semgrep tetap menganalisisnya lewat pfff tanpa galat; di scan lokal, temuan PGP di `redaction.py` keluar dari jalur ini.
    - Menulis ulang 50+ regex di modul redaksi yang baru di-sign-off hanya demi parser cadangan tidak sepadan dengan risikonya [Kemungkinan Besar].
  - **Tanpa test guard baru.**
    - Gate Semgrep sudah memblokir setiap galat scan; yang kurang hanya diagnosisnya, dan itu kini tercatat di sini dan di komentar kode.
    - Guard berbasis teks hanya menebak kombinasi pemicu yang sudah diketahui. Contohnya "tidak ada `rf` di modul yang punya method async".
- Bukti lokal @ commit perbaikan (PostgreSQL 16 + Redis lokal):

```text
$ semgrep-core -lang python -tree_sitter_only -dump_ast backend/app/agents/runtime.py
(sebelum) Common.Impossible  ·  (sesudah) AST tanpa galat
$ uvx --exclude-newer 2026-10-10T00:00:00Z semgrep==1.180.0 scan --config <semgrep-rules/python> --config <semgrep-rules/generic/secrets>
(sebelum, 5 modul ber-rf) errors 1 (runtime.py:804) · ERROR detected-pgp-private-key-block redaction.py:226
(sesudah, seluruh repo)   errors 0 · 484 files scanned · tanpa temuan PGP; runtime.py kini dianalisis (2 WARNING maintainability, non-blocking, false positive atribut `is_error`)
$ python: old/new _URL_SCHEME dan _KEY_BEFORE_QUOTE
pattern identical: True · flags identical: True (keduanya)
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports   # backend
All checks passed! · 332 files already formatted · 0 errors · Contracts: 10 kept, 0 broken
$ f1-pytest.sh -q                                   # backend, suite penuh (Semgrep + AG-13 berjalan bersamaan)
1 failed, 5246 passed in 562.82s   # test_grep_parses_off_the_event_loop: timing flaky di bawah beban (WP-2.1d, di luar WP)
$ uv run pytest -q <test itu> + test bukti T5 (delta_redaction, delta_streams, redaction, redaction_internals, secret_redaction, redaction_linear, delta_redactor_guard)   # kode final
1278 passed in 34.32s
```

- Batasnya: rule set lokal adalah direktori `python/` dan `generic/secrets/` dari `semgrep-rules`, superset dari `p/python` dan `p/secrets` CI, bukan rule set yang sama. Bukti akhirnya adalah run `security-scan` di PR perbaikan.
- **Konvensi (sampai Semgrep dinaikkan):** di modul target Semgrep yang punya method async di dalam class, hindari raw f-string dengan teks di sekitar field (`rf"…{x}…"`). Pakai konkatenasi atau template `.replace`. Aturan ini tidak memprediksi setiap kombinasi pemicu [Kemungkinan Besar]; gate tetap memblokir setiap galat scan.
- **Tindak lanjut:** periksa versi Semgrep yang lebih baru saat `exclude-newer` dimajukan. Apakah versi baru memperbaiki parser ini belum diketahui [Menebak].
- **AG-13 (perbaikan Semgrep): SIGNED OFF WITH CONDITIONS 🔒.** Tidak ada temuan CRITICAL/HIGH/MEDIUM. Dua temuan LOW sudah ditutup di commit ini:
  - placeholder diganti dari `KEY` menjadi `<SECRET_KEY>` supaya kata lain di template tidak ikut terganti;
  - rumusan pemicu di komentar dan konvensi dilunakkan.
  Pola tetap identik sesudah kedua perubahan itu (7/7 `re.Pattern`, diverifikasi ulang). Syarat sign-off:
  1. CI PR hijau di head final, termasuk test bukti T5 dan `security-scan` dengan rule registry `p/*` (errors 0, tanpa finding ERROR);
  2. commit yang di-push berisi diff yang di-review ditambah kedua penutupan LOW di atas.

**Sesudah PR #34 (fakta, 16 Nov 2026) [Pasti]:** PR #34 (perbaikan Semgrep) CI 9/9 di 2503265, di-merge PO 16 Nov 2026 (688e7e5). Push-CI `main` 688e7e5: `security-scan` hijau, kesebelas langkah termasuk Semgrep dan Trivy; frontend, sandbox, infra hijau. Syarat AG-13 perbaikan Semgrep terpenuhi.

### WP-3.1f2b1 (🔒 integritas akhir run) — recovery `agent_runs`/`tool_calls`, sweep run basi, id run dari pemanggil, `start` idempoten, `read_run_outcome`, `fail()` membawa breach (G1–G6 spec 3.1f2b; T10, T4, T5)

**Dokumen kerja:**
- Spec `docs/superpowers/specs/2026-11-15-wp-3.1f2b-runtime-recovery-design.md`: Keputusan Lead 3.1f2b #1–#15, konflik K1–K10 ke #72, builder check.
- Plan `docs/superpowers/plans/2026-11-15-wp-3.1f2b1-run-recovery.md` (6 task).

**Cara dikerjakan:** subagent-driven-development. Setiap task punya implementer dan review sendiri; Task 1 dan Task 5 masing-masing butuh satu putaran perbaikan. Sesudah itu ada review akhir, satu fix wave (F1–F15), satu wave terakhir (G1–G7, ruling R9), dan penutupan syarat AG-13 delta-2 (H1–H3).

**Yang dibangun:**
- **Recovery run per task, satu transaksi** (`app/services/run_recovery.py`, penulis kedua `agent_runs`). Urutan kunci: baris task (`FOR NO KEY UPDATE SKIP LOCKED`), lalu run dan tool call (`SKIP LOCKED`).
  - Run `running` ditutup bila lease task tidak hidup, atau bila sudah basi: `started_at + timeout_seconds profil (aman: jsonb number, dijepit 0..3600, selain itu 3600) + 60 dtk < clock_timestamp()`.
  - Run yang ditutup menjadi `failed/interrupted`; usage `partial`/`unavailable`, `duration_ms` dijepit int4; `agent.run_finished` sesudah commit.
  - Tool call `running` ditutup bila lease task mati, run-nya ikut ditutup, atau run-nya sudah terminal. Penutupnya `close_abandoned_calls` di gateway: `error/outcome_unknown`, audit `tool.executed` R1+ oleh `system/recovery` dengan `error_code` dan `correlation_id`. Guard AST membatasi pemanggilnya.
  - Baris yang dilewati (task sibuk, baris terkunci) dihitung sebagai `skipped` dan di-log.
  - Job `recovery_sweep` dan CLI `recover` menjalankan recovery task lalu recovery run, masing-masing dengan anggaran waktu sendiri. Galat dikumpulkan; urutan raise: galat fase task, `RecoveryIncomplete`, galat fase run, `RunRecoveryIncomplete`.
- **Id run dari pemanggil.** `AgentRunRequest.agent_run_id` (default `uuid4`), dibawa `RunStart`.
  - `RunStore.start(run, *, retry)`: start pertama yang tidak membuat baris → `AgentRunIdConflict` (tidak ada yang ditulis atau dijalankan). Retry sesudah ack hilang idempoten untuk baris `running` beridentitas sama. Baris yang sudah berakhir → `RunAlreadyFinished` → `AgentRunUnfinished`.
  - `fail(agent_run_id, *, task_id, agent_id, breach)` terikat identitas.
  - `read_run_outcome(session, id, *, task_id, agent_id)` → `finished`/`paused`/`running`/`missing`.
  - Kontrak pemanggil di ARCHITECTURE §6.1: setiap jalan keluar selain hasil membaca baris DB; id baru untuk setiap `run()`, tidak pernah dipakai ulang.
- **D-I5 (K7 diluruskan).** `fail()` menulis `usage.budget_exceeded` dan audit `budget.exceeded` di SAVEPOINT dalam transaksi akhir minimal. Kegagalan audit di-log `budget_audit_unrecorded` (dengan `breach_kind`) dan tidak membatalkan akhir minimal. Satu resolver project (`task_project_id` di `app/core/events.py`) melayani `finish` dan `fail`. D-I5 kini tertutup; baris "aa7d66b (D-I5)" di atas hanya benar untuk event `agent.run_finished`.
- **Hook event (`app/core/events.py::_on_rollback`).** Galat flush di dalam savepoint memicu soft rollback SUBTRANSACTION. Hook kini hanya membuang event yang diantrikan sesudah savepoint, padahal sebelumnya seluruh antrean terbuang, termasuk `agent.run_finished`. Ini cacat hook lama yang baru terpicu oleh SAVEPOINT D-I5. Dijaga test properti (100 program savepoint acak; published == stored).

**Bukti (lokal, PostgreSQL 16 + Redis):**

```text
$ f1-pytest.sh -q                                  # suite penuh @ 8d7ea30
1 failed, 5323 passed   # test_grep_parses_off_the_event_loop (0,52 dtk > 0,5; flaky WP-2.1d) → lulus saat diulang sendiri
$ f1-pytest.sh -q tests/integration/test_task_events.py tests/integration/test_task_event_rollbacks.py   # @ e7b2d48
22 passed
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 336 files already formatted · 0 errors · Contracts: 10 kept, 0 broken
$ mutan predikat (Task 5): drop stale, drop lease_dead (run/call), drop (b), drop (c), fallback 0/10^7, bound 0, usage lengkap, jam worker, tanpa kunci
semua 10+1 tertangkap; mutan hook mark_none_keeps/old/keep_on_sub tertangkap (stop_at_first_parent ekuivalen pada keadaan yang dapat dicapai)
```

**Review:**

| Review | Hasil | Ditutup di |
|---|---|---|
| Per task (spec + kualitas) | T1 Needs fixes (konflik id menutup run task lain), T5 Needs fixes (overflow `duration_ms`), lainnya Approved | 430de6d, 0cba553 |
| `kk-backend-reviewer` @ 89e018b | APPROVE WITH NOTES; 4 MEDIUM (project audit di `finish`, isolasi sweep, margin test ±1 dtk, aktor literal) | F6, F7, F8, F9 |
| `kk-silent-failure-hunter` @ 89e018b | 0 CRITICAL/HIGH; 4 MEDIUM (lewatan tak terhitung, id terpakai dijalankan ulang, konflik menelan cancel, audit breach membatalkan akhir minimal), 6 LOW | F1–F7, F13, F14 |
| AG-13 @ 89e018b | SIGNED OFF WITH CONDITIONS; MEDIUM-1 (id terpakai menjalankan run baru di bawah baris terminal, PoC), LOW-1 (id asing sampai ke `fail`, PoC), LOW-2 (tracker), INFO-1..5 | F1, F2, F11, F15 |
| Re-review fix wave @ efb0903 | F1–F15 ADDRESSED; N1 Important (antrean event terbuang saat flush gagal di savepoint, probe) | G3 |
| AG-13 delta @ efb0903 | SIGNED OFF WITH CONDITIONS; MEDIUM-2 (start pertama mengambil alih baris `running` beridentitas sama, PoC V1/V2), LOW-2 (`read_run_outcome` tanpa agent) | G1, G2, G4, G7 |
| Re-review wave terakhir @ 8d7ea30 | G1–G7 ADDRESSED; deviasi G3 terverifikasi terhadap SQLAlchemy 2.1.4; N-1 (klaim dokumen terlalu mutlak) | H1, H3 |
| AG-13 delta 2 @ 8d7ea30 | **SIGNED OFF WITH CONDITIONS 🔒**; tanpa CRITICAL/HIGH; MEDIUM-2, LOW-2, N1 tertutup (fuzz 400 program); LOW sisa jendela retry; LOW cabang savepoint tanpa mark tak terpatok | H1, H2 (e7b2d48) |

`/code-review` @ e7b2d48:
- **Standards:** tanpa pelanggaran keras. Lokasi test baru kini terdaftar di TEST_STRATEGY. Smell yang dicatat dan ditunda: duplikasi `_close_run`/`finish` serta predikat `_held`, data clump `(agent_run_id, task_id, agent_id)`, flag `retry`/`start_sent`, tangga raise sweep.
- **Spec:** tidak ada yang memblokir. Tracker dan HANDOFF masuk di commit ini, dan docstring serta baris ADR-075 yang basi sudah diluruskan. Spec #3 diselaraskan dengan R8.

**Status sign-off AG-13 WP-3.1f2b1: SIGNED OFF WITH CONDITIONS 🔒** (89e018b; delta efb0903; delta 2 8d7ea30). AG-13 menyatakan tidak perlu review delta lagi. Syarat-syaratnya:
1. Koreksi klaim [Pasti] dan baris residu §13 untuk jendela retry. Terpenuhi di e7b2d48.
2. Test regresi savepoint tanpa mark. Terpenuhi di e7b2d48.
3. Tracker ini. Terpenuhi.
4. CI 9/9 hijau di head final.

**Keputusan Lead selama eksekusi (ruling, dari ledger SDD):**
- **R1.** Kasus "profil tanpa timeout" diuji lewat `limits` tanpa kunci, karena ada FK `agent_runs → agent_profiles`.
- **R2.** `AgentRunIdConflict` tidak pernah memanggil `fail`. Ini mengesampingkan baris plan "fail setiap kali akhir tidak tertulis".
- **R3.** Pembacaan `timeout_seconds` dibuat aman, mengesampingkan cast `::int` di plan.
- **R4.** Recovery (c) menuntut WP-3.2 memegang run tetap `running` dan lease tetap hidup selama tool berjalan.
- **R5/R5'.** Id terpakai pada start pertama menjadi konflik; start pertama vs retry ditentukan oleh `start_sent`.
- **R6.** `fail` dan `read_run_outcome` terikat identitas.
- **R7.** Audit breach ditulis di SAVEPOINT.
- **R8.** Fase sweep berjalan terpisah, dengan urutan raise yang tetap.
- **R9.** Wave kode kedua sesudah fix wave akhir. Ini sengaja menyimpang dari aturan satu wave SDD, karena syarat AG-13 wajib tertutup sebelum merge.
- **R10.** `start(run, *, retry)`.
- **R11.** `read_run_outcome` terikat agent, ditambah syarat id baru per `run()`.
- **R12.** N1 diperbaiki di akar hook.
- **R13.** Syarat delta-2 ditutup dalam satu commit dokumen dan test.

**Syarat yang dibawa:**
- **WP-3.2 (engine, pemanggil produksi pertama):**
  - id `agent_run_id` baru untuk setiap `run()`, tidak dipakai ulang lintas retry atau redelivery;
  - jalur "reopen" yang ditinjau AG-13 untuk melanjutkan `tool_r3` yang disetujui di bawah id yang sama; run tetap `running` dan lease tetap hidup selama tool berjalan (R4, ARCHITECTURE §5.3);
  - token start per `_Run` untuk menutup jendela retry (SECURITY_MODEL §13);
  - pemicu tinjau ulang LOW-3 bila ada resume atau retry otomatis task `interrupted` (3.1f2b #7);
  - K6 (run fase `draft` tanpa lease) belum diputuskan.
- **Ditunda (bukan blocker):**
  - helper bersama `_close_run`/`finish`, dibuat sebelum WP-3.2 menambah jalur penulis ketiga;
  - COUNT `skipped` di dalam transaksi yang memegang kunci (N4);
  - alias di dalam gateway lolos dari guard pemanggil (INFO-3);
  - `FOR NO KEY UPDATE` untuk `agent_runs`;
  - letak `lease_dead`, dan cakupan test AST jam DB;
  - CLI belum mencetak tipe exception, dan galat fase (bukan `RecoveryIncomplete`) di CLI `recover` menghasilkan traceback tanpa hitungan (`/code-review` Spec); log recovery tanpa `correlation_id`;
  - waktu recovery task turun dari 25 dtk ke 12,5 dtk per sweep karena R8; `finished_at` run yang dipulihkan memakai `now()` (awal transaksi), sedangkan predikat memakai `clock_timestamp()`;
  - ORDER BY dan backoff untuk task beracun (INFO-5);
  - pengetikan `RunOutcome` yang lebih ketat;
  - nit Task 1;
  - `Session.close()` dengan transaksi terbuka meninggalkan antrean event (sudah ada sebelumnya, tidak berbahaya untuk sesi per unit kerja).
- **Test flaky di luar WP:** `tests/integration/test_git_adapter.py::test_grep_parses_off_the_event_loop`.
- **3.1f2b2 (berikutnya):** G7–G10 spec 3.1f2b, yaitu reset readiness `auth`/404, `pricing_version`, `agent_activity`, dan teks `RUNTIMES_AVAILABLE`.

**Sesudah PR #35 (fakta, 17 Nov 2026) [Pasti]:**
- PR #35 (WP-3.1f2b1) mencapai CI 9/9 di 88c0d0f, yang memenuhi syarat AG-13 #4.
- PO me-merge-nya pada 17 Nov 2026 03:22 UTC (d0abaa5).
- Push-CI `main` d0abaa5: `security-scan`, frontend, sandbox, dan infra hijau.

### WP-3.1f2b2 (🔒 gerbang belajar dan tampilan) — reset readiness pada penolakan nyata, `pricing_version` di gerbang worker, dashboard `agent_activity`, teks `runtime_unavailable` (G7–G10 spec 3.1f2b; T10, T4, T5, AC-01)

**Dokumen kerja:**
- Spec `docs/superpowers/specs/2026-11-15-wp-3.1f2b-runtime-recovery-design.md`: Keputusan Lead #9 dan #13–#15, ditambah blok "Penajaman final review".
- Plan `docs/superpowers/plans/2026-11-17-wp-3.1f2b2-gate-learns.md` (5 task).

**Cara dikerjakan:** subagent-driven-development, dengan implementer dan review per task. Task 3 butuh satu putaran perbaikan, karena test tarif sama ternyata vakum. Sesudah itu ada review akhir dari empat reviewer, satu fix wave (F1–F13), dan delta AG-13.

**Yang dibangun:**
- **Port runtime:**
  - `ProviderGate.check` kini mengembalikan `GateResult(models, report_at)`. `report_at` bernilai `None` bila readiness tidak diwajibkan.
  - Port baru `reject(cause, *, report_at, scope)`. Runtime memanggilnya bila ada `auth` (401/403, termasuk billing/permission dari stream) atau 404/`not_found_error` yang nyata, dan hanya bila stop run belum terpasang.
  - Akhir run dihitung **sebelum** reset, sehingga stop yang datang selama reset tidak mengubahnya.
  - Reset bersifat best-effort, dengan batas tenggat + `REJECT_GRACE_S` 5 dtk. Kegagalannya di-log `provider_reject_unrecorded`.
  - Penolakan nyata yang percobaannya hilang dari ledger tetap dilaporkan lewat `AttemptRecord.error` (`repr=False`, tidak disimpan).
  - `report_at` yang lebih baru hanya diambil dari check yang model tier-nya sama dengan model run.
- **`provider_readiness.invalidate_report`:**
  - Compare-and-set pada `readiness_checked_at`, dibaca segar (`populate_existing`) di bawah `FOR UPDATE`.
  - Satu reset per laporan, karena laporan yang sudah `invalidated` dilewati.
  - Menulis `readiness_status=unknown` dan penanda `invalidated {cause, at}`.
  - Audit `provider.readiness_reset` ditulis di transaksi yang sama. Isinya metadata `{provider, cause}`, `project_id`, dan `correlation_id` `agent_run:<id>`.
  - No-op di-log `provider_reset_skipped` dengan alasannya.
- **Verdict:**
  - Penanda `auth`/`not_found` → `provider_rejected`.
  - Gerbang worker menolak dengan `pricing_changed` bila `pricing_version` laporan berbeda dari tabel tarif yang dipegang worker. Laporan tanpa versi juga ditolak (R1, gagal tertutup).
  - Penolakan tarif dicatat dengan penanda dan audit yang sama (cause `pricing_changed`), sehingga verdict api dan layar Settings ikut menampilkan `pricing_changed` (R2). Ini menajamkan #14.
- **Dashboard `agent_activity`:** 10 run terbaru di project yang terlihat (`services/agents.recent_runs`, dipakai juga oleh `get_agent`), di snapshot yang sama dengan bagian lain. `meta.unavailable` kini `[]`.
- **Layar:**
  - Teks untuk dua alasan baru.
  - `runtime_unavailable` berbunyi "belum ada mesin yang menjalankan agent", tanpa nomor WP.
  - `RUNTIMES_AVAILABLE` tetap `False` (#9).

**Bukti (lokal, PostgreSQL 16 + Redis):**

```text
$ f1-pytest.sh -q                                   # suite penuh @ f7f4477 (kode sama dengan head)
5378 passed
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 337 files already formatted · 0 errors · Contracts: 10 kept, 0 broken
$ cd frontend && npm run format:check && npm run lint && npm run lint:guards && npm run typecheck && npm test
603 passed (45+ file); lint guards: every contract rule rejects its violation
PoC AG-13 (LOW-1 stop saat reject, LOW-2 identity map basi, LOW-3 audit tak tertelusur) → lulus di f7f4477; 20 reject paralel → 1 reset + 1 audit; 8 gerbang tarif paralel → 1 audit
```

**Review:**

| Review | Hasil | Ditutup di |
|---|---|---|
| Per task (5) | T3 Needs fixes (test tarif sama vakum); lainnya Approved | 134cd10 |
| `kk-backend-reviewer` @ dbd4a0b | APPROVE WITH NOTES; 2 MEDIUM (`populate_existing`, audit wajib) | F5, F6 |
| `kk-frontend-reviewer` @ dbd4a0b | APPROVE WITH NOTES (assert lewat kunci, nomor WP di teks, fixture `unknown`) | F12 |
| `kk-silent-failure-hunter` @ dbd4a0b | 0 CRITICAL; 1 HIGH (`pricing_changed` tak terlihat di layar), 3 MEDIUM (reset hilang bila ledger gagal, stop mengubah akhir, 404 model lama mereset laporan baru), 4 LOW | F1–F4, F8, F9 |
| AG-13 @ dbd4a0b | SIGNED OFF WITH CONDITIONS; LOW-1/LOW-2 (PoC), LOW-3, INFO-1..6 | F3, F5, F7, F10, F13 |
| Re-review fix wave @ f7f4477 | F1–F13 ADDRESSED; Clean (3 INFO) | — |
| AG-13 delta @ f7f4477 | **SIGNED OFF WITH CONDITIONS 🔒**; LOW-1..3 tertutup; LOW-A baru (gateway); INFO-A..D | d6999b0 (LOW-A) |
| `/code-review` | Standards: tanpa pelanggaran keras, smell ditunda. Spec: tanpa celah pemblokir (402 sudah diungkap di §13) | — |

**Status sign-off AG-13 WP-3.1f2b2: SIGNED OFF WITH CONDITIONS 🔒** (dbd4a0b; delta f7f4477). Syarat-syaratnya:
1. `security-scan` hijau di CI pada head final.
2. LOW-A dicatat. Terpenuhi: SECURITY_MODEL §13 baris (a) kini memuat batas gateway dan respons operator.
3. Daftar ditunda masuk tracker. Terpenuhi, lihat di bawah.

**Keputusan Lead selama eksekusi (ruling):**
- **R1:** laporan tanpa `pricing_version` vs worker yang memegang versi → `pricing_changed` (gagal tertutup).
- **R2:** penolakan tarif dicatat lewat penanda yang sama, sehingga api ikut melihatnya (menajamkan #14).
- **R3:** akhir run dihitung sebelum reset, dan reset punya grace 5 dtk sendiri.
- **R4:** `report_at` hanya diambil dari check yang model tier-nya sama dengan model run.
- **R5:** LOW-3 diperbaiki sekarang (port membawa scope run), bukan ditunda.
- **R6:** teks `runtime_unavailable` tanpa nomor WP.

**Ditunda (bukan blocker):**
- identitas worker sebagai `actor_id` audit (B-L1, relevan untuk T10);
- detail log reject;
- total `agent_activity`;
- satu sumber `RejectCause`;
- `RunSummaryOut` dipindah ke modul `*_out` bersama;
- helper penanda `invalidated` (kini dicek di tiga tempat) dan tipe `Invalidation` dengan pemetaan cause→reason;
- `_invalidate` privat bersama di `DbProviderGate`;
- konstanta `UNAVAILABLE` kosong;
- id review dalam komentar kode diganti kalimat mandiri;
- `AttemptRecord.error` sebagai pembawa;
- penanda tarif ditulis sebelum project dinilai (INFO-A, audit bisa ber-`project_id` project yang tidak ada);
- event platform ber-`project_id` (INFO-B, untuk WP tampilan audit);
- test stop-saat-reject tanpa timeout tingkat test;
- ADR-032 sebaiknya diamandemen dengan penanda jelas.

**Syarat yang dibawa ke WP-3.2:**
- bootstep worker memuat tabel tarif yang sama di semua worker (SECURITY_MODEL §13 baris c);
- tampilan audit platform vs project (INFO-B);
- 402 `billing_error` ke `auth` bila PO menghendaki (§13 baris b);
- syarat WP-3.1f2b1 tetap berlaku.

**Sesudah PR #36 (fakta, 17 Nov 2026) [Pasti]:**
- PR #36 (WP-3.1f2b2) mencapai CI 9/9 di 6abcf73, sehingga syarat AG-13 terakhir (`security-scan` hijau) terpenuhi.
- PO me-merge-nya pada 17 Nov 2026 06:50 UTC (a75c612).
- Push-CI `main` a75c612 hijau di kelima workflow (backend, frontend, sandbox, infra, security).

### WP-3.2a (API task & chat) — conversations/messages, buat/daftar/detail task di belakang gerbang engine, validasi `context_refs` (sub-WP pertama WP-3.2; AC-04 sebagian; FR-033/034/037/038)

**Dokumen kerja:**
- Spec induk `docs/superpowers/specs/2026-11-17-wp-3.2-workflow-engine-design.md`. Isinya:
  - pembagian 10 sub-WP (§7.2);
  - Keputusan Lead 3.2 #1–#26 (§8);
  - syarat warisan beserta pemiliknya (§9);
  - konflik N1–N18 (§10, dilaporkan di #72 bullet "3.2");
  - rancangan rinci 3.2a (§12) dan builder check (§12.4).
- Plan `docs/superpowers/plans/2026-11-17-wp-3.2a-task-chat-api.md` (6 task).

**Cara dikerjakan:** subagent-driven-development, dengan implementer dan review per task.
- Task 2 (refs) butuh satu putaran perbaikan: galat internal tampil sebagai galat input.
- Task 3 (buat task) butuh satu putaran: CRLF ditolak, panjang diukur sebelum `strip()`.
- Task 4 (daftar/detail) butuh satu putaran: test 404 vakum.

Review akhir datang dari lima reviewer: kk-backend-reviewer (APPROVE WITH CONDITIONS), kk-silent-failure-hunter (0C/0H/2M/5L), AG-13 (SIGNED OFF WITH CONDITIONS), serta `/code-review` sumbu Standards dan Spec. Sesudahnya ada satu fix wave (F1–F14), re-review terlingkup (Approved), dan delta AG-13 (**SIGNED OFF 🔒**).

**Yang dibangun:**
- **Migrasi 0012:**
  - tabel `messages`: role CHECK; FK conversation/project CASCADE, user/task SET NULL;
  - index `(conversation_id, created_at, id)`, `task_id`, `project_id`, `user_id`;
  - kolom `tasks.context_refs jsonb` (Keputusan #22).
- **`POST /projects/{id}/tasks`** (202) membuat task `draft`.
  - **Gerbang:** 503 `workflow_engine_unavailable` sebelum menulis apa pun, sampai `RUNTIMES_AVAILABLE["workflow_engine"]` dibuka di 3.2d (#7).
  - **Teks:** CRLF/CR → LF lalu `strip()`, panjang 1..20 000 diukur pada teks itu, karakter tersembunyi ditolak, lalu teks diredaksi sebelum disimpan (R3/R4).
  - **Default:** judul turunan dari baris pertama prompt yang sudah diredaksi; `modify`/`normal` dengan `checkpoint.user_set` (#17/#23).
  - **Budget efektif disalin** lewat `dump_budget`. Request di luar `BUDGET_MAX_*` → 422; budget project rusak → 409 `project_budget_invalid` + log.
  - **Status project:** project `archived`/bukan `active` → 409; repo belum `ready` → 409 (#25).
  - **Audit:** `task.created` `{task_id, source, workflow_type}` di transaksi yang sama.
- **`GET /projects/{id}/tasks`** (filter `status` dipisah koma, `q` literal, paginasi, usage dan pending approval per halaman tanpa N+1) dan **`GET /tasks/{id}`** (bentuk `Task` §5 + §11 #1; 404 identik dengan id acak).
- **Conversations dan messages:**
  - conversation milik pembuatnya; selain pembuat → 404 (#21);
  - membuat conversation butuh project `active` (R8);
  - pesan dengan task: 202, pesan dan task dalam satu transaksi;
  - pesan tanpa task: 201 `completed` (#26);
  - `workflow_type`/`budget` tanpa task → 422 `only_with_task` (R6);
  - ref path pada repo yang belum siap → 409 (R5).
- **`context_refs`** (#13):
  - tipe `file`/`folder`/`task`/`diff`; `test_run`/`finding` → `context_ref_unavailable`;
  - path dicek oleh `Workspace.probe` baru: resolusi, policy, dan no-follow yang sama dengan read, tanpa membaca isi (R7);
  - ref identik dibuang sebelum IO; probe berjalan di luar transaksi DB, lalu project dikunci dan dicek ulang (R11);
  - path berkarakter tersembunyi ditolak (R12);
  - yang disembunyikan policy → 422 `context_ref_hidden`, tidak pernah dibuang diam-diam (#25);
  - root repo yang hilang → 500, bukan galat input.
- **Ketahanan:** view dibangun sebelum commit, sehingga 5xx tidak meninggalkan task dan retry dengan `Idempotency-Key` yang sama tidak menggandakan task (F1).
- **Matriks T6/CSRF** memuat route ber-ID (`/tasks/{task_id}`, `/conversations/{conversation_id}/messages`), dengan guard.
- **Dokumen:** API §5 (catatan WP-3.2a), DATA_MODEL `messages` dan `tasks.context_refs`, GLOSSARY (istilah engine), #72 bullet "3.2".

**Bukti (lokal, PostgreSQL 16 + Redis):**

```text
$ p32-pytest.sh -q                                   # suite penuh @ e7dcd04 (kode = head d7ebd06 kecuali escape test)
5535 passed, 1 failed  (test_git_adapter::test_grep_parses_off_the_event_loop 0.506 s > 0.5 s; flaky yang sudah tercatat, lulus sendiri)
$ p32-pytest.sh -q -p no:randomly tests/integration/test_tasks_api.py tests/integration/test_conversations_api.py tests/integration/test_message_tables.py
63 passed
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 349 files already formatted · 0 errors · Contracts: 10 kept, 0 broken
```

AG-13 PoC (scratchpad `ag13poc-3.2a`):

| Pengukuran | Sebelum perbaikan | Sesudah |
|---|---|---|
| GET tak terkait selama 16 POST paralel (20 ref ke file 64 MiB) | melambat ~385× | 1,3×–24× (absolut ≤ 214 ms) |
| 20× cek ref 64 MiB (`probe` vs `read_file`) | 893 ms | 4,2 ms |

Selama fase probe tidak ada transaksi idle maupun baris project terkunci.

**Keputusan Lead selama eksekusi (ruling, dari ledger SDD):**
- **R1:** pesan tanpa task butuh project `active`, tidak butuh repo `ready`.
- **R2:** assert budget lewat `dump_budget`.
- **R3:** CRLF dinormalisasi.
- **R4:** prompt disimpan sesudah normalisasi + strip; batas mentah route 2 × `PROMPT_MAX`.
- **R5:** ref path di repo yang belum siap → 409 `repository_not_ready`.
- **R6:** `workflow_type`/`budget` tanpa task → 422.
- **R7:** `Workspace.probe` tanpa baca.
- **R8:** membuat conversation butuh project `active`.
- **R9:** index FK `messages` (migrasi 0012 diedit di tempat, belum dirilis).
- **R10:** ref folder `"."` tetap ditolak.
- **R11:** dedup sebelum IO, probe di luar transaksi, kunci + cek ulang.
- **R12:** path ref berkarakter tersembunyi ditolak.

**Ditunda (bukan blocker):**
- 503 mendahului 404 untuk chat saat gerbang tertutup (yang bocor hanya status gerbang);
- isi pesan dibersihkan dua kali di jalur chat + task (idempoten);
- test R5 tanpa spy disk;
- `EACCES` → 500 mentah (sama dengan `read_file`);
- test tie-breaker urutan;
- *data clump* `workflow_type/budget/priority/title`;
- salinan field view/Out;
- `services/tasks.py` dipecah;
- rantai `env.audit.redactor`;
- rate limit per user untuk POST pesan/task (AG-13, opsional);
- guard matriks berbasis nama parameter (INFO-F);
- Zs/U+3164 di nama path diterima (INFO-C).

**Syarat yang dibawa:**
- **Backlog hardening (AG-13 LOW):** `paths.resolve` mengikuti link yang keluar lalu masuk lagi ke root, sehingga ada oracle "apakah komponen host berupa symlink" lewat `..` leksikal. Perbaikannya resolusi di bawah root fd (`openat2` `RESOLVE_IN_ROOT` atau walk `readlinkat`). Perilaku ini sudah ada sebelumnya; tidak ada akses ke luar root.
- **3.2d (konsumen A04, AG-13 INFO-B):** baca ulang setiap ref dengan `AGENT_READ`, karena ref tersimpan bukan otorisasi (ada jendela antara probe dan insert). Nama target alias dan isi listing folder dibungkus dan disaring sebelum masuk prompt (T1). Syarat ini masuk spec dan test 3.2d.
- **PR ini (Merge Danger):** DB lokal yang sudah menjalankan 0012 versi lama (tanpa index `project_id`/`user_id`) gagal `downgrade base`. Buat ulang DB, atau tambahkan kedua index secara manual. CI dan DB baru tidak terdampak.
- Syarat WP-3.1f2b1/3.1f2b2 dan spec induk §9 tetap berlaku untuk 3.2b–3.2h.

**Sesudah PR #37 (fakta, 18 Nov 2026) [Pasti]:**
- PR #37 (WP-3.2a) mencapai CI 9/9 di 830027c. PO me-merge-nya pada 18 Nov 2026 01:00 UTC (baf29a4).

### WP-3.2b (SSE + riwayat event) — `GET /tasks/{id}/events`, `/events/history`, `TaskEventHub` per proses, klien `ended` + batas memori (sub-WP kedua WP-3.2; AC-05; FR-035/083/145; LOW-14; utang WP-1.4a/b)

**Dokumen kerja:**
- Spec induk §13: rancangan rinci 3.2b, Keputusan Lead #27–#36, dan builder check §13.5.
- Plan `docs/superpowers/plans/2026-11-18-wp-3.2b-task-event-stream.md` (6 task).

**Cara dikerjakan:** subagent-driven-development, dengan implementer dan review per task. Task 2 (hub), Task 3 (generator), dan Task 4 (route) masing-masing butuh satu putaran perbaikan.

Review akhir datang dari enam reviewer:
- kk-backend-reviewer: APPROVE WITH CONDITIONS;
- kk-frontend-reviewer: APPROVE;
- kk-silent-failure-hunter: 1H/3M;
- AG-13: SIGNED OFF WITH CONDITIONS;
- `/code-review` Standards dan Spec.

Sesudahnya ada satu fix wave (F1–F13, + R7), re-review terlingkup (satu regresi hook ditemukan), satu putaran mikro R8, dan delta AG-13 (**SIGNED OFF**).

**Yang dibangun:**
- **`GET /tasks/{id}/events` (SSE):**
  - Titik lanjut: `Last-Event-ID` menang atas `after_seq`; header kosong dianggap tidak ada. Nilai harus 0..2^63−1, selain itu 422 dengan loc yang terdokumentasi.
  - Urutan galat pra-stream: 401 → 422 → 404 (identik dengan id acak) → 429 `too_many_streams` + `Retry-After: 5` (8 stream per user, 256 per proses).
  - Listener hub didaftarkan sebelum replay. Replay DB per halaman 500, setiap halaman di sesi pendek; tidak ada sesi yang terbuka saat menunggu.
  - Live: pesan lama dibuang, `cursor+1` dikirim, celah diisi dari DB. Ping 15 dtk membaca `event_seq`/status, sehingga event dari penulis yang commit tanpa publish ikut sampai (LOW-14).
  - `stream.end` (tanpa `id`) hanya dari pembacaan status yang segar: task `FINISHED` dengan semua event terkirim, atau task hilang (`status: null`). `task.status_changed` memicu cek segera.
  - Umur 49,5–55 menit (jitter hanya memendekkan). Akses diperiksa ulang setiap 60 dtk secara **read-only** (`resolve_session(touch=False)`); route juga memakai `current_actor_readonly`, yang hanya untuk GET. Stream dan reconnect otomatisnya tidak memperpanjang sesi idle.
  - `TaskEventResponse` melepas slot dan menutup generator di setiap jalur, termasuk klien yang pergi sebelum respons, ASGI 2.4, dan klien yang berhenti membaca (tenggat umur + 30 dtk).
  - Frame:
    - `data` JSON satu baris, ASCII saja, `allow_nan=False`;
    - `type` dicek regex, dan `stream.end`/`event.invalid` dicadangkan;
    - event tersimpan bertipe tidak sah dikirim sebagai placeholder `event.invalid` dengan `id` miliknya;
    - `emit_task_event` menolak type yang tidak sah saat tulis.
  - Galat tak terduga di generator di-log `task_stream_failed` beserta `request_id`.
- **`GET /tasks/{id}/events/history`:** `limit` 1..500, urut `seq` naik, `meta.next_after_seq`.
- **`TaskEventHub`:**
  - satu koneksi `psubscribe kk:task:*` per proses dengan klien Redis sendiri (retry dipin 0, keepalive);
  - pesan dicek kanal dan bentuknya, lalu dibangun ulang dari lima field;
  - antrean 1000 per stream, dengan `lagged` yang memicu baca DB;
  - pembacanya tidak pernah mati karena pesan apa pun; berhentinya di-log;
  - `subscribed` terpisah dari `running`;
  - dimulai di lifespan.
- **Frontend:**
  - `openEventStream` mengenal `stream.end` → `ended` (tanpa reconnect); `retry()` dari `ended`/`failed` melapor `connecting`; 429 tetap dicoba ulang.
  - `useTaskEvents` menyimpan 500 event terakhir dan menghitung `dropped`. Titik lanjut terikat ke task-nya, termasuk A→null→A.
- **Dokumen:** API §5/§5.1 (catatan WP-3.2b; baris `stream.end`/`event.invalid`), ARCHITECTURE §9, SECURITY_MODEL T4/T6/§8 (kontrol SSE dan asumsi kepercayaan Redis), spec §13.

**Bukti (lokal, PostgreSQL 16 + Redis):**

```text
$ p32-pytest.sh -q                      # suite backend penuh @ 1cbf89e (+ commit dokumen)
1 failed, 5670 passed  (test_git_adapter::test_grep_parses_off_the_event_loop: flaky waktu yang sudah tercatat; dijalankan sendiri: 1 passed)
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 0 errors · Contracts: 10 kept, 0 broken
$ cd frontend && npm run format:check && npm run lint && npm run lint:guards && npm run typecheck && npm test
617 passed
```

AG-13 PoC (scratchpad `ag13poc-3.2b`):
- Slot dan listener dilepas tanpa GC di ASGI 2.3 dan 2.4. Skenario yang diuji: putus di tengah, pergi sebelum mulai, `send` macet (dilepas tepat di tenggat), dibatalkan, generator gagal. Pembanding di e8307a3: ASGI 2.4 "pergi sebelum mulai" membocorkan slot.
- Pesan Redis berisi key tambahan, NaN, atau `stream.end` palsu tidak pernah sampai ke klien.
- Event tersimpan bertipe tidak sah: 1 koneksi dengan seqs `[1,2,3]`. Sebelum perbaikan: 21 koneksi dalam 400 ms.

**Keputusan Lead selama eksekusi (ruling, dari ledger SDD):**
- **R1:** pengerasan hub ikut putaran perbaikan Task 2.
- **R2:** cek ulang akses read-only.
- **R3:** route SSE me-resolve sesi read-only.
- **R4:** `data` ASCII saja.
- **R5:** placeholder `event.invalid` dan validasi type saat tulis.
- **R6:** `Last-Event-ID` kosong dianggap tidak ada.
- **R7:** jitter umur hanya memendekkan.
- **R8:** putaran mikro untuk regresi hook A→null→A dan kalimat kepercayaan.

**Ditunda (bukan blocker):**
- memecah `services/task_events.py` menjadi modul hub dan stream;
- kolom readiness hub di `/health`;
- cek `task_id` di sisi klien pada `stream.end` (server kini mencadangkan type itu);
- Caddy `encode` untuk `text/event-stream` belum diverifikasi dengan Caddy sungguhan (AG-13 INFO-3) → verifikasi deploy/E2E;
- fixture `addressed` lintas project dipersempit;
- audit untuk sesi yang kedaluwarsa saat stream terbuka (SF L3);
- riwayat (`/events/history`) mengembalikan type tersimpan apa adanya, tanpa placeholder;
- batas ukuran payload dan validasi `ts` ISO-8601 di hub (AG-13 INFO-B);
- `OSError` dari server di ASGI 2.4 berlabel `client_gone` (INFO-C);
- uvicorn mencatat satu baris error pada `send_timeout`;
- `_on_reader_done` akan menulis "NoneType" bila `_run` kembali normal;
- test catch-all hub langsung;
- salinan array O(500) per event.

**Syarat yang dibawa:**
- **3.2h1 (layar task):**
  - panggil `reconnect()` saat status task keluar dari `FINISHED`;
  - tampilkan `dropped` ("N event lama disembunyikan") dan muat sisanya lewat `/events/history`;
  - konsumsi `invalidFrames`;
  - tangani `event.invalid` sebagai event yang tidak ditampilkan.
- **Tier di atas S:** penghitung slot pindah ke Redis.
- **Syarat 3.2a/3.1f2b dan spec induk §9** tetap berlaku untuk 3.2c–3.2h.

**Sesudah PR #38 (fakta, 18 Nov 2026) [Pasti]:**
- PR #38 (WP-3.2b) mencapai CI 9/9 di bb3d718. PO me-merge-nya pada 18 Nov 2026 06:13 UTC (157acad).

### WP-3.2c1 (kerangka engine) — job `run_task`, claim `draft|queued`, langkah berurutan dan idempoten lewat checkpoint, heartbeat berbatas, sweep dispatch yatim (sub-WP ketiga WP-3.2; K6/N5, N7, N11, N12; LOW-3 ditinjau ulang)

**Dokumen kerja:**
- Spec induk §14: rancangan rinci 3.2c1, Keputusan Lead #37–#45, builder check §14.4a, dan ruling eksekusi §14.5 #46.
- Plan `docs/superpowers/plans/2026-11-18-wp-3.2c1-engine-skeleton.md` (6 task).

**Cara dikerjakan:** subagent-driven-development, dengan implementer dan review per task.
- Task 1 (`fail_task`), Task 3 (engine), dan Task 6 (dokumen) masing-masing butuh satu putaran perbaikan.
- Engine (Task 3) juga mendapat satu amandemen sebelum review (R-T3f).

Review akhir datang dari lima kursi:
- kk-backend-reviewer: BLOCK (log spec #43, konflik antrean N19);
- kk-silent-failure-hunter: 2 Important, 9 Minor;
- AG-13: **SIGNED OFF** dengan syarat C1 dan C2;
- `/code-review` Standards dan Spec.

Sesudahnya ada satu fix wave (FW1–FW9), lalu re-review terlingkup dan delta AG-13 (**SIGNED OFF (delta)**: L2, L7, C1 tertutup). Re-review menemukan satu regresi MEDIUM dari fix wave itu sendiri (galat claim/setup tidak di-log dengan `task_id`, traceback Celery terpotong), ditutup di putaran mikro R-F5. Syarat AG-13 C2 (suite penuh hijau di head final) terpenuhi di 7a7e134.

**Yang dibangun:**
- **`claim_lease(..., claimable=...)`** (default `{"queued"}`; engine memakai `{"draft","queued"}`). Kapasitas dihitung dari semua lease hidup, apa pun statusnya (N12).
- **`fail_task`** (`app/workflow/states.py`): `error_code` divalidasi `^[a-z][a-z0-9_]{0,63}$`, pesan diredaksi dan dipotong 1000. Kolom error dan transisi ke `failed` ditulis dalam satu savepoint, jadi transisi yang ditolak ikut membatalkan kolom error.
- **`TaskEngine`** (`app/workflow/engine.py`):
  - Claim dan status di satu transaksi: `queued → running`, atau `draft` dengan `dispatch.planning_attempts += 1`. Claim ke-4 menghasilkan `failed planning_interrupted`.
  - `PIPELINE`: `draft` → `intake`, `context`, `plan`; `running` → `implement`. Langkah di `completed_steps` dilewati.
  - Setiap tulisan di transaksi pendeknya sendiri plus `commit_and_publish`. Tidak ada sesi DB yang terbuka saat langkah berjalan (dibuktikan dengan `pg_stat_activity`).
  - Hasil `transition` dicatat sebagai langkah selesai (`step_finished done`); hasil `fail` meng-emit `step_finished failed` tanpa masuk `completed_steps` (R-T3f).
  - Heartbeat berbatas: perpanjangan yang gagal atau macet diulang hanya sampai `last_ok + lease − heartbeat_s`, dengan timeout per percobaan. Lewat itu dianggap `LeaseLost` dan langkah dibatalkan.
  - Galat tak terduga: di-log `task_engine_failed` (task_id, step, tipe galat), lease dilepas best-effort, galat dilempar ulang tanpa menulis status (spec #43, R-T3c).
  - Status berubah dari luar (di dalam atau di antara langkah) → lease dilepas tanpa transisi.
- **`app/workflow/checkpoint.py`:** helper `jsonb_set` per kunci; checkpoint tidak pernah ditimpa utuh.
- **Sweep dispatch yatim** (`app/workflow/dispatch.py`, beat `dispatch-sweep` 30 dtk, `expires` 25):
  - kandidat `draft|queued` dengan `dispatch.at` ada, lease mati, dan `dispatch.at` lebih tua dari 60 dtk; paling tua dulu, paling banyak 100 per sweep;
  - per kandidat `FOR UPDATE SKIP LOCKED` dan cek ulang, lalu `dispatch.at`/`count` dimajukan, commit, enqueue;
  - enqueue yang gagal membuat job melempar `DispatchIncomplete` (setara `RecoveryIncomplete`).
- **Worker:**
  - `run_task(task_id)`: id tidak sah di-log lalu job kembali tanpa raise; `AT_CAPACITY`/`BUSY` → `task_claim_deferred` tanpa retry Celery; `NOT_FOUND` → `task_not_found`; setiap galat (termasuk saat claim dan setup) di-log `run_task_failed` (task_id, tipe galat) lalu dilempar sebagai `RunTaskFailed(tipe) from None`, sehingga baris kegagalan Celery tidak membawa teks galat.
  - `worker_id()` per proses dan aman terhadap fork (`host:pid:token`, ≤ 120).
  - `broker_transport_options` `visibility_timeout` 7200.
  - `build_orchestrator` (`app/services/orchestrator.py`) dengan registry langkah kosong di produksi. Gerbang 503 `workflow_engine_unavailable` tetap tertutup sampai 3.2d.
- **Dokumen:**
  - ARCHITECTURE §5.3 (N12): claim, kapasitas, sweep dispatch, heartbeat, nama log.
  - AGENT_CATALOG §9 (N11).
  - API §5: catatan WP-3.2c1, kode error `planning_interrupted`/`step_unavailable`, event `task.step_*`.
  - DATA_MODEL: kunci `checkpoint`, `error_code`.
  - SECURITY_MODEL §13: LOW-3 ditinjau ulang.
  - TEST_STRATEGY, GLOSSARY ("Sweep dispatch").
  - Spec §14.5 dan konflik N19.

**Bukti (lokal, PostgreSQL 16 + Redis):**

```text
$ p32-pytest.sh -q -rw                  # suite backend penuh @ 7a7e134 (head kode final; commit sesudahnya hanya dokumen)
5756 passed in 579.00s                  (tanpa warning; test_git_adapter flaky tidak gagal)
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 363 files already formatted · 0 errors, 0 warnings · Contracts: 10 kept, 0 broken
```

AG-13 PoC (scratchpad `ag13poc-3.2c1`):
- Loop dispatch ulang berbatas. Langkah yang tidak pernah bertransisi atau selalu melempar galat dijalankan tepat 3 kali, lalu menjadi `failed planning_interrupted`. Task `running` tanpa lease menjadi `interrupted` lewat recovery.
- Koneksi DB "black hole" di tengah statement: heartbeat membatalkan langkah tepat di tenggat.
- Pesan broker palsu tidak bisa memilih project, approve, melewati kapasitas, atau menjalankan task yang sudah selesai. Id tidak sah tidak menjadi poison.
- Tidak ada kebocoran koneksi broker selama 40 sweep.

**Keputusan Lead selama eksekusi (ruling, dari ledger SDD; daftar lengkap di laporan akhir sesi):**
- **R-P1/R-P2:** `fail_task` meredaksi sendiri; test `enqueue_task` di `tests/unit/test_job_queue.py`.
- **R-T2a:** `worker_id()` aman terhadap fork.
- **R-T3a–R-T3q:** tanpa port `clock`; aktor `system:engine`; exception langkah dilempar ulang tanpa status; `pipeline_exhausted`; `planning_attempts` membuat objek `dispatch`; hasil `transition` mencatat langkah; heartbeat berbatas (R-T3h diubah sesudah review); reset putaran checkpoint milik penulis edge masuk ulang (R-T3k); enam Minor dinaikkan ke putaran perbaikan.
- **R-T4a–R-T4c:** kandidat wajib punya `dispatch.at`; urutan tertua dan batas 100; invarian `dispatch.at` didokumentasikan, tidak dijaga di kode.
- **R-T5a–R-T5c:** id tidak sah tidak di-raise; belum ada batas durasi job (3.2c2); `visibility_timeout` digabung, bukan diganti.
- **R-T6a–R-T6c:** Task 6 tanpa suite; dua Minor dokumen dinaikkan.
- **R-F1:** baris `enforce_budget` di AGENT_CATALOG bukan scope creep (N11).
- **R-F2:** konflik antrean N19, keputusan sementara antrean sendiri untuk `run_task` (butuh PO).
- **R-F3:** `DispatchIncomplete`.
- **R-F4:** fix wave ikut menutup AG-13 L2 dan L7.
- **R-F5:** putaran mikro untuk regresi diagnosis dari fix wave (`run_task_failed`); duplikat log untuk crash langkah diterima.

**Ditunda (bukan blocker):**
- savepoint `_finish` berlebih; `StepContext.checkpoint` dict yang bisa diubah; kombinasi `StepResult` hanya dijaga `assert`;
- tidak ada guard `0 < heartbeat_s < lease` (tidak terjangkau, nilainya konstanta);
- test hang macet di `__aenter__`, bukan renewal sungguhan (PoC black-hole AG-13 membuktikan jalur nyata);
- hasil langkah yang sukses dibuang tanpa log bila heartbeat menang (silent M3);
- `pipeline_exhausted` berujung pesan `planning_interrupted` yang menyesatkan (silent M4);
- log `task_redispatch_failed` tanpa fase (mark/enqueue) (silent M5);
- `CeleryJobQueue` per sweep tidak ditutup (AG-13: tidak ada kebocoran dalam 40 sweep);
- test job deferred memakai engine palsu; merge `visibility_timeout` belum terbukti dengan opsi yang sudah ada; test id tidak sah hanya untuk string panjang;
- helper lepas-lease + commit yang berulang di engine; status masih string mentah (smell Standards);
- test fork `worker_id` memakai `filterwarnings`; lebih baik fork di dalam subprocess baru yang single-thread;
- `DispatchIncomplete` turunan `Exception`, sedangkan `RunRecoveryIncomplete` turunan `RuntimeError`.

**Syarat yang dibawa:**
- **3.2c2 (syarat masuk dan syarat sign-off AG-13):**
  - **N19 / AG-13 L4:** pisahkan antrean `run_task` (keputusan sementara R-F2), pasang `TASK_MAX_DURATION_MINUTES` di sekitar `engine.run` (R-T5b), dan batasi batch sweep dengan kapasitas yang tersisa.
  - **AG-13 L3:** margin heartbeat nol pada kasus terburuk. Batasi tiap percobaan dengan `min(beat, last_ok + lease − SAFETY − now)`, beri lease guard di `StepContext` untuk tulisan langkah, dan jadikan PoC black-hole test regresi.
  - **AG-13 L6:** lease owner per delivery, atau pool `prefork` dipin dengan test.
  - **AG-13 I7:** token start `RunStore.start` (SECURITY_MODEL §13), karena delivery ganda kini normal.
  - Transaksi engine dibatasi `bound_transaction` (lock/statement timeout).
  - Allowlist target transisi per pipeline (AG-13 I2).
  - Log di `workflow/recovery.py:113` dan `worker/celery_app.py:112` masih `exc_info=True`; jadikan hanya tipe galat saat disentuh (AG-13 delta INFO-1).
- **3.2d:**
  - Pembuat task menulis `checkpoint.dispatch.at` dari `clock_timestamp()` di transaksi pembuatan (R-T4c), lalu enqueue sesudah commit. Draft tanpa `dispatch.at` tidak pernah disapu (silent M9).
  - Jawaban klarifikasi me-reset `completed_steps`/`planning_attempts` (R-T3k); reset hanya di edge manusia (LOW-3 b).
  - Opsi marker/reservasi LOW-3 (spec 3.1f2b §6.3 A) diputuskan sebelum langkah LLM pertama terdaftar (AG-13 L1 d).
  - Claim menolak task milik project yang tidak `active` (AG-13 L5).
  - Keadilan antrean: task baru langsung di-enqueue, task lama menunggu grace (AG-13 I5).
  - Validasi `error_code` saat `StepResult.fail` dibuat, supaya kode yang salah tertangkap di test langkah, bukan menjadi `RunTaskFailed` (AG-13 delta INFO-2).
- **3.2e:** selama pipeline `running` hanya berisi `implement`, task `interrupted` yang di-queue ulang langsung `pipeline_exhausted`. Langkah sesudah `implement` mengakhiri perilaku ini.
- **3.2f:** resume mempertahankan `completed_steps`; retry `failed → draft` me-reset langkah planning dan `planning_attempts` (R-T3k); putuskan apakah langkah yang selesai saat pause dicatat (R-T3g).
- **3.2g:** approval `→ draft` menentukan reset-nya sendiri (R-T3k).
- **Syarat 3.2a/3.2b/3.1f2b dan spec induk §9** tetap berlaku.

**Sesudah PR #39 (fakta, 21 Nov 2026) [Pasti]:**
- PR #39 (WP-3.2c1) mencapai 8/9 job CI di 02b7e80. security-scan merah karena CVE upstream di image caddy (Go stdlib 1.26.10 → 1.26.11) dan web (nginx 1.30.6 → 1.30.7). Kedua image itu tidak disentuh PR ini.
- PO menandai PR #39 ready, lalu me-merge-nya pada 21 Nov 2026 23:03 UTC (a82006c).
- **Utang terbuka:** security-scan `main` merah sampai base image caddy dan web dinaikkan. `nginxinc/nginx-unprivileged` belum menerbitkan 1.30.7 per 21 Nov, padahal image resmi `nginx:1.30.7-alpine` sudah ada. Keputusan base image web menunggu PO.

### WP-3.2c2a (🔒 integritas RunStore) — token start per run, satu penutup baris `agent_runs`, registry di worker, tarif seragam (sub-WP keempat WP-3.2; §9 baris 3/12/16; AG-13 3.2c1 I7; AG-13 3.1f2b1 delta-2 LOW-1)

**Dokumen kerja:**
- Spec induk §16: pemecahan 3.2c2 menjadi a/b/c, konflik N20–N37, Keputusan Lead #47–#72, rancangan rinci §16.3, dan builder check §16.3a.
- Plan `docs/superpowers/plans/2026-11-21-wp-3.2c2a-runstore-integrity.md` (5 task).

**Cara dikerjakan:** subagent-driven-development, dengan implementer dan review per task. Kelima task lolos tanpa putaran perbaikan. Review akhir datang dari lima kursi:
- kk-backend-reviewer: APPROVE;
- kk-silent-failure-hunter: approve with conditions (1 Medium);
- AG-13: **SIGNED OFF 🔒** dengan syarat;
- `/code-review` Standards dan Spec.

Sesudahnya ada satu fix wave (FW1–FW8), re-review terlingkup (semua ADDRESSED, tanpa kerusakan baru), dan delta AG-13 (**SIGNED OFF (delta)**).

Delta AG-13 dijalankan di DB terpisah `kodekantor_test_32b`, karena review akhir sebelumnya memakai satu DB bersama dan menghasilkan galat palsu. Hasilnya:
- MEDIUM-1 (14 idiom guard) CLOSED: PoC `test_poc_guard_bypass.py` kini 14 failed, artinya semua idiom tertangkap.
- LOW-1 (token None) CLOSED: PoC pengambilalihan dibalik.
- FW1, FW2, dan FW7 CLOSED.
- Test: 154 passed (guard, token, writer, smoke, tarif) dan 46 passed (recovery).
- gitleaks/semgrep tidak terpasang di container ini, jadi tidak dijalankan. Scanner dijalankan CI sebelum merge.

**Yang dibangun:**
- **Token start** (`agent_runs.start_token`, migrasi 0013):
  - `_Run.start_token` dibuat sekali per run, dan `RunStart.start_token` wajib.
  - `AgentRunWriter.start(retry=True)` memeriksa identitas lebih dulu (task, agent, token; token None di sisi mana pun ditolak), baru status.
  - `RunStore.fail(..., start_token)` hanya mengakhiri baris dengan tokennya sendiri, dengan `start_token IS NOT NULL` di WHERE.
  - Token tidak pernah keluar dari DB.
  - Hasilnya, jendela retry `start` dan pintu `fail` tertutup.
- **Satu penutup baris** `app/services/agent_run_rows.py::close_run_row`:
  - dipakai `finish`, `fail`, dan recovery;
  - ditulis sesudah test karakterisasi kolom per kolom, tanpa perubahan perilaku kecuali clamp `INT4_MAX` yang kini seragam.
  - Guard AST penulis `agent_runs` dikeraskan: kini menangkap 14 idiom jalan pintas (alias, `__table__`, query/bulk, tulisan atribut ORM, SQL mentah dengan schema atau kutip, string rakitan). Guard pemanggil `close_run_row` juga ada.
  - `fail` yang tidak menutup baris apa pun mencatat log `agent_run_not_marked`, berisi id saja.
- **Registry di worker** (`app/worker/registry.py`): `RegistryStep` memuatnya sekali saat start. Registry rusak membuat worker tidak start, dan log hanya mencatat tipe galat dan jumlah masalah.
- **Tarif seragam:**
  - `SmokeEnv.pricing` diinjeksi; job memakai `worker_pricing()`, sedangkan CLI memuat tabel sekali.
  - Tabel yang belum dimuat, atau file non-UTF-8, menjadi check `pricing_verified` gagal dengan laporan tercatat, dan lock dilepas.
  - Test kebijakan compose: satu image backend; tanpa `PRICING_PATH`/`AGENT_REGISTRY_PATH`; tanpa volume, tmpfs, atau `working_dir` yang menimpa `/app`.
- **Log hanya tipe galat** di `task_recovery_failed` dan `startup_recovery_failed`.
- **Isolasi test:** fixture conftest memulihkan app Celery aktif. Sebelumnya enam test gagal bila urutan file dibalik.
- **Dokumen:**
  - SECURITY_MODEL §13 (jendela retry ditutup);
  - DATA_MODEL (`start_token` adalah nonce korelasi, bukan kredensial; penulis `agent_runs`);
  - ARCHITECTURE §5.3/§6.1, CONFIGURATION, DEPLOYMENT, TEST_STRATEGY.

**Bukti (lokal, PostgreSQL 16 + Redis):**

```text
$ p32-pytest.sh -q -rw            # suite backend penuh @ 8b4a1c7 (head kode final)
5810 passed in 580.33s            (tanpa warning)
$ p32-pytest.sh -q tests/unit/test_celery_app.py tests/integration/test_worker_engine_jobs.py tests/integration/test_recovery.py
86 passed                         (sebelum fixture: 6 failed)
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 0 errors · Contracts: 10 kept, 0 broken
$ python3 -m unittest discover -s infra/tests
Ran 114 tests … OK (skipped=1)
```

AG-13 PoC (scratchpad `ag13poc-3.2c2a`):
- Probe jendela retry lama direproduksi di dfed5cb (baris B diakhiri A), lalu tertutup.
- 20 ronde balapan retry dan start pertama: selalu tepat satu pemenang, dan yang kalah mendapat `AgentRunIdConflict`.
- Mutan "`fail` tanpa token" tertangkap 3/3.
- Token tidak muncul di stdout/stderr, `task_events`, `audit_events`, atau traceback.
- Empat file registry jahat membuat worker keluar dengan rc=1 tanpa canary di output, dan tag YAML tidak dieksekusi.

**Keputusan Lead selama eksekusi (ruling, dari ledger SDD):**
- **R-A1:** sentinel `UNWRITTEN` mempertahankan JSON null milik `finish` vs SQL NULL milik `fail`/recovery.
- **R-A2:** sebagian digantikan R-F7.
- **R-A3:** docstring pra-token diperbaiki di Task 5.
- **R-F6:** guard dikeraskan sekarang, tanpa backstop mapper event (fixture ORM menyisipkan baris).
- **R-F7:** `RowOwner.start_token` wajib; `start` menolak token None.
- **R-F8:** nama `start_token` dipertahankan, dengan penjelasan di DATA_MODEL.
- **R-F9:** aturan compose diperluas; path tarif bawaan tetap relatif.

**Ditunda (bukan blocker):**
- guard belum melihat `session.delete(loaded_row)` (LOW), baris yang dioper ke helper di modul yang tidak mengimpor `AgentRun`, dan string yang dirakit saat runtime. Semuanya terdokumentasi di docstring guard;
- guard pemanggil mengimpor helper privat dari modul test guard penulis;
- `_closable_runs` masih memilih `agent_id` yang tidak terpakai;
- smell Standards: `close_run_row` punya 12 parameter dengan flag `with_duration`; identitas run dikodekan dua kali (tuple `start` dan `RowOwner`); `registry.py` dan `pricing.py` berbentuk serupa (disengaja);
- diagnosabilitas log yang hanya tipe galat (silent L4) dan `IndexError` pada `PricingError` kosong (L5, tidak terjangkau);
- `pricing_version` masih string yang dideklarasikan, bukan hash isi (sudah ada sebelumnya).

**Syarat yang dibawa:**
- **3.2c2c (syarat sign-off AG-13):**
  - INFO-2: `read_run_outcome` membaca id, task, dan agent tanpa token, jadi perlu diverifikasi bahwa `agent_run_id` baru per `run()`, atau token ditambahkan ke pembacaan;
  - INFO-1: `finish` sebaiknya juga lewat `RowOwner` dengan token (pertahanan berlapis);
  - test end-to-end positif retry ack hilang dengan token sama, sebagai bagian test `ScriptedProvider`;
  - guard ditambah `session.delete`/`merge` atas baris yang dimuat, bila guard disentuh lagi.
- **3.2c2c (invarian #11):** registry worker diinjeksi dari `app.worker`; agent baru gagal FK bila worker start sebelum api menyinkronkan `agent_profiles`.
- **PR ini:** situs `exc_info` di luar cakupan disebut di PR: gateway, approval handlers, project delete/imports, `projects.py:432`, `core/errors.py:153`, workspace API, dan repo index.
- **Sebelum 3.2c2c merge (syarat delta AG-13):** guard menangkap `session.delete`/`merge` atas baris yang dimuat, dan SQL mentah dengan spasi atau komentar di sekitar titik (`public . agent_runs`, `/* c */`). Bila murah, tambah `TRUNCATE`/`MERGE INTO`/`COPY`. Celah yang tidak dapat diputuskan secara statis (alias `__table__` lewat variabel, `__dict__`, helper di modul yang tidak mengimpor `AgentRun`, SQL rakitan runtime) dicatat sebagai batas; penjaganya review kode ditambah pemeriksaan owner dan token di SQL.
- **Compose (delta AG-13, LOW):** aturan volume diperluas ke target `/app` dan `/app/app`, karena volume di sana menutupi tarif dan registry bawaan image.
- **INFO (delta AG-13):** INSERT pertama dengan token None tidak ditolak; baris seperti itu hanya dapat ditutup recovery. Pertimbangkan migrasi NOT NULL sesudah baris lama habis.
- **Syarat 3.2c1 untuk 3.2c2b** tetap: N19/N25 antrean (butuh PO), durasi job, L3, L6, `bound_transaction`, dan allowlist I2.

**Sesudah PR #40 (fakta, 22 Nov 2026) [Pasti]:**
- PR #40 (WP-3.2c2a) mencapai 8/9 job CI. security-scan merah karena CVE di image upstream (web nginx/libxml2, postgres libxml2), yang tidak disentuh PR ini.
- PO me-merge PR #40 pada 22 Nov 2026 06:31 UTC (ca80a39).
- **Utang terbuka:** security-scan `main` masih merah, dan keputusan base image web masih menunggu PO.

### WP-3.2c2b1 (🔒 pengerasan engine) — kontrak hasil langkah, owner lease per delivery, transaksi berbatas, margin heartbeat dan lease guard, batas durasi per delivery dengan batas pembersihan, dispatch sesuai kapasitas, celah guard `agent_runs` (sub-WP kelima WP-3.2; AG-13 3.2c1 L3/L4-batch/L6/I2, delta INFO-2)

**Dokumen kerja:**
- Spec induk:
  - §16.4: pemecahan 3.2c2b, konflik N38–N49, Keputusan Lead #73–#81;
  - §16.5: rancangan rinci;
  - §16.5a: builder check, jawaban 1–12;
  - §16.5b: ruling eksekusi R-B1–R-B6 dan tiga konflik internal spec.
- Plan `docs/superpowers/plans/2026-11-22-wp-3.2c2b1-engine-hardening.md` (8 task).

**Cara dikerjakan:** subagent-driven-development, dengan implementer dan review per task.
- **Review per task:** kedelapan task di-Approve, dan temuan minor ditutup controller dengan commit lanjutan.
- **Kerja paralel:**
  - Task 7, yang hanya menyentuh test, dikerjakan di worktree terpisah lalu di-cherry-pick.
  - Task 6 berjalan bersamaan dengan review Task 5. Akibatnya c7565b4 ter-commit saat `test_engine` masih punya 1 kegagalan dan 1 galat pyright: kwarg `max_active` yang baru diwajibkan belum dipakai di satu pemanggil. Diperbaiki di 25f1381; pelajarannya ada di ledger.
- **Review akhir lima kursi:**
  - kk-backend-reviewer: **APPROVE**, 5 Minor.
  - kk-silent-failure-hunter: pass with follow-ups, 3 Medium dan 8 Low.
  - AG-13: **SIGNED OFF WITH CONDITIONS 🔒**. Syarat C1 adalah batas waktu pembersihan sesudah cancel karena batas durasi; C2 diverifikasi di 3.2c2c.
  - `/code-review` Standards: 1 pelanggaran keras, yaitu literal mirip secret di test.
  - `/code-review` Spec: tidak ada requirement yang hilang atau salah; ada 3 konflik internal spec.
- **Perbaikan dan putaran berikutnya:**
  - Satu fix wave dikerjakan dua fixer paralel di file yang terpisah: E1–E7 (engine) dan L1–L4 (lease, dispatch, guard).
  - Re-review terlingkup: **APPROVE**, semua temuan ADDRESSED.
  - Delta AG-13: **SIGNED OFF WITH CONDITIONS (delta)**, C1 TERPENUHI.
  - Gelombang kecil terakhir menutup INFO-D4/D5/D6.

**Yang dibangun:**
- **Kontrak hasil langkah** (`workflow/engine.py`):
  - `StepResult.interrupt(reason)` dan exception publik `StepAbandoned(reason)`.
  - `ALLOWED_STEP_TARGETS`: `draft` → `planned`/`needs_clarification`; `running` → `interrupted`. Pelanggaran membuat task `failed` `step_result_invalid` di savepoint `_finish`, tanpa raise.
  - `check_error_code` (`states.py`) dijalankan saat hasil dibuat.
  - `StepResult` menolak `kind` yang tidak dikenal, menolak `transition` tanpa `to`, dan mengubah `to` menjadi `TaskStatus`.
  - Nilai yang bukan `StepResult` dibaca sebagai `foreign:<tipe>`, lalu menjadi `step_result_invalid`.
- **Owner per delivery:** `delivery_owner()` = `worker_id():token_hex(4)`. Panjangnya ≤ `LEASE_OWNER_LENGTH` (120) berapa pun panjang hostname. Nilainya dibuat sekali per `execute_task`. Test L6 di tingkat engine: delivery kedua dalam satu proses memagari delivery pertama.
- **Transaksi berbatas:**
  - Ketujuh jenis transaksi engine lewat `_transaction()`, yaitu `asyncio.timeout(ENGINE_WRITE_TIMEOUT_S=15)` ditambah `bound_transaction` sebagai statement pertama.
  - `UPDATE` claim di savepoint. Lock timeout (sqlstate `55P03` saja) → `BUSY`.
  - PoC black hole asyncpg asli sebelum `_finish` menjadi test regresi.
- **Heartbeat:**
  - H = last_ok + lease − `lease_safety_s` (`LEASE_SAFETY_SECONDS=10`), di jam loop.
  - Tiap percobaan dibatasi `timeout_at(min(attempt+beat, H, attempt+15))`, dan engine menyerah secara deterministik.
  - Log menyerah memuat penyebab terakhir, atau `reason=lease_margin_spent`.
  - Invarian diperiksa saat engine dibuat.
  - `LeaseGuard(task_id, owner)` dengan `hold(db)` adalah field kelima `StepContext`, dengan empat aturan.
- **Batas delivery:**
  - `TASK_DELIVERY_MAX_MINUTES`: bawaan 60, maksimum 110. `create_celery` menolak nilai di atasnya dengan `ConfigError` tanpa menyebut nilainya.
  - Status jujur: `running` → `interrupted duration_exceeded`, `draft` → `failed duration_exceeded`. Tenggat dicek sebelum dan sesudah `_start`.
  - Cancel hanya sekali, dan heartbeat tetap hidup selama langkah membersihkan diri.
  - **Batas pembersihan (C1):** `STEP_CLEANUP_GRACE_S` = 300. Sesudahnya hanya heartbeat yang dibatalkan, lease kedaluwarsa, recovery mengambil task, dan engine tidak menulis apa pun.
  - Log: `task_delivery_limit`, `step_cleanup_overrun`, `step_cleanup_waiting` (sesudah 1 dtk), dan `step_result_dropped`.
- **Dispatch sesuai kapasitas:** kapasitas = `max_active` − lease hidup − in flight, dihitung dalam satu statement yang hanya membaca baris hidup atau menunggu.
  - Kapasitas 0: tanpa query kandidat. Bila ada task yatim, dicatat `task_dispatch_no_capacity` (warning). Bila kapasitas terpotong, `task_dispatch_capped`.
  - `max_active` adalah kwarg wajib. `DispatchResult` tidak berubah.
- **Guard penulis `agent_runs`** (test):
  - SQL dinormalkan dengan lexer yang sadar literal: standar, E-string, dollar-quote, `U&`.
  - Menangkap TRUNCATE/MERGE/COPY FROM, `delete`/`merge` atas baris yang dimuat, alias model, kelas DML, `local_table`/`persist_selectable`/`metadata.tables`, `' '.join`, dan `set_attribute`.
- **Dokumen:**
  - API §5: kode `step_result_invalid`, `duration_exceeded`, `step_unavailable`; `step_finished interrupted`; `StepAbandoned`; kelas N34.
  - DATA_MODEL `error_code`.
  - ARCHITECTURE §5.3, termasuk perbaikan teks `visibility_timeout` dan owner lease.
  - SECURITY_MODEL §13, CONFIGURATION, `.env.example`, compose (satu baris env), TEST_STRATEGY §2.5, GLOSSARY, spec induk #8.

**Bukti (lokal, PostgreSQL 16 + Redis):**

```text
$ p32-pytest.sh -q -rw            # suite backend penuh @ bc7aab2 (sesudah fix wave)
5908 passed in 611.53s            (tanpa warning)
$ p32-pytest.sh -q -rw            # suite backend penuh @ fea61ce (head kode final)
5910 passed in 583.42s            (tanpa warning)
$ p32-pytest.sh -q tests/integration/test_engine.py   # 4× sesudah fea61ce
86 passed (×4)
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 370 files already formatted · 0 errors · Contracts: 10 kept, 0 broken
$ python3 -m unittest discover -s infra/tests
Ran 114 tests … OK
```

**Hasil PoC AG-13** (scratchpad `ag13poc-3.2c2b1`, `ag13poc-3.2c2b1-delta`):
- **Black hole sebelum `_finish`** (`ENGINE_WRITE_TIMEOUT_S=2`): `run()` berakhir dengan `TimeoutError` 6,01 dtk sesudah freeze, dengan maupun tanpa pre-ping.
- **Heartbeat black hole** (lease 6, beat 1, safety 3,5): sisa lease saat langkah dibatalkan +1,99 dtk, syaratnya ≥ 1,0.
- **Langkah macet di pembersihan:**
  - Sebelum C1: slot terpakai dan recovery tidak bisa masuk.
  - Sesudah C1: lease kedaluwarsa ±2,3 dtk sesudah grace, recovery mengambil task, A tidak menulis apa pun, dan langkah dibatalkan sekali.
- **Renewal yang sedang berjalan saat overrun** memperpanjang lease paling lama sampai overrun + lease. Ini masih di dalam margin.
- **Guard:** 10 idiom PoC kini tertangkap. 6 idiom yang tercatat "belum" memang masih lolos, ditambah 4 idiom alias tabel (INFO-D5) yang kini tercatat.
- **Scanner:**
  - pip-audit (dependensi tidak berubah): No known vulnerabilities.
  - `npm audit --omit=dev`: 0 vulnerabilities.
  - semgrep offline (595 rules): tidak ada temuan keamanan baru.
  - gitleaks dan trivy tidak terpasang di container. Gantinya grep pola secret atas baris tambahan, hasilnya 0. CI menjalankan kedua scanner itu.

**Keputusan Lead selama eksekusi:** R-B1–R-B6 di spec induk §16.5b.
- **R-B2:** C1 dikerjakan di WP ini, tidak dibawa.
- **R-B3:** parameter black hole mengikuti §16.5a #1.
- **R-B4:** `DispatchResult` tetap. Bukti kapasitas ditulis di log.
- **R-B5:** `token_hex(4)`.
- **R-B6:** lock timeout dikenali dari sqlstate saja.

**Konflik internal spec** (kode mengikuti §16.5a; dilaporkan di #72):
- #74 "tidak lebih kecil" vs maksimum 110 menit.
- #77 vs §16.5a #5.
- "keenam" transaksi vs tujuh.

**Ditunda (bukan blocker):**
- **Smell Standards:**
  - `worker_id` vs owner: satu konsep dengan dua nama (Ports, `claim_lease`).
  - `_stop_before_step` mirip bentuk `_finish`.
  - Daftar `kind` ditulis berulang.
  - Data clump timing (`heartbeat_s`/`lease_safety_s`/`delivery_limit_s`/`cleanup_grace_s`).
  - `engine.py` berubah karena empat alasan.
  - `type: ignore` berulang untuk fixture `make_task`.
- **Dari silent-failure:**
  - L4: nama langkah di log bila `_start` gagal.
  - L5: heartbeat menganggap semua galat sementara.
  - L6: `StepAbandoned` meninggalkan `step_started` tanpa `step_finished` (terdokumentasi).
  - L8: timeout `_claim` dicatat oleh `run_task_failed`.
- **Backend M3:** claim tanpa log `task_engine_failed`.
- **Test bergantung waktu:** black hole dengan margin ±1 dtk; overrun dengan ±0,7 dtk.
- **Re-review LOW:** `kind` StepResult yang rusak masih di-echo di log (hanya nilai).

**Syarat yang dibawa:**
- **3.2c2c (syarat AG-13 C2, diperluas delta):**
  - `build_agent_runtime` memakai owner delivery yang sama.
  - Adapter `AgentStep` meneruskan `CancelledError`.
  - `LeaseGuard` langkah dicabut saat overrun, dibuktikan dengan test (delta LOW-D1).
- **Sebelum 3.2c2c/3.2d mendaftarkan langkah:**
  - INFO-1: guard statis untuk impor `transition`/`fail_task`.
  - LOW-D2: cancel dari luar sesudah overrun ditahan sampai langkah selesai.
  - LOW-D3: `idle_in_transaction_session_timeout` di `bound_transaction`, dengan test black hole.
- **WP cancel:** INFO-2, engine membaca `cancel_requested`.
- **Syarat 3.2c2a untuk 3.2c2c tetap berlaku:**
  - INFO-2 `read_run_outcome`;
  - INFO-1 `finish` lewat `RowOwner`;
  - test e2e ack hilang;
  - invarian #11;
  - planning `provider_not_ready` → `fail`.
- **3.2c2b2:** N25/N19 topologi antrean, yaitu sisi antrean L4 (butuh PO). Juga aturan volume `/app` dan N38/N44/N45/N46/N48.

**Sesudah PR #41 (fakta, 22 Nov 2026) [Pasti]:**
- PR #41 (WP-3.2c2b1) mencapai 8/9 job CI di 436433b. Job `security-scan` merah karena CVE di image upstream: web nginx 1.30.6/libxml2 dan postgres libxml2. Workflow `security` di base `main` ca80a39 juga merah karena temuan yang sama, dan penjelasannya sudah dikomentari di PR.
- PO menandai PR #41 ready, lalu me-merge-nya pada 22 Nov 2026 ±11:05 UTC (8b36d82).

### WP-3.2c2c1 (🔒 pagar engine sebelum pemanggil pertama) — `StepContext.pipeline`, pencabutan owner lease, cancel luar ditahan, batas transaksi menganggur, guard statis penulis status, `finish` terikat token (sub-WP keenam WP-3.2; AG-13 3.2c2b1 delta LOW-D1/LOW-D2/LOW-D3/INFO-1; AG-13 3.2c2a INFO-1; dasar N53)

**Dokumen kerja:**
- Spec induk §16.6:
  - pemecahan 3.2c2c menjadi c1 dan c2;
  - konflik N50–N63 dan Keputusan Lead #82–#99, dengan c1 mencakup #83–#88;
  - rancangan rinci §16.6.3;
  - builder check §16.6.4, termasuk ruling R-C1: cancel luar ikut mencabut owner.
- Plan `docs/superpowers/plans/2026-11-22-wp-3.2c2c1-engine-fences.md` (6 task).
- Discovery dan builder check ada di scratchpad (`discovery-3.2c2c.md`, `builder-check-3.2c2c1.md`).

**Cara dikerjakan:**
- Subagent-driven-development, dengan implementer dan review per task. Keenam task di-Approve. Minor dari review ditutup controller, misalnya busy spin `_settle` di 0e6bb3d.
- Review akhir lima kursi:
  - kk-backend-reviewer: **APPROVE**;
  - kk-silent-failure-hunter: pass with fixes (M2, L4);
  - AG-13: **SIGNED OFF WITH CONDITIONS 🔒** (1 LOW, 4 INFO);
  - `/code-review` Standards: tanpa pelanggaran keras;
  - `/code-review` Spec: tanpa kekurangan kode.
- Fix wave dikerjakan dua fixer paralel di file terpisah (A: engine/lease/recovery; B: guard/runtime). Re-review terlingkup: **APPROVE**, semua temuan ADDRESSED. Lalu delta AG-13.

**Yang dibangun:**
- **`StepContext.pipeline`** (`draft`/`running`, #83): dasar adapter c2 memilih `fail` atau `interrupt`.
- **Pencabutan owner** (#84, R-C1):
  - `revoke_lease_owner` mengisi himpunan proses-lokal. `renew_lease` menolak owner yang dicabut sebelum SQL, dan `claim_lease` juga menolaknya (`HELD`, tanpa SQL).
  - Engine mencabut owner pada tiga kejadian: overrun pembersihan (sebelum `beat.cancel()`), heartbeat menyerah, dan cancel luar pertama selama langkah hidup.
  - Pencabutan ini menjangkau `LeaseGuard.hold`, `_locked`, heartbeat engine, dan `LeaseHeartbeat` runtime (N53).
  - Fixture autouse mengosongkan himpunan itu antar-test.
- **Cancel luar ditahan** (#85):
  - `_settle` menggantikan `gather`. Langkah dibatalkan sekali, cancel berikutnya ditahan sampai langkah selesai, lalu `CancelledError` dilempar.
  - Yang dibuang di-log: `step_error_dropped`, `lease_lost_dropped`, `step_result_dropped`.
  - Heartbeat yang tidak kunjung tertutup di-log sekali (`heartbeat_close_waiting`).
- **`idle_in_transaction_session_timeout` 30 dtk** (#86) sebagai GUC ketiga `bound_transaction`. Urutan 15 < 30 < 60 dijaga test. Batas BC-12 (transaksi aborted) tercatat.
- **Guard statis** (#87, fix wave AG-13 LOW; **sebagian**, lihat delta AG-13):
  - `transition`/`fail_task` hanya boleh dirujuk lima modul allowlist, termasuk lewat ekspor ulang, alias, getattr konstan/alias, `__getattribute__`, `getattr_static`, `match`, dan impor `*` relatif.
  - Penanda `status_writer` dicari sebagai kata utuh di setiap string. Juga dicek `UPDATE [ONLY] [schema.]tasks [AS a] SET` dan `table("tasks")`.
  - Batas runtime yang diterima tercatat di docstring.
- **`RunStore.finish` terikat** `task_id`/`agent_id`/`start_token` lewat `RowOwner` (#88), sama seperti `fail`. Pesan `AgentRunUnfinished` kini hanya menyatakan "not closed by this call".
- **Owner lease dikeluarkan** dari log dan teks `LeaseLost` (AG-13 INFO-3).
- **Dokumen:** SECURITY_MODEL §13, API §5, ARCHITECTURE §5.3, DATA_MODEL `agent_runs`, TEST_STRATEGY §2.6, GLOSSARY, spec induk.

**Bukti (lokal, PostgreSQL 16 + Redis):**

```text
$ p32-pytest.sh -q -rw            # suite backend penuh @ 80e0312 (head kode final; sesudahnya hanya dokumen)
5964 passed in 710.87s            (tanpa warning)
$ p32-pytest.sh -q -rw            # suite backend penuh @ da6357c (sebelum fix wave)
5954 passed in 662.85s
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 372 files already formatted · 0 errors · Contracts: 10 kept, 0 broken
```

AG-13 PoC (scratchpad `ag13poc-3.2c2c1`):
- **N53:** `LeaseHeartbeat` dan `_keep_alive` asli berhenti tanpa `UPDATE tasks` sesudah pencabutan, sedangkan kontrol tanpa pencabutan menghasilkan 60 perpanjangan dan lease tidak pernah lepas. Pada overrun dan cancel luar, lease lepas sekitar 2 dtk dan recovery mengambil task.
- **LOW-D2, jendela `notice`/`wait`/22 cancel:** langkah dibatalkan sekali, lease tidak dilepas selama langkah hidup, dan nol tulisan sesudah overrun.
- **LOW-D3, partisi:** dengan batas 2 dtk, recovery mengambil task pada 3,01 dtk. Kontrol `0` tetap terkunci.
- **Prefork:** 2 child × 500 delivery tanpa kebocoran owner.
- **Mutan M1–M6 mati.**
- **Scanner:**
  - pip-audit: bersih.
  - semgrep offline: tanpa temuan baru.
  - gitleaks/trivy tidak terpasang di container dan dijalankan CI.

**Delta AG-13 atas fix wave (`da6357c..80e0312`): SIGNED OFF WITH CONDITIONS (delta)** [Pasti]:
- INFO-1b (claim gate), INFO-2 (batas perpanjangan) dan INFO-3 (owner keluar dari log dan teks) **CLOSED**. Probe: owner yang dicabut mendapat `held` dengan `statements=[]`, owner baru `acquired`.
- LOW-D1/D2/D3 tanpa regresi: lapse 2,00/2,01/2,04 dtk; tulisan engine dan langkah sesudah overrun = 0; recovery pada 3,02 dtk dengan batas 2 dtk; N53 tanpa pencabutan menghasilkan 59 perpanjangan, dengan pencabutan 0.
- Guard LOW **SEBAGIAN**:
  - ejaan PoC kini tertangkap (penulis 9/10, penanda 5/5, SQL 6/7), dan serangan gabungan PoC tertangkap;
  - ejaan lain lolos lagi. Contohnya penanda `'kk.Status_Writer'` (PostgreSQL membaca nama GUC tanpa membedakan huruf) atau penanda yang dipecah di dalam kata; SQL dengan komentar atau spasi; MERGE/ON CONFLICT; bentuk alias `getattr` lain.
  - Gabungan `'kk.Status_Writer'` + `UPDATE public . tasks SET status` lolos semua scanner dan diterima trigger.
  - Celah ini dicatat di docstring guard dan di baris INFO-1 SECURITY_MODEL §13 sebagai "sebagian".
  - Guard penanda approval (3.1d) punya celah yang sama.

**Keputusan Lead selama eksekusi:**
- **R-C1 (BC-7):** cancel luar pertama mencabut owner.
- **BC-6:** fixture autouse.
- **Gelombang perbaikan:**
  - `claim_lease` dipagari, karena murah dan tanpa false positive (owner unik per delivery);
  - guard Fix 1–4 dikerjakan sekarang, tidak dibawa ke 3.2d;
  - teks `AgentRunUnfinished` dijujurkan, dengan atribusi lewat `read_run_outcome` di adapter c2.

**Ditunda (bukan blocker):**
- **Smell Standards:**
  - triple owner sebagai data clump (tipe port netral, pertimbangkan di c2);
  - validasi `pipeline` ditulis dua kali (dijaga test kesamaan);
  - `held` berupa int yang dipakai sebagai bool.
- **Silent-failure:** sisa di luar cakupan. Cancel luar yang jatuh di wait pertama (`held == 0`) membuang hasil langkah tanpa log sendiri (`task_engine_cancelled` tetap ada). Ditangani di jalur adapter c2.
- **BC-21:** `_projects.pop` pada `finish` asing.
- **Test berbasis waktu:** black hole ±13 dtk.

**Syarat yang dibawa ke 3.2c2c2:**
- **AG-13 C2:**
  - `build_agent_runtime` memakai owner delivery yang sama, dibuktikan test;
  - adapter meneruskan `CancelledError` (F11/N52) dan `LeaseLost` (N57 #5);
  - regresi N53 lewat `build_agent_runtime` di dalam langkah engine untuk overrun, give-up, dan cancel luar, plus kontrol tanpa pencabutan (templat `test_poc_n53_runtime_heartbeat.py`).
- **N60:** import-linter, yaitu paket langkah tidak mengimpor `project_tasks`/`tool_r3`/`recovery`, ditambah usul AG-13 bahwa paket langkah juga tidak mengimpor `app.workflow.states`/`app.workflow.lease` secara langsung.
- **Keputusan #89–#99 c2** dan syarat 3.2c2a yang tersisa:
  - test e2e ack hilang;
  - invarian #11 dan N56 (pemeriksaan `AgentProfile`);
  - planning `provider_not_ready` → `fail`;
  - RD-6.
- **3.2c2b2 (N25, butuh PO)** tetap menjadi syarat masuk 3.2d.

**Syarat sebelum 3.2d (delta AG-13 3.2c2c1):**
- Perkeras guard penulis status:
  - penanda tanpa beda huruf;
  - tripwire `set_config`/`SET [LOCAL] x`/`server_settings` di luar allowlist, dengan nama GUC konstan yang dikenal;
  - RAW_SQL toleran komentar dan spasi, alias berkutip, `*`, MERGE, ON CONFLICT;
  - bentuk alias `getattr` lain (`ImportFrom asname`, anotasi, walrus, tuple, `partial`).
- Perbaiki guard penanda approval pada pass yang sama, atau catat setiap celah sebagai batas yang diterima.
- N60 tidak memenuhi syarat ini, karena hanya melihat impor.
- Backstop DB (fungsi `SECURITY DEFINER`, cabut `UPDATE(status)` dari role worker) tetap backlog.
- → Dikerjakan di WP-3.2c2c2 (Task 8, gelombang B, perbaikan delta). Statusnya lihat § WP-3.2c2c2; backstop DB menjadi usul WP-3.2c2b3.

**Sesudah PR #42 (fakta, 23 Nov 2026) [Pasti]:**
- CI PR #42 (WP-3.2c2c1) di af4d5ce: 8/9 job hijau.
  - `sandbox-isolation` sempat gagal satu kali di `test_memory_limit`: hasilnya `('failed', 137, None)`, padahal seharusnya `OOM_KILLED`. Ini kelas race late-OOM yang sama dengan PR #23. Job itu lulus setelah satu kali re-run. PR ini tidak menyentuh kode sandbox.
  - `security-scan` merah karena CVE di image web/postgres upstream, sama seperti di `main`.
- PO menandai PR #42 ready, lalu me-merge-nya pada 23 Nov 2026 ±07:28 UTC (cd3b138).

### WP-3.2c2c2 (🔒 wiring runtime) — pemetaan hasil run, adapter `AgentStep`, perakitan runtime per delivery dengan owner lease delivery, drain sebelum `dispose`, kontrak import N60, e2e runtime asli, pengerasan guard (sub-WP ketujuh WP-3.2; Keputusan Lead #89–#99, ruling R-D1–R-D5; AG-13 3.2c2c1 C2 dan syarat guard sebelum 3.2d; RD-6)

**Dokumen kerja:**
- Spec induk §16.6.5 (rancangan rinci A–H) dan §16.6.6 (builder check BC-1–BC-30, ruling Lead R-D1–R-D5, catatan realisasi).
- Plan `docs/superpowers/plans/2026-11-23-wp-3.2c2c2-runtime-wiring.md` (9 task).
- Rancangan rinci dan builder check ada di scratchpad (`design-3.2c2c2.md`, `builder-check-3.2c2c2.md`).

**Cara dikerjakan:**
- Subagent-driven-development. Implementer per task, lalu review per task (spec + kualitas). Kesembilan task di-Approve. Temuan Important dari review per task ditutup controller dengan test merah lebih dulu:
  - T2: guard `succeeded` tanpa output dan propagasi galat `on_success` dipatok. Mutan "hapus guard" kini gagal di 2 test.
  - T3: `engine.dispose()` tetap jalan bila `redis.aclose()` melempar.
  - T5: assertion hitungan perpanjangan dijujurkan, karena engine dan runtime menulis statement yang sama. Bukti C2 adalah pasangan run yang berhasil dan kontrol `lease_lost`.
  - T6: test RD-6 diberi kontrol positif. Mutan "tidak ada stream" kini gagal.
  - T8: re-review menutup `SET` dengan nama terhitung, `join` dengan potongan tak terbaca, dan `--nama=` di `options` libpq.
- T7, T8, dan gelombang perbaikan B dikerjakan di worktree terpisah dengan DB sendiri, lalu di-cherry-pick.
- Review akhir lima kursi atas `cd3b138..b2dc812`:
  - kk-backend-reviewer: **APPROVE WITH CHANGES** (1 MEDIUM, 4 LOW);
  - kk-silent-failure-hunter: 0 CRITICAL/HIGH, 3 MEDIUM, 4 LOW;
  - AG-13: **SIGNED OFF WITH CONDITIONS 🔒** (1 LOW, 5 INFO);
  - `/code-review` Standards: tanpa pelanggaran keras;
  - `/code-review` Spec: tanpa requirement yang hilang.
- Gelombang perbaikan dikerjakan dua fixer paralel di file terpisah:
  - A: kode app (`3a2df93`, `1c3de03`, `46c3eca`, `369da63`);
  - B: guard (`0859777`, `78fc42d`).
  Re-review terlingkup A: **Approved**, A1–A7 ADDRESSED. Re-review B: **Approved**, keempat temuan ADDRESSED. Sisa dua LOW yang dibuat-buat: modul yang di-alias `asyncio`, dan konstruktor `x.Task(status=…)` (insert). Lalu delta AG-13.

**Yang dibangun:**
- **`app/workflow/run_outcomes.py`** (murni, T1):
  - `verdict_for_end`/`verdict_for_row` memetakan akhir run ke `StepResult` atau `StepAbandoned`;
  - himpunan tertutup `TASK_ERROR_CODES` (19) dan `ABANDON_REASONS` (8);
  - 13 kalimat tetap `FAIL_MESSAGES`;
  - kode provider di `draft` → `fail`, di `running` → `interrupt` (#8 final).
- **Adapter `app/services/agent_step.py`** (T2, R-D1/R-D3/R-D4/R-D5):
  - `AgentStep(agent_id, build_input, on_success)` dan `bind_agent_steps`;
  - urutan tangkap N57: `CancelledError`/`AgentRunIdConflict`/`LeaseLost` diteruskan, penolakan → `fail` dengan kalimat tetap, selain itu baca baris run lalu petakan;
  - `agent_run_id` baru per panggilan (N59);
  - pemeriksaan `AgentProfile` (N56);
  - `on_success` hanya bila `succeeded`, tanpa kode, dengan output, dan id run sama dengan yang diminta;
  - `validate_agent_steps` murni;
  - log hanya id, tipe galat, dan kosakata terbatas (`unrecognised` bila di luar).
- **Perakitan** (T3, #91, C2): `build_orchestrator` membangun runtime hanya bila ada `AgentStep`, dengan `worker_id` yang sama dengan `WorkflowPorts` (`delivery_owner()` per delivery). Registrasi divalidasi sebelum runtime dibangun. Registry dan tarif wajib dimuat sebelum koneksi atau claim.
- **Drain N54** (T3):
  - `RUNTIME_DRAIN_S = 3 * CLOSE_TIMEOUT_S` (15 dtk), hanya untuk task milik delivery;
  - task sisa yang gagal di-log menurut tipe (`delivery_task_failed`); yang tertinggal di-log dengan nama coroutine (`delivery_tasks_abandoned`);
  - tidak pernah melempar;
  - `dispose` tetap jalan.
- **Engine** (T4, R-D2): cancel luar di wait pertama me-log apa yang dibuang.
- **Kontrak import-linter: 12 kontrak** (N60 + larangan `states`/`lease` langsung untuk paket langkah). `app.services.orchestrator`/`agent_step` dilarang di proses api dan di himpunan terlarang `test_provider_secrets`.
- **`AGENT_STEPS` kosong di produksi** (N27). `RUNTIMES_AVAILABLE["workflow_engine"]` tetap `False`, jadi wiring belum aktif sampai 3.2d.
- **E2E runtime asli** (T5–T7):
  - `test_engine_runtime.py` (22): jalur bahagia, C2 dengan owner lain, dan setiap baris tabel #8 termasuk RD-6, S20, N33/N62 dan N56;
  - `test_engine_runtime_cancel.py` (13): cancel per pipeline, N34, ack hilang, N53 × 3 × {asli, kontrol}, N54 nyala/mati.
- **Pengerasan guard** (T8 + gelombang B):
  - `tests/static_scan.py` bersama;
  - penanda tanpa beda huruf;
  - tripwire GUC (`set_config`, `SET [LOCAL|SESSION]` di posisi mana pun, `server_settings`, opsi libpq, `DO $…$`, `UESCAPE`, `EXECUTE` SQL, DDL fungsi/prosedur, `ALTER TABLE`, `DISABLE/DROP TRIGGER`, `pg_settings`), dengan allowlist tepat `GUC_WRITERS`;
  - SQL status setelah normalisasi (komentar, spasi, kutip, `*`, MERGE, ON CONFLICT, potongan tak terbaca `{}`);
  - `Task` dikenali bagaimana pun diimpor;
  - `Table`/`tables['tasks']`;
  - pemindaian `.status =` lintas modul dengan allowlist tepat 6 modul;
  - bentuk alias `getattr`.
- **Dokumen:** API §5, DATA_MODEL `tasks.error_code`, ARCHITECTURE §6.1/§5.4, SECURITY_MODEL §13 (RD-6, C2, INFO-1, N62, LOW-3), TEST_STRATEGY §2.7, GLOSSARY, spec induk, #72.

**Bukti (lokal, PostgreSQL 16 + Redis):**

```text
$ p32-pytest.sh -q -rw            # suite backend penuh @ 23dc0b0 (sesudahnya: test guard unit, satu docstring jobs.py, dokumen)
6465 passed in 768.98s            (tanpa warning)
$ uv run pytest -q <lima file guard>   # @ HEAD
59 passed
$ p32-pytest.sh -q -rw            # suite backend penuh @ b2dc812 (sebelum gelombang perbaikan)
6438 passed in 747.81s            (tanpa warning)
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports
All checks passed! · 382 files already formatted · 0 errors · Contracts: 12 kept, 0 broken
```

- **C2/N53** (`test_engine_runtime_cancel.py`):
  - jalur asli: lease lepas 1,95–2,02 dtk sesudah pencabutan pertama, dengan 0 perpanjangan sesudahnya; recovery mengambil task, dan run `failed lease_lost`;
  - kontrol: 57–58 perpanjangan dalam 6 dtk;
  - mutan revoke no-op: ketiga kasus asli gagal.
- **Mutan owner AG-13** (`orchestrator.py`, `worker_id + "-mutant"`): 9 test gagal (spy, dua e2e jalur bahagia, N53).

**Review akhir AG-13 (@ b2dc812): SIGNED OFF WITH CONDITIONS 🔒** [Pasti]:
- C2 **MET**.
- N60 **MET** untuk WP ini. Mutan a/b/c BROKEN. Mutan d (`app/services/steps/__init__.py`) lolos, jadi paket itu harus eksplisit di 3.2d (INFO-1).
- Pengerasan guard **PARTIAL**:
  - PoC delta 3.2c2c1 tertutup penuh;
  - ejaan baru lolos (LOW-1): N1 `DO $$ EXECUTE …`, N3/N4/S5 `UESCAPE`, S1 `Task` lewat `app.workflow.engine`, S2–S4, S7, serta A1/A3 untuk approval. Ditutup gelombang B.
- INFO-2 (drain di ketaksamaan margin) dan INFO-3 (id run asing) ditutup gelombang A.
- INFO-4: approval `pending` tertinggal (N62), dibawa ke 3.2g.
- INFO-5: urutan tangkap di bawah pembungkusan aman, karena masuk ke cabang baca baris.

**Delta AG-13 atas gelombang perbaikan (`b2dc812..78fc42d`): SIGNED OFF WITH CONDITIONS 🔒 (3 LOW, 2 INFO)** [Pasti]:
- 14 ejaan PoC sebelumnya tertutup. INFO-2 dan INFO-3 **CLOSED**. C2, N53, dan N60 bertahan.
- **D3 (regresi gelombang B):** lubang `{}` yang membuka komentar (`'/*' + x + " UPDATE tasks SET status …"`) menyembunyikan SQL sesudahnya. Syarat C1: tutup sebelum PR ini merge. **Ditutup di 1e36f0f**: setiap node string dibaca sekali per baris, H1/H2/H6 RED lebih dulu. AG-13 memeriksa ulang di 1e36f0f: **C1 MET**. Dari 15 varian dekat, 13 tertangkap; dua sisanya (`'DO ' + BODY`, `f'DO {body}'`) ditutup di 1939864.
- **D1:** bentuk `DO` lain, built-in SPI (`query_to_xml`, `ts_stat`), dan DDL routine. AG-13 membuktikan dengan DB nyata bahwa bentuk itu menyetel penanda, termasuk approval `pending` → `approved` di modul yang tidak memicu satu scanner pun. Ejaan murah ditutup di 1e36f0f (G1–G8, G11, X1–X4). Kelas sisi SQL tetap terbuka: denylist statis tidak dapat menutupnya.
- **D2:** 16 ejaan tulisan ORM `status` yang tidak dibaca kedua scan (W1–W16). **Terbuka**, wajib sebelum merge 3.2d. Dicatat sebagai terbuka, bukan sebagai batas yang diterima.
- **D4:** `_drain` hanya mengambil task sisa yang masih hidup saat drain dimulai. Docstring sudah dipersempit; exception handler loop menyusul di 3.2d.
- **D5:** baris INFO-1 SECURITY_MODEL sebelumnya mengklaim berlebih. Sudah diperbaiki.

**Flake yang ditemukan dan akar masalahnya (systematic-debugging) [Pasti]:**
- Suite penuh sesudah gelombang perbaikan gagal sekali di `test_engine.py::test_the_step_is_cancelled_once_at_the_limit` dengan `InterfaceError: connection is closed`. Test itu lulus 0/25 gagal bila dijalankan sendirian.
- Akar masalah ada di SQLAlchemy 2.1.4: `_ConnectionRecord.invalidate()` baru mengosongkan `dbapi_connection` sesudah `__close(terminate=True)`. Fungsi `_close_connection` melempar ulang `CancelledError`, sehingga cancel yang jatuh saat koneksi heartbeat diputus meninggalkan koneksi tertutup di record pool.
- Produksi (`make_engine`) memakai `pool_pre_ping=True`, yang mengganti koneksi itu saat checkout. Fixture test bersama `engine` tidak memakainya.
- Reproduksi: `scratchpad/pooldebug/repro.py` (tanpa pre-ping gagal, dengan pre-ping pulih).
- Perbaikan (23dc0b0): fixture memakai `pool_pre_ping=True`. `tests/integration/test_db_pool.py` merah untuk fixture lama, hijau untuk `make_engine` dan fixture baru.
- Delta AG-13: perubahan ini infrastruktur test saja, tanpa dampak keamanan.

**Keputusan Lead selama eksekusi:**
- T8 dikerjakan di WP ini, tidak diangkat menjadi PR sendiri.
- LOW-1 AG-13 ditutup sekarang, padahal tenggatnya "sebelum merge 3.2d". Alasannya, S1 adalah pola impor yang dianjurkan R-D3 untuk langkah 3.2d.
- Status C2 di SECURITY_MODEL baru ditulis "ditutup" setelah regresi N53 dan sign-off AG-13 (3384c6d).
- Pola menambal guard statis tidak dijadikan kontrol utama. Kelas sisi SQL terbuka, sehingga backstop DB diusulkan sebagai WP sendiri (WP-3.2c2b3) sebelum 3.2d, lewat #72.
- Catatan realisasi spec dibatasi pada drift yang tercatat.

**Ditunda (bukan blocker):**
- **Silent-failure:**
  - L2: `planning_interrupted` tidak menyebut alasan abandon terakhir;
  - L3: tipe exception tak dikenal di-log pada level warning.
- **Smell Standards:**
  - blok penolakan ganda dan `_log_ended` di `_bind`;
  - data clump `(ctx, agent_id, run_id)`;
  - nama `done`/`_unknown`/`outer`.
- **Backend NIT:** sleep nyata 3–6 dtk di test cancel; `make_task` sebaiknya ke conftest.
- **Re-review T5/T6/T7 Minor:** assertion `usage.updated`, run row pada test penghentian provider, dan memperpendek kontrol N53.

**Syarat yang dibawa ke 3.2d (AG-13 3.2c2c2 delta):**
- **C3, sebelum 3.2d dimulai:** backstop DB (cabut `UPDATE(status)` dari role runtime; tulisan status lewat fungsi definer milik role migrasi; perlu pengecualian sengaja di `audit_guard_problems`) mendapat ID WP, pemilik, dan tenggat. **Usul Lead: WP-3.2c2b3 (🔒 backstop DB penulis status dan approval)**, dikerjakan sebelum 3.2d. Dilaporkan ke #72 untuk keputusan PO soal urutan gate.
- **C2, sebelum 3.2d merge:** tutup D2, plus sisa D1 bila ada, atau catat masing-masing sebagai batas yang diterima di docstring guard dan SECURITY_MODEL.
- **C4, paling lambat 3.2d:** exception handler loop per delivery (D4).
- `app.services.steps` eksplisit di kedua kontrak N60, di PR yang membuat paket itu (AG-13 INFO-1).
- Penulis `AgentSuccess.output` meredaksi.
- 3.2c2b2 (N25, butuh PO) tetap syarat masuk 3.2d.
- Backstop DB (`SECURITY DEFINER`, cabut `UPDATE(status)` dari role worker) tetap backlog. Guard statis tetap pagar kode first-party.

**Syarat yang dibawa ke 3.2g:** approval `pending` pada task `failed approval_unsupported` (N62, AG-13 INFO-4).

**Sesudah PR #43 (fakta, 24 Nov 2026) [Pasti]:**
- CI PR #43 (WP-3.2c2c2) di 797dac7: 8/9 job hijau. `security-scan` merah oleh 8 CVE di image upstream: nginx dan libxml2 di `kodekantor/web`, libxml2 di `postgres:16.16-alpine`. Kedelapan temuan itu identik dengan yang muncul di `main` cd3b138 (push run 45131287429), dan sudah dikomentari sekali di PR.
- PO menandai PR #43 ready, lalu me-merge-nya pada 24 Nov 2026 ±07:28 UTC (32816a7).
- PO tidak memberi tanggapan atas usul WP-3.2c2b3 maupun soal base image web dan postgres.
- **Keputusan Lead (24 Nov 2026), dicatat sesuai mandat "jalan tanpa menunggu":** WP-3.2c2b3 (🔒 backstop DB penulis status) dijadwalkan sesudah 3.2f dan sebelum 3.2d. Pemiliknya Lead, dengan sign-off AG-13. Tenggatnya sebelum 3.2d dimulai. Dengan ini syarat AG-13 C3 (ID WP, pemilik, tenggat) terpenuhi sementara, sampai PO memutuskan lain. Urutan yang diusulkan: 3.2f → 3.2c2b3 → 3.2c2b2 (N25, butuh PO) → 3.2d.

### WP-3.2f1 (🔒 cancel) — `POST /tasks/{task_id}/cancel`, penulis cancel hibrida, token cancel milik engine, kill sandbox sesudah commit dengan penanda `cancel_unconfirmed`, empat test AC-14 (sub-WP kedelapan WP-3.2; Keputusan Lead #100–#114, ruling R-F1..R-F10; AC-14; FR task cancel; INFO-2 SECURITY_MODEL)

**Dokumen kerja:**
- Spec induk:
  - §16.7.1: pecahan 3.2f1/3.2f2 (#100);
  - §16.7.2: Keputusan Lead #101–#114 atas N64–N77;
  - §16.7.3: rancangan rinci A–K;
  - §16.7.4: builder check dan ruling R-F1..R-F10, plus addendum ruling SDD.
- Plan `docs/superpowers/plans/2026-11-24-wp-3.2f1-cancel.md` (8 task).
- Discovery di scratchpad (`discovery-3.2f.md`, N64–N77 dengan bukti file:line).

**Cara dikerjakan:**
- Subagent-driven-development: implementer per task, lalu review per task (spec + kualitas). Kedelapan task di-Approve.
- Temuan dari review per task ditutup lewat fix loop:
  - T2: fault injection N53 `give_up` dipindah ke `renew_lease_flags` dan `renew_lease` sekaligus (76db25e).
  - T4: task ber-flag yang lease-nya sudah mati langsung ditransisikan (R5, d5c62dc).
  - T5: tangkapan galat kill dilebarkan. Rekaman sesudah commit dijaga, dan `aclose` masuk Protocol `SandboxClient` (R6, b097237).
- Ruling Lead R1–R13 dicatat di ledger SDD. Yang mengubah rancangan dimasukkan ke addendum spec §16.7.4.
- Review akhir lima kursi atas `32816a7..6ee3a98`:
  - kk-backend-reviewer: **APPROVE WITH CHANGES** (3 MEDIUM);
  - kk-silent-failure-hunter: 0 CRITICAL, 2 HIGH, 4 MEDIUM, 6 LOW;
  - AG-13: **NOT SIGNED OFF** (H1 matriks cross-project merah; M1 N60);
  - `/code-review` Standards: tanpa pelanggaran keras;
  - `/code-review` Spec: tanpa gap yang memblokir.
- Suite penuh di 6ee3a98 **macet 25 menit**:
  - `test_engine_blackhole.py` membungkus `TaskEngine._locked` dengan signature lama, tanpa `finishing=`. Wrapper itu melempar `TypeError`, lalu loop tunggu test berputar tanpa batas.
  - Celah prosesnya: verifikasi per task hanya menjalankan file test yang disebut plan, bukan semua test yang mem-patch fungsi yang berubah.
  - Suite ulang tanpa test itu: 1 gagal (matriks AG-13 H1), 6519 lulus.
- Suite penuh @ e4518a7 saat delta AG-13 berjalan paralel: 1 gagal, `test_git_adapter.py::test_grep_parses_off_the_event_loop` (jeda loop 0,528 dtk > 0,5).
  - Modul gitops tidak disentuh 3.2f1 (diff kosong).
  - Sendirian test itu lulus 10/10.
  - Kesimpulan: flake waktu karena CPU berebut, tidak di-skip.
- Gelombang perbaikan dikerjakan dua fixer paralel (R12):
  - A, kode + test: `13b13d7`, `567ab15`, `713e7b6`, `b94df67`, `52edb2f`;
  - B, dokumen + test AC-14: `f31566d`, `e4518a7`, dikerjakan di worktree terpisah lalu di-cherry-pick.
- Re-review terlingkup atas `6ee3a98..e4518a7`: **Approved**, A1–A12 dan B1–B9 ADDRESSED, tanpa kerusakan Critical/Important. Dua nit dokumen ditutup controller: kutip `resource_type`, kalimat H1 di SECURITY_MODEL.
- Lalu delta AG-13 (di bawah).

**Yang dibangun:**
- **Lease** (`app/workflow/lease.py`, T1): `renew_lease_flags` mengembalikan `LeaseFlags(cancel_requested, pause_requested)` bersama perpanjangan lease. `renew_lease` dan `renew_lease_flags` berbagi `_renew`, termasuk gerbang owner yang dicabut.
- **Token cancel milik engine** (T2, #102/#103):
  - `StepContext.cancel` adalah `CancelToken` baru per `_start` (R2).
  - Heartbeat engine menembakkan token itu bila flag terbaca.
  - `AgentStep` meneruskannya ke runtime (`cancel=ctx.cancel`), dan ToolGateway memeriksanya sebelum tiap tool.
- **Penulis `cancelled` di engine** (T3, #104–#106, R-F3/R-F4):
  - Engine menulis `cancelled` di beberapa titik: saat claim (sebelum `count_planning_attempt` dan `queued→running`), di setiap `_locked`, sesudah `StepAbandoned`, sebelum hasil batas delivery, dan di setiap pelepasan lease tanpa transisi terminal.
  - Kedua titik penulisan memakai satu helper `_write_cancelled` (gelombang A).
  - `CANCEL_REASON` tunggal ada di `app/workflow/states.py`, dipakai engine, `control` dan `recovery`.
- **Penulis API** (`app/workflow/control.py`, T4, #101, R5):
  - `request_cancel` mengunci baris (`FOR UPDATE`), lalu membaca lease hidup dari `clock_timestamp()`.
  - Flag selalu diset. `transition → cancelled` hanya terjadi bila tidak ada lease hidup.
  - `reason` diredaksi dan dipotong 200 karakter. Baris yang tidak ada menjadi `LookupError` → 404 (R4).
  - Kunci yang tertahan (55P03) menjadi 409 `CONFLICT` busy dengan `Retry-After: 1` (R11, AG-13 L2).
  - UPDATE flag dibangun di satu helper, yang juga dipakai `cancel_open_tasks` saat project dihapus.
- **Kill sandbox** (`app/services/task_control.py`, T5, #110, R6/R9):
  - Kill berjalan sesudah commit, di luar sesi DB, dalam `asyncio.timeout(KILL_TIMEOUT_S=10.0)`.
  - Bila `killed > 0`, ditulis audit `sandbox.run_killed`.
  - Kegagalan apa pun ditulis dalam satu transaksi: event `task.log` `cancel_unconfirmed` dengan kalimat tetap, plus audit `task.cancel_unconfirmed` (`result="error"`, `{error_type}`).
  - Setiap rekaman sesudah commit dibatasi `RECORD_TIMEOUT_S = 5.0`. Kegagalannya di-log level error lalu ditelan; `CancelledError` diteruskan.
  - Respons membawa `meta.kill`: `not_needed`, `confirmed` atau `unconfirmed`.
- **Route** `POST /api/v1/tasks/{task_id}/cancel` (T6):
  - Body opsional `{reason?}`, `extra="forbid"`, maks 200 karakter.
  - Karakter kontrol C0 (kecuali tab/LF/CR) dan DEL ditolak dengan 422 (AG-13 L1).
  - Mengembalikan 200 `TaskOut`, dan tidak digerbangi flag engine.
  - Ketiga audit membawa `ip` dan `correlation_id = "task:<id>"` (AG-13 L4).
- **Test:**
  - AC-14 (`tests/integration/test_cancellation.py`, T7 + gelombang B):
    - `test_cancel_queued_immediate`;
    - `test_cancel_running_kills_sandbox`, dengan `killed_tasks`;
    - `test_cancel_during_llm_stream`, dengan sinyal stream provider sudah mulai dan usage parsial tercatat;
    - `test_unkillable_marked`, dengan kalimat penanda dipatok.
  - Cancel di route ditambah, juga matriks cross-project (AG-13 H1).
  - Cabang R-F4 diuji, `test_engine_blackhole.py` gagal cepat, dan guard penulis status ikut mencakup `control.py`.
- **Kontrak import N60** melarang paket langkah memakai `app.workflow.control` dan `app.services.task_control` (AG-13 M1). Mutan langsung maupun lewat rantai impor BROKEN.

**Bukti:**
```text
$ p32-pytest.sh -q -rw                 # suite backend penuh @ e4518a7 (tanpa proses lain berjalan)
6547 passed in 788.25s                (tanpa warning)
$ uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run lint-imports   # @ e4518a7
All checks passed! · 388 files already formatted · 0 errors · Contracts: 12 kept, 0 broken
```

**Review akhir AG-13 (@ 6ee3a98): NOT SIGNED OFF** [Pasti]:
- **H1 (C-a):** route cancel tidak ada di matriks lintas-project, sehingga test matriks merah di HEAD. Assert CSRF tanpa-efek juga tidak bermakna untuk cancel.
- **M1 (C-b):** N60 belum melarang `app.workflow.control` dan `app.services.task_control`. Mutan b lolos.
- **L1, L2, L4 (C-c, tenggat 3.2f2):** dikerjakan sekarang (R10).
- **L3 (C-d):** amplifikasi cancel berulang, tenggat 3.2h1.
- **I2:** SLA cancel hanya berlaku untuk langkah yang menghormati `ctx.cancel`.
- **I4:** TEST_STRATEGY salah menyebut cakupan test unkillable.
- Race di jalur cancel dirunut lewat PoC: semuanya terserialisasi.

**Delta AG-13 atas gelombang perbaikan (`6ee3a98..e4518a7`): SIGNED OFF WITH CONDITIONS 🔒** [Pasti]:
- **C-a MET.** Mutan "scope" dan "csrf" gagal di matriks. Assert efek CSRF tetap menangkap pelanggaran walau assert status dan kode dihapus.
- **C-b MET.** Mutan N60 a, b (yang dulu lolos), c, dan d (`app/services/steps/planner.py`) semuanya BROKEN.
- **C-c MET:**
  - L1: NUL, ESC, dan surrogate tunggal → 422 tanpa efek.
  - L2: 409 busy dalam 5,01 dtk, tanpa teks SQL. Stranger tetap 404 dalam 0,01 dtk karena `authorize` berjalan sebelum `FOR UPDATE`. `Idempotency-Key` yang sama dieksekusi ulang sesudah kunci lepas. **R11 diterima.**
  - L4: mutan L4a dan L4b gagal.
- Sembilan mutan kode/test lain mati: `meta.kill`, `RECORD_TIMEOUT_S`, blackhole. `-W error`: 289 lulus.
- **LOW D1:** kalimat H1 di SECURITY_MODEL mengklaim lebih dari yang dibuktikan matriks. **Ditutup** di commit tracker, dengan bukti dirinci dan "tanpa kill" diberi label `[Kemungkinan Besar]` (urutan kode).
- **INFO:**
  - D2 (redaksi L3): diperbaiki.
  - D3 (`ip` opsional di `request_cancel`) dan D4 (`is` lemah karena interning): R15, dibawa ke 3.2f2.
  - D5 (nit dokumen): ditutup.
  - D6 (C1/bidi diterima di `reason`): UI 3.2h1 wajib merender dengan isolasi bidi.
- **Syarat:**
  1. Sebelum merge: job CI `security.yml` (gitleaks, pip-audit, Semgrep registry) hijau di PR, karena scanner itu tidak bisa dijalankan di container.
  2. C-d/L3 paling lambat merge 3.2h1.

**Keputusan Lead selama eksekusi (ledger SDD):**
- R1: test (vi) T3 menyetel flag sesudah `_finish` terakhir kembali.
- R2: `StepContext.cancel` memakai `default_factory`.
- R3: audit `result` bernilai `success`/`error` (CHECK DB).
- R4: `LookupError` → 404.
- R5: task ber-flag dengan lease mati ditransisikan sekarang.
- R6: tangkapan kill dilebarkan; rekaman sesudah commit ditelan.
- R7: sisi API tidak punya bus event. SSE melihat event lewat replay/ping, dengan jeda paling lama 15 dtk.
- R8: `_release_after_error` dikecualikan dari R-F3.
- R9: `meta.kill`.
- R10: AG-13 L1/L2/L4 dikerjakan sekarang; L3 ke 3.2h1.
- R11: 409 busy, bukan 503.
- R12: dua fixer paralel.
- R13: smell gaya kode ditunda.
- R14: 503 di R10 digantikan R11.
- R15: AG-13 INFO D3/D4 ke 3.2f2.

**Ditunda (bukan blocker):**
- Smell Standards:
  - field `CancelDecision` yang tidak terpakai;
  - data clump `(env, actor, task_id, project_id)`;
  - tuple `finishing`;
  - dua tangga `try` serupa;
  - rantai `audit.redactor`.
- Backend LOW-1: helper test lintas modul sebaiknya ke `tests/cancel_fakes.py`.
- Silent-failure M2/M3/M4/L6: log opsional, dan penanda ganda pada kegagalan berulang (tidak diwajibkan).
- Catatan UX untuk 3.2h1: `step_finished "cancelled"` adalah nilai baru bagi frontend, dan timeline (iii) belum punya `step_finished`.

**Syarat yang dibawa:**
- **AG-13 C-d, paling lambat 3.2h1:** L3, amplifikasi cancel berulang saat sandbox-manager mati (penanda idempoten atau rate limit).
- **3.2d:** SLA cancel hanya berlaku untuk langkah yang menghormati `ctx.cancel` (AG-13 I2). Langkah mentah wajib memeriksa atau menunggu token itu.
- **3.2f2:** pause/resume/retry (ADR-076). `ip` di `request_cancel` dijadikan keyword wajib (AG-13 D3). Koreksi P20: flag pause dibaca dari baris di `_locked` pada batas langkah, bukan dari `LeaseFlags.pause_requested` (lihat § WP-3.2f2).
- **3.2h1:** `reason` (audit/task UI) dirender sebagai teks dengan isolasi bidi (AG-13 D6). `step_finished "cancelled"` ditangani frontend.
