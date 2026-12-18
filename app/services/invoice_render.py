"""Plain-text rendering of an invoice (the PDF service consumes this)."""

from sqlalchemy.orm import Session

from app.i18n import t
from app.i18n.formatting import format_date, format_hours, format_money
from app.models import Client, Firm, Invoice, Matter


def render_text(session: Session, firm: Firm, invoice: Invoice) -> str:
    """Render an invoice as localised plain text for the PDF service.

    Labels, dates and money use the firm's locale (not the client's). Drafts have no number and are labelled
    as drafts. Loads matter and client with session.get, so callers must pass an already firm-checked invoice.
    """
    matter = session.get(Matter, invoice.matter_id)
    client = session.get(Client, matter.client_id)
    loc = firm.locale

    def money(x: float) -> str:
        """Format an amount in the invoice currency and firm locale."""
        return format_money(x, invoice.currency, loc)

    title = t("invoice.title", loc)
    if invoice.number is None:
        title = f"{title} ({t('invoice.draft', loc)})"

    out = [firm.name, title]
    if invoice.number:
        out.append(f"{t('invoice.number', loc)}: {invoice.number}")
    if invoice.issued_on:
        out.append(f"{t('invoice.date', loc)}: {format_date(invoice.issued_on, loc)}")
    if invoice.due_on:
        out.append(f"{t('invoice.due', loc)}: {format_date(invoice.due_on, loc)}")
    out.append(f"{t('invoice.bill_to', loc)}: {client.name}")
    out.append(f"{t('invoice.matter', loc)}: {matter.title}")
    out.append("")
    for line in invoice.lines:
        qty = format_hours(line.quantity, loc) if line.kind == "time" else "1"
        out.append(f"  {line.description:<40} {qty:>6} x {money(line.unit_price):>12} = {money(line.amount):>12}")
    out.append("")
    out.append(f"{t('invoice.subtotal', loc)}: {money(invoice.subtotal)}")
    out.append(f"{t('invoice.tax', loc)}: {money(invoice.tax)}")
    out.append(f"{t('invoice.total', loc)}: {money(invoice.total)}")
    if invoice.amount_paid:
        out.append(f"{t('invoice.paid', loc)}: {money(invoice.amount_paid)}")
        out.append(f"{t('invoice.balance', loc)}: {money(invoice.balance_due)}")
    return "\n".join(out)
