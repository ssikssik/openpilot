"""Scalar-only operations for Hyundai float-valued control/HUD fields."""
from collections.abc import Sequence

from numpy import interp


def clip_float(value: float, lower: float, upper: float) -> float:
  # Match float(np.clip(...)) for float inputs, including NaN, reversed bounds
  # and signed zero. Array and integer clip operations keep their NumPy path.
  if value != value:
    return float(value)
  if lower != lower:
    return float(lower)
  if upper != upper or lower > upper:
    return float(upper)
  return float(lower if value < lower else upper if value > upper else value)


def interp_float(value: float, xp: Sequence[float], fp: Sequence[float]) -> float:
  """Retain the existing controller interpolation, including platform rounding."""
  return float(interp(value, xp, fp))
