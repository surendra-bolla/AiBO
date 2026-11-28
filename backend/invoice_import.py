import re
from datetime import date
from decimal import Decimal

from sqlalchemy import select

from .models import Company, Customer, Invoice, Supplier


def import_invoice(db, document, *, invoice_number=None, due_date=None, gross_amount=None):
    """Import the labelled bilingual invoice format, or return a review message."""
    text = document.extracted_text
    if not text or document.document_type != "invoice":
        return None
    scoped = select(Invoice).where(Invoice.company_id == document.company_id)
    if db.scalar(scoped.where(Invoice.document_id == document.id)):
        return None
    identity = re.search(r"Invoice number\s*\nInvoice date\s*\nDue date\s*\n([^\n]+)\n(\d{4}-\d\d-\d\d)\n([^\n]+)", text)
    totals = re.search(r"Net amount EUR\s*\nVAT amount EUR\s*\nGross / total EUR\s*\n([\d,.]+)\n([\d,.]+)\n([\d,.]+)", text)
    parties = re.search(r"CUSTOMER / RECHNUNGSEMPFAENGER\s*\n([^\n]+)\n[^\n]+\n([^\s@]+@[^\s]+)\n[^\n]+\n([^\n]+)\n[^\n]+\n([^\s@]+@[^\s]+)", text)
    payment = re.search(r"Payment status at issue: (Unpaid|Paid)\s*(?:\n|$)", text)
    if not identity or not totals or not parties or not payment:
        return "Finance review: invoice fields or payment status could not be verified."
    number, issued, due = identity.groups()
    number = invoice_number if invoice_number is not None else number
    issues = []
    if not re.fullmatch(r"[\w][\w./-]{0,79}", number.strip()):
        issues.append("missing or invalid invoice number")
    number = number.strip()
    try:
        issued = date.fromisoformat(issued)
        if not all(re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)\.\d{2}", value) for value in totals.groups()):
            return "Finance review: invalid amounts."
        net, vat, gross = (Decimal(value.replace(",", "")) for value in totals.groups())
    except ValueError:
        return "Finance review: invalid invoice dates."
    try:
        due = due_date if due_date is not None else date.fromisoformat(due)
    except ValueError:
        due = None
        issues.append("missing or invalid due date")
    if due and due < issued:
        issues.append("due date is before the invoice date")
    if gross_amount is not None:
        gross = gross_amount
    if gross <= 0 or net + vat != gross:
        issues.append(f"gross amount €{gross:,.2f} does not match net plus VAT (€{net + vat:,.2f})")
    if issues:
        return "Finance review: " + "; ".join(issues) + "."

    seller, seller_email, buyer, buyer_email = parties.groups()
    company = db.get(Company, document.company_id)
    synthetic = text.startswith("SYNTHETIC DEMO DATA |")
    owner = company.name.casefold().strip()
    if synthetic:
        owner = "lindenwerk praezisionstechnik gmbh"
    if (seller.casefold().strip() == owner) == (buyer.casefold().strip() == owner):
        return "Finance review: direction cannot be matched to the workspace company."
    outgoing = seller.casefold().strip() == owner
    model = Customer if outgoing else Supplier
    name, email = (buyer, buyer_email) if outgoing else (seller, seller_email)
    kind = "customer" if outgoing else "supplier"
    party = db.scalar(select(model).where(model.company_id == document.company_id, model.email == email))
    if party:
        party_column = Invoice.customer_id if outgoing else Invoice.supplier_id
        if db.scalar(scoped.where(Invoice.invoice_number == number, Invoice.kind == kind, party_column == party.id)):
            return "Finance import skipped: duplicate invoice number for this counterparty."
    else:
        party = model(company_id=document.company_id, name=name, email=email)
        db.add(party)
        db.flush()

    paid = payment[1] == "Paid"
    db.add(Invoice(company_id=document.company_id, document_id=document.id, invoice_number=number,
                   kind=kind, invoice_date=issued, due_date=due, net_amount=float(net),
                   vat_amount=float(vat), gross_amount=float(gross), paid_amount=float(gross) if paid else 0,
                   status="paid" if paid else "open", customer_id=party.id if outgoing else None,
                   supplier_id=party.id if not outgoing else None))
    db.flush()
    return "Finance import: synthetic invoice, not valid for accounting or payment." if synthetic else None


def sync_invoice(db, document):
    warning = import_invoice(db, document)
    if warning:
        lines = [line for line in document.validation_warnings.splitlines()
                 if not line.startswith(("Finance review:", "Finance import"))]
        document.validation_warnings = "\n".join([*lines, warning])
