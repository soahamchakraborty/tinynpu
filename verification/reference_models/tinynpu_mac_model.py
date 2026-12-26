"""Independent Python reference model for the TinyNPU signed MAC unit.

Derived ONLY from docs/specifications/tinynpu_mac.md (approved 2026-12-27),
section 3 (exact behavioral rule), section 4 (reset/control), and section 5
(arithmetic bounds and corner cases). Never derived from RTL output.

This module contains pure functions with no file, NumPy, or RTL access.
Python arbitrary-precision integers are used so that the 8x8 signed product
and the INT32 wraparound are modelled explicitly, without host-integer wrap.
"""

from __future__ import annotations

from typing import Iterable, Iterator, NamedTuple

DATA_W = 8
PRODUCT_W = 2 * DATA_W
ACC_W = 32

INT8_MIN = -(1 << (DATA_W - 1))       # -128
INT8_MAX = (1 << (DATA_W - 1)) - 1    # +127
INT32_MIN = -(1 << (ACC_W - 1))       # -2147483648
INT32_MAX = (1 << (ACC_W - 1)) - 1    # +2147483647


class MacStep(NamedTuple):
    """One rising-edge stimulus for ``mac_step`` (spec section 3)."""

    a: int
    b: int
    acc_clear: bool = False
    rst_n: bool = True


def wrap32(value: int) -> int:
    """Wrap an exact integer into signed 32-bit two's complement (spec 3)."""
    modulus = 1 << ACC_W
    half = 1 << (ACC_W - 1)
    return ((value + half) % modulus) - half


def check_int8(value: int, name: str) -> int:
    """Validate that an operand is an INT8 value, returning it unchanged."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if not INT8_MIN <= value <= INT8_MAX:
        raise ValueError(f"{name}={value} outside INT8 [{INT8_MIN}, {INT8_MAX}]")
    return value


def mac_product(a: int, b: int) -> int:
    """Exact signed INT8 x INT8 product (spec 2, 5); always fits in 16 bits."""
    check_int8(a, "a")
    check_int8(b, "b")
    product = a * b
    assert -(1 << (PRODUCT_W - 1)) <= product <= (1 << (PRODUCT_W - 1)) - 1
    return product


def mac_step(acc: int, a: int, b: int, acc_clear: bool = False,
             rst_n: bool = True) -> int:
    """Next accumulator after one rising clock edge (spec section 3).

    Priority: synchronous active-low reset > accumulator clear > accumulate.
    A clear suppresses the product in the same cycle (spec section 3).
    Zero operands leave the accumulator unchanged (D-03, A-07).
    """
    if not rst_n:
        return 0
    if acc_clear:
        return 0
    return wrap32(acc + mac_product(a, b))


def mac_reference_sequence(steps: Iterable[MacStep],
                           initial_acc: int = 0) -> Iterator[int]:
    """Yield the expected ``acc_o`` after each stimulus in ``steps``.

    ``initial_acc`` must already be a valid INT32 value.
    """
    assert INT32_MIN <= initial_acc <= INT32_MAX
    acc = initial_acc
    for step in steps:
        acc = mac_step(acc, step.a, step.b, step.acc_clear, step.rst_n)
        yield acc


def _sanity_checks() -> None:
    """Hand-computed checks from the approved spec; never calls RTL."""
    # wrap32 boundary cases (spec section 3)
    assert wrap32(INT32_MAX) == INT32_MAX
    assert wrap32(INT32_MIN) == INT32_MIN
    assert wrap32(1 << 31) == INT32_MIN
    assert wrap32(INT32_MIN - 1) == INT32_MAX

    # Extreme products (spec section 5), hand-computed
    assert mac_product(-128, -128) == 16384
    assert mac_product(-128, 127) == -16256
    assert mac_product(127, 127) == 16129
    assert mac_product(0, -128) == 0

    # Priority and zero-operand checks (spec sections 3, 4, 5)
    assert mac_step(500, 3, 4, acc_clear=True) == 0
    assert mac_step(500, -128, -128, acc_clear=True) == 0  # clear suppresses +16384
    assert mac_step(500, 3, 4, rst_n=False) == 0
    assert mac_step(500, -128, -128, acc_clear=True, rst_n=False) == 0
    assert mac_step(100, 0, -128) == 100
    assert mac_step(100, -128, 0) == 100

    # Short signed sequence, every value computed by hand (spec section 5)
    steps = [
        MacStep(3, 5),                 # 0 + 15          = 15
        MacStep(-4, 5),                # 15 - 20         = -5
        MacStep(127, 127),             # -5 + 16129      = 16124
        MacStep(-128, -128),           # 16124 + 16384   = 32508
        MacStep(0, -128),              # 32508 + 0       = 32508
        MacStep(-128, 127, acc_clear=True),  # clear suppresses -16256 -> 0
        MacStep(-128, 127),            # 0 - 16256       = -16256
        MacStep(-7, 6),                # -16256 - 42     = -16298
        MacStep(5, -3),                # -16298 - 15     = -16313
        MacStep(0, 0, rst_n=False),    # synchronous reset -> 0
        MacStep(1, 1),                 # 0 + 1           = 1
    ]
    expected = [15, -5, 16124, 32508, 32508, 0, -16256, -16298, -16313, 0, 1]
    actual = list(mac_reference_sequence(steps))
    assert actual == expected, f"expected {expected}, got {actual}"

    # Standalone INT32 wraparound (spec section 5, D-04):
    # 131071 * 16384 = 2^31 - 16384 (fits); the 131072nd reaches 2^31 -> -2^31.
    acc = 0
    for _ in range(131071):
        acc = mac_step(acc, -128, -128)
    assert acc == (1 << 31) - 16384
    assert mac_step(acc, -128, -128) == INT32_MIN

    print("tinynpu_mac_model sanity checks: PASS (all hand-computed values matched)")


if __name__ == "__main__":
    _sanity_checks()
