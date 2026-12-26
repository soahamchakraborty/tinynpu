# TinyNPU — Signed MAC Unit Specification (`tinynpu_mac`)

> **Status: APPROVED (2026-12-27) by the project owner.** No RTL, Python reference model, or tests exist for this module yet. This document is derived from `ARCHITECTURE.md` §6, §7, §10, §14 and §16 (approved D-04, D-05, D-11), and from `SKILL.md` §7–§8. Confidence: **Reasoned** — mathematical specification only; nothing has been simulated.

## 1. Purpose and beginner explanation

The **MAC (multiply-accumulate) unit** is the arithmetic heart of one processing element (PE). On each clock edge it multiplies two signed 8-bit numbers and adds the product into a 32-bit running sum called the **accumulator**:

```text
acc ← acc + (a × b)
```

Think of it like a running total on a calculator: each cycle you add one more product to the total, and a separate `acc_clear` button resets the total to zero before starting a new sum. In the full accelerator, one PE's accumulator ends up holding one element `C[i][j]` of the output matrix.

This spec covers **only the MAC arithmetic unit**. The PE's forwarding registers (`a_out`, `b_out`), the 4×4 array, the skew schedule, buffers, and the controller are specified separately (Week 3 and Month 2).

### Why sign extension matters

INT8 values are signed two's-complement numbers in the range −128 … +127. The product of two INT8 values needs 16 signed bits: the most extreme case is `(−128) × (−128) = +16384`, which fits in signed 16 bits (−32768 … +32767) but **not** in signed 8 bits. Before adding that 16-bit product to the 32-bit accumulator, it must be **sign-extended** to 32 bits (copy the sign bit into the upper 16 bits). If any operand in a SystemVerilog expression is unsigned, the whole expression becomes unsigned and negative products break silently — so signedness must be explicit in RTL and verified with negative test values.

## 2. Interface

Port names follow `SKILL.md` §7 (`_i` / `_o` suffixes, active-low `_n`); these are provisional until the owner approves them, consistent with the provisional names in `ARCHITECTURE.md` §6 and §11.

| Port | Direction | Width / type | Description |
|---|---|---|---|
| `clk_i` | in | 1 | Single clock; all state updates on the rising edge (D-05) |
| `rst_n_i` | in | 1 | Synchronous, active-low reset (D-05). Zeroes the accumulator |
| `acc_clear_i` | in | 1 | Synchronous accumulator clear for run-to-run clearing (D-05) |
| `a_i` | in | 8, signed (`logic signed [7:0]`) | Signed INT8 operand `a` |
| `b_i` | in | 8, signed (`logic signed [7:0]`) | Signed INT8 operand `b` |
| `acc_o` | out | 32, signed (`logic signed [31:0]`) | Current accumulator value (`acc_q`) |

**Internal constants (localparams, not exposed as module parameters in v1):**

- `DATA_W = 8`
- `PRODUCT_W = 2 * DATA_W = 16`
- `ACC_W = 32`

Width parameterization beyond fixed INT8 → INT32 is out of scope for v1 and belongs to Month 2 per D-11 (`ARCHITECTURE.md` §14: "Do not parameterize anything the tests do not exercise").

**No `acc_en` port.** `ARCHITECTURE.md` §6 defines `acc_clear` as the only accumulator control signal. Accumulation is inhibited by feeding zero operands, which is the approved bubble policy (D-03, A-07). Adding an enable would change the PE interface and requires a separate decision.

**Port style (D-09):** all ports are flat packed vectors; there are no arrays or unpacked interfaces.

## 3. Exact behavioral rule

Let `wrap32(x)` mean 32-bit two's-complement wraparound:

```text
wrap32(x) = ((x + 2^31) mod 2^32) - 2^31      # result in [-2147483648, +2147483647]
```

Let `P = a_i × b_i` be the **exact** integer product of the two signed INT8 values (`P ∈ [−16256, +16384]`). `P` always fits in 16 signed bits without truncation.

On **every rising edge of `clk_i`**, in priority order:

1. **Reset (highest priority):** if `rst_n_i == 0`, then `acc_q ← 0`.
2. **Clear:** else if `acc_clear_i == 1`, then `acc_q ← 0`.
3. **Accumulate:** else `acc_q ← wrap32(acc_q + P)`.

Combinational output: `acc_o = acc_q` (the current accumulator register value). There is no combinational path from `a_i`/`b_i` to `acc_o`; a new product becomes visible in `acc_o` after the next rising edge where it was sampled.

### Clarification of the open detail in `ARCHITECTURE.md` §6

`ARCHITECTURE.md` §6 notes: *"Whether clear also lets a new product in during the same cycle is a detail to specify in the PE spec."*

**This spec chooses: clear takes priority and suppresses the product in the same cycle.** When `acc_clear_i == 1`, `acc_q` becomes 0 regardless of `a_i` and `b_i`. This matches the step order in §6 (clear first, otherwise accumulate) and the controller's `CLEAR → RUN` sequence in §9. The PE spec (Week 3) must either inherit this rule or explicitly propose a different one through the decision process.

### Input sampling convention for tests

Inputs are sampled on the rising edge of `clk_i`. A cocotb testbench drives `a_i`, `b_i`, `acc_clear_i`, and `rst_n_i` after a rising edge (or at a consistent offset before the next edge) and observes the resulting `acc_o` after the following edge. This convention will be written into the test plan before RTL exists.

## 4. Reset and control behavior

- **Synchronous reset:** `rst_n_i == 0` has no effect between clock edges; it takes effect on the next rising edge. The testbench holds `rst_n_i = 0` for at least two rising edges at the start of each test, then releases it.
- **Reset vs. clear:** `rst_n_i` is the global reset; `acc_clear_i` is the normal run-to-run clear. `rst_n_i` has priority if both are asserted. Both produce `acc_q = 0`, so priority is visible only in internal structure, not in `acc_o`; it is still specified for clarity.
- **Reset does not clear forwarding registers** because this module has none (they belong to the PE spec).
- **No saturation and no overflow flag** (D-04). If a 32-bit wraparound occurs, it wraps silently according to `wrap32`. In the full accelerator, `K ≤ 131071` guarantees no overflow (`ARCHITECTURE.md` §7, A-05); forcing wraparound is therefore a standalone MAC semantics test only, not a supported accelerator workload.

## 5. Arithmetic bounds and corner cases

| Case | `a_i` | `b_i` | Exact product `P` | Notes |
|---|---|---|---|---|
| Zero operand | 0 | any | 0 | `acc_q` holds its value (A-07) |
| Largest positive product | −128 | −128 | +16384 | NaN-free; needs 16 signed bits |
| Largest negative product | −128 | +127 | −16256 | |
| Largest positive × positive | +127 | +127 | +16129 | |
| Mixed signs | −7 | +6 | −42 | Sign extension check |
| Negative accumulation | +5 | −3 | −15 | Following the above: `acc_q = −57` |
| Clear with nonzero inputs | any | any | suppressed | `acc_clear_i = 1` → `acc_q = 0` |

**Exact wraparound example (standalone semantics only):** 131071 consecutive accumulations of `(−128) × (−128) = +16384` produce `131071 × 16384 = 2^31 − 16384 = 2147479552`, which fits in INT32. The 131072nd accumulation reaches `2^31 = 2147483648`, which wraps to `−2147483648`.

## 6. Non-goals and out-of-scope items

- No registered forwarding (`a_out`, `b_out`) — PE spec, Week 3.
- No valid bits, bubble insertion, or skew logic — controller / PE specs, D-02, D-03.
- No parameterization of `DATA_W` / `ACC_W` — Month 2, D-11.
- No saturation, flags, or rounding — D-04.
- No synthesis claims; Yosys support for the chosen SystemVerilog subset is still open (D-12, A-03).

## 7. Verification implications (outline)

Per the approved workflow, the **independent Python reference model and test plan are written after this spec is approved and before any RTL**, derived only from the mathematical rule in §3.

Planned coverage (to be detailed in the test plan):

- **Directed:** reset, clear priority, zero operands, all corner cases in §5, a short hand-computed accumulation sequence with mixed signs, and the standalone INT32 wraparound case.
- **Randomized:** seeded NumPy `default_rng(seed)` INT8 operand streams (including extremes), with seed printed/logged and **exact** integer comparison against the wide-integer reference.
- **Reference model rule:** compute `a`, `b`, and `P` as Python arbitrary-precision integers (not NumPy `int8`, which wraps on multiply), apply `wrap32` explicitly, and never derive expected values from RTL output.
- **Bug-injection readiness (Month 3 / DoD):** the negative-operand and `−128 × −128` directed cases are designed to catch an accidental unsigned multiply; clear-priority and zero-operand cases catch clear/enable mistakes.

## 8. Decision and assumption references

- **D-04 (APPROVED):** INT32 wraparound, no saturation, documented `K ≤ 131071` bound (§3, §4, §5).
- **D-05 (APPROVED):** single clock, synchronous active-low `rst_n`, separate `acc_clear` (§2, §3, §4).
- **D-09 (APPROVED):** flattened packed-vector ports (§2).
- **D-11 (OPEN):** widths fixed at 8/32 in v1; parameterization deferred to Month 2 (§2).
- **D-12 / A-03 (OPEN):** Yosys SystemVerilog subset not yet tested (§6).
- **A-05 / A-07 (to validate):** no overflow within the K bound; zero-operand bubbles leave the accumulator unchanged (§4, §5).

## 9. Owner approval checklist

- [x] Port names (`clk_i`, `rst_n_i`, `acc_clear_i`, `a_i`, `b_i`, `acc_o`) and fixed 8/32-bit widths.
- [x] Priority: `rst_n_i` > `acc_clear_i` > accumulate; **clear suppresses the product in the same cycle**.
- [x] No `acc_en` port; zero operands inhibit accumulation (D-03 / A-07).
- [x] Zero-latency combinational multiply into a 32-bit accumulator register (`acc_o = acc_q`).

Approved by the project owner on 2026-12-27.
