"""cocotb tests for tinynpu_mac, derived from the approved test plan.

Spec: docs/specifications/tinynpu_mac.md (APPROVED 2026-12-27).
Test plan: docs/specifications/tinynpu_mac_test_plan.md.
Expected values come only from verification/reference_models/tinynpu_mac_model.py;
no expected value is derived from RTL output.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import NextTimeStep, ReadOnly, RisingEdge

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reference_models"))
from tinynpu_mac_model import (  # noqa: E402
    INT8_MAX,
    INT8_MIN,
    INT32_MIN,
    MacStep,
    mac_step,
    mac_reference_sequence,
)

DEFAULT_SEED = 20261227
SEED = int(os.environ.get("MAC_SEED", str(DEFAULT_SEED)))
RUN_SLOW = os.environ.get("MAC_RUN_SLOW", "0") == "1"


def acc_signed(dut) -> int:
    """Read acc_o as a signed 32-bit integer (spec §2)."""
    value = dut.acc_o.value
    if hasattr(value, "to_signed"):
        return int(value.to_signed())
    raw = int(value) & 0xFFFFFFFF
    return raw - (1 << 32) if raw & (1 << 31) else raw


def drive(dut, a: int, b: int, acc_clear: bool = False, rst_n: bool = True) -> None:
    """Drive inputs using two's-complement bit patterns for signed ports."""
    dut.rst_n_i.value = 1 if rst_n else 0
    dut.acc_clear_i.value = 1 if acc_clear else 0
    dut.a_i.value = a & 0xFF
    dut.b_i.value = b & 0xFF


async def step(dut, model_acc: int, a: int, b: int,
               acc_clear: bool = False, rst_n: bool = True) -> int:
    """Drive inputs once, then sample acc_o at the next rising edge.

    ``NextTimeStep`` leaves the read-only phase from the previous check;
    inputs are driven well before the rising edge and are applied on exactly
    one edge. Expected acc_o comes from the independent model, never RTL.
    """
    await NextTimeStep()
    expected = mac_step(model_acc, a, b, acc_clear=acc_clear, rst_n=rst_n)
    drive(dut, a, b, acc_clear=acc_clear, rst_n=rst_n)
    await RisingEdge(dut.clk_i)
    await ReadOnly()
    actual = acc_signed(dut)
    assert actual == expected, (
        f"mismatch: a={a} b={b} acc_clear={acc_clear} rst_n={rst_n} "
        f"model_acc={model_acc} expected={expected} actual={actual}"
    )
    return expected


async def start_test(dut):
    """Start the clock with reset asserted for two rising edges (plan §2)."""
    drive(dut, 0, 0, acc_clear=False, rst_n=False)
    clock = Clock(dut.clk_i, 10, unit="ns")
    clock.start(start_high=False)  # do NOT await a continuous clock task
    for _ in range(2):
        await RisingEdge(dut.clk_i)
    await ReadOnly()
    assert acc_signed(dut) == 0, "acc_o must be 0 after synchronous reset"
    # Leave the read-only phase before driving again.
    await NextTimeStep()
    drive(dut, 0, 0, acc_clear=False, rst_n=True)
    return clock


@cocotb.test(timeout_time=10, timeout_unit="us")
async def test_mac_reset_and_release(dut) -> None:
    """Check synchronous reset and accumulation after release (spec §3-4)."""
    clock = await start_test(dut)
    try:
        model_acc = await step(dut, 0, 3, 5)
        model_acc = await step(dut, model_acc, -4, 5)
        assert model_acc == -5
    finally:
        clock.stop()  # synchronous in cocotb 2.1


@cocotb.test(timeout_time=10, timeout_unit="us")
async def test_mac_clear_priority(dut) -> None:
    """Clear suppresses the product in the same cycle (spec §3)."""
    clock = await start_test(dut)
    try:
        model_acc = 0
        for a, b in [(3, 5), (-4, 5), (127, 127), (-128, -128)]:
            model_acc = await step(dut, model_acc, a, b)
        assert model_acc == 32508
        model_acc = await step(dut, model_acc, -128, -128, acc_clear=True)
        assert model_acc == 0, "clear must suppress +16384 in the same cycle"
        model_acc = await step(dut, model_acc, -128, -128)
        assert model_acc == 16384
    finally:
        clock.stop()


@cocotb.test(timeout_time=10, timeout_unit="us")
async def test_mac_reset_priority_over_clear(dut) -> None:
    """Reset dominates clear when both are asserted (spec §3-4)."""
    clock = await start_test(dut)
    try:
        model_acc = await step(dut, 0, 3, 5)
        model_acc = await step(dut, model_acc, -128, -128,
                               acc_clear=True, rst_n=False)
        assert model_acc == 0
        model_acc = await step(dut, model_acc, 1, 1)
        assert model_acc == 1
    finally:
        clock.stop()


@cocotb.test(timeout_time=10, timeout_unit="us")
async def test_mac_zero_operands_hold(dut) -> None:
    """Zero operands leave the accumulator unchanged (D-03, A-07)."""
    clock = await start_test(dut)
    try:
        model_acc = await step(dut, 0, 3, 5)
        model_acc = await step(dut, model_acc, 0, -128)
        model_acc = await step(dut, model_acc, -128, 0)
        assert model_acc == 15
    finally:
        clock.stop()


@cocotb.test(timeout_time=10, timeout_unit="us")
async def test_mac_extreme_products(dut) -> None:
    """Extreme and mixed-sign products, isolated and accumulated (spec §5)."""
    clock = await start_test(dut)
    try:
        model_acc = 0
        for a, b, expected in [
            (-128, -128, 16384),
            (-128, 127, -16256),
            (127, 127, 16129),
            (-7, 6, -42),
            (5, -3, -15),
        ]:
            model_acc = await step(dut, model_acc, 0, 0, acc_clear=True)
            model_acc = await step(dut, model_acc, a, b)
            assert model_acc == expected

        model_acc = await step(dut, model_acc, 0, 0, acc_clear=True)
        model_acc = await step(dut, model_acc, -7, 6)
        model_acc = await step(dut, model_acc, 5, -3)
        assert model_acc == -57
    finally:
        clock.stop()


@cocotb.test(timeout_time=10, timeout_unit="us")
async def test_mac_signed_sequence(dut) -> None:
    """11-step hand-computed signed sequence from the model sanity checks."""
    clock = await start_test(dut)
    try:
        steps = [
            MacStep(3, 5),
            MacStep(-4, 5),
            MacStep(127, 127),
            MacStep(-128, -128),
            MacStep(0, -128),
            MacStep(-128, 127, acc_clear=True),
            MacStep(-128, 127),
            MacStep(-7, 6),
            MacStep(5, -3),
            MacStep(0, 0, rst_n=False),
            MacStep(1, 1),
        ]
        model_acc = 0
        for stimulus, expected in zip(steps, mac_reference_sequence(steps)):
            model_acc = await step(dut, model_acc, stimulus.a, stimulus.b,
                                   acc_clear=stimulus.acc_clear,
                                   rst_n=stimulus.rst_n)
            assert model_acc == expected
        assert model_acc == 1
    finally:
        clock.stop()


@cocotb.test(
    skip=not RUN_SLOW,
    timeout_time=100,
    timeout_unit="ms",
)
async def test_mac_int32_wraparound(dut) -> None:
    """Standalone INT32 wraparound semantics (131072 edges; opt-in, spec §5)."""
    clock = await start_test(dut)
    try:
        model_acc = 0
        for _ in range(131071):
            model_acc = await step(dut, model_acc, -128, -128)
        assert model_acc == (1 << 31) - 16384
        model_acc = await step(dut, model_acc, -128, -128)
        assert model_acc == INT32_MIN
    finally:
        clock.stop()


@cocotb.test(timeout_time=100, timeout_unit="us")
async def test_mac_random_seeded(dut) -> None:
    """500 seeded random steps with exact per-cycle model comparison."""
    dut._log.info("SEED=%d iterations=500", SEED)
    clock = await start_test(dut)
    try:
        rng = np.random.default_rng(SEED)
        model_acc = 0
        for i in range(500):
            a = int(rng.integers(INT8_MIN, INT8_MAX + 1))
            b = int(rng.integers(INT8_MIN, INT8_MAX + 1))
            acc_clear = bool(rng.random() < 0.05)
            rst_n = i != 250
            if i % 37 == 0:
                a, b = -128, -128
            elif i % 53 == 0:
                a, b = -128, 127
            model_acc = await step(dut, model_acc, a, b,
                                   acc_clear=acc_clear, rst_n=rst_n)
    finally:
        clock.stop()
