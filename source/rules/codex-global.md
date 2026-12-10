<!-- Source copy for adaptation; sanitised. Not loaded by Copilot. -->
---
root: true
targets:
  - codexcli
---
# Global Skill Workflows

- After writing or modifying code, and before declaring work done, committing,
  merging, or shipping, run the `confidence-review` skill. Enumerate everything
  you are least confident about, investigate each point to its root cause,
  adversarially verify suspected bugs, and patch confirmed issues. Do not skip
  this because a change looks small.
- After writing or modifying non-trivial code, and before declaring work done or
  committing, run the `rewrite-tournament` skill in no-argument post-edit mode
  on the functions changed. Skip trivial edits such as renames, comments, docs,
  config, test-only changes, and generated files.

## Scoped pre-merge sweep

- For each PR, add a short pre-merge checklist tailored to the changed behavior,
  its consumers and earlier fixes or optimizations it could undo. Use existing
  checks and independent examples. For documentation, verify the affected claims,
  instructions and links.
- Verify on the candidate integrated with its intended target after conflict
  resolution. Reuse evidence for that revision. If the target or candidate moves,
  repeat the affected checks. Record both revisions, results and remaining gaps
  in the existing PR or verification record.
- For affected measured workloads, compare the integrated candidate with its
  immediate base and the retained sweep baseline using comparable conditions.
  Repeat noisy measurements before drawing conclusions. Resolve confirmed
  regressions or obtain an explicit maintainer decision before merge.

A project's instruction file (`AGENTS.md`) adds to these; on conflict the project wins.

## 1. Model matrix and sub-agent-driven development

- Sensitive code = money, ordering/concurrency, security.
- "Done" means the project's gates, and the comparisons its plan names, ran and exited 0. A syntax-only check does not count. A task whose affected tests are deferred is built, not done, and its report says so.

## 2. ICM (Interpretable Context Methodology)

- Layers: L0 `AGENTS.md` identity (~800 tokens, always loaded) · L1 `CONTEXT.md` routing (~300) · L2 `stages/<slug>/CONTEXT.md` stage contract (200–500) · L3 stable references (500–2k) · L4 working artifacts (per run).

## 5. Harness facts and project amendments

§7 (coordinator sessions and pre-merge review) is in `~/.claude/CLAUDE.md`.
