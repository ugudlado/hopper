# Setup notes

Decisions about hopper's tooling and checks, the upkeep log, and gaps that are known but not yet fixed. Newest first.

## 2026-12-02: agent docs

- `AGENTS.md` (repo facts plus the synced shared rules, the only agent instruction file), `PRODUCT.md`, `docs/architecture.md` and this file follow Hawkeye's agent-files standard; `.tmp/` is git-ignored for worktrees.
- `CLAUDE.md` is gone. Its rules moved into `AGENTS.md` (approach before implementation, minimal fixes, root-cause debugging, supervise is cost-only) and `docs/architecture.md` (vendor contract, spend log format). `spec/project.yaml` stays as the structured project context.
- Skills are pinned per repo in `skills-lock.json` (develop, explorer, designer, design-reviewer, developer, code-reviewer, qa-tester, learner from `ugudlado/agent-skills`; `project-setup` from `ugudlado/hawkeye`).

## Known gaps (not filled on purpose)

- No CI, no tests for the harness, no formatter and no pre-commit hook. `shellcheck` runs clean of errors but reports existing warnings (for example SC1090, SC2034, SC2064); there is no config for it.
- The profiles in `src/profiles/` still reference an old `H100_A100_FIXES.md` name; the file is now `docs/archive/h100-a100-fixes.md`.
- `src/legacy/setup-ollama.sh` is unused and undocumented.
- `spec/project.yaml` mentions `~/.workflows/-/.last-pod-id`, which nothing in `src/` or `docs/` uses (checked with grep).
