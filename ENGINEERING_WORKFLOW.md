# TinyNPU — Engineering Workflow

> **Status: process definition.** Tool versions are pinned in `ARCHITECTURE.md` §16 (D-13), with Python package pins in `requirements.txt`; the toolchain was exercised by the Week 1 throwaway smoke test (see `DESIGN_LOG.md`). No TinyNPU RTL, simulation, or synthesis results exist yet.

This document defines *how* TinyNPU is developed. `ARCHITECTURE.md` defines *what* is built; `SKILL.md` defines how AI assistants must behave inside this process.

## 1. Principles

1. **The human owner decides.** The owner approves specifications, architecture, and merges.
2. **AI output is a draft, never evidence.** Code that compiles, or that passes tests written by the same AI, is not thereby correct.
3. **Independent verification.** Correctness is judged by a Python reference model derived from the mathematical specification, not from the RTL.
4. **Reproducible evidence.** A claim is accepted only with the command, tool versions, commit hash, and (for random tests) the seed needed to reproduce it.
5. **Small steps.** One reviewable change at a time, always from a known-working baseline.

## 2. The engineering cycle

```mermaid
flowchart TD
    S1["1. Understand the concept"] --> S2["2. Write specification"]
    S2 --> S3["3. Discuss and approve architecture"]
    S3 --> S5["5. Python reference model and test plan"]
    S5 --> S4["4. Generate modular RTL"]
    S4 --> S6["6. cocotb tests"]
    S6 --> S7["7. Simulate with Verilator"]
    S7 -->|"fail"| S9["9. Debug systematically"]
    S9 --> S4
    S7 -->|"pass"| S8["8. Inspect waveforms in GTKWave"]
    S8 --> S10["10. Synthesize with Yosys"]
    S10 --> S11["11. Record results and limitations"]
    S11 --> S12["12. Integrate via Git and GitHub"]
    S12 --> S1
```

**Ordering note.** The requested list puts RTL generation (step 4) before the reference model (step 5). We recommend doing step 5 *first or in parallel*, deriving it only from the specification. Reason: if the reference model and tests are written after seeing the RTL — especially by the same AI — they tend to copy the RTL's mistakes. The diagram reflects this recommendation; the step numbers keep the original list for reference. This is a deliberate, documented deviation awaiting owner approval.

### Step-by-step

| # | Step | Purpose | Human owner | AI assistant | Output / exit criterion |
|---|---|---|---|---|---|
| 1 | Understand the concept | Know what you are building before building it | Asks questions; explains the concept back in own words | Explains concepts at beginner level with examples; flags advanced terms | Owner can explain the concept; open questions listed |
| 2 | Define specification | Precise, testable behavior | Approves content | Drafts spec: ports, widths, timing, reset, corner cases | `docs/specifications/<module>.md` approved |
| 3 | Discuss and approve architecture | Choose structure deliberately | Decides; records decision | Presents alternatives with trade-offs and a recommendation | Decision recorded in `docs/design-decisions/` and `DESIGN_LOG.md` |
| 4 | Generate modular RTL | Implement spec | Reviews every line; can explain it | Writes one small module at a time, explains choices, lists assumptions | Lint-clean RTL in a feature branch |
| 5 | Build independent Python reference model | Define "correct" | Reviews against the math/spec | Drafts model from spec only | Model passes its own sanity checks (known small examples) |
| 6 | Create cocotb tests | Automatic self-checking | Reviews test plan before and after | Drafts tests from spec and test plan | Tests compare RTL to the model, print seeds and mismatches |
| 7 | Simulate with Verilator | Run tests | Runs the commands; pastes real output | Suggests commands; never claims to have run them | Logged pass/fail with seeds |
| 8 | Inspect waveforms in GTKWave | Understand behavior, not only pass/fail | Looks at waveforms for at least one passing and each failing case | Says which signals and cycles to inspect and why | Notes on observed timing vs. spec |
| 9 | Debug systematically | Fix root causes | Decides which hypothesis to test | Helps form hypotheses; proposes one change at a time | Root cause documented; regression added |
| 10 | Synthesize with Yosys | Check synthesizability | Runs script; reads warnings | Explains reports and warnings; flags unsupported constructs | Recorded synthesis log and statistics |
| 11 | Record results and limitations | Honest record | Approves wording | Drafts entries; never invents numbers | `DESIGN_LOG.md` entry, updated status labels |
| 12 | Integrate via Git and GitHub | Controlled merges | Opens PR, reviews, merges | Drafts PR text and commit messages | CI green; tagged baseline when appropriate |

## 3. Responsibilities

**Human project owner:**

- Owns goals, scope, and every architectural decision.
- Reviews all generated code and tests; understands them before merging ("explain-it-back" rule).
- Runs tools and supplies real output.
- Decides when something is done.
- Records decisions and failures.

**AI assistant:**

- Acts as tutor, architecture discussion partner, RTL/test drafter, debugging partner, and documentation helper.
- Explains what it is doing and why, at a beginner-friendly level, before introducing advanced concepts.
- Challenges incorrect assumptions, including the owner's.
- States clearly what has been verified (tool actually run), what is reasoned but unrun, and what is uncertain.

## 4. Rules

1. **Explain before implementing.** Unfamiliar hardware concepts are explained first.
2. **Prefer small, reviewable changes.** One module or one behavior per change.
3. **Never generate the entire project in one step.**
4. **Never silently change a specification to make tests pass.** If the spec seems wrong, stop, state the problem, and propose a spec change through the decision process.
5. **Never fabricate results.** No invented simulation output, synthesis statistics, timing, area, power, or performance numbers.
6. **Keep a known-working baseline.** `main` always passes the regression; baselines are tagged.
7. **Document failed experiments** and design decisions, including why they were rejected.
8. **Require independent verification** for important functionality (reference model + randomized and directed tests).
9. **No FPGA claims without an FPGA test.**
10. **No unattributed copying.** Code or architecture inspired by or taken from other projects is credited in the code header and docs, and licenses are checked for compatibility.
11. **One source of truth.** If documents conflict, fix the documents; do not leave contradictions.
12. **Status honesty.** Use the status vocabulary in `PROJECT_OVERVIEW.md` §11.

## 5. Evidence conventions

A recorded result should include:

- Exact command(s) run.
- Tool versions (Verilator, cocotb, Python, NumPy, Yosys, GTKWave).
- Git commit hash.
- For random tests: the seed(s) and number of iterations.
- Raw log saved (committed under a documented location, or kept as a CI artifact with a pointer in `DESIGN_LOG.md`).
- Observations *and* limitations (what the test does **not** cover).

Synthesis statistics (e.g., cell counts) are recorded as tool output for a specific configuration and script. They are not presented as area, power, or performance results.

## 6. Handling AI-specific risks

| Risk | Mitigation |
|---|---|
| AI writes RTL and tests with the same misunderstanding | Reference model derived from the math/spec; owner reviews the test plan before RTL; deliberate bug-injection checks (see DoD) |
| Syntax or constructs that simulate but do not synthesize | Lint with Verilator, synthesize early with Yosys, use a conservative SystemVerilog subset |
| Signed/unsigned mistakes | Dedicated negative-value and extreme-value tests; explicit signedness in RTL |
| Spec drift to make tests pass | Rule 4; spec changes go through decisions and logs |
| Overconfidence ("this works") | Rule 5; confidence labels in AI answers (see `SKILL.md`) |
| Owner loses understanding of the design | Explain-it-back before merge; small modules |
| Large, unreviewable AI patches | Rule 2 and 3 |

## 7. Tooling and environment

| Purpose | Tool | Notes |
|---|---|---|
| RTL | SystemVerilog | Restricted synthesizable subset (see `SKILL.md`) |
| Simulation | Verilator | Also used for lint; waveform tracing must be enabled explicitly |
| Verification | cocotb + Python | Version compatibility with Verilator checked in Week 1 (A-02, D-13) |
| Reference models | Python, NumPy | |
| Waveforms | GTKWave | |
| Synthesis | Yosys | SystemVerilog support is partial; see D-12 and A-03 |
| Physical design | OpenROAD (later) | Not in the three-month core scope |
| VCS / CI | Git, GitHub, GitHub Actions | |

Do not add dependencies without a reason recorded in `DESIGN_LOG.md`. On Windows, WSL2 is the common way to get this toolchain; on Linux/macOS use the package manager or build from source as documented in each tool's manual. Pin and record versions after the Week 1 smoke test.

## 8. Repository layout (proposed, with reasons for changes)

```text
tinynpu/
├── README.md
├── LICENSE                    # Apache-2.0 (D-14, approved 2026-12-27)
├── PROJECT_OVERVIEW.md
├── ARCHITECTURE.md
├── ENGINEERING_WORKFLOW.md
├── SKILL.md
├── CONTRIBUTING.md
├── DESIGN_LOG.md              # chronological log: results, failures, decisions
├── .gitignore
├── docs/
│   ├── specifications/        # one approved spec per module
│   ├── design-decisions/      # one short record per decision (D-xx)
│   ├── diagrams/
│   └── references/            # (added) notes/links on papers and tool docs
├── rtl/
│   ├── common/                # (added) shared parameters/utilities, if needed
│   ├── pe/
│   ├── systolic_array/
│   ├── controller/
│   ├── memory/
│   └── top/
├── verification/
│   ├── cocotb/                # tests, per module
│   ├── reference_models/      # independent Python models
│   └── test_vectors/
├── simulation/                # run scripts/configs; build outputs are git-ignored
├── synthesis/
│   ├── scripts/               # (added) Yosys scripts
│   └── reports/               # (added) recorded logs with command and versions
├── benchmarks/                # placeholder; empty until real measurements exist
├── scripts/                   # helper scripts (setup check, run-all)
├── third_party/               # (added, later) any external code, with license and attribution
└── .github/workflows/
```

Changes from the starting proposal: `rtl/common/` (avoids duplicating shared definitions), `docs/references/`, `synthesis/scripts` and `synthesis/reports` (keep scripts separate from recorded evidence), `third_party/` (forces attribution of anything external), and `.gitignore` (keeps build outputs out of version control). `benchmarks/` stays empty until measured data exists.

## 9. Git and GitHub practice

- `main` is always green and releasable as a baseline. No direct commits to `main` once CI exists.
- Branches: `feature/<module>-<topic>`, `fix/<topic>`, `docs/<topic>`, `exp/<topic>` (experiments, may be discarded but are logged).
- Commits: small, one logical change, message format `type(scope): summary` where type ∈ `feat`, `fix`, `test`, `docs`, `refactor`, `chore`, `ci`, `synth`.
- Pull requests: link the spec and decision IDs, state what was run (with real output), state limitations.
- Tags: `baseline-<milestone>` at each verified milestone.

## 10. Debugging workflow (summary)

1. Reproduce with the exact seed and commit.
2. Reduce to the smallest failing input.
3. Decide where the bug could be: spec, reference model, testbench, RTL, or tool/setup.
4. Compare expected vs. actual on a tiny case, preferably worked by hand.
5. Inspect waveforms at the first cycle where behavior diverges from the spec.
6. Form one hypothesis, make one change, rerun.
7. Add a regression test; log root cause.

Full guidance is in `SKILL.md`.

## 11. Definition of done — every hardware module

A module is **not done** until all boxes are checked (each with evidence):

- [ ] Specification exists, is approved, and matches the code.
- [ ] Interface (ports, widths, signedness, reset behavior, timing) documented.
- [ ] RTL is lint-clean with Verilator in warning-strict mode, with no unexplained waivers.
- [ ] No inferred latches; no non-synthesizable constructs in RTL.
- [ ] Independent Python reference model exists and is sanity-checked on hand-computed examples.
- [ ] Directed tests cover: reset, normal operation, boundaries, and negative/extreme values.
- [ ] Randomized tests run with logged seeds and compare exactly against the model.
- [ ] Bug-injection check: at least one deliberately introduced RTL bug is caught by the tests.
- [ ] Waveforms inspected for a passing case and one failing (injected-bug) case.
- [ ] Module synthesizes in Yosys; warnings reviewed; statistics recorded without performance claims.
- [ ] Owner can explain how the module works and why it is written that way.
- [ ] Documentation updated; status label updated; `DESIGN_LOG.md` entry written (including limitations and failed attempts).
- [ ] CI (when available) passes; change merged via pull request.
- [ ] Baseline tag created if this is a milestone.

## 12. Milestone gates

| Milestone | Gate |
|---|---|
| M1 end | PE and 4×4 array meet the DoD; one command runs the regression |
| M2 end | Top-level end-to-end verified; first Yosys report recorded |
| M3 end | CI green; hardened verification; synthesis experiments recorded; feasibility notes written |

## References

- Verilator manual: <https://verilator.org/guide/latest/>
- cocotb documentation: <https://docs.cocotb.org/>
- Yosys documentation: <https://yosyshq.readthedocs.io/projects/yosys/en/latest/>
- GTKWave: <https://gtkwave.sourceforge.net/>
- GitHub Actions: <https://docs.github.com/actions>
- IEEE Std 1800-2017 (SystemVerilog).
