# TinyNPU — Architecture (Draft v0.1)

> **Status: proposal.** Nothing described here is implemented or verified. Latency and utilization formulas are *analytical derivations*, not measurements. No area, power, timing, or performance results exist.

## 0. How to read this document

Every architectural statement carries one of three labels:

- **PROPOSED (D-xx):** our recommended choice. Needs the owner's approval before RTL begins.
- **OPEN (D-xx):** undecided. Alternatives are listed with a recommendation.
- **ASSUMPTION (A-xx):** something we believe but must validate during implementation.

Section 16 collects them all. Terminology is defined in `PROJECT_OVERVIEW.md` §12. In this document:

- **N** = array dimension (initially 4). The array has N × N PEs.
- **K** = inner dimension of the product (columns of A = rows of B).
- **Tile** = one N × N block of C computed in one run, with inner dimension K.
- **Cycle** = one clock period.

## 1. Scope of the v1 architecture

Computes one tile: C (N×N, INT32) = A (N×K, INT8) × B (K×N, INT8). Matrices larger than N×N, or with larger K than the buffers allow, are the host's responsibility (software tiling; APPROVED, D-10). Not in v1: activation, requantization, saturation, bus protocols, DMA, CPU.

## 2. Background concepts

**Matrix multiplication.** C[i][j] = Σ over k of A[i][k] · B[k][j]. Each output needs K multiplications and K additions, and every A and B element is reused N times.

**Systolic array.** Instead of fetching operands from memory for every MAC, operands are passed between neighboring PEs each cycle. Data enters at the edges, flows through the grid, and each value is used by many PEs. This keeps memory traffic low and wiring local (Kung, 1982).

**Dataflow** describes what stays put in each PE and what moves:

| Dataflow | Stays in PE | Moves | Notes |
|---|---|---|---|
| **Output-stationary** | Partial sum (accumulator) | A and B | No partial-sum traffic; simple PE; results must be read out afterward |
| Weight-stationary | One weight (B element) | A and partial sums | Reuses weights; partial sums move between PEs (as in the TPU, Jouppi et al. 2017) |
| Input-stationary | One input (A element) | B and partial sums | Symmetric to weight-stationary |

**PROPOSED (D-01): output-stationary** for v1. Rationale: each PE's accumulator holds exactly one C element, so correctness is easy to reason about and test; PEs need no partial-sum input; it suits a first project. Trade-off: all of A and B must stream through, and results need a readout step. Weight-stationary is a candidate for the Month 3 exploration (study-level).

## 3. High-level architecture

```mermaid
flowchart LR
    Host["Host: Python / cocotb testbench (v1)"]
    subgraph TOP["tinynpu_top (planned)"]
        CTRL["Controller (FSM)"]
        ABUF["A buffer (INT8)"]
        BBUF["B buffer (INT8)"]
        ARR["N x N systolic array (N = 4)"]
        CBUF["C buffer (INT32)"]
    end
    Host -- "load A" --> ABUF
    Host -- "load B" --> BBUF
    Host -- "start, k_len" --> CTRL
    CTRL -- "read addresses / enables" --> ABUF
    CTRL -- "read addresses / enables" --> BBUF
    CTRL -- "acc_clear" --> ARR
    ABUF -- "A row streams" --> ARR
    BBUF -- "B column streams" --> ARR
    ARR -- "N x N accumulators" --> CBUF
    CTRL -- "capture" --> CBUF
    CBUF -- "read results" --> Host
    CTRL -- "busy, done" --> Host
```

## 4. Block-level explanation

| Block | Responsibility | Status |
|---|---|---|
| **MAC / PE** | acc ← acc + a×b; forward a and b to neighbors | Planned |
| **Systolic array** | N×N PEs connected so A moves left→right and B top→bottom | Planned |
| **A buffer / B buffer** | Hold input matrices; supply one INT8 value per row (A) or column (B) per cycle | Planned |
| **C buffer** | Holds the N×N INT32 results after a run so the host can read them | Planned |
| **Controller** | Sequences clear → stream → capture → done; generates addresses and the skew schedule | Planned |
| **Top level** | Wires blocks; exposes the host-facing interface | Planned |

## 5. The 4×4 systolic array

```mermaid
flowchart LR
    A0["A row 0"] --> P00
    A1["A row 1"] --> P10
    A2["A row 2"] --> P20
    A3["A row 3"] --> P30
    B0["B col 0"] -.-> P00
    B1["B col 1"] -.-> P01
    B2["B col 2"] -.-> P02
    B3["B col 3"] -.-> P03

    P00["PE 0,0"] --> P01["PE 0,1"] --> P02["PE 0,2"] --> P03["PE 0,3"]
    P10["PE 1,0"] --> P11["PE 1,1"] --> P12["PE 1,2"] --> P13["PE 1,3"]
    P20["PE 2,0"] --> P21["PE 2,1"] --> P22["PE 2,2"] --> P23["PE 2,3"]
    P30["PE 3,0"] --> P31["PE 3,1"] --> P32["PE 3,2"] --> P33["PE 3,3"]

    P00 -.-> P10 -.-> P20 -.-> P30
    P01 -.-> P11 -.-> P21 -.-> P31
    P02 -.-> P12 -.-> P22 -.-> P32
    P03 -.-> P13 -.-> P23 -.-> P33
```

*Solid arrows: A data moving right. Dashed arrows: B data moving down.* PE(i,j) accumulates C[i][j].

**Why skew is needed.** PE(i,j) must multiply A[i][k] and B[k][j] for the *same k* in the same cycle. Because values take one cycle to hop between PEs, row i of A is delayed by i cycles and column j of B by j cycles at the array edge. The result is a diagonal "wavefront" of useful work.

**PROPOSED (D-02): skew is created by the controller's read schedule**, not by triangular shift registers inside the array. Row i of the A buffer starts being read i cycles after the start of streaming; column j of the B buffer starts j cycles after. This keeps the array a pure grid of identical PEs. Alternative: skew registers at the array input (more flops, simpler controller).

**PROPOSED (D-03): pipeline bubbles are filled with zeros** (the buffer output is forced to 0 outside its K-cycle window) rather than carrying a valid tag with each datum. In an output-stationary array a zero operand adds 0 to the accumulator, so extra cycles are harmless and PEs need no valid logic. Trade-off: toggling zeros wastes some dynamic power (not measured, only noted). Alternative: valid bits per PE.

### Timing rule (derived, ASSUMPTION A-01)

Define **cycle 0** as the first cycle in which A[0][0] and B[0][0] are present at the inputs of PE(0,0). With each PE registering its forwarded outputs (one cycle per hop):

- A[i][k] reaches the edge of row i at cycle k + i, and reaches PE(i,j) at cycle **k + i + j**.
- B[k][j] reaches the edge of column j at cycle k + j, and reaches PE(i,j) at cycle **k + i + j**.

Both operands meet at PE(i,j) in the same cycle, as required. Worked example, N = 4, K = 4:

| Cycle t | PE(0,0) works on k | PE(1,1) works on k | PE(3,3) works on k |
|---|---|---|---|
| 0 | 0 | – | – |
| 1 | 1 | – | – |
| 2 | 2 | 0 | – |
| 3 | 3 | 1 | – |
| 4 | – | 2 | – |
| 5 | – | 3 | – |
| 6 | – | – | 0 |
| 7 | – | – | 1 |
| 8 | – | – | 2 |
| 9 | – | – | 3 |

The final MAC (PE(N−1,N−1), k = K−1) happens in cycle (K−1) + 2(N−1) = K + 2N − 3, so a run needs **K + 2N − 2** compute cycles (10 for N = K = 4). This must be confirmed against the Python model and by waveform inspection (A-01), since exact timing depends on register placement.

## 6. Processing element and MAC operation

**Behavior (PROPOSED):** on each rising clock edge, when not in reset:

1. If `acc_clear` is asserted: acc ← 0.
2. Otherwise: acc ← acc + sign_extend(a_in × b_in).
3. Always: a_out ← a_in and b_out ← b_in (registered forwarding).

Clear takes priority over accumulation. (Whether clear also lets a new product in during the same cycle is a detail to specify in the PE spec.)

| Signal | Dir | Width | Meaning |
|---|---|---|---|
| `clk` | in | 1 | Clock |
| `rst_n` | in | 1 | Synchronous active-low reset (D-05) |
| `acc_clear` | in | 1 | Synchronously zero the accumulator |
| `a_in` | in | 8, signed | A operand from left neighbor/edge |
| `b_in` | in | 8, signed | B operand from top neighbor/edge |
| `a_out` | out | 8, signed | Registered copy of `a_in` for right neighbor |
| `b_out` | out | 8, signed | Registered copy of `b_in` for bottom neighbor |
| `acc_out` | out | 32, signed | Current accumulator value |

Signal names are provisional until the PE specification is approved. Ports are flattened packed vectors (D-09).

## 7. Signed arithmetic and overflow

- INT8 range: −128 … 127. Product of two INT8 values: range −16256 … +16384 (the maximum, +16384, comes from (−128) × (−128)). This fits in 16 signed bits.
- The product is sign-extended to 32 bits before adding. Mixing signed and unsigned operands in SystemVerilog expressions silently changes the result (the whole expression becomes unsigned), so signedness must be explicit in the RTL and tested with negative operands.
- **Overflow bound (derived, A-05):** the largest possible accumulated magnitude after K products is K × 16384. INT32 holds up to 2³¹ − 1, so no overflow is possible when **K ≤ 131071**. K_MAX will be far smaller than this because of buffer size.

**PROPOSED (D-04): INT32 two's-complement wraparound, no saturation, no overflow flag** in v1, with the K bound documented. Alternatives: saturating accumulator (adds logic and changes the reference model), sticky overflow flag (extra state). Since K_MAX is small, overflow cannot occur in supported configurations; the reference model should still compare against a wider-integer computation to *prove* this in tests.

## 8. Input, weight, and output storage

- **A buffer:** N banks (one per array row) × up to K_MAX INT8 entries. **B buffer:** N banks (one per column) × K_MAX INT8 entries. Naming: "weights" correspond to B in a neural-network layer, though in this dataflow both matrices stream.
- **C buffer:** N × N INT32 entries holding the results of the last completed run.
- **Accumulators** live inside the PEs.

**PROPOSED (D-06):** at the end of a run the controller captures all N × N accumulators into the C buffer in one cycle. This decouples readout from computation and lets a later version start the next tile while the host reads the previous results. Cost: extra N × N × 32 = 512 bits of storage for N = 4. Alternative: the host reads accumulators directly through a read mux (less storage; blocks the next run until read).

**PROPOSED (D-07):** buffers are implemented as plain registers/arrays in RTL, with simple synchronous write and read ports. SRAM macros and memory compilers are out of scope. Synchronous-read buffers return data one cycle after the address; the controller must account for that latency in its schedule.

## 9. Controller responsibilities

- Accept `start` and `k_len` (1 ≤ k_len ≤ K_MAX).
- Assert `busy` from start until results are captured; assert `done` when the C buffer is valid.
- Clear the accumulators before streaming.
- Generate per-row (A) and per-column (B) read addresses, delayed by the skew schedule (D-02), and force zeros outside each window (D-03).
- Count K + 2N − 2 streaming cycles, then trigger capture.
- Ignore `start` while busy (behavior to be specified and tested).

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> CLEAR: start
    CLEAR --> RUN: accumulators cleared
    RUN --> CAPTURE: streamed K + 2N - 2 cycles
    CAPTURE --> DONE: C buffer written
    DONE --> IDLE: result read or new start
```

Exact FSM encoding, handling of `start` in DONE, and error cases belong in the controller specification (`docs/specifications/`).

## 10. Clock and reset assumptions

**PROPOSED (D-05):**

- One clock domain, one clock `clk`, rising-edge triggered. No clock gating, no multiple clocks in v1.
- Synchronous, active-low reset `rst_n`, applied to control state and (at least) accumulators. Data-path pipeline registers (`a_out`, `b_out`) may or may not be reset; this is decided in the PE spec and tested either way.
- A separate synchronous `acc_clear` zeros accumulators between runs; reset is not used for that.
- The simulation testbench holds reset for several cycles at start and checks outputs after release.

Why synchronous: simple, behaves predictably in cycle-based simulation, and works on FPGAs and ASIC flows. Asynchronous reset is a valid alternative that may matter for later physical-design work; revisit then.

## 11. Interfaces between modules

**Host-facing top-level interface (PROPOSED, D-08; names provisional):**

| Signal group | Signals | Notes |
|---|---|---|
| Clock/reset | `clk`, `rst_n` | |
| Control | `start` (pulse), `k_len`, `busy`, `done` | `done` stays high until the next `start` (to be confirmed in spec) |
| Load A | `a_wr_en`, `a_wr_row`, `a_wr_addr`, `a_wr_data[7:0]` | One element per write |
| Load B | `b_wr_en`, `b_wr_col`, `b_wr_addr`, `b_wr_data[7:0]` | One element per write |
| Read C | `c_rd_row`, `c_rd_col`, `c_rd_data[31:0]` | Valid only when `done` is high |

This is intentionally a plain register/memory-style interface, not AXI, Wishbone, or any standard bus; a bus wrapper is a later, separate step (D-15).

**Internal interfaces:**

- Controller → buffers: read enable and address per bank.
- A buffer → array: N values of INT8 (one per row); B buffer → array: N values of INT8 (one per column), with zeros outside the K-cycle window.
- Controller → array: `acc_clear`.
- Array → C buffer: N × N accumulator values; controller → C buffer: `capture`.

**PROPOSED (D-09): port style.** Multi-element ports are flattened packed vectors (e.g., one wide vector for N × 8 bits) rather than arrays of ports. Rationale: simplest to drive from cocotb and portable across Verilator and Yosys. Index ordering will be documented in each module spec.

## 12. Matrix multiplication execution flow

```mermaid
sequenceDiagram
    participant H as Host (cocotb)
    participant C as Controller
    participant B as Buffers
    participant S as Systolic array
    H->>B: write A and B
    H->>C: start, k_len
    C->>S: acc_clear
    loop K + 2N - 2 cycles
        C->>B: skewed read addresses
        B->>S: A row values and B column values (zeros outside window)
    end
    C->>B: capture accumulators into C buffer
    C-->>H: done
    H->>B: read C
    H->>H: compare against NumPy reference
```

## 13. Latency and throughput considerations

All of the following are **analytical, not measured**:

- Compute latency of one tile: K + 2N − 2 cycles (A-01), excluding buffer loading, capture, and host overhead.
- Peak parallelism: N² MACs per cycle (16 for N = 4), only when every PE has useful data.
- Single-tile utilization: (N² · K) useful MACs over N² PEs × (K + 2N − 2) cycles = **K / (K + 2N − 2)** (40% for N = K = 4). The idle time is the pipeline fill and drain of the skewed wavefront.
- Utilization improves with larger K, or by overlapping the next tile's fill with the current tile's drain (a future optimization, not in v1).
- Real throughput depends on clock frequency, loading time, and host interface — none of which are known yet.

## 14. Potential parameterization

**OPEN (D-11).** Candidate parameters: `N` (array dimension), `DATA_W` (8), `ACC_W` (32), `K_MAX` (buffer depth). **Recommendation:** write the array with `N` as a parameter from the start (Month 1; check N = 2 and N = 4), and add `DATA_W`, `ACC_W`, and `K_MAX` in Month 2, verifying more than one configuration. Do not parameterize anything the tests do not exercise. Fixed for now: signed INT8 inputs, INT32 accumulation, one dataflow.

## 15. Future RISC-V integration (not designed now)

RISC-V is an instruction-set architecture; TinyNPU does not implement it. A future integration would attach TinyNPU to an *existing* RISC-V core's system. **OPEN (D-15), decided in the Month 3 feasibility study.** Options:

| Option | Idea | Notes |
|---|---|---|
| Memory-mapped peripheral | CPU writes/reads TinyNPU registers and buffers over a bus (e.g., Wishbone, AXI-Lite, or the core's native bus) | Most conventional; matches the D-08 interface; **recommended starting point** |
| Custom instruction / coprocessor interface | Tightly coupled to the CPU pipeline | Needs a core that exposes such an interface; more complex |
| Co-simulation with software only | Keep Python as host | Already our v1 setup |

Candidate open-source cores to *evaluate* (not selected, licenses to be checked): PicoRV32, Ibex, VexRiscv. Vector-processing extensions (the RISC-V "V" extension) are a separate exploration, not a TinyNPU requirement.

## 16. Decision and assumption register

*Status updated 2026-12-23 by project owner decision.*

**Approved (2026-12-23):**

| ID | Decision |
|---|---|
| D-01 | Output-stationary dataflow |
| D-02 | Skew generated by controller read schedule |
| D-03 | Fill pipeline bubbles with zeros; no valid tags |
| D-04 | INT32 wraparound; no saturation; documented K bound |
| D-05 | Single clock; synchronous active-low `rst_n`; separate `acc_clear` |
| D-06 | Capture accumulators into a C buffer at end of run |
| D-07 | Register/array-based buffers; synchronous ports |
| D-08 | Plain register/memory-style host interface (no bus protocol) |
| D-09 | Flattened packed-vector ports |
| D-10 | How to handle K > K_MAX and matrices larger than N×N: v1 computes one tile per run; host does tiling in software; consider an "accumulate without clearing" mode later |
| D-13 | Week 1 development toolchain pins: Python 3.14.4, Verilator 5.054, cocotb 2.1.0, NumPy 2.5.5, and Yosys 0.52; GTKWave 3.3.126 recorded as a supporting tool |

**Open (alternatives documented; recommendation given):**

| ID | Question | Recommendation |
|---|---|---|
| D-11 | Which parameters to expose and when | N from Month 1; widths and K_MAX in Month 2 |
| D-12 | How to run SystemVerilog through Yosys (native `read_verilog -sv`, `sv2v`, or a SystemVerilog frontend plugin) | Try native first on a restricted SV subset; escalate only if it fails |
| D-15 | RISC-V integration style | Deferred to Month 3 study |

**Approved (previously deferred):**

| ID | Question | Status |
|---|---|---|
| D-14 | Open-source license | **APPROVED (2026-12-27): Apache License, Version 2.0**; `LICENSE` added. |

**Assumptions to validate:**

| ID | Assumption | How to validate |
|---|---|---|
| A-01 | Timing rule and K + 2N − 2 latency hold with registered forwarding | Python cycle model plus waveform inspection |
| A-02 | Verilator + cocotb versions chosen work together on the owner's OS (on Windows, WSL2 is the usual route) | Week 1 smoke test |
| A-03 | Yosys can parse the SystemVerilog subset we use | First synthesis attempt (Month 2) |
| A-04 | Register-based buffers are acceptable for small N and K_MAX | Record Yosys statistics; no PPA claims |
| A-05 | No overflow for K ≤ 131071 | Extreme-value tests against a wide-integer reference |
| A-06 | The three-month plan fits the owner's weekly time | Review at each month's end |
| A-07 | Zero-filled bubbles leave accumulators unchanged | Directed tests with idle cycles |

## 17. Verification implications

The independent NumPy reference (INT8 inputs promoted to wide integers before multiplying) defines correct results. Required test themes: all zeros; identity-like patterns; all −128 and all +127; mixed signs; random matrices with logged seeds; K = 1, K = K_MAX; back-to-back runs; reset mid-run. See `ENGINEERING_WORKFLOW.md` for the process and per-module definition of done.

## References

- IEEE Std 1800-2017, *SystemVerilog — Unified Hardware Design, Specification, and Verification Language*.
- Verilator manual: <https://verilator.org/guide/latest/>
- cocotb documentation: <https://docs.cocotb.org/>
- Yosys documentation: <https://yosyshq.readthedocs.io/projects/yosys/en/latest/>
- RISC-V specifications: <https://riscv.org/technical/specifications/>
- OpenROAD documentation: <https://openroad.readthedocs.io/>
- H. T. Kung, "Why Systolic Architectures?", *IEEE Computer*, 1982.
- N. P. Jouppi et al., "In-Datacenter Performance Analysis of a Tensor Processing Unit", ISCA 2017.
- Mermaid diagram syntax: <https://mermaid.js.org/>
