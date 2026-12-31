<div align="center">

  <h1>CivicFlow</h1>
  <p><strong>Privacy-First, AI-Assisted Form Automation</strong></p>
  <p><em>Built by <strong>Team Tensors</strong> for the <strong>Faraway Hackathon 2026</strong></em></p>
  <p>
    <a href="https://react-app-rho-mauve.vercel.app">Live Frontend (Vercel)</a> ·
    <a href="https://github.com/kaival775/faraway-hack">GitHub Repository</a> ·
    <a href="#api-reference">API Reference</a>
  </p>

</div>

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Features & Detailed Implementation](#features--detailed-implementation)
  - [1. Authentication & Family/Relative Accounts](#1-authentication--familyrelative-accounts)
  - [2. AES-256 Encrypted Reusable Profile](#2-aes-256-encrypted-reusable-profile)
  - [3. Document Vault, OCR & AI Extraction](#3-document-vault-ocr--ai-extraction)
  - [4. Ranked Document-to-Field Matching](#4-ranked-document-to-field-matching)
  - [5. Unified OpenRouter LLM Client with Fallback Chain](#5-unified-openrouter-llm-client-with-fallback-chain)
  - [6. Multi-Source Form Discovery & URL Verification](#6-multi-source-form-discovery--url-verification)
  - [7. LangGraph Form Automation Pipeline](#7-langgraph-form-automation-pipeline)
  - [8. Review-Before-Filing & Sanitization Gate](#8-review-before-filing--sanitization-gate)
  - [9. Script Generation, Execution & Human-in-the-Loop Pause/Resume](#9-script-generation-execution--human-in-the-loop-pauseresume)
  - [10. CivicFlow AI Assistant](#10-civicflow-ai-assistant)
  - [11. Real-Time WebSockets & Telegram Bot Integration](#11-real-time-websockets--telegram-bot-integration)
- [API Reference](#api-reference)
- [MongoDB Collections](#mongodb-collections)
- [Privacy & Security Design](#privacy--security-design)
- [Technology Stack](#technology-stack)
- [Repository Structure](#repository-structure)
- [Getting Started (Local Development)](#getting-started-local-development)
- [Environment Variables](#environment-variables)
- [Docker & Deployment](#docker--deployment)
- [Current Scope & Limitations](#current-scope--limitations)
- [Team](#team)

---

## Overview

Government, education, recruitment, and institutional portals constantly force users to re-type the same personal details and re-upload the same supporting documents. **CivicFlow** solves this by acting as a private, user-controlled application layer:

1. Store your structured profile once (AES-256-GCM encrypted at rest).
2. Upload identity, academic, and supporting documents into a local Document Vault.
3. Extract structured fields via OCR (`ocr_service` with local `PyPDF2` fallback for text PDFs) + LLM parsing.
4. Search for a target process or paste any form URL directly.
5. Scrape, classify, and map fields automatically through a **LangGraph** multi-agent pipeline.
6. Review, edit, attach documents, and confirm every value **before** execution.
7. Run a generated **Playwright** automation script with human-in-the-loop pause/resume for **CAPTCHA** and **OTP** checkpoints.

---

## Architecture

```mermaid
flowchart TB
    subgraph FE["Frontend — React 18 + Vite 5 (Vercel)"]
        Router["React Router\n/login · /dashboard · /profile-setup\n/documents · /form-search · /form-review/:id\n/execution/:id · /session/:id"]
        ChatUI["CivicFlow AI Widget\n(ChatBot.jsx)"]
        WSClient["Live Status / WS Client"]
    end

    subgraph API["Backend — FastAPI (civicflow/backend/main.py)"]
        AuthAPI["/auth/*"]
        DocsAPI["/documents/*"]
        SearchAPI["/search/* & /forms/search"]
        SessionAPI["/start & /sessions/*"]
        ChatAPI["/chat/*"]
        TGAPI["/telegram/*"]
        WSAPI["WS /ws/{session_id}"]
    end

    subgraph Pipeline["LangGraph Orchestrator (pipeline/orchestrator.py)"]
        Scout["1. Scout\n(Playwright headless HTML + screenshot)"]
        Scraper["2. Scraper\n(BeautifulSoup/lxml + CAPTCHA detection)"]
        Analyst["3. Analyst\n(Profile-to-field mapping)"]
        Check["4. Check Completeness\n(File matching + blocker report)"]
        Review(["Human Review Gate\n(GET/POST /confirm-data, /confirm)"])
        ScriptGen["5. ScriptGen\n(Playwright script builder / LLM)"]
        Executor["6. Executor\n(Subprocess + Redis pause/resume)"]
        Notifier["7. Notifier\n(Logs + Telegram)"]
    end

    subgraph AI["AI & OCR Layer"]
        LLM["Unified LLMClient\n(OpenRouter free model fallback chain)"]
        OCR["OCR Service (:8081)\nPaddleOCR + Poppler\n(fallback: local PyPDF2)"]
    end

    subgraph Data["Storage & Coordination"]
        Mongo[("MongoDB\nusers · user_profiles · user_documents\nsessions · telegram_link_tokens")]
        Redis[("Redis (optional)\nCAPTCHA/OTP signals\n(fallback: in-memory)")]
        Disk[("./uploads/\nuser_docs · scripts · screenshots")]
    end

    Router -->|HTTP + JWT| API
    ChatUI -->|POST /chat| ChatAPI
    WSClient <-->|WS| WSAPI

    SessionAPI --> Scout --> Scraper --> Analyst --> Check --> Review
    Review -->|POST /execute| ScriptGen --> Executor --> Notifier

    DocsAPI --> OCR --> LLM
    SearchAPI --> LLM
    ChatAPI --> LLM
    ScriptGen -.->|optional| LLM

    AuthAPI --> Mongo
    DocsAPI --> Mongo
    DocsAPI --> Disk
    SessionAPI --> Mongo
    Executor --> Redis
    Notifier --> TGAPI
```

---

## Features & Detailed Implementation

### 1. Authentication & Family/Relative Accounts
- **Files:** `civicflow/backend/api/auth.py`, `civicflow/backend/utils/auth.py`, `civicflow/backend/models/user_models.py`, `civicflow/frontend/react-app/src/components/Login.jsx`
- **How it works:**
  - Passwords are hashed using **PBKDF2-SHA256** via `passlib` (`bcrypt` retained as deprecated for backward compatibility).
  - `POST /auth/register` normalizes emails to lowercase, prevents duplicates, hashes the password, optionally links a `relative` account to a `parent_user_id` (`linked_user_ids`), and returns `{ access_token, token_type, user }`.
  - `POST /auth/login` verifies credentials and issues a signed **HS256 JWT** (24-hour expiry via `python-jose`). `POST /auth/token` implements the OAuth2 password form flow for Swagger UI (`/api/docs`).
  - `GET /auth/me` validates the Bearer token and returns `UserDBPublic` (including `name`, `email`, `role`, `linked_user_ids`). Never exposes `password_hash`.
  - `POST /auth/add-relative` and `GET /auth/relatives` support managing linked family accounts under a primary account.
  - On the frontend, `App.jsx` restores the JWT from `localStorage`, attaches the `Authorization: Bearer <token>` header globally on `axios`, guards all authenticated routes, and displays a loading screen during session restoration.

### 2. AES-256 Encrypted Reusable Profile
- **Files:** `civicflow/backend/utils/encryption.py`, `civicflow/backend/utils/profile_normalizer.py`, `civicflow/backend/api/auth.py`, `civicflow/frontend/react-app/src/components/ProfileSetup.jsx`
- **How it works:**
  - User-specific 256-bit keys are **never stored** — they are derived deterministically on demand using **PBKDF2-HMAC-SHA256** (100,000 iterations) from `(user_id, ENCRYPTION_SALT)`.
  - Sensitive fields (`basic_info.full_name`, `basic_info.dob`, `basic_info.address`, `basic_info.phone`, `contact.phone`, `identity.pan_number`) are encrypted with **AES-256-GCM** using a random 96-bit nonce per encryption, stored as `<nonce_b64>:<ciphertext_b64>`.
  - **Cross-user isolation:** Decrypting user A's ciphertext with user B's derived key fails authentication and returns `""`.
  - **Aadhaar privacy:** Full 12-digit Aadhaar numbers are automatically stripped down to the **last 4 digits** (`aadhaar_last4`) before storage.
  - `profile_normalizer.py` maps frontend/OCR field aliases (e.g., `date_of_birth` → `dob`, `mobile` → `phone`, `address_line1`/`address_line2` → `address`, `institution_name` → `college`) into canonical `UserProfileData` sections (`basic_info`, `contact`, `identity`, `education`).
  - `GET /auth/profile` decrypts and returns all sections; `POST /auth/profile` normalizes, merges, encrypts, and persists changes. `ProfileSetup.jsx` binds directly to both endpoints so edits persist across page reloads.

### 3. Document Vault, OCR & AI Extraction
- **Files:** `civicflow/backend/api/documents.py`, `civicflow/backend/agents/doc_vault_v2.py`, `civicflow/backend/db/vault_db.py`, `civicflow/backend/utils/vault_storage.py`, `civicflow/backend/utils/ocr.py`, `civicflow/backend/utils/llm_extractor.py`, `civicflow/ocr_service/`
- **Frontend:** `DocumentList.jsx`, `DocumentUpload.jsx`, `DocumentPickerModal.jsx`, `FileUploadModal.jsx`
- **How it works:**
  - **Upload validation:** Enforces a 10 MB size cap, rejects empty files, and detects true MIME types using `python-magic` (magic-byte sniffing rather than trusting file extensions — e.g., disguised `.exe` files are rejected with `400`).
  - **Local vault storage:** Files are saved under `./uploads/user_docs/{user_id}/{category}/{timestamp}__{safe_name}` and indexed in MongoDB `user_documents` with soft deletion (`is_active: false`). Double-deleting an inactive document returns `404`.
  - **Strict ownership (IDOR protection):** Every vault `GET`, `PATCH`, `DELETE`, and session attach verifies `user_id` ownership (`403`/`404`).
  - **OCR pipeline with fallback:**
    1. Calls the optional PaddleOCR + Poppler microservice (`OCR_API_URL`, default `http://localhost:8081`).
    2. If the microservice is offline and the file is a text-based PDF, automatically falls back to **local `PyPDF2` text extraction**.
    3. Passes extracted text to `extract_fields_with_llm()` (OpenRouter) with a strict JSON-only prompt that extracts `name`, `dob` (`YYYY-MM-DD`), `gender`, `aadhaar_last4`, `pan_number`, `passport_number`, `address`, `pincode`, `phone`, `father_name`, and `expiry_date`.
    4. If the LLM fails, falls back to regex extraction inside `doc_vault_v2.py`.
    5. Cross-validates extracted values against the existing decrypted profile using **RapidFuzz** Levenshtein similarity to surface mismatch conflicts (e.g., spelling differences in name or DOB mismatch).
  - **User confirmation:** Extracted fields are shown in an editable confirmation modal in `DocumentUpload.jsx`; only after user approval (`POST /documents/confirm/{doc_id}`) are they encrypted and merged into `user_profiles`.

### 4. Ranked Document-to-Field Matching
- **Files:** `civicflow/backend/utils/document_matcher.py`
- **How it works:**
  - Inspects every `<input type="file">` field's `label`, `name`, and `accept` attribute.
  - Filters compatible vault documents by extension/MIME type and scores them against semantic document categories (identity, photo, resume, address proof, education, financial, medical).
  - Surfaces suggested documents first in `DocumentPickerModal.jsx` during the review step, or lets the user upload a new file (with a toggle to save it to the Vault for future reuse).

### 5. Unified OpenRouter LLM Client with Fallback Chain
- **Files:** `civicflow/backend/utils/llm.py`, `civicflow/backend/config.py`
- **How it works:**
  - All LLM consumers (CivicFlow AI chat, OCR field extraction, form portal finder, knowledge fusion, optional AI scriptgen) share a single async `LLMClient` backed by **OpenRouter**.
  - Default model: `nvidia/nemotron-3.5-lightning:free` (configurable via `OPENROUTER_MODEL` and `LLM_EXTRACTION_MODEL`).
  - Automatic fallback chain handles provider rate limits (`429`), errors, timeouts, and empty reasoning outputs by iterating through:
    1. `nvidia/nemotron-3.5-lightning:free`
    2. `nvidia/nemotron-3-ultra-550b-a55b:free`
    3. `recursive/flint-v1.1:free`
    4. `liquid/lfm-3-1.7b:free`
    5. `google/gemma-4-31b-it:free`
    6. `google/gemma-4-26b-a4b-it:free`
    7. `z-ai/glm-5.3:free`
  - Tracks `last_used_model` so extraction metadata records the exact model that succeeded.
  - Config always loads `civicflow/backend/.env` relative to `config.py`, independent of the current working directory.

### 6. Multi-Source Form Discovery & URL Verification
- **Files:** `civicflow/backend/api/search.py`, `civicflow/backend/agents/form_finder.py`, `civicflow/backend/agents/fixed_enhanced_form_search.py`, `civicflow/backend/services/search_pipeline.py`, `civicflow/backend/services/classifier.py`, `civicflow/backend/services/ranking.py`, `civicflow/backend/services/youtube_provider.py`, `civicflow/backend/services/knowledge_fusion.py`, `civicflow/backend/utils/form_detection.py`
- **Frontend:** `FormSearch.jsx`
- **How it works:**
  - **Direct Form URL mode:** Accepts any `http://` or `https://` website (government or private) and starts the automation pipeline immediately via `POST /start`.
  - **URL Verification (`POST /search/verify`):** Uses Playwright (`scout`) + `scraper` to report whether a URL is reachable, contains a form, how many fillable fields exist, page title, and whether it is a government domain.
  - **Portal Finder (`POST /forms/search`):** Uses OpenRouter LLM (with deterministic keyword fallback) against a curated directory of 24 common portals (Passport Seva, UIDAI, DigiLocker, PAN, Voter ID, Sarathi, Vahan, Income Tax, EPFO, PM-Kisan, PM-JAY, NSP, GST, MCA21, e-District, UMANG, Udyam, etc.), rejecting hallucinated URLs. Custom URLs auto-prefix `https://`.
  - **Enhanced Multi-Source Search (`POST /search/form/enhanced`):** Runs a staged pipeline using DuckDuckGo (`duckduckgo-search`), URL normalization & deduplication, page-type classification (`direct_form`, `official_guidance`, `document_checklist`, `faq`, `youtube_video`), YouTube transcript fetching (`youtube-transcript-api`), and LLM **Knowledge Fusion** to produce unified steps, document checklists, and readiness insights. `FormSearch.jsx` gracefully falls back to `/search/form` if enhanced search fails.

### 7. LangGraph Form Automation Pipeline
- **Files:** `civicflow/backend/pipeline/orchestrator.py`, `civicflow/backend/agents/scout.py`, `civicflow/backend/agents/scraper.py`, `civicflow/backend/agents/analyst.py`, `civicflow/backend/models/session_models.py`
- **How it works:**
  - Orchestrated as a typed **LangGraph `StateGraph`** with conditional routing and hard failure guards:
    1. **Scout (`agents/scout.py`):** Launches headless Playwright Chromium in a dedicated thread pool (Windows `ProactorEventLoop` safe), waits for `domcontentloaded` + SPA hydration retries, captures full HTML and a full-page screenshot.
    2. **Scraper (`agents/scraper.py`):** Parses HTML with `BeautifulSoup` + `lxml`, scores forms (heavily penalizing search boxes and filtering CSRF/honeypot/disabled fields), extracts `text`, `email`, `tel`, `date`, `number`, `select`, `radio`, `checkbox`, `textarea`, `password`, and `file` inputs with selectors, options, required flags, and section legends. Detects **reCAPTCHA** (iframe, `.g-recaptcha` div, `g-recaptcha-response`), **hCaptcha** (`.h-captcha`, `h-captcha-response`), **Cloudflare Turnstile** (`.cf-turnstile`), and generic CAPTCHA containers without matching plain prose mentions of the word "captcha".
    3. **Analyst (`agents/analyst.py`):** Maps decrypted profile attributes to scraped form fields and computes pre-filled vs missing fields.
    4. **Check Completeness:** Fetches user Vault documents, runs ranked file matching, builds blockers, sets status to `awaiting_confirmation`, and **pauses the graph (`END`)** until explicit human confirmation.
    5. **Resume (`resume_pipeline`):** After `POST /sessions/{id}/confirm` and `POST /sessions/{id}/execute`, re-enters at `scriptgen` → `executor` → `notifier` (with retry limits on script errors).
  - **Session persistence:** `SessionStore` auto-selects **MongoDB** (`db.sessions` using `MONGO_DB_NAME`) → **Redis** → **In-Memory** fallback.

### 8. Review-Before-Filing & Sanitization Gate
- **Files:** `civicflow/backend/api/routes.py`, `civicflow/backend/utils/field_validation.py`, `civicflow/backend/utils/generic_mapper.py`, `civicflow/frontend/react-app/src/components/FormReview.jsx`, `civicflow/frontend/react-app/src/components/DynamicReviewForm.jsx`
- **How it works:**
  - `GET /sessions/{id}/confirm-data` decrypts the user profile via `flatten_canonical_profile()` and runs every value through `sanitize_autofill_value()`:
    - Blocks AES-GCM ciphertext (`nonce:ciphertext`), dev-mode `plain:...` strings, non-printable characters, high-entropy encoded blobs, invalid emails, and too-short phone numbers.
    - Returns structured `summary`, `canonical_fields`, `editable_required_fields`, `editable_optional_fields`, `missing_required_fields`, `file_requirements`, `blockers`, and `warnings`.
  - **Inline edits (`POST /sessions/{id}/confirm-data`):** Users fill missing required fields directly on the review screen. Safe non-sensitive fields can be persisted (encrypted) to `user_profiles` for future reuse, while **sensitive fields (`password`, `pwd`, `secret`, `otp`, `captcha`, `cvv`) are strictly session-only and blocked from DB persistence**.
  - `POST /sessions/{id}/confirm` re-validates required fields and only sets `status="confirmed"` and `ready_for_execution=True` when no required fields are missing.
  - `POST /sessions/{id}/execute` refuses (`400`) to run if the session is not yet confirmed.

### 9. Script Generation, Execution & Human-in-the-Loop Pause/Resume
- **Files:** `civicflow/backend/agents/scriptgen.py`, `civicflow/backend/agents/executor.py`, `civicflow/backend/agents/executor_field_handler.py`, `civicflow/frontend/react-app/src/components/ExecutionView.jsx`
- **How it works:**
  - `scriptgen.py` generates a standalone Python Playwright script saved to `./uploads/scripts/{session_id}.py` (retrievable via `GET /sessions/{id}/script`). Honors `PLAYWRIGHT_HEADLESS` (`false` locally so users can watch automation live, `true` in Linux/Docker containers).
  - Scripts emit structured `EVENT:` stdout lines (`field_filled`, `file_uploaded`, `captcha_detected`, `submission_complete`, `error`) parsed in real time by `executor.py`.
  - **Pause & resume signaling:** Uses Redis (`ExecutorRedis`, with automatic in-memory fallback when Redis is absent) to store `resume:{session_id}` and `otp:{session_id}` signals with 300s TTL.
  - `POST /sessions/{id}/resume` validates `type` (`"captcha"` or `"otp"`) and requires `value` for OTP submissions.
  - `ExecutionView.jsx` polls status, renders CAPTCHA screenshots from `${API_BASE}${pauseScreenshot}`, and provides inline controls for CAPTCHA continuation and OTP entry.

### 10. CivicFlow AI Assistant
- **Files:** `civicflow/backend/agents/counsellor.py`, `civicflow/backend/api/chat.py`, `civicflow/frontend/react-app/src/components/ChatBot.jsx`
- **How it works:**
  - Floating chat widget available on every authenticated route.
  - Calculates live profile completion percentage from MongoDB `user_profiles` (`basic_info`, `contact`, `identity`, `education`, `uploaded_documents`).
  - Loads recent conversation history from `db.sessions`, invokes OpenRouter `LLMClient` (`max_tokens=1500`) with CivicFlow AI's system instructions, and parses optional JSON `triggered_action` directives (`start_form_fill`, `update_profile`, `upload_document`) to navigate users directly in React Router.
  - Saves every turn to `db.sessions.conversation_history` (readable via `GET /chat/history/{session_id}`).
  - Falls back cleanly to deterministic rule-based replies if OpenRouter is unreachable or unconfigured.

### 11. Real-Time WebSockets & Telegram Bot Integration
- **Files:** `civicflow/backend/api/websocket.py`, `civicflow/backend/api/telegram.py`, `civicflow/backend/agents/notifier.py`
- **How it works:**
  - **WebSocket (`WS /ws/{session_id}`):** `ConnectionManager` tracks connections per session, broadcasts `status_changed`, `field_extracted`, `captcha_detected`, and `error` events, cleans up dead sockets, and supports `ping`/`pong` heartbeats.
  - **Telegram Bot:**
    - `GET /telegram/link-token` issues a one-time 8-character token (15-minute expiry in `telegram_link_tokens`).
    - `POST /telegram/webhook` verifies `X-Telegram-Bot-Api-Secret-Token` (`401` on mismatch) and handles `/start <token>`, `/status` (reads most recent session from `db.sessions`), and `/help`.
    - Outbound messages use `python-telegram-bot` (`TELEGRAM_BOT_TOKEN`).

---

## API Reference

Interactive Swagger docs are served at **`/api/docs`** and ReDoc at **`/api/redoc`**.

| Group | Method | Endpoint | Auth | Purpose |
|---|---|---|---|---|
| Health | `GET` | `/`, `/health`, `/health/runtime` | No | Service status, Mongo/OpenRouter/Telegram checks, diagnostics |
| Auth | `POST` | `/auth/register` | No | Create account; returns `{ access_token, token_type, user }` |
| Auth | `POST` | `/auth/login` | No | Login; returns JWT + user profile |
| Auth | `POST` | `/auth/token` | No | OAuth2 password form flow for Swagger UI |
| Auth | `POST` | `/auth/logout` | JWT | Logout acknowledgment |
| Auth | `GET` | `/auth/me` | JWT | Current user info |
| Auth | `GET` / `POST` | `/auth/profile` | JWT | Load decrypted / save AES-256 encrypted profile |
| Auth | `POST` / `GET` | `/auth/add-relative`, `/auth/relatives` | JWT | Link and list family accounts |
| Documents | `POST` | `/documents/vault/upload` | JWT | Validate, store, and OCR/extract vault document |
| Documents | `GET` | `/documents/vault/list` | JWT | List user's vault docs (optional `?category=`) |
| Documents | `GET` / `PATCH` / `DELETE` | `/documents/vault/{document_id}` | JWT | Read, update metadata, or soft-delete vault doc |
| Documents | `POST` | `/documents/confirm/{doc_id}` | JWT | Save user-verified OCR fields (encrypted) into profile |
| Documents | `POST` | `/documents/session/{session_id}/attach-document` | JWT | Attach existing vault doc to a form file field |
| Documents | `POST` | `/documents/session/{session_id}/upload-document` | JWT | Upload file during review (temp or save to vault) |
| Documents | `POST` / `GET` | `/documents/users/{user_id}/documents[/upload]` | JWT | Owner-scoped physical document storage |
| Search | `POST` | `/forms/search` | No | AI + keyword portal finder (accepts custom URLs) |
| Search | `POST` | `/search/form` | JWT | Legacy search agent |
| Search | `POST` | `/search/form/enhanced` | JWT | Multi-source search + YouTube transcripts + knowledge fusion |
| Search | `POST` | `/search/verify` | JWT | Check reachability, form count, and field count via Playwright |
| Sessions | `POST` | `/start` | JWT | Create session and launch LangGraph analysis in background |
| Sessions | `GET` | `/sessions` | Optional JWT | List sessions (scoped to user when authenticated) |
| Sessions | `GET` | `/sessions/{session_id}` / `/status` | No | Session state, summaries, missing fields |
| Sessions | `GET` / `POST` | `/sessions/{session_id}/confirm-data` | No | Fetch sanitized review schema / save inline edits |
| Sessions | `POST` | `/sessions/{session_id}/confirm` | No | Explicitly confirm values before execution |
| Sessions | `POST` | `/sessions/{session_id}/execute` | No | Generate and run Playwright automation script |
| Sessions | `POST` | `/sessions/{session_id}/resume` | No | Resume after CAPTCHA or OTP (`{ type, value }`) |
| Sessions | `GET` | `/sessions/{session_id}/script` | No | Retrieve generated Python Playwright script |
| Sessions | `DELETE` | `/sessions/{session_id}` | No | Delete session |
| Chat | `POST` | `/chat` | JWT | Send message to CivicFlow AI |
| Chat | `GET` | `/chat/history/{session_id}` | JWT | Fetch last 50 messages from `db.sessions` |
| Telegram | `GET` | `/telegram/link-token` | JWT | Generate 15-min one-time linking token |
| Telegram | `POST` | `/telegram/link` | No | Manual link fallback |
| Telegram | `POST` | `/telegram/webhook` | Secret Header | Telegram bot webhook (`/start`, `/status`, `/help`) |
| WebSocket | `WS` | `/ws/{session_id}` | No | Live events + `ping`/`pong` |

---

## MongoDB Collections

| Collection | Purpose |
|---|---|
| `users` | Auth records (`user_id`, `name`, `email`, `password_hash`, `role`, `linked_user_ids`, `telegram_chat_id`) |
| `user_profiles` | Encrypted reusable profile sections (`basic_info`, `contact`, `identity`, `education`, `uploaded_documents`) |
| `user_documents` | Document Vault metadata (soft-deleted via `is_active: false`) |
| `documents` | OCR processing logs and results |
| `physical_documents` | Legacy physical file records |
| `sessions` | Automation sessions, scraped form schemas, mapped values, blockers, `conversation_history` |
| `telegram_link_tokens` | Short-lived Telegram account-linking tokens |

---

## Privacy & Security Design

- **AES-256-GCM field encryption at rest** with per-user PBKDF2-derived keys (100k iterations).
- **Aadhaar minimization:** Automatically truncated to the last 4 digits; full numbers are never persisted.
- **Session-only secrets:** Password/OTP/PIN/CVV/CAPTCHA fields are blocked from being saved to `user_profiles`.
- **Ciphertext & readability gate:** `field_validation.py` prevents encrypted blobs or malformed data from reaching the review UI or being typed into forms.
- **IDOR protection:** Vault CRUD, physical document endpoints, and document attachment enforce `user_id` ownership.
- **Safe validation errors:** Pydantic v2 `422` errors are sanitized with `jsonable_encoder` and raw request bodies (which can contain passwords) are never logged.
- **Clean git history:** `civicflow/backend/uploads/` and automation screenshots are gitignored and were scrubbed from git history via `git-filter-repo`.

---

## Technology Stack

- **Frontend:** React 18, Vite 5, React Router DOM 6, Axios, Lucide React, custom CSS design system
- **Backend:** Python 3.11, FastAPI, Uvicorn, Pydantic v2, pydantic-settings, Motor (async MongoDB), LangGraph, LangChain
- **Automation & Scraping:** Playwright (Chromium), BeautifulSoup4, lxml, DuckDuckGo Search, youtube-transcript-api
- **AI & OCR:** OpenRouter API (`nvidia/nemotron-3.5-lightning:free` + automatic free-model fallback chain), optional PaddleOCR + Poppler microservice (`ocr_service`), local `PyPDF2` fallback, RapidFuzz
- **Security:** `passlib` (PBKDF2-SHA256), `python-jose` (HS256 JWT), `cryptography` (AES-256-GCM), `python-magic` / `python-magic-bin`
- **Infra & Messaging:** MongoDB, Redis (optional, with in-memory fallback), WebSockets, `python-telegram-bot`, Docker & Docker Compose, Vercel

---

## Repository Structure

```text
faraway-hack/
├── README.md
└── civicflow/
    ├── .env.example
    ├── docker-compose.yml
    ├── ocr_service/                 # Optional PaddleOCR + Poppler microservice (:8081)
    │   ├── app.py
    │   ├── Dockerfile
    │   └── requirements.txt
    ├── backend/
    │   ├── main.py                  # FastAPI entrypoint, CORS, middleware, routers
    │   ├── config.py                # Centralized pydantic-settings config
    │   ├── Dockerfile               # Cloud/Linux image with Playwright Chromium
    │   ├── requirements.txt         # Local deps (OS-gated python-magic)
    │   ├── requirements-prod.txt    # Lean Linux production deps
    │   ├── api/                     # auth, routes, documents, search, chat, telegram, websocket
    │   ├── agents/                  # scout, scraper, analyst, collector, scriptgen, executor,
    │   │                            # counsellor, doc_vault_v2, form_finder, notifier, etc.
    │   ├── pipeline/
    │   │   └── orchestrator.py      # LangGraph StateGraph workflow
    │   ├── services/                # search_pipeline, classifier, ranking, youtube, knowledge_fusion
    │   ├── db/                      # mongo.py, vault_db.py
    │   ├── models/                  # Pydantic models for auth, profile, vault, form, session, chat
    │   └── utils/                   # encryption, auth, llm, llm_extractor, ocr, field_validation,
    │                                # generic_mapper, profile_normalizer, document_matcher, vault_storage
    └── frontend/
        ├── index.html               # Legacy static UI
        └── react-app/               # Main React 18 + Vite 5 SPA (deployed on Vercel)
            ├── vercel.json          # SPA rewrite rules
            ├── vite.config.js       # Dev proxy config
            └── src/
                ├── App.jsx
                └── components/      # Login, Dashboard, ProfileSetup, DocumentList, DocumentUpload,
                                     # FormSearch, FormReview, DynamicReviewForm, ExecutionView,
                                     # SessionDetail, ChatBot, Header, Toast, modals
```

---

## Getting Started (Local Development)

### 1. Clone the repository

```bash
git clone https://github.com/kaival775/faraway-hack.git
cd faraway-hack
```

### 2. Configure environment variables

```bash
cp civicflow/.env.example civicflow/backend/.env
```

Fill in at least `OPENROUTER_API_KEY`, `JWT_SECRET`, `ENCRYPTION_SALT`, and `MONGO_URI` (leave `MONGO_URI` blank to fall back to in-memory storage).

### 3. Backend setup

```bash
cd civicflow/backend
pip install -r requirements.txt
playwright install chromium
python main.py
```

Backend runs at `http://localhost:8000` (API docs at `http://localhost:8000/api/docs`).

### 4. Frontend setup

```bash
cd civicflow/frontend/react-app
npm install
npm run dev
```

Frontend runs at `http://localhost:3000`.

### 5. Optional: OCR Microservice

For scanned PDFs and image documents (Aadhaar/PAN photos), run `civicflow/ocr_service` on port `8081` (or via Docker Compose with `--profile ocr`). Without it, text-based PDFs automatically fall back to local `PyPDF2`.

---

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `MONGO_URI` | `""` | MongoDB connection URI (blank = in-memory fallback) |
| `MONGO_DB_NAME` | `civicflow` | MongoDB database name |
| `JWT_SECRET` | dev placeholder | HS256 signing secret (generate 64-char hex for prod) |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm |
| `ENCRYPTION_SALT` | dev placeholder | Salt for PBKDF2 AES-256 key derivation (**keep constant once deployed**) |
| `OPENROUTER_API_KEY` | `""` | OpenRouter API key for LLM features |
| `OPENROUTER_MODEL` | `nvidia/nemotron-3.5-lightning:free` | Primary OpenRouter model |
| `LLM_EXTRACTION_MODEL` | `nvidia/nemotron-3.5-lightning:free` | Model used for document field extraction |
| `OCR_API_URL` | `http://localhost:8081` | URL of optional PaddleOCR microservice |
| `OCR_API_ENABLED` | `true` | Enable/disable external OCR microservice calls |
| `REDIS_URL` | `redis://localhost:6379` | Redis URL for executor pause/resume signaling |
| `UPLOAD_DIR` | `./uploads` | Directory for vault docs, scripts, and screenshots |
| `MAX_FILE_SIZE_MB` | `10` | Maximum upload size per file |
| `FRONTEND_URL` | `""` | Deployed frontend origin added to CORS |
| `ALLOWED_ORIGINS` | `""` | Extra comma-separated CORS origins |
| `CORS_ORIGIN_REGEX` | `http://localhost(:\d+)?` | Regex for allowed CORS origins |
| `PLAYWRIGHT_HEADLESS` | `false` (`true` in Docker) | Run generated automation scripts headlessly |
| `PORT` | `8000` | Server port |
| `TELEGRAM_BOT_TOKEN` | `""` | Bot token from `@BotFather` |
| `TELEGRAM_BOT_USERNAME` | `CivicFlowBot` | Bot username for account linking |
| `TELEGRAM_WEBHOOK_SECRET` | `""` | Secret verified via `X-Telegram-Bot-Api-Secret-Token` |
| `VITE_API_URL` | `http://localhost:8000` | Frontend build-time backend API base URL |

---

## Docker & Deployment

### Local Docker Compose

```bash
cd civicflow
docker compose up --build                # Redis + MongoDB + Backend (headless Playwright)
docker compose --profile ocr up --build  # Include optional PaddleOCR microservice
```

### Cloud Deployment

- **Frontend (live):** Deployed on Vercel at [https://react-app-rho-mauve.vercel.app](https://react-app-rho-mauve.vercel.app) using `civicflow/frontend/react-app/vercel.json` for SPA routing. Set `VITE_API_URL` in Vercel Project Settings once the backend is hosted publicly.
- **Backend:** Deploy `civicflow/backend/` using `civicflow/backend/Dockerfile` on Render, Railway, or Fly.io with MongoDB Atlas (`MONGO_URI`), `OPENROUTER_API_KEY`, `JWT_SECRET`, `ENCRYPTION_SALT`, `FRONTEND_URL`, and `PLAYWRIGHT_HEADLESS=true`.

---

## Current Scope & Limitations

- **Hardening TODO before public multi-user launch:** Enforce `require_auth` + session ownership checks on `/sessions/{id}*` routes (`status`, `confirm-data`, `confirm`, `execute`, `resume`, `script`, `DELETE`).
- **Cloud storage:** `./uploads/` uses local disk (fine locally or with a Docker volume; use S3/R2/Blob for stateless PaaS deploys).
- **Multi-instance scaling:** Redis is required in production if running more than one backend worker (WebSocket manager is currently single-process).
- **Image OCR:** Scanned images require `ocr_service` running; text PDFs work locally without it.
- **Enhanced search latency:** `/search/form/enhanced` scrapes live search results and can take 30–60s depending on external portals.
- **UI polish:** Chat widget currently renders markdown tokens (e.g., `**70%**`) as plain text.

---

## Team

**Team Tensors** — Built for the **Faraway Hackathon 2026**.
