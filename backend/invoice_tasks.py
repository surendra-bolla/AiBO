from datetime import date

from sqlalchemy import select

from .models import Invoice, Task


def reconcile_invoice_tasks(db):
    """Create one internal follow-up per overdue customer invoice."""
    existing = set(db.execute(select(Task.company_id, Task.related_id).where(
        Task.related_type == "invoice"
    )).all())
    today = date.today()
    overdue = db.scalars(select(Invoice).where(
        Invoice.kind == "customer", Invoice.status != "paid",
        Invoice.gross_amount > Invoice.paid_amount, Invoice.due_date < today,
    ))
    for invoice in overdue:
        if (invoice.company_id, invoice.id) in existing:
            continue
        description = "Review the outstanding balance and confirm the payment status."
        db.add(Task(company_id=invoice.company_id, title=f"Follow up {invoice.invoice_number}",
                    description=description, priority="urgent", due_date=today, status="open",
                    related_type="invoice", related_id=invoice.id))
