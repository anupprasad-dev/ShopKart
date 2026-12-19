from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def split_amount(amount, percent):
    """
    Splits a sale amount into (platform commission, seller amount).
    Example: split_amount(Decimal("999.00"), Decimal("10")) -> (Decimal("99.90"), Decimal("899.10"))

    The seller amount is "amount - commission", so the two parts always add up
    to the exact total with no paisa lost to rounding. Used by orders (Step 6).
    """
    amount = Decimal(amount)
    percent = Decimal(percent)
    if amount < 0:
        raise ValueError("amount cannot be negative")
    if not Decimal("0") <= percent <= Decimal("100"):
        raise ValueError("percent must be between 0 and 100")
    commission = (amount * percent / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
    return commission, amount - commission
