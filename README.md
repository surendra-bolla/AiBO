# AiBO

AiBO is a semi-autonomous invoice follow-up workspace for small manufacturers. It helps an owner see what customers owe, catch invoice issues, and prepare payment reminders for review.

## What it does

- Imports invoices from text-based PDFs and flags missing fields, inconsistent totals, and duplicates.
- Lets the owner correct flagged fields and import the corrected invoice while preserving the original PDF.
- Tracks customer receivables, overdue balances, and upcoming supplier bills separately.
- Creates internal follow-up tasks for overdue customer invoices and surfaces alerts in the notification bell.
- Prepares reminder drafts. An owner must approve live email delivery. Drafts for fictional recipients are available for internal review.
- Updates outstanding balances after the owner confirms full payment. The owner can also close a follow-up without changing the invoice.
- Answers questions using workspace records, recent conversation context, and relevant excerpts from uploaded documents.

## Stack

Next.js, React, and TypeScript for the frontend. FastAPI, SQLAlchemy, and Pydantic for the backend. SQLite for local development and PostgreSQL for deployment. PyMuPDF extracts invoice text. The default local model is Qwen 2.5 1.5B through Ollama. A compatible vLLM endpoint can be configured separately.

## Run locally

Use Node.js with npm, Python, and a running Ollama instance. The following commands are for Windows PowerShell, from the project folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull qwen2.5:1.5b
.\.venv\Scripts\python.exe -m backend.local_setup
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8123
```

Run `backend.local_setup` once per fresh local workspace. It creates a private `.env.local-owner` and configures the local SQLite database. Reuse the existing file if the workspace has already been set up.

In another terminal:

```powershell
npm install
npm run dev -- -H 127.0.0.1 -p 3100
```

Open [AiBO locally](http://127.0.0.1:3100/sign-in). On a fresh database, choose **Sign up** to create the first workspace. Use `owner` and the value of `OWNER_PASSWORD` from `.env.local-owner`. Keep that file private.

### Configuration

Use `.env` to override the local settings. The example file shows a PostgreSQL and vLLM deployment configuration.

| Setting | Purpose |
|---|---|
| `DATABASE_URL` | Database connection. Use PostgreSQL for deployment. |
| `OWNER_PASSWORD` | Owner credential. Use a unique secret of at least 24 characters. |
| `APP_ORIGIN` | Exact frontend origin, such as `http://127.0.0.1:3100`. |
| `BACKEND_URL` | Next.js API proxy destination. Defaults to `http://127.0.0.1:8123`. |
| `VLLM_BASE_URL`, `VLLM_MODEL`, `VLLM_API_KEY` | Model endpoint, model name, and access key. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` | Optional STARTTLS email integration. |
| `MAX_UPLOAD_MB` | Upload size limit. Defaults to 10 MB. |

## Demo walkthrough

1. Upload a text-based invoice PDF in **Documents**.
2. If the invoice is flagged, open **Fill in correction**, enter the missing or corrected values, and save.
3. Open **Finance** and **Overview** to review the balance. An overdue customer invoice also creates a follow-up in **Tasks**.
4. Ask **Operator** to draft a reminder for an overdue invoice. Review the recipient and wording in **Approvals**.
5. Once payment has been confirmed, choose **Done** on the follow-up and select **Mark paid and complete**. Check Finance for the updated balance and Activity for the record.

## Verification and limits

```powershell
.\.venv\Scripts\python.exe -m tests.smoke
npm run build
```

The smoke test covers chat routing, invoice grounding, document retrieval, and approval gating. The demo was exercised with 17 sample invoice files. Thirteen imported initially, one was recognized as a duplicate, and three were flagged for correction.

GitHub Actions runs the smoke test and frontend build on pushes and pull requests. To run the same checks before pushing from a local clone, enable the tracked hook once:

```powershell
git config core.hooksPath .githooks
```

AiBO supports a single owner workspace. Invoice import expects the supported labelled invoice format. Scanned files without an extractable text layer require review. SMTP acceptance confirms submission to the mail server. Check the provider when delivery is uncertain.
