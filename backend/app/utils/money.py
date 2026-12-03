from decimal import Decimal, ROUND_HALF_UP

TWO_PLACES = Decimal("0.01")
THREE_PLACES = Decimal("0.001")


def to_decimal(value: Decimal | int | float | str | None, default: str = "0.00") -> Decimal:
    if value is None:
        return Decimal(default)
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def quantize_money(value: Decimal | int | float | str | None) -> Decimal:
    return to_decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def quantize_litres(ml: int) -> Decimal:
    return (Decimal(ml) / Decimal(1000)).quantize(THREE_PLACES, rounding=ROUND_HALF_UP)


def compute_daily_charge(quantity_ml: int, price_per_litre: Decimal | int | str) -> Decimal:
    if quantity_ml <= 0:
        return Decimal("0.00")
    litres = Decimal(quantity_ml) / Decimal(1000)
    price = to_decimal(price_per_litre)
    return (litres * price).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def format_inr(amount: Decimal | int | float | str | None, include_symbol: bool = True) -> str:
    """Format Decimal as Indian Rupee currency with Indian comma grouping (e.g. ₹1,23,456.78)."""
    value = quantize_money(amount)
    negative = value < 0
    abs_val = abs(value)
    integer_part, frac_part = f"{abs_val:.2f}".split(".")

    if len(integer_part) > 3:
        last_three = integer_part[-3:]
        rest = integer_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted_int = ",".join(groups) + "," + last_three
    else:
        formatted_int = integer_part

    prefix = "-" if negative else ""
    symbol = "₹" if include_symbol else ""
    return f"{prefix}{symbol}{formatted_int}.{frac_part}"
