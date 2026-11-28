from datetime import date, timedelta
from unittest.mock import AsyncMock, patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from backend.database import Base
from backend.models import ApprovalRequest, Company, Customer, Document, Invoice, Task
from backend.services import AIPlan, InvoiceQuery, Orchestrator


async def main():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    today = date.today()
    with Session(engine) as db:
        db.add_all([
            Company(id=1, name="Test company", is_demo=False),
            Document(company_id=1, filename="Purchasing.md", file_path="unused",
                     extraction_status="extracted", extracted_text="All purchasing requests require a manager's signature."),
            Document(company_id=2, filename="Other company.md", file_path="unused",
                     extraction_status="extracted", extracted_text="Purchasing requests require two signatures."),
            Customer(id=1, company_id=1, name="Test customer", email="customer@example.test"),
            Invoice(company_id=1, customer_id=1, invoice_number="TEST-1", kind="customer",
                    invoice_date=today - timedelta(days=20), due_date=today - timedelta(days=1),
                    net_amount=100, vat_amount=19, gross_amount=119, status="open"),
        ])
        db.commit()
        planner = AsyncMock(return_value=AIPlan(intent="question", summary="One overdue invoice."))
        with patch("backend.services.AIClient.plan", planner):
            planner.return_value = AIPlan(intent="question", summary="Good to hear from you.")
            greeting = await Orchestrator().run(db, "hi")
            assert greeting["summary"] == "Good to hear from you."
            assert not greeting["approvals"] and not greeting["show_financials"]
            planner.assert_awaited_once()
            planner.return_value = AIPlan(intent="question", summary="Here's the breakdown.",
                                          invoice_query=InvoiceQuery(status="overdue", kind="customer"))
            listing = await Orchestrator().run(db, "Which customers have balances past their deadlines?")
            assert "TEST-1" in listing["summary"] and "119.00" in listing["summary"]
            assert not listing["approvals"]
            result = await Orchestrator().run(db, "What is overdue?")
            assert result["analysis"]["overdue_amount"] == 119
            assert result["status"] == "COMPLETED"
            assert not db.scalars(select(Task)).all()
            assert not db.scalars(select(ApprovalRequest)).all()
            planner.return_value = AIPlan(intent="prepare_followups", summary="I can prepare a follow-up.")
            result = await Orchestrator().run(db, "Draft a reminder for overdue receivables.")
            assert result["status"] == "AWAITING_APPROVAL"
            assert len(result["approvals"]) == 1
            assert result["approvals"][0]["communication_status"] == "draft"
        with patch("backend.services.AIClient.plan", AsyncMock(side_effect=ValueError("Model unavailable"))):
            result = await Orchestrator().run(db, "What do purchasing requests require?")
            assert result["mode"] == "retrieval_only"
            assert "manager's signature" in result["summary"]
            assert [source["title"] for source in result["sources"]] == ["Purchasing.md"]
            assert not result["approvals"]
    print("Chat grounding and follow-up gating smoke check passed.")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
