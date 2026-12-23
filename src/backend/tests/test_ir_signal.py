"""Tests del Value Object IRSignal (código NEC del YS-IRTM)."""
from __future__ import annotations

import pytest

from domain.exceptions import InvalidValueError
from domain.value_objects import IRSignal


def test_nec_code_roundtrip_and_hex() -> None:
    signal = IRSignal.from_bytes([0x1C, 0x2F, 0x33])
    assert signal.code == (0x1C, 0x2F, 0x33)
    assert signal.hex == "1C 2F 33"
    assert signal.protocol == "NEC"


@pytest.mark.parametrize("code", [[0, 255], [0, 255, 69, 1], [0, 256, 1], [-1, 0, 0], [0, 0, True]])
def test_invalid_codes_are_rejected(code: list[int]) -> None:
    with pytest.raises(InvalidValueError):
        IRSignal.from_bytes(code)
