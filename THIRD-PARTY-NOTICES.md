# Third-party notices

Each entry in the table below is vendored under `.github/skills/` and is MIT-licensed. The MIT licence text is the same for all of them (only the copyright line differs); the text is given once at the end. Two further skills, `impeccable` (Apache-2.0) and `unslop` (CC-BY-4.0), have their own sections after the MIT text. Owner-authored skills are covered by this repository's `LICENSE`.

| Skill folders | Upstream | Licence | Copyright |
| :--- | :--- | :--- | :--- |
| `subagent-driven-development`, `writing-plans`, `executing-plans`, `test-driven-development`, `systematic-debugging`, `verification-before-completion`, `requesting-code-review`, `receiving-code-review`, `dispatching-parallel-agents`, `finishing-a-development-branch`, `using-git-worktrees`, `brainstorming` | https://github.com/obra/superpowers (plugin version 7.0.2) | MIT | Copyright (c) 2025 Jesse Vincent |
| `ponytail`, `ponytail-review`, `ponytail-audit`, `ponytail-debt`, `ponytail-help` | https://github.com/DietrichGebert/ponytail (plugin version 4.7.0) | MIT | Copyright (c) 2026 DietrichGebert |
| `adversarial-reviewer` | https://github.com/alirezarezvani/claude-skills (`engineering-team/skills/adversarial-reviewer`); the skill's own frontmatter names author ekreloff | MIT | Copyright (c) 2025 Alireza Rezvani |
| `codebase-design`, `domain-modeling`, `grilling`, `resolving-merge-conflicts` | https://github.com/mattpocock/skills (`skills/engineering/*`, `skills/productivity/grilling`; `resolving-merge-conflicts` was removed upstream in v1.3.0 and is archived there) | MIT | Copyright (c) 2026 Matt Pocock |

Local copies of the `mattpocock/skills` folders may be older than upstream's current ones; the copy here is what the owner had installed.

## MIT License text

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## impeccable (Apache-2.0)

- Folder: `.github/skills/impeccable/` (version 4.11.0, the copy the owner had installed).
- Upstream: https://github.com/pbakaus/impeccable
- Licence: Apache License 2.0. Full text: `.github/skills/impeccable/LICENSE` (fetched from upstream). Upstream's `NOTICE.md` is kept as `.github/skills/impeccable/NOTICE`; it records that a platform-reference file is distilled from MIT-licensed ehmo/platform-design-skills and lists fonts under their own OFL licences (fonts belong to upstream's browser extension and are not part of this folder).
- Copyright: Copyright 2025 Paul Bakaus.
- Changes made: none. The folder is a verbatim copy of the installed skill; only `LICENSE` and `NOTICE` were added beside it.
- Bundled library: `scripts/modern-screenshot.umd.js` is a minified build of modern-screenshot, https://github.com/qq15725/modern-screenshot , MIT, Copyright (c) 2021-present wxm (licence read from the upstream repository's LICENSE file via the GitHub API; the bundle carries no banner and its version is not recorded). The MIT text above applies, with this copyright line.

## unslop (CC-BY-4.0)

- Folder: `.github/skills/unslop/` (the copy the owner had installed).
- Upstream: https://github.com/heydamir/unslop (`skills/unslop`); author site https://heydamir.design/unslop.
- Author: Damir Sokolovsky (@heydamir), who started the Unslopping series on X.
- Licence: Creative Commons Attribution 4.0 International, https://creativecommons.org/licenses/by/4.0/ . Licence text: `.github/skills/unslop/LICENSE` (fetched from upstream).
- Changes made: none to the skill text or its images. The folder is a verbatim copy; only `LICENSE` was added beside it. The credit paragraph at the top of its `SKILL.md` is kept as upstream requires. It includes `references/refs/*.webp` images (upstream's example before/after images that its `SKILL.md` references).
