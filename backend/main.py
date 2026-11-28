import os, json, uuid, secrets, base64, hmac, time, asyncio, logging
from datetime import datetime, date
from decimal import Decimal
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Request
from fastapi.responses import JSONResponse
import httpx
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from .database import Base,engine,get_db,SessionLocal
from .models import *
from .services import AIClient,Orchestrator,FinancialService,DocumentService,ExecutionService,approval_dict,invoice_dict,COMPANY_ID,USER_ID
from .config import settings
from .invoice_import import import_invoice, sync_invoice
from .invoice_tasks import reconcile_invoice_tasks

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    async def sync_tasks():
        while True:
            try:
                with SessionLocal() as db:
                    reconcile_invoice_tasks(db)
                    db.commit()
            except Exception:
                logging.getLogger(__name__).exception("Invoice task refresh failed")
            await asyncio.sleep(5)

    async with asyncio.TaskGroup() as workers:
        worker = workers.create_task(sync_tasks())
        try:
            yield
        finally:
            worker.cancel()


app=FastAPI(title=settings.app_name,version="0.1.0",lifespan=lifespan)
COOKIE = "operator_session"
SESSION_SECONDS = 8 * 60 * 60


def session_signature(expiry: str) -> str:
    return hmac.digest(settings.owner_password.encode(), f"operator-session:{expiry}".encode(), "sha256").hex()


def valid_session(token: str) -> bool:
    expiry, _, signature = token.partition(".")
    return (len(settings.owner_password) >= 24 and expiry.isascii() and expiry.isdecimal()
            and len(expiry) <= 12 and int(expiry) > time.time()
            and secrets.compare_digest(signature.encode(), session_signature(expiry).encode()))


@app.middleware("http")
async def authenticate(request: Request, call_next):
    if request.method not in {"GET", "HEAD"}:
        origin = request.headers.get("origin")
        if origin and origin not in {settings.app_origin, settings.tunnel_origin}:
            return JSONResponse({"detail": "Unexpected request origin"}, status_code=403)
    if request.url.path in {"/api/health", "/api/auth/sign-in", "/api/auth/sign-up"}:
        return await call_next(request)
    expected = settings.owner_password
    try:
        scheme, encoded = request.headers.get("authorization", "").split(" ", 1)
        username, password = base64.b64decode(encoded, validate=True).decode().split(":", 1)
        authorized = (scheme.lower() == "basic" and username == "owner" and
                      len(expected) >= 24 and secrets.compare_digest(password.encode(), expected.encode()))
    except (ValueError, UnicodeError):
        authorized = False
    if not authorized and not valid_session(request.cookies.get(COOKIE, "")):
        return JSONResponse({"detail": "Owner sign-in required"}, status_code=401)
    with SessionLocal() as db:
        owner = db.get(User, USER_ID)
        role = db.get(Role, owner.role_id) if owner else None
        company = db.get(Company, COMPANY_ID)
        if not owner or owner.company_id != COMPANY_ID or not role or role.name != "Owner" or not company or company.is_demo:
            return JSONResponse({"detail": "Provision a live company and owner before using this service"}, status_code=503)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response

class ChatIn(BaseModel):
    message: str = Field(min_length=2,max_length=4000)
    previous_workflow_id: int | None = Field(default=None, gt=0)

class Credentials(BaseModel):
    username: str = Field(max_length=80)
    password: str = Field(max_length=512)

class Signup(Credentials):
    company: str = Field(min_length=1, max_length=160)
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=200, pattern=r"^[^\s@]+@[^\s@]+$")

def check_credentials(payload: Credentials):
    expected = settings.owner_password
    if len(expected) < 24:
        raise HTTPException(503, "Configure the owner password on the server first.")
    if payload.username != "owner" or not secrets.compare_digest(payload.password.encode(), expected.encode()):
        raise HTTPException(401, "Username or password is incorrect.")

def signed_in(request: Request):
    expiry = str(int(time.time()) + SESSION_SECONDS)
    response = JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})
    origin = request.headers.get("origin", "")
    secure = settings.app_origin.startswith("https://") or bool(settings.tunnel_origin and origin == settings.tunnel_origin)
    response.set_cookie(COOKIE, f"{expiry}.{session_signature(expiry)}", max_age=SESSION_SECONDS,
                        httponly=True, secure=secure, samesite="strict")
    return response

@app.post("/api/auth/sign-in")
def sign_in(payload: Credentials, request: Request, db: Session = Depends(get_db)):
    check_credentials(payload)
    owner = db.get(User, USER_ID)
    company = db.get(Company, COMPANY_ID)
    if not owner or not company or company.is_demo:
        raise HTTPException(409, "Create the owner workspace on the sign-up page first.")
    return signed_in(request)

@app.post("/api/auth/sign-up")
def sign_up(payload: Signup, request: Request, db: Session = Depends(get_db)):
    check_credentials(payload)
    if db.scalar(select(Company.id).limit(1)) or db.scalar(select(User.id).limit(1)):
        raise HTTPException(409, "An owner workspace already exists. Sign in instead.")
    try:
        role = db.scalar(select(Role).where(Role.name == "Owner")) or Role(name="Owner")
        db.add(role)
        db.add(Company(id=COMPANY_ID, name=payload.company, is_demo=False))
        db.flush()
        db.add(User(id=USER_ID, company_id=COMPANY_ID, role_id=role.id, name=payload.name, email=payload.email))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An owner workspace already exists. Sign in instead.")
    return signed_in(request)
class TaskIn(BaseModel): title:str; description:str=""; priority:str="normal"; due_date:date; related_type:str="manual"; related_id:int|None=None
class StatusIn(BaseModel):
    status: str
    paid_in_full: bool = False
def audit_dict(x): return {"id":x.id,"action":x.action,"status":x.status,"actor":x.actor,"details":x.details,"simulated":x.simulated,"created_at":x.created_at.isoformat(),"workflow_id":x.workflow_id}

@app.get("/api/health")
def health(): return {"status":"ok","app":settings.app_name,"database":"sqlite" if settings.database_url.startswith("sqlite") else "postgresql"}
@app.get("/api/ai/health")
async def ai_health(): return await AIClient().health()
@app.get("/api/session")
def session(db: Session = Depends(get_db)):
    return {"company": db.get(Company, COMPANY_ID).name, "owner": db.get(User, USER_ID).name}
@app.post("/api/chat")
async def chat(payload:ChatIn,db:Session=Depends(get_db)):
    try:
        return await Orchestrator().run(db,payload.message,payload.previous_workflow_id)
    except (httpx.HTTPError, ValueError, KeyError, IndexError):
        raise HTTPException(503, "The configured model could not produce a valid answer. Try again shortly.")
@app.get("/api/dashboard/overview")
def dashboard(db:Session=Depends(get_db)):
    f=FinancialService().analyse(db); tasks=db.scalars(select(Task).where(Task.company_id==COMPANY_ID,Task.status!="done").order_by(Task.due_date)).all(); approvals=db.scalars(select(ApprovalRequest).where(ApprovalRequest.company_id==COMPANY_ID,ApprovalRequest.status=="pending")).all(); activity=db.scalars(select(ActionLog).where(ActionLog.company_id==COMPANY_ID).order_by(ActionLog.created_at.desc()).limit(5)).all()
    return {"company":db.get(Company, COMPANY_ID).name,"illustrative":False,"financials":f,"open_tasks":len(tasks),"pending_approvals":len(approvals),"tasks":[task_dict(x) for x in tasks[:4]],"activity":[audit_dict(x) for x in activity]}
@app.get("/api/invoices")
def invoices(db:Session=Depends(get_db)): return [invoice_dict(x) for x in db.scalars(select(Invoice).where(Invoice.company_id==COMPANY_ID).order_by(Invoice.due_date)).all()]
@app.get("/api/invoices/overdue")
def overdue(db:Session=Depends(get_db)): return FinancialService().analyse(db)["overdue_invoices"]
def task_dict(x): return {"id":x.id,"title":x.title,"description":x.description,"priority":x.priority,"due_date":x.due_date.isoformat(),"status":x.status,"related_type":x.related_type,"related_id":x.related_id}
@app.get("/api/tasks")
def tasks(db:Session=Depends(get_db)): return [task_dict(x) for x in db.scalars(select(Task).where(Task.company_id==COMPANY_ID).order_by(Task.due_date)).all()]
@app.post("/api/tasks")
def create_task(payload:TaskIn,db:Session=Depends(get_db)):
    x=Task(company_id=COMPANY_ID,assigned_user_id=USER_ID,**payload.model_dump()); db.add(x); db.flush(); db.add(ActionLog(company_id=COMPANY_ID,action="task_created",status="completed",actor="owner",details=x.title)); db.commit(); db.refresh(x); return task_dict(x)
@app.patch("/api/tasks/{task_id}")
def update_task(task_id:int,payload:StatusIn,db:Session=Depends(get_db)):
    if payload.status not in {"open","in_progress","done"}: raise HTTPException(422,"Invalid task status")
    x=db.scalar(select(Task).where(Task.id==task_id,Task.company_id==COMPANY_ID).with_for_update())
    if not x: raise HTTPException(404,"Task not found")
    if payload.paid_in_full:
        if payload.status != "done" or x.related_type != "invoice" or not x.related_id:
            raise HTTPException(422, "A payment can only be recorded when completing an invoice follow-up.")
        invoice = db.scalar(select(Invoice).where(
            Invoice.id == x.related_id, Invoice.company_id == COMPANY_ID,
        ).with_for_update())
        if not invoice:
            raise HTTPException(404, "Linked invoice not found.")
        if invoice.status != "paid" or invoice.paid_amount != invoice.gross_amount:
            remaining = max(0, invoice.gross_amount - invoice.paid_amount)
            invoice.status = "paid"
            invoice.paid_amount = invoice.gross_amount
            db.add(ActionLog(company_id=COMPANY_ID, action="invoice_marked_paid", status="completed",
                             actor="owner", details=f"{invoice.invoice_number}: confirmed €{remaining:,.2f} outstanding balance paid."))
    x.status=payload.status; db.add(ActionLog(company_id=COMPANY_ID,action="task_updated",status="completed",actor="owner",details=f"{x.title}: {x.status}")); db.commit(); return task_dict(x)
@app.get("/api/approvals")
def approvals(db:Session=Depends(get_db)): return [approval_dict(x) for x in db.scalars(select(ApprovalRequest).where(ApprovalRequest.company_id==COMPANY_ID).order_by(ApprovalRequest.created_at.desc())).all()]
def decide(approval_id:int,decision:str,db:Session):
    x=db.scalar(select(ApprovalRequest).where(ApprovalRequest.id==approval_id, ApprovalRequest.company_id==COMPANY_ID).with_for_update())
    if not x or x.company_id!=COMPANY_ID: raise HTTPException(404,"Approval not found")
    if x.status!="pending": return approval_dict(x)
    review_only = x.action_type == "review_email"
    if decision=="approved" and not review_only and not settings.smtp_host:
        raise HTTPException(503,"Configure SMTP before approving email delivery.")
    claimed = db.execute(update(ApprovalRequest).where(
        ApprovalRequest.id == approval_id, ApprovalRequest.company_id == COMPANY_ID,
        ApprovalRequest.status == "pending"
    ).values(status=decision, decided_by=USER_ID, decided_at=datetime.utcnow()))
    if claimed.rowcount != 1:
        db.rollback()
        return approval_dict(x)
    if review_only:
        x.communication.status = "reviewed" if decision == "approved" else "preview_rejected"
        db.add(ActionLog(company_id=COMPANY_ID,workflow_id=x.workflow_id,approval_id=x.id,
                         action="review_email",status=decision,actor="owner",
                         details="Internal draft reviewed. No email was submitted."))
    elif decision=="approved":
        # Persist the claim before crossing the SMTP boundary. Never retry it automatically.
        x.communication.status="submitting"
        db.add(ActionLog(company_id=COMPANY_ID,workflow_id=x.workflow_id,approval_id=x.id,
                         action="send_email",status="submitting",actor="owner",details="Owner approved email submission."))
        db.commit()
        try: ExecutionService().execute_email(db,x)
        except Exception as e:
            x.communication.status="delivery_uncertain"
            db.add(ActionLog(company_id=COMPANY_ID,workflow_id=x.workflow_id,approval_id=x.id,
                             action="send_email",status="failed",actor="execution_engine",
                             details="SMTP submission failed or could not be confirmed. Check provider records before resending."))
            db.commit()
            raise HTTPException(502,"SMTP submission could not be confirmed. Check Activity.")
    else:
        x.communication.status="rejected"; db.add(ActionLog(company_id=COMPANY_ID,workflow_id=x.workflow_id,approval_id=x.id,action="send_email",status="rejected",actor="owner",details="Owner rejected the proposed message."))
    db.commit(); db.refresh(x); return approval_dict(x)
@app.post("/api/approvals/{approval_id}/approve")
def approve(approval_id:int,db:Session=Depends(get_db)): return decide(approval_id,"approved",db)
@app.post("/api/approvals/{approval_id}/reject")
def reject(approval_id:int,db:Session=Depends(get_db)): return decide(approval_id,"rejected",db)
@app.get("/api/activity")
def activity(db:Session=Depends(get_db)): return [audit_dict(x) for x in db.scalars(select(ActionLog).where(ActionLog.company_id==COMPANY_ID).order_by(ActionLog.created_at.desc())).all()]

@app.get("/api/notifications")
def notifications(db: Session = Depends(get_db)):
    reminders = db.scalars(select(ActionLog).where(
        ActionLog.company_id == COMPANY_ID, ActionLog.action.like("payment_reminder:%"),
        ActionLog.status.in_(["open", "urgent"]),
    ).order_by(ActionLog.id.desc()).limit(30)).all()
    tasks = db.scalars(select(Task).where(
        Task.company_id == COMPANY_ID, Task.related_type == "invoice", Task.status != "done"
    ).order_by(Task.id.desc()).limit(30)).all()
    approvals = db.scalars(select(ApprovalRequest).where(
        ApprovalRequest.company_id == COMPANY_ID, ApprovalRequest.status == "pending"
    ).order_by(ApprovalRequest.id.desc()).limit(30)).all()
    documents = db.scalars(select(Document).where(
        Document.company_id == COMPANY_ID, Document.validation_warnings.contains("Finance review:")
    ).order_by(Document.id.desc()).limit(30)).all()
    alerts = [
        {"id": f"reminder:{item.id}:{item.status}" if item.status == "urgent" else f"reminder:{item.id}",
         "title": "Urgent payment reminder" if item.status == "urgent" else "Overdue payment reminder",
         "detail": item.details, "href": "/tasks", "created_at": item.updated_at.isoformat()} for item in reminders
    ] + [
        {"id": f"task:{item.id}", "title": item.title, "detail": item.description,
         "href": "/tasks", "created_at": item.created_at.isoformat()} for item in tasks
    ] + [
        {"id": f"approval:{item.id}", "title": "Approval requested", "detail": item.communication.subject,
         "href": "/approvals", "created_at": item.created_at.isoformat()} for item in approvals
    ] + [
        {"id": f"document:{item.id}", "title": f"Review {item.filename}",
         "detail": next(line for line in item.validation_warnings.splitlines() if "Finance review:" in line),
         "href": "/documents", "created_at": item.created_at.isoformat()} for item in documents
    ]
    return sorted(alerts, key=lambda item: item["created_at"], reverse=True)
@app.get("/api/workflows/{workflow_id}")
def workflow(workflow_id:int,db:Session=Depends(get_db)):
    x=db.get(WorkflowExecution,workflow_id)
    if not x or x.company_id!=COMPANY_ID: raise HTTPException(404,"Workflow not found")
    return {"id":x.id,"status":x.status,"intent":x.intent,"mode":x.mode,"plan":json.loads(x.plan_json),"result":json.loads(x.result_json),"created_at":x.created_at.isoformat()}
@app.get("/api/documents")
def documents(db:Session=Depends(get_db)): return [{"id":x.id,"filename":x.filename,"document_type":x.document_type,"extraction_status":x.extraction_status,"validation_warnings":x.validation_warnings.split("\n") if x.validation_warnings else [],"created_at":x.created_at.isoformat()} for x in db.scalars(select(Document).where(Document.company_id==COMPANY_ID).order_by(Document.created_at.desc())).all()]

class InvoiceCorrection(BaseModel):
    invoice_number: str | None = Field(default=None, min_length=1, max_length=80)
    due_date: date | None = None
    gross_amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)


@app.post("/api/documents/{document_id}/invoice-correction")
def correct_invoice(document_id: int, correction: InvoiceCorrection, db: Session = Depends(get_db)):
    document = db.scalar(select(Document).where(
        Document.id == document_id, Document.company_id == COMPANY_ID,
    ).with_for_update())
    if not document:
        raise HTTPException(404, "Document not found.")
    if "Finance review:" not in document.validation_warnings:
        raise HTTPException(409, "This document is not awaiting invoice correction.")
    values = correction.model_dump(exclude_none=True)
    if not values:
        raise HTTPException(422, "Enter at least one correction.")
    warning = import_invoice(db, document, **values)
    if warning and not warning.startswith("Finance import:"):
        raise HTTPException(422, warning)
    invoice = db.scalar(select(Invoice).where(
        Invoice.company_id == COMPANY_ID, Invoice.document_id == document_id
    ))
    if not invoice:
        raise HTTPException(422, "This document could not be imported as an invoice.")
    document.validation_warnings = "\n".join(
        [line for line in document.validation_warnings.splitlines() if not line.startswith("Finance review:")]
        + ["Finance import: corrected by the owner."]
    )
    db.add(ActionLog(company_id=COMPANY_ID, action="invoice_corrected", status="completed", actor="owner",
                     details=f"{document.filename}: {correction.model_dump_json(exclude_none=True)}"))
    db.commit()
    return {"invoice_number": invoice.invoice_number}

@app.post("/api/documents/upload")
async def upload(file:UploadFile=File(...),db:Session=Depends(get_db)):
    suffix=Path(file.filename or "").suffix.lower(); svc=DocumentService()
    if suffix not in svc.allowed: raise HTTPException(415,"Only PDF, PNG, JPG, JPEG, TXT and Markdown files are accepted.")
    data=await file.read((settings.max_upload_mb*1024*1024)+1)
    if len(data)>settings.max_upload_mb*1024*1024: raise HTTPException(413,f"File exceeds {settings.max_upload_mb} MB limit.")
    os.makedirs("uploads",exist_ok=True); safe=f"{uuid.uuid4().hex}{suffix}"; path=Path("uploads")/safe; path.write_bytes(data)
    try: text,fields,warnings=svc.extract(path); status="extracted" if text else "needs_review"
    except Exception as e: text=""; fields={}; warnings=[f"Extraction failed: {e}"]; status="failed"
    doc=Document(company_id=COMPANY_ID,filename=Path(file.filename or safe).name,file_path=str(path),document_type="invoice" if "invoice" in text.lower() or "rechnung" in text.lower() else "unknown",extraction_status=status,extracted_text=text,validation_warnings="\n".join(warnings))
    db.add(doc)
    db.flush()
    sync_invoice(db, doc)
    warnings = doc.validation_warnings.splitlines()
    db.add(ActionLog(company_id=COMPANY_ID,action="document_processed",status=status,actor="document_service",details=f"{doc.filename}: {len(warnings)} validation warning(s)"))
    db.commit()
    return {"id":doc.id,"filename":doc.filename,"status":status,"fields":fields,"warnings":warnings,"untrusted_input":True}
