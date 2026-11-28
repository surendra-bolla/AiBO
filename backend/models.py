import enum
from datetime import datetime, date
from sqlalchemy import String, Integer, Date, DateTime, Float, Boolean, ForeignKey, Text, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

class WorkflowStatus(str, enum.Enum):
    RECEIVED="RECEIVED"; UNDERSTANDING="UNDERSTANDING"; PLANNING="PLANNING"; RETRIEVING_DATA="RETRIEVING_DATA"; ANALYSING="ANALYSING"; ACTION_PROPOSED="ACTION_PROPOSED"; AWAITING_APPROVAL="AWAITING_APPROVAL"; APPROVED="APPROVED"; EXECUTING="EXECUTING"; VERIFYING="VERIFYING"; COMPLETED="COMPLETED"; FAILED="FAILED"; REJECTED="REJECTED"
class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
class Company(TimestampMixin, Base):
    __tablename__="companies"; id: Mapped[int]=mapped_column(primary_key=True); name: Mapped[str]=mapped_column(String(160)); is_demo: Mapped[bool]=mapped_column(Boolean,default=True)
class Role(TimestampMixin, Base):
    __tablename__="roles"; id: Mapped[int]=mapped_column(primary_key=True); name: Mapped[str]=mapped_column(String(40),unique=True)
class User(TimestampMixin, Base):
    __tablename__="users"; id: Mapped[int]=mapped_column(primary_key=True); company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True); role_id: Mapped[int]=mapped_column(ForeignKey("roles.id")); name: Mapped[str]=mapped_column(String(120)); email: Mapped[str]=mapped_column(String(200))
class Customer(TimestampMixin, Base):
    __tablename__="customers"; id: Mapped[int]=mapped_column(primary_key=True); company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True); name: Mapped[str]=mapped_column(String(160)); email: Mapped[str]=mapped_column(String(200))
class Supplier(TimestampMixin, Base):
    __tablename__="suppliers"; id: Mapped[int]=mapped_column(primary_key=True); company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True); name: Mapped[str]=mapped_column(String(160)); email: Mapped[str]=mapped_column(String(200))
class Document(TimestampMixin, Base):
    __tablename__="documents"; id: Mapped[int]=mapped_column(primary_key=True); company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True); filename: Mapped[str]=mapped_column(String(240)); file_path: Mapped[str]=mapped_column(String(500)); document_type: Mapped[str]=mapped_column(String(60),default="unknown"); extraction_status: Mapped[str]=mapped_column(String(40),default="pending"); extracted_text: Mapped[str]=mapped_column(Text,default=""); validation_warnings: Mapped[str]=mapped_column(Text,default="")
class Invoice(TimestampMixin, Base):
    __tablename__="invoices"; id: Mapped[int]=mapped_column(primary_key=True); company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True); customer_id: Mapped[int|None]=mapped_column(ForeignKey("customers.id"),nullable=True); supplier_id: Mapped[int|None]=mapped_column(ForeignKey("suppliers.id"),nullable=True); document_id: Mapped[int|None]=mapped_column(ForeignKey("documents.id"),nullable=True); invoice_number: Mapped[str]=mapped_column(String(80)); kind: Mapped[str]=mapped_column(String(30)); invoice_date: Mapped[date]=mapped_column(Date); due_date: Mapped[date]=mapped_column(Date,index=True); net_amount: Mapped[float]=mapped_column(Float); vat_amount: Mapped[float]=mapped_column(Float); gross_amount: Mapped[float]=mapped_column(Float); paid_amount: Mapped[float]=mapped_column(Float,default=0); status: Mapped[str]=mapped_column(String(30),index=True); has_discrepancy: Mapped[bool]=mapped_column(Boolean,default=False); discrepancy_note: Mapped[str]=mapped_column(String(300),default=""); customer: Mapped[Customer|None]=relationship(); supplier: Mapped[Supplier|None]=relationship(); document: Mapped[Document|None]=relationship()
    __table_args__=(Index("ix_invoice_company_status","company_id","status"),)
class Payment(TimestampMixin, Base):
    __tablename__="payments"; id: Mapped[int]=mapped_column(primary_key=True); company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True); invoice_id: Mapped[int]=mapped_column(ForeignKey("invoices.id")); amount: Mapped[float]=mapped_column(Float); due_date: Mapped[date]=mapped_column(Date); status: Mapped[str]=mapped_column(String(30))
class Task(TimestampMixin, Base):
    __tablename__="tasks"; id: Mapped[int]=mapped_column(primary_key=True); company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True); title: Mapped[str]=mapped_column(String(200)); description: Mapped[str]=mapped_column(Text); priority: Mapped[str]=mapped_column(String(20)); due_date: Mapped[date]=mapped_column(Date); status: Mapped[str]=mapped_column(String(30),default="open"); related_type: Mapped[str]=mapped_column(String(40),default=""); related_id: Mapped[int|None]=mapped_column(nullable=True); assigned_user_id: Mapped[int|None]=mapped_column(ForeignKey("users.id"),nullable=True)
class Communication(TimestampMixin, Base):
    __tablename__="communications"; id: Mapped[int]=mapped_column(primary_key=True); company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True); recipient: Mapped[str]=mapped_column(String(200)); subject: Mapped[str]=mapped_column(String(240)); body: Mapped[str]=mapped_column(Text); status: Mapped[str]=mapped_column(String(30),default="draft"); related_invoice_id: Mapped[int|None]=mapped_column(ForeignKey("invoices.id"),nullable=True); simulated: Mapped[bool]=mapped_column(Boolean,default=True)
class WorkflowExecution(TimestampMixin, Base):
    __tablename__="workflow_executions"; id: Mapped[int]=mapped_column(primary_key=True); company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True); user_message: Mapped[str]=mapped_column(Text); status: Mapped[str]=mapped_column(String(40)); intent: Mapped[str]=mapped_column(String(100),default=""); plan_json: Mapped[str]=mapped_column(Text,default="[]"); result_json: Mapped[str]=mapped_column(Text,default="{}"); mode: Mapped[str]=mapped_column(String(30),default="deterministic_demo")
class ApprovalRequest(TimestampMixin, Base):
    __tablename__="approval_requests"; id: Mapped[int]=mapped_column(primary_key=True); company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True); workflow_id: Mapped[int]=mapped_column(ForeignKey("workflow_executions.id")); communication_id: Mapped[int]=mapped_column(ForeignKey("communications.id")); action_type: Mapped[str]=mapped_column(String(50)); reason: Mapped[str]=mapped_column(Text); status: Mapped[str]=mapped_column(String(30),default="pending"); decided_by: Mapped[int|None]=mapped_column(ForeignKey("users.id"),nullable=True); decided_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True); execution_key: Mapped[str]=mapped_column(String(120),unique=True)
    communication: Mapped[Communication]=relationship()
class ActionLog(TimestampMixin, Base):
    __tablename__="action_logs"; id: Mapped[int]=mapped_column(primary_key=True); company_id: Mapped[int]=mapped_column(ForeignKey("companies.id"),index=True); workflow_id: Mapped[int|None]=mapped_column(ForeignKey("workflow_executions.id"),nullable=True); approval_id: Mapped[int|None]=mapped_column(ForeignKey("approval_requests.id"),nullable=True); action: Mapped[str]=mapped_column(String(120)); status: Mapped[str]=mapped_column(String(40)); actor: Mapped[str]=mapped_column(String(80)); details: Mapped[str]=mapped_column(Text); simulated: Mapped[bool]=mapped_column(Boolean,default=False)
