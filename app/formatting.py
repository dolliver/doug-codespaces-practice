from datetime import date


def format_date(d: date, locale: str = "en_US") -> str:
    return d.strftime("%m/%d/%Y")


def format_money(amount: float, currency: str = "USD", locale: str = "en_US") -> str:
    return f"${amount:,.2f}"


def render_invoice_text(firm: dict, invoice: dict) -> str:
    issued = date.fromisoformat(invoice["issued_on"])
    lines = [
        f"{firm['name']}",
        f"Invoice {invoice['number']}",
        f"Date: {format_date(issued, firm['locale'])}",
        f"Subtotal: {format_money(invoice['subtotal'], locale=firm['locale'])}",
        f"Tax: {format_money(invoice['tax'], locale=firm['locale'])}",
        f"Total: {format_money(invoice['total'], locale=firm['locale'])}",
    ]
    return "\n".join(lines)
