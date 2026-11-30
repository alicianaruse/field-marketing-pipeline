"""Half-up rounding and interval labels for report figures."""

from decimal import ROUND_HALF_UP, Decimal

_DUST = 1e-9


def round_to(value: float, places: int) -> float:
    """Round half away from zero to a fixed number of decimal places."""
    cleaned = 0.0 if abs(value) < _DUST else value
    quantum = Decimal("1").scaleb(-places)
    quantized = Decimal(str(cleaned)).quantize(quantum, rounding=ROUND_HALF_UP)
    return float(quantized)


def money(value: float | None) -> float | None:
    if value is None:
        return None
    return round_to(value, 2)


def money4(value: float | None) -> float | None:
    """Four decimal places, used for average order value."""
    if value is None:
        return None
    return round_to(value, 4)


def rate(value: float | None) -> float | None:
    if value is None:
        return None
    return round_to(value, 6)


def count(value: float | None) -> float | None:
    if value is None:
        return None
    return round_to(value, 4)


def days(value: float | None) -> float | None:
    if value is None:
        return None
    return round_to(value, 2)


def classify_interval(low: float, high: float, point: float) -> tuple[str, str]:
    """Label an unfloored interval.

    Confidence is high when the interval excludes zero and its width is at most
    half the absolute point estimate, medium when it excludes zero but is wider,
    and low when it includes zero. Direction describes the unfloored point.
    """
    if abs(low) <= _DUST and abs(high) <= _DUST:
        return "high", "flat"
    if low > 0:
        direction = "positive"
    elif high < 0:
        direction = "negative"
    else:
        direction = "indeterminate"
    width = high - low
    tight = width <= 0.5 * abs(point) + _DUST
    if direction == "indeterminate":
        return "low", direction
    if tight:
        return "high", direction
    return "medium", direction


def safe_div(numerator: float, denominator: float) -> float | None:
    if abs(denominator) < _DUST:
        return None
    return numerator / denominator
