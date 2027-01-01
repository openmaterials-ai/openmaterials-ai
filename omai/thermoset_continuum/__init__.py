"""Thermoset continuum characterization domain (chemo-rheology, DMA, CLT, LFA metrology)."""
from __future__ import annotations

import math
from typing import Any

ZERO_C_K = 273.15


def _real_finite_float(val: Any, label: str) -> float:
    if isinstance(val, (bool, complex)):
        raise ValueError(f"{label} must be a real finite scalar, got {val!r}")
    out = float(val)
    if not math.isfinite(out):
        raise ValueError(f"{label} must be finite, got {val!r}")
    return out


def celsius_to_kelvin(t_c: Any) -> float:
    """Affine conversion for absolute temperatures; refuses non-finite or < -273.15 C."""
    v = _real_finite_float(t_c, "Absolute temperature (C)")
    if v < -ZERO_C_K:
        raise ValueError(f"Absolute temperature {t_c!r} C lies below absolute zero (-273.15 C)")
    return 0.0 if v == -ZERO_C_K else (v + ZERO_C_K)


def kelvin_to_celsius(t_k: Any) -> float:
    """Affine conversion for absolute temperatures; refuses non-finite or < 0 K."""
    v = _real_finite_float(t_k, "Absolute temperature (K)")
    if v < 0.0:
        raise ValueError(f"Absolute temperature {t_k!r} K cannot be negative")
    return v - ZERO_C_K
