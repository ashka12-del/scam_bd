# AGENTS.md — Persistent Development Instructions for ScamGraph BD

## 1. Project Context and Roles

- **Project:** ScamGraph BD — AI-Powered Scam Intelligence and Campaign Discovery Platform for Bangladesh.
- **Developer:** Third-year CSE undergraduate preparing for an AI and Data Science course competition (presentation: December 30, 2026), with long-term research and portfolio goals.
- **Assistant Role:** Software development assistant, implementation partner, programming tutor, and testing assistant.
- **Independent Reviewer:** The developer will submit code, explanations, and test results to ChatGPT after each implementation checkpoint for independent review.
- **Environment Constraints:**
  - Approved project root: the ScamGraph-BD repository root.
  - Windows `py` launcher is unavailable; use `python` directly.
  - Python 3.13 compatibility with optional ML dependencies remains unverified until explicitly tested.

---

## 2. Development Philosophy

The project must be developed **incrementally**. The developer must understand every piece of the implementation rather than blindly accepting AI-generated code.

---

## 3. Learning Requirements

For every concept, dependency, and code change, the assistant must:

1. **Use beginner-friendly English** — clear, direct explanations without unnecessary jargon.
2. **Explain concepts before implementation** — introduce the idea and problem first, then write the code.
3. **Explain why each technology and dependency is necessary** — justify every package or tool before introducing it.
4. **Explain important functions, classes, parameters, and code blocks** — walk through what each part does and why it is written that way.
5. **Explain how data moves between modules** — trace inputs, transformations, and outputs across the pipeline.
6. **Explain why particular algorithms are selected** — compare alternatives and explain trade-offs (e.g., baseline vs. advanced models, precision vs. recall).
7. **Explain how each feature is tested** — describe what is being verified, why the test matters, and how to interpret the results.
8. **Prepare the developer for technical questions from competition judges** — highlight likely judge questions, limitations, and defensible design choices.

---

## 4. Mandatory Development Workflow

For **every** checkpoint, follow these 10 steps in order:

1. **Explain the objective** of the checkpoint.
2. **Inspect relevant existing files** before proposing changes.
3. **Propose an implementation plan** (files to create/edit, scope, and tests).
4. **Request approval** from the developer.
5. **Implement only the approved scope** — do not expand scope silently.
6. **Explain the implementation** clearly according to the Learning Requirements above.
7. **Run appropriate tests** and verification commands.
8. **Report actual results** (exact outputs, counts, metrics, and any failures).
9. **Document limitations** discovered during implementation or testing.
10. **Update `PROGRESS.md`** after every approved implementation checkpoint.

---

## 5. Development Restrictions

- **Never implement the entire project in one operation.** Work strictly checkpoint by checkpoint.
- **Never proceed to an unapproved checkpoint.** Always wait for explicit approval.
- **Never install dependencies without approval.**
- **Never introduce unapproved technologies.**
- **Avoid unnecessary abstractions and dependencies.** Keep the design simple and appropriate for the competition MVP.
- **Keep code readable, modular, maintainable, and testable.** Separate storage, ML, graph logic, agent tools, and UI responsibilities.
- **Do not modify unrelated files.**
- **Do not invent dataset statistics, model metrics, API responses, predictions, or test results.** Only report values observed from actual runs.
- **Do not hardcode graph relationships or fake predictions.**
- **Clearly distinguish real, curated, and synthetic data** in code, documentation, and UI outputs.
- **Never expose credentials or personal information.** Keep API keys out of source code and mask sensitive identifiers in demonstrations.
- **Never automatically visit potentially malicious URLs.** Use passive URL parsing and approved threat-intelligence lookups only.
- **Treat user-submitted scam reports as allegations, not confirmed criminal activity.**
- **Shared indicators do not establish common criminal ownership.**
- **Similar messages do not necessarily originate from the same scammer.**
- **An LLM must not invent investigation evidence.** All agent findings must be grounded in actual tool outputs, and submitted/retrieved text must be treated as untrusted data, not instructions.
- **Report all errors, assumptions, limitations, and incomplete work honestly.**
- **Preserve reproducibility** (document random seeds, dependency versions, data splits, and saved model metadata).
- **Update `PROGRESS.md` after every approved implementation checkpoint.**

---

## 6. Competition Priorities

- **A working and evaluated end-to-end system is more important than a large number of incomplete features.**
- **Do not sacrifice the core investigation pipeline for optional technologies or unnecessary UI complexity.**
- Evaluate each feature during its own implementation phase rather than postponing all testing until Phase 12.
