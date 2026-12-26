# TinyNPU — MAC Unit Test Plan (`tinynpu_mac`)

> **Status: APPROVED (2026-12-27); implemented and passing simulation (Verified).** Written from the approved `tinynpu_mac.md` **before any RTL existed**, per the owner-approved workflow change in `DESIGN_LOG.md`.

## 1. Independence rules

- Expected values come **only** from `verification/reference_models/tinynpu_mac_model.py`, which is derived from `docs/specifications/tinynpu_mac.md` §3–§5.
- **Never** derive an expected value from RTL output, and **never** edit the model or spec to make a failing test pass (`ENGINEERING_WORKFLOW.md` §4 rule 4).
- Integer comparisons are **exact**; no tolerances (D-04, `SKILL.md` §8).
- On mismatch, print the cycle index, stimulus `(a, b, acc_clear, rst_n)`, expected `acc_o`, actual `acc_o`, and the seed if randomized.

## 2. Testbench timing convention

From spec §3–§4:

- Clock period 10 ns (`Clock(..., unit="ns")` via the standard cocotb clock helper; `clock.start()` called **without `await`**, `clock.stop()` called without `await`, per the Week 1 finding in `DESIGN_LOG.md`).
- At the start of every test, hold `rst_n_i = 0` for **at least two rising edges**; drive `a_i = 0`, `b_i = 0`, `acc_clear_i = 0` during this sequence. Check `acc_o == 0` before releasing reset.
- Drive inputs **before** a rising edge, then sample `acc_o` in the `ReadOnly()` phase of that same edge. Specifically: `await NextTimeStep()` to leave the previous read-only phase, set `rst_n_i`/`acc_clear_i`/`a_i`/`b_i`, `await RisingEdge(dut.clk_i)`, then `await ReadOnly()` and read `acc_o`. Each stimulus is applied on exactly one edge, matching `acc_o = acc_q` in spec §3. (cocotb 2.1 forbids driving during `ReadOnly` and forbids `await ReadWrite()` directly from `ReadOnly`; see `DESIGN_LOG.md` for the three testbench-only mistakes corrected.)
- Every test has a timeout so a hung simulation fails rather than hangs (`SKILL.md` §8).

Signal names: `clk_i`, `rst_n_i`, `acc_clear_i`, `a_i`, `b_i`, `acc_o` (spec §2, approved).

## 3. Directed tests (one behavior per test)

| Test name | Stimulus | Exact expected behavior | Spec / decision |
|---|---|---|---|
| `test_mac_reset_and_release` | Hold `rst_n_i=0` for 2 edges with nonzero `a_i/b_i`; release with `(3, 5)` then `(-4, 5)` | `acc_o=0` during reset; `15`, then `-5` after release | §3, §4, D-05 |
| `test_mac_clear_priority` | Build `acc=32508`; assert `acc_clear_i=1` with `(-128, -128)` | `acc_o=0`, **not** `+16384` (clear suppresses product) | §3 |
| `test_mac_reset_priority_over_clear` | Build nonzero `acc`; assert `rst_n_i=0` and `acc_clear_i=1` together with `(-128, -128)` | `acc_o=0` (same output as clear; priority documented) | §3, §4 |
| `test_mac_zero_operands_hold` | Build nonzero `acc`; feed `(0, -128)` and `(-128, 0)` | `acc_o` unchanged on both edges | §5, D-03, A-07 |
| `test_mac_extreme_products` | Clear before each pair: `(-128,-128)`, `(-128,127)`, `(127,127)`, `(-7,6)`, `(5,-3)`; then one contiguous mixed-sign pair `(-7,6)` followed by `(5,-3)` | `16384`, `-16256`, `16129`, `-42`, `-15` in isolation; then `-42`, `-57` when accumulated | §5, D-04 |
| `test_mac_signed_sequence` | The 11-step hand-computed sequence in model `_sanity_checks()` | `[15, -5, 16124, 32508, 32508, 0, -16256, -16298, -16313, 0, 1]` | §3, §5 |
| `test_mac_int32_wraparound` (slow, opt-in) | 131071 accumulations of `(-128,-128)`, then one more | `2147479552`, then `-2147483648` | §5, D-04 |

`test_mac_extreme_products` clears before each pair so every product is checked in isolation, then checks one contiguous mixed-sign accumulation (`-42` then `-57`). All expectations still come from the model.

**Note on the wraparound test:** with 8-bit inputs, the fastest possible route to INT32 overflow is `+16384` per edge, requiring **131072 clock edges**. That is a standalone MAC semantics check only — `K ≤ 131071` means the full accelerator never overflows (A-05). The Python model verifies wraparound instantly; the RTL check is **slow / opt-in** (`MAC_RUN_SLOW=1`) so it does not slow the normal regression. Both the default (skip) and opt-in (pass) runs are recorded in `DESIGN_LOG.md`.

## 4. Randomized test

| Test name | Stimulus | Expectation |
|---|---|---|
| `test_mac_random_seeded` | `np.random.default_rng(seed)` generating 500 steps of `(a_i, b_i)` in `[−128, 127]`, plus occasional `acc_clear_i=1` and a documented reset mid-stream; seed printed at start and overridable from the environment | Compare `acc_o` **every cycle** against `mac_step()` / `mac_reference_sequence()`; exact equality, print seed and first mismatch |

Seed policy: default fixed seed for reproducibility, printed on every run (e.g. `SEED=20261227`); accept an environment variable so any failing run can be replayed exactly (`SKILL.md` §8). The random draw explicitly includes the extreme values `−128` and `+127` so negative/extreme coverage is not left to chance.

## 5. Bug-injection readiness (definition of done)

Planned deliberate RTL bugs to be injected later (Month 3 / `ENGINEERING_WORKFLOW.md` §11), each expected to be caught by the directed tests above:

1. **Signed × signed made unsigned** (e.g. dropping `signed` on `a_i`/`b_i`) → must be caught by negative-operand and `−128 × −128` cases.
2. **Missing sign extension** of the 16-bit product to 32 bits (zero-extension instead) → must be caught by negative products such as `−128 × 127 = −16256` in `test_mac_extreme_products` / `test_mac_signed_sequence`. (The positive `−128 × −128 = +16384` case does not catch this.)
3. **Clear allows product in the same cycle** → must be caught by `test_mac_clear_priority`.
4. **Zero bubbles not benign** (e.g. clear on zero operand) → must be caught by `test_mac_zero_operands_hold` (A-07).

All four injections were executed on an isolated copy of the RTL (`/home/soaham/tinynpu-inject/`, never on the repo RTL) after the clean RTL passed; each was caught by its targeted directed test, and the sandbox RTL was restored byte-for-byte. Full results: `DESIGN_LOG.md` (2026-12-27 bug-injection entry).

## 6. Command and evidence conventions (for the future RTL step)

- Lint: `verilator --lint-only -Wall <rtl>/tinynpu_mac.sv` (D-13 Verilator 5.054).
- Simulate: cocotb 2.1.0 + Verilator 5.054 + Python 3.14.4 + NumPy 2.5.5 via a Makefile with `--trace --trace-structs`; log saved under `simulation/` or `verification/cocotb/` with exact command, seed, and `TESTS/PASS/FAIL/SKIP` summary.
- Waveform inspection in GTKWave 3.3.126 on a passing case: inspect `clk_i`, `rst_n_i`, `acc_clear_i`, `a_i`, `b_i`, `acc_o` at the reset/clear and `−128 × −128` edges.
- Yosys 0.52 synthesis is **out of scope** for Week 2 (Month 2, D-12 / A-03).

## 7. Out of scope

PE forwarding registers (`a_out`, `b_out`), skew/bubble generation, systolic array timing, buffers, controller, top-level `C = A × B`, synthesis, and performance claims.

## 8. Owner review checklist

- [x] Timing convention: drive before a rising edge, sample `acc_o` in `ReadOnly()` of that edge (one-edge latency).
- [x] Directed case list, including clear priority and the 11-step signed sequence.
- [x] Randomized test: 500 seeded steps, exact per-cycle comparison, seed logged.
- [x] Slow opt-in INT32 wraparound test with 131072 edges.
- [x] Four planned bug-injection checks executed on an isolated RTL copy; all caught, RTL restored.
- [x] GTKWave signal-by-signal review via `dump.gtkw` (owner confirmed values match).
