# Astryx as a reference

Astryx is Meta's open-source React design system (`facebook/astryx`; the upstream README states
MIT, beta, React 19 and StyleX). This skill may use it **as a reference only**: as a source of
names for step 1 and of alternatives for step 3. It is not a dependency of the project.

## Off until the owner rules

A project turns this on by recording, in its design rules, the owner's dated ruling that Astryx
may be used as a reference. Until then `SKILL.md` does not offer it. Before first use, pin a real
version, read the licence in the package, and confirm the commands below with `--help`. The
summary here comes from the upstream READMEs as read on 2026-12-10 and was not checked against a
run.

## Allowed once ruled

Run the CLI from a scratch folder outside the repository, at the pinned version:

```bash
mkdir -p "$SCRATCH/astryx" && cd "$SCRATCH/astryx"
npx -y @astryxdesign/cli@<pinned> component --list
npx -y @astryxdesign/cli@<pinned> component Table
npx -y @astryxdesign/cli@<pinned> template --list
npx -y @astryxdesign/cli@<pinned> docs principles   # also: tokens, layout, styling
npx -y @astryxdesign/cli@<pinned> search "<element>"
```

Record the version you ran. The upstream docs disagree on the current version, so do not use
`latest` without recording what it resolved to.

- **Step 1 (Inventory):** names for elements that the design rules do not name.
- **Step 3 (Grill):** an alternative's structure and behaviour, labelled "Astryx `<Component>`
  (reference)", restyled to the project's tokens. Astryx's own themes are never offered.

## Never

- `astryx init` in the project. It writes its own guide into `AGENTS.md` and `CLAUDE.md`.
- Installing `@astryxdesign/*` or `@stylexjs/stylex` in the application. If the app already uses
  another styling system (Tailwind, CSS modules), Astryx adds a second one. Adopting it as code
  needs a decision record and the owner's approval.
- `astryx doctor` (checks Astryx code) and `astryx swizzle` (copies source): neither applies to a
  reference.
- `astryx mcp`: the CLI is enough. Adding an MCP server is a settings change for the owner.
