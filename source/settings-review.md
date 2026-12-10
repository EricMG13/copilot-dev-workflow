<!-- Source copy for adaptation; sanitised. Not loaded by Copilot. -->
# Settings review across providers

A sanitised summary of how the workflow is configured on each client, so it can be mapped onto GitHub Copilot. Token, key and path values are omitted. The Copilot column rests on `copilot-docs` facts fetched 2026-12-10 from docs.github.com and code.visualstudio.com; items marked "not confirmed" were not confirmed there.

## Claude Code (`~/.claude/settings.json`)

| Area | Setting | Purpose |
| :--- | :--- | :--- |
| env | `ENABLE_TOOL_SEARCH=true` | Defer tool schemas, load on demand |
| env | `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS=8` | Cap parallel sub-agents |
| env | `CLAUDE_CODE_SUBAGENT_MODEL=sonnet` | Default sub-agent model alias; does not override `mx-*` frontmatter models (tested 2026-11-25) |
| env | `CLAUDE_CODE_PLUGIN_DIRS` (value omitted) | Extra plugin directories |
| permissions | `defaultMode: auto` | Auto permission mode |
| model | `effortLevel: high`, `outputStyle: concise`, `autoCompactWindow: 500000` | Session default effort, terse output, compaction at 500K tokens |
| skillOverrides | 42 skills set `off` (mobile, cloud, legal, growth and similar unrelated domains; `grill-me` off in favour of `grilling`) | Keep the loaded skill list small |
| enabledPlugins | 5 on: `superpowers` (official marketplace), `ponytail`, `fallow`, two supply-chain/security audit plugins; 8 off | Workflow skills and reviewers |
| statusLine | command script from the `ponytail` plugin | Status bar |
| autoMode | allow-list of a few read-only or build commands for specific repos | Skip prompts for known-safe commands |

Hooks by event:

| Event | Matcher | Purpose |
| :--- | :--- | :--- |
| PreToolUse | `Grep\|Glob\|Bash` | Code-graph index hook (GitNexus) enriches searches |
| PreToolUse | `Bash` | `rtk-scoped.sh`: compress command output |
| PreToolUse | `Bash` | `dep-guard.py` (in `source/hooks/`): check package names in install commands against registries; deny unknown names, ask on new or deprecated ones |
| PostToolUse | `Bash` | Code-graph index hook (change tracking) |
| PostToolUse | `Edit\|Write` | Design-detector check on UI files |
| SessionStart | `startup\|resume\|clear\|compact` | `review-reminder.sh`: inject the review reminder where a project names no review regime |
| SessionStart | `startup\|resume\|clear` | Fallow review session hook |
| SessionStart | all | Design detector start |
| FileChanged | `feed.jsonl` | Fallow review feed hook |
| Stop | all | Design detector full pass |

Agents: `~/.claude/agents/mx-*.md`, frontmatter `name`, `description`, `model`, `effort`, `tools` (see `source/agents/claude/` and `source/model-matrix.md`). Command: `/advisor` (`source/commands/advisor.md`).

## Codex (`~/.codex/config.toml`, `~/.codex/hooks.json`)

| Area | Setting | Purpose |
| :--- | :--- | :--- |
| model | `gpt-6.1-terra`, `model_reasoning_effort = "high"`, `model_verbosity = "low"`, `service_tier = "ultrafast"` | Session default |
| sandbox | `sandbox_mode = "workspace-write"`, `[sandbox_workspace_write] network_access = false` | Write inside the workspace, no network |
| approval | `approval_policy = "on-request"`, `approvals_reviewer = "user"` | Ask the user when needed |
| `[features]` | `hooks = true`, `js_repl = false` | Hooks on, JS REPL off |
| `[agents]` | `max_concurrent_threads_per_session = 6`, `max_depth = 1`, `default_subagent_model = "gpt-6-luna"`, `default_subagent_reasoning_effort = "medium"` | Sub-agent limits and defaults |
| mcp_servers | code-graph, docs lookup, design tools (several; endpoints omitted) | Tools |
| plugins / marketplaces | document, PDF, spreadsheet and presentation runtime plugins on; `ponytail` plugin off; several marketplaces registered | Tooling |
| desktop | selectable reasoning efforts: low, medium, high, xhigh, ultra | UI |
| `hooks.json` | PostToolUse `Edit\|Write\|apply_patch` and Stop: the design-detector hook | Same as Claude |
| agents | `~/.codex/agents/mx-*.toml` with `name`, `description`, `model_reasoning_effort`, `developer_instructions` (see `source/agents/codex/`) | Role agents |

## Antigravity (`~/.gemini/`)

| Area | Setting | Purpose |
| :--- | :--- | :--- |
| Global rules | `~/.gemini/GEMINI.md` (generated from the shared rules by rulesync) | Same rules, Antigravity wording (`source/rules/antigravity-global.md`) |
| Model matrix | `~/.gemini/config/model-matrix.md` | Maps `mx-*` roles to Gemini tiers: `flash` for `mx-scaffold`/`mx-feature`/`browser`; `pro` for reviewers, with `inherit` when the coordinator runs the top tier; coordinators run the top Gemini tier |
| Agents | `~/.gemini/config/agents/mx-*.md`, frontmatter `name`, `description`, `model` (`flash`/`pro`), `subagent`, `mainAgent`, `tools` | Role agents |
| Skills | `~/.gemini/config/skills/` (a large vendored set, `advisor` among them) | Skill folders |
| Config | `~/.gemini/config/config.json`: `plugins`, `sidecars`, `userSettings`; not hand-edited | Managed through the client |
| Hooks | `~/.gemini/config/hooks.json`: design-detector (PostToolUse on file writes, Stop) and review-reminder (SessionStart) | Same as Claude |

## rulesync (`~/.agents/rulesync.jsonc`)

| Key | Value | Purpose |
| :--- | :--- | :--- |
| `global` | `true` | Generate to the home folders |
| `delete` | `false` | Never delete unmanaged files |
| targets | `claudecode`: rules, subagents, commands, skills; `codexcli`: rules, skills; `antigravity-ide` and `antigravity-cli`: rules, skills | One source (`~/.agents/.rulesync/rules/00-shared.md`, `10-claude.md`, `20-codex.md`, `30-antigravity.md`) feeds every client |

## Cross-provider concept map

| Concept | Claude Code | Codex | Antigravity | GitHub Copilot |
| :--- | :--- | :--- | :--- | :--- |
| Always-on instructions | `~/.claude/CLAUDE.md` plus project `CLAUDE.md` | `~/.codex/AGENTS.md` plus project `AGENTS.md` | `~/.gemini/GEMINI.md`, `AGENTS.md` | `.github/copilot-instructions.md`; `AGENTS.md` (nearest wins); a single root `CLAUDE.md` or `GEMINI.md` is also read |
| Scoped instructions | skill descriptions, project rules | project `AGENTS.md` per folder | project `.agents/` | `.github/instructions/**/NAME.instructions.md` with `applyTo` (and optional `excludeAgent`) |
| Skills | `SKILL.md` folders | `SKILL.md` folders | `SKILL.md` folders | `SKILL.md` folders in `.github/skills`, `.claude/skills` or `.agents/skills` (Agent Skills standard); frontmatter limits not confirmed |
| Role agents | `~/.claude/agents/*.md` (`model`, `effort`, `tools`) | `~/.codex/agents/*.toml` | `~/.gemini/config/agents/*.md` | `.github/agents/NAME.agent.md` (`name`, `description`, `tools` aliases, `model`; in VS Code also `reasoning-effort`, `agents`, `handoffs`, `skills`) |
| Model and effort per role | frontmatter `model` + `effort` | `model_reasoning_effort` | `model` tier (`flash`/`pro`) | `model` (string or ordered list) and `reasoning-effort` in VS Code; exact model-string format and effort level names not confirmed |
| Sub-agent dispatch | Agent tool by `mx-*` name | native subagent control; `[agents] max_depth = 1` | `invoke_subagent` with `TypeName` | `agent` tool plus the `agents` allow-list (VS Code) |
| Slash command | `commands/advisor.md` | skills | skills | skills (prompt files `.github/prompts/*.prompt.md` run only in the VS Code local harness and are deprecated, removal Feb 2027) |
| Hooks | `settings.json` `hooks` by event and matcher | `hooks.json` | `hooks.json` | `.github/hooks/*.json` with events sessionStart, preToolUse (allow/deny/modify), postToolUse, agentStop, subagentStop, sessionEnd |
| Dependency guard | PreToolUse hook `dep-guard.py` | not wired | not wired | preToolUse hook can deny or modify; port needed |
| Sandbox and approval | `permissions.defaultMode` | `sandbox_mode`, `approval_policy` | client managed | cloud agent: Linux, network restricted to GitHub hosts by default; setup in `.github/workflows/copilot-setup-steps.yml` (job `copilot-setup-steps`) |
| MCP tools | `.mcp.json`, settings | `[mcp_servers.*]` | `mcp_config.json` | repository settings JSON or agent `mcp-servers:` (cloud agent only); secrets as Agents secrets |
| Rule sync | rulesync | rulesync | rulesync | not applicable; one repository folder |
| Cross-vendor loop | `~/.agents/xloop.json` (`source/xloop.json`) | same | same | not applicable |

## Review commands

Where each command or review step lives today, and its Copilot equivalent. Copilot facts are from the fetched documentation (see the concept map above); items not confirmed there are marked.

| Command or step | Claude Code | Codex | Antigravity | GitHub Copilot equivalent |
| :--- | :--- | :--- | :--- | :--- |
| `/dev` (development coordinator) | `commands/dev.md` in a project (`source/commands/dev.md`) plus the coordinator rules in `AGENTS.md` | project skill `dev` (`source/skills-project/dev/SKILL.md`) | read the coordinator specification by path ("Start the development loop") | skill `dev`, written from `source/skills-project/dev/SKILL.md` and `source/workflow/dev-coordinator-spec.md`; custom agents for the `mx-*` roles; the ledger tools are project code, not Copilot features |
| `/advisor` | `commands/advisor.md` dispatching `mx-advisor` (`source/commands/advisor.md`) | `mx-advisor` custom agent (`source/agents/codex/mx-advisor.toml`) | `advisor` skill | custom agent `mx-advisor` (`.github/agents/mx-advisor.agent.md`, read-only `tools`), invoked by name; a skill if no agent harness is available |
| `/pr-manager` | `commands/pr-manager.md` plus skill (`source/commands/pr-manager.md`) | project skill `pr-manager` | read the skill by path ("Start the PR manager") | skill `pr-manager` (from `source/skills-project/pr-manager/SKILL.md` and `source/workflow/pr-manager-ruling.md`); needs `gh` or an equivalent; merges stay a manual owner step |
| `/code-review` | built-in command on a PR | built-in review | none | Copilot code review on the pull request (built in); path-specific `.instructions.md` with `excludeAgent: "cloud-agent"` tunes it; a `/ship`-style automatic run is not confirmed |
| `/security-review` | built-in command | none | none | skill `security-review` (`.github/skills/security-review`), for use where no built-in command exists |
| `/ship` | typed line that runs `/code-review` on the PR before merge; a session cannot start it itself | none | none | none: manual step (request Copilot code review on the PR, then act on High and Medium findings) |
| `confidence-review` | skill | skill | skill | skill `confidence-review` (`.github/skills/confidence-review`) |
| `rewrite-tournament` | skill | skill | skill | skill `rewrite-tournament` (`.github/skills/rewrite-tournament`) |
| `adversarial-reviewer` | skill (`mx-architect` runs it on the PR diff) | skill | skill | skill `adversarial-reviewer` (`.github/skills/adversarial-reviewer`); the pre-merge reviewer is a custom agent that loads it |
| `/sweep` | skill (plus a project-specific variant, not included) | skill | skill | skill `sweep` (`.github/skills/sweep`) |
