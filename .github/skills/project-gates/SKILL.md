---
name: project-gates
description: Use when starting a project, adding CI, or when a repo lacks the standard quality gates; it detects the stack and scaffolds the gates as pre-commit plus CI, baselining legacy violations instead of loosening rules.
---

Dispatch: run scaffolding through the `mx-scaffold` agent (global AGENTS.md section 1).

## 1. Detect
- `pyproject.toml` or `uv.lock` = Python. `Package.swift` = Swift. `package.json` = TypeScript/JS. `Cargo.toml` = Rust. `go.mod` = Go. Several can apply; handle each.
- List what exists: `.pre-commit-config.yaml`, `.github/workflows/*`, `.gitleaks*`, lint and format configs.
- Add only what is missing. Do not replace working config.

## 2. Gate set per stack
- Source of truth: `source/rules/shared.md` section 3. Read it fresh; do not copy the table here.
- Python: every gate in the section 3 table.
- Swift, TypeScript, Rust, Go: the "Other stacks" line of section 3. If a stack is absent there, use the stack's equivalent of each section 3 row and say so in the report.
- Every stack: gitleaks in pre-commit and in CI, and the 800-line PR-size check from section 3.

## 3. Baseline rule
- Run each gate once on the existing code before wiring it.
- If a gate fails on legacy code and the tool can report per-violation, baseline it: record the current count in a committed baseline file and fail on new violations. The count may fall, never rise.
- Never loosen a rule. Never add a blanket ignore, `--exit-zero`, or `|| true`.
- If the tool would rewrite most of the repo (for example swift-format with 100k+ warnings), leave it out and list it under "Not adopted" in the report with the gate, the violation count and why. Never fake a pass.

## 4. Wiring
- One `.pre-commit-config.yaml` and one CI workflow. CI runs the same commands as local.
- Put CI-only secret scanning (full history, `fetch-depth: 0`) on `ubuntu-latest` where the stack allows.
- Pin hook revisions. Pin every action to a full commit SHA with the tag in a comment. Run gitleaks as the pinned binary, not gitleaks-action.
- `~/.Codex/hooks/dep-guard.py` is a local agent guard; never wire it into a repo's pre-commit or CI.

## 5. Verify
- Run every gate command locally; each must exit 0. Record each command and its exit code.
- For EVERY gate command (not only custom checks), use `git worktree add <tmp> HEAD` (tracked files only), add a deliberately bad input, and confirm the command exits non-zero. Never break the real tree.
- Report exit codes for both runs.

## 6. Hands off
- Do not commit, push, run `pre-commit install`, or rewrite history unless the user says so.
- End the report by listing which of these the user still has to do: commit, push, `pre-commit install`, enable CI or required checks.

Do not include license scanning.
