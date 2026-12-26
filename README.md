# TinyNPU

A small, configurable, open-source **edge-AI accelerator** for INT8 matrix multiplication, written in SystemVerilog and engineered with Python-based verification.

## Current status

**Documentation phase with the first MAC unit verified in simulation.** The architecture is documented and approved decisions are recorded in `ARCHITECTURE.md` §16. **No full-accelerator RTL, synthesis results, or hardware results exist yet.**

| Item | Status |
|---|---|
| Project overview, architecture, workflow, AI-assistant instructions | Drafted (open decisions still listed in `ARCHITECTURE.md` §16) |
| Signed MAC unit (`rtl/pe/tinynpu_mac.sv`) | Verified (simulation) |
| Processing element and 4×4 systolic array | Planned |
| Controller, buffers, top level | Planned |
| MAC Python reference model and cocotb tests | Verified (simulation) |
| Full-accelerator reference model and tests | Planned |
| Yosys synthesis | Planned |
| FPGA prototype | Not started; no FPGA claims are made |

## What TinyNPU will be

Computes **C = A × B** with signed INT8 inputs and INT32 accumulation on a **4×4 systolic array** of multiply-accumulate processing elements. In the first version it is driven by a Python/cocotb testbench; there is no CPU or SoC. RISC-V is a possible future host (RISC-V is an instruction set, and TinyNPU does not implement it).

```mermaid
flowchart LR
    Host["Python / cocotb host"] --> CTRL["Controller"]
    Host --> BUF["A and B buffers"]
    CTRL --> BUF
    BUF --> ARR["4x4 systolic array of MAC PEs"]
    ARR --> CBUF["C buffer (INT32)"]
    CBUF --> Host
```

Details, open decisions, and assumptions: [`ARCHITECTURE.md`](ARCHITECTURE.md).

## Technology stack (intended)

| Purpose | Technology |
|---|---|
| Hardware description | SystemVerilog |
| Simulation | Verilator |
| Verification | cocotb |
| Reference models | Python, NumPy |
| Waveform inspection | GTKWave |
| Logic synthesis | Yosys |
| Physical design exploration | OpenROAD (later) |
| Version control / CI | Git, GitHub, GitHub Actions |
| Future hardware prototyping | FPGA, board TBD |

## Roadmap (three months)

- **Month 1 — Foundation:** environment, signed MAC, PE, systolic array, Python reference model, automated simulation.
- **Month 2 — Integration:** controller, buffers, top level, integration tests, parameterization, Python workload interface, first Yosys synthesis.
- **Month 3 — Maturity:** verification hardening, regression and CI, synthesis experiments, dataflow exploration, RISC-V and FPGA feasibility studies, documentation and demo.

The week-by-week plan, success criteria, and cut line are in [`PROJECT_OVERVIEW.md`](PROJECT_OVERVIEW.md).

## How we work

AI-assisted, not AI-generated: a human owner makes decisions; AI assistants tutor, draft, and help debug; correctness is judged by an independent Python reference model and reproducible tool runs. No result is recorded without the command and tool versions needed to reproduce it. See [`ENGINEERING_WORKFLOW.md`](ENGINEERING_WORKFLOW.md) and [`SKILL.md`](SKILL.md).

## Documentation

| File | Purpose |
|---|---|
| [`PROJECT_OVERVIEW.md`](PROJECT_OVERVIEW.md) | Vision, scope, non-goals, roadmap, success criteria |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Proposed hardware design, decision and assumption register |
| [`ENGINEERING_WORKFLOW.md`](ENGINEERING_WORKFLOW.md) | Development process, rules, definition of done |
| [`SKILL.md`](SKILL.md) | Standing instructions for AI assistants |

`DESIGN_LOG.md` records decisions, results, and failed attempts chronologically. Planned: `CONTRIBUTING.md`.

## Repository layout (planned)

See [`ENGINEERING_WORKFLOW.md`](ENGINEERING_WORKFLOW.md) §8. Directories will be created as they are needed.

## Contributing

Contribution guidelines are not written yet. Until then: small changes, tests with every change, and documented decisions (see the workflow document).

## License

Licensed under the [Apache License, Version 2.0](LICENSE) (D-14, approved 2026-12-27).

## Acknowledgements and references

TinyNPU builds on published ideas and does not copy code from other projects. Background reading: H. T. Kung, "Why Systolic Architectures?" (1982); Jouppi et al., TPU paper (ISCA 2017); Sze et al., "Efficient Processing of Deep Neural Networks" (2017); Gemmini (Genc et al., DAC 2021); NVDLA. Tool documentation: [Verilator](https://verilator.org/guide/latest/), [cocotb](https://docs.cocotb.org/), [Yosys](https://yosyshq.readthedocs.io/projects/yosys/en/latest/), [GTKWave](https://gtkwave.sourceforge.net/), [RISC-V specifications](https://riscv.org/technical/specifications/).
