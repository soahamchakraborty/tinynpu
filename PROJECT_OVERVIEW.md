# TinyNPU — Project Overview

> **Status: documentation phase.** No RTL, simulation code, or synthesis results exist yet. Everything below describes what we *intend* to build, not what works today.

## 1. Introduction

TinyNPU is a small, configurable, open-source **edge-AI accelerator**: a piece of digital hardware, written in **SystemVerilog**, that performs the matrix multiplications at the heart of neural-network inference faster and more efficiently than a general-purpose processor executing the same arithmetic one instruction at a time.

The first version is deliberately narrow:

- Computes **C = A × B** for signed INT8 matrices.
- Accumulates in **INT32** so sums of many products do not overflow.
- Uses a **4×4 systolic array** of multiply-accumulate (MAC) processing elements.
- Is driven, in the beginning, only by a **Python-based simulation testbench** (cocotb) — there is no CPU, bus, or SoC in the first version.

TinyNPU is also a **learning and engineering-discipline project**. It is built by a first-year ECE student working with AI assistants, so the process (reference models, reproducible evidence, documented decisions) matters as much as the hardware.

## 2. Problem being addressed

**Technical problem.** Neural-network inference is dominated by matrix multiplication (fully connected layers directly; convolutions after a rearrangement such as im2col). A CPU executes this as many fetch–decode–execute steps, spending much of its energy and time on instruction overhead and data movement rather than arithmetic. Dedicated accelerators exploit the regular structure of matrix multiplication: many MAC units working in parallel, with data reused as it flows between them. Edge devices, which have tight power and area budgets, benefit most from this approach.

**Educational / community problem.** Mature open accelerator projects exist (for example Gemmini and NVDLA, see References), but they are large and take considerable expertise to read end to end. There is room for a *small* design whose every block can be understood, whose verification is transparent, and whose engineering process is documented well enough for a newcomer to follow and contribute to.

TinyNPU does not claim to compete with those projects. It borrows well-known ideas (systolic arrays, INT8 inference) and credits the literature that introduced them.

## 3. Vision and objectives

**Vision.** A well-documented, reproducible, open-source accelerator that demonstrates professional hardware engineering practice at small scale, and that can grow over time (FPGA prototype, RISC-V host, alternative dataflows).

**Objectives for the first three months:**

1. Build a working accelerator for INT8 matrix multiplication, verified in simulation against an independent Python reference model.
2. Show that the RTL is synthesizable with an open-source flow (Yosys), and record what the tools report without over-interpreting it.
3. Make every result reproducible from the repository by someone else.
4. Record architectural decisions, failed experiments, and limitations honestly.
5. Study (not necessarily implement) RISC-V integration and FPGA prototyping.

## 4. What TinyNPU is and is not

| TinyNPU **is** | TinyNPU **is not** |
|---|---|
| A matrix-multiplication accelerator core (C = A × B, INT8 → INT32) | A complete SoC, a CPU, or a RISC-V processor |
| Written in synthesizable SystemVerilog | A high-level-synthesis or code-generation framework (in v1) |
| Verified in simulation against a NumPy reference model | A formally verified or silicon-proven design |
| A teaching-grade, readable design with documented decisions | A production, commercial-grade, or tape-out-ready IP block |
| An open-source project open to contributions | A benchmark winner — no performance claims are made |
| Possibly integrable into a RISC-V SoC *later*, via a documented interface | A RISC-V implementation (RISC-V is an ISA, not an HDL; TinyNPU does not implement it) |

## 5. Intended applications

Realistic uses, roughly in order of how soon they might apply:

- **Learning platform:** a hands-on way to understand MAC arrays, dataflow, signed arithmetic, and hardware verification.
- **Architecture exploration:** a small testbed for comparing dataflows and buffer organizations in simulation.
- **Accelerating GEMM-style layers of small quantized models** (fully connected layers, and convolutions after rearrangement). Running a real model end to end is **out of scope** for the first three months.
- **A building block** for future FPGA or RISC-V experiments.

## 6. Target users and open-source philosophy

**Target users:** students and hobbyists learning computer architecture; engineers who want a small readable systolic-array reference; contributors interested in open-source hardware verification.

**Philosophy:**

- **Evidence over claims.** A feature is "working" only when tests run and the commands to reproduce them are in the repo.
- **Honest status.** Every feature is labeled with a status (see §11). Planned is not implemented; implemented is not verified.
- **Small, reviewable changes.** Contributions are small and come with tests and documentation.
- **Attribution.** Ideas and code from other projects are credited and licence-checked. Nothing is copied silently.
- **AI as assistant, not author of record.** AI tools help with explanation, drafting, and debugging; the human owner understands, reviews, and approves every design decision (see `ENGINEERING_WORKFLOW.md` and `SKILL.md`).

## 7. Initial scope versus long-term possibilities

| Area | Initial scope (3-month target) | Long-term possibilities (not committed) |
|---|---|---|
| Workload | C = A × B, signed INT8 → INT32 | Convolution via im2col, requantization, activation functions |
| Array | 4×4 systolic array, one dataflow | Larger or non-square arrays, other dataflows |
| Host | Python/cocotb testbench | RISC-V CPU as host through a documented interface |
| Verification | Simulation (Verilator + cocotb), reference model | Constrained-random frameworks, formal methods |
| Implementation evidence | Yosys synthesis statistics | OpenROAD physical-design exploration |
| Hardware validation | None (simulation only) | FPGA prototype (board TBD) |
| Software | Python host scripts | Drivers, compilers, model mapping tools |
| AI-assisted engineering | Process described in this repo | A broader AI-assisted hardware engineering platform |

## 8. Three-month development objective and roadmap

**Target outcome:** a reproducible, functional, synthesizable accelerator with credible verification and synthesis evidence — *not* a fabricated or commercial-grade chip.

> Assumption **A-06** (see `ARCHITECTURE.md`): this plan assumes a steady weekly time budget alongside coursework. The owner should state that budget and adjust scope, not quality, if it is lower. Weeks 4, 8, and 12 deliberately contain slack.

### Month 1 — Foundation and first functional hardware

| Week | Focus | Expected evidence |
|---|---|---|
| 1 | Development environment; SystemVerilog fundamentals; toolchain smoke test (a trivial throwaway design to prove Verilator + cocotb + GTKWave work) | Documented install, tool versions recorded |
| 2 | Signed multiplier and MAC unit: spec, Python reference, tests | MAC passes directed + random tests; waveform reviewed |
| 3 | Processing element and a small systolic array (written for parameter N; first checked at N=2 where results are hand-computable, then N=4) | Array matches reference model on directed tests |
| 4 | Automated simulation script, basic regression, Month 1 review, baseline tag (slack week) | One command runs all Month 1 tests |

**Month 1 exit:** PE and 4×4 array verified in simulation against the NumPy reference for directed and random inputs; documented, reproducible run command.

### Month 2 — Accelerator integration

| Week | Focus | Expected evidence |
|---|---|---|
| 5 | Buffer and controller specifications; buffer RTL | Specs approved; buffer tests pass |
| 6 | Controller RTL and tests | FSM tests pass, including reset and back-to-back runs |
| 7 | Top-level integration; end-to-end tests | Full C = A × B through top level matches reference |
| 8 | Parameterization (beyond N: data/accumulator widths, K_MAX); Python workload interface; first Yosys synthesis (slack week) | Multiple configs tested; first synthesis report recorded with limitations |

**Month 2 exit:** top-level accelerator verified end to end; first Yosys run documented.

### Month 3 — Engineering maturity

| Week | Focus | Expected evidence |
|---|---|---|
| 9 | Verification hardening: more random tests, corner cases, coverage review, deliberate bug-injection checks | Tests shown to catch injected bugs |
| 10 | Regression testing and GitHub Actions CI | Green CI on `main` |
| 11 | Synthesis experiments; architecture and dataflow exploration (study-level) | Recorded synthesis comparisons; written dataflow note |
| 12 | RISC-V integration feasibility study; FPGA feasibility assessment; documentation and demonstration (slack week) | Feasibility notes; demo script; final status report |

**Cut line if the schedule slips** (drop in this order): dataflow exploration beyond a written comparison → FPGA assessment beyond a written note → RISC-V study depth → additional synthesis experiments. Core verification and documentation quality are **not** cut.

## 9. Explicit non-goals

For the first three months TinyNPU will **not**:

- Be taped out, or claim readiness for silicon.
- Implement a CPU, RISC-V core, bus fabric, DMA, or full SoC.
- Implement floating-point, sparsity, training, or compression features.
- Implement activation functions, requantization, or pooling (the output is raw INT32).
- Provide a compiler, ML-framework integration, or model-mapping toolchain.
- Claim performance, power, area, or timing figures without a recorded tool run behind them.
- Claim FPGA validation without a real FPGA test.
- Perform physical design with OpenROAD beyond exploration notes.

## 10. Success criteria

**Must have (defines success):**

- [ ] 4×4 INT8→INT32 systolic accelerator RTL exists and is lint-clean.
- [ ] Independent Python reference model; RTL results match exactly on directed, random, and extreme-value tests.
- [ ] One documented command runs the full regression from a clean checkout.
- [ ] Yosys synthesis completes; outputs and limitations are recorded.
- [ ] Architecture, workflow, and design decisions documented and consistent.
- [ ] Every status claim in the README is backed by a reproducible command.

**Should have:**

- [ ] CI runs lint and regression on every pull request.
- [ ] Parameterization (array size and widths) verified across more than one configuration.
- [ ] Bug-injection checks show the tests can fail.
- [ ] Written RISC-V and FPGA feasibility notes.

**Stretch (not promised):**

- [ ] Alternative dataflow prototype compared with the baseline.
- [ ] Minimal host-register interface prototype aimed at a future RISC-V SoC.
- [ ] Public demo for contributors.

## 11. Status vocabulary (used across all documents)

| Label | Meaning |
|---|---|
| **Planned** | Described only in documentation |
| **In progress** | Being implemented; not yet passing its tests |
| **Implemented** | RTL/code exists |
| **Verified (simulation)** | Passing tests with reproducible commands and recorded seeds |
| **Synthesized** | Yosys run completed with recorded output |
| **FPGA-validated** | Run on real FPGA hardware — *not claimed anywhere today* |

## 12. Key terms for newcomers

- **Matrix multiplication (GEMM):** C[i][j] = Σₖ A[i][k] · B[k][j].
- **MAC (multiply-accumulate):** acc ← acc + (a × b). The basic operation of this design.
- **Processing element (PE):** one small unit containing a MAC and a few registers.
- **Systolic array:** a grid of PEs where data moves rhythmically from neighbor to neighbor each clock cycle, so each fetched value is reused many times.
- **INT8 / INT32:** signed 8-bit and 32-bit two's-complement integers.
- **Accumulator:** the register that collects the running sum.
- **Tile:** one output block (here 4×4) computed in one run.
- **RTL:** the register-transfer-level hardware description we write in SystemVerilog.
- **Reference model (golden model):** an independent software implementation used to judge whether the hardware is correct.

## 13. Related documents

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — proposed hardware design, open decisions, assumptions.
- [`ENGINEERING_WORKFLOW.md`](ENGINEERING_WORKFLOW.md) — how we develop, verify, and record work.
- [`SKILL.md`](SKILL.md) — standing instructions for any AI assistant on this project.
- [`README.md`](README.md) — short entry point.

## References

- J. Hennessy and D. Patterson, *Computer Architecture: A Quantitative Approach* (background on accelerators and domain-specific architectures).
- H. T. Kung, "Why Systolic Architectures?", *IEEE Computer*, 1982.
- N. P. Jouppi et al., "In-Datacenter Performance Analysis of a Tensor Processing Unit", ISCA 2017.
- V. Sze et al., "Efficient Processing of Deep Neural Networks: A Tutorial and Survey", *Proceedings of the IEEE*, 2017.
- H. Genc et al., "Gemmini: Enabling Systematic Deep-Learning Architecture Evaluation via Full-Stack Integration", DAC 2021.
- NVIDIA Deep Learning Accelerator (NVDLA): <http://nvdla.org/>
