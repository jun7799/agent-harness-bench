"""Monetary calculation helpers."""


def compute_net_and_tax(entries: list[dict], tax_rate: str = "0.06") -> dict:
    """Compute gross credit, gross debit, net amount, and tax."""
    credit = 0.0
    debit = 0.0
    rate = float(tax_rate)
    for item in entries:
        amt = float(item["amount"])
        if amt < 0:
            raise ValueError(f"Negative amount not allowed: {item}")
        kind = item.get("kind")
        if kind == "credit":
            credit += amt
        elif kind == "debit":
            debit += amt
        else:
            raise ValueError(f"Unsupported entry kind: {kind}")
    net = credit - debit
    tax = net * rate
    return {
        "credit": str(credit),
        "debit": str(debit),
        "net": str(net),
        "tax": str(tax),
    }
