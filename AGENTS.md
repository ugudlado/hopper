# Working on hopper (for agents)

hopper is a personal GPU-rental harness in bash: it provisions a vLLM pod on Vast.ai or RunPod, exposes it over Tailscale as an OpenAI-compatible endpoint, and terminates it when the daily budget is spent. `src/gpu.sh` is a name-based dispatcher (`gpu.sh <vendor> <command>` calls `<vendor>_<command>`), `src/vendors/` holds one file per vendor, `src/lib/gpu-common.sh` the shared primitives, `src/profiles/*.env` the per-model and per-GPU configs. [README.md](README.md) is the full guide; [spec/project.yaml](spec/project.yaml) holds the project context (vision, contract, gotchas, learnings). Anything that consumes the endpoint (agent harnesses, prompt routing, workflow tooling) lives in `~/code/orchestrator`: don't reach back across that boundary.

## Commands

| What | Command |
| --- | --- |
| Lint | `shellcheck src/*.sh src/lib/*.sh src/vendors/*.sh` (no config in the repo; shellcheck is installed locally) |
| Types | None |
| Tests | None for the harness (`bats` is installed but unused). The course has `docs/course/test/run-tests.sh` for its sample app |
| Build | None |
| Dev | `cp src/.env.example src/.env`, then `PROFILE=<name> ./src/gpu.sh <vendor> <command>` (see the README quickstart) |

## Read before you change

- **What it is for and its limits:** [PRODUCT.md](PRODUCT.md).
- **How it's built (dispatcher, vendor contract, spend log):** [docs/architecture.md](docs/architecture.md).
- **Decisions, upkeep log and known gaps:** [docs/setup-notes.md](docs/setup-notes.md).
- **Vendor quirks and recovery steps:** [docs/gpu-runbook.md](docs/gpu-runbook.md); the doc index is [docs/README.md](docs/README.md).
- **Confirmed gotchas and learnings:** `gotchas:` and `learnings:` in [spec/project.yaml](spec/project.yaml).

## Rules

- There is no CI. Run shellcheck on the scripts you changed yourself before you push or merge. Nothing here is covered by an automated test, so exercise a change against a real pod or a stubbed vendor CLI and say which.
- Nothing runs from the main checkout except what you start by hand. `gpu.sh ... create` rents a real GPU and costs money, and `supervise` is what stops it: don't create a pod unless asked, and never leave one running.
- Secrets live in `src/.env` (git-ignored; template in `src/.env.example`). Never print or commit them. Runtime state (`src/.spend-log`, `src/.last-pod-id`, `src/.vast-instance-id-*`) is git-ignored too.
- **State the approach before you implement**, in three bullets: files touched, the mechanism in one sentence, and what you are deliberately not doing. Skip this only for trivial single-file edits under about 10 lines.
- **Keep fixes minimal.** The repo is small on purpose: no registry, plugin system or framework, and no "while I'm here" cleanups. If a refactor starts to feel generic, stop and confirm.
- **Debug the root cause.** Vendor CLIs lie (Vast's `gpu_ram` filter returns nothing, `--ssh` provisions but doesn't start, `destroy` prompts, hosts go offline). Check whether the CLI is the bug first (`docs/gpu-runbook.md`), verify flags with `--raw` output, and document a vendor bug and work around it explicitly instead of adding guardrails.
- **`supervise` is cost and hours only.** Don't add health recovery or auto-recreate; that was dropped on purpose.
- Adding a vendor, or changing the spend log format (`<epoch> <pod_id> <rate_or_STOP>`, parsed by `compute_spend_today`'s awk), follows the contract in [docs/architecture.md](docs/architecture.md). Keep the `KNOWN_COMMANDS` regex in `src/gpu.sh` in sync with the real verbs.

<!-- shared-rules:start v=246e2137 (synced from Hawkeye skills/project-setup/agent-files/shared-rules.md; edit it there) -->
## Shared rules (every project)

Every repo carries the same copy of this section, so each one works on its own without user-global instructions. Don't edit it here: change the source in Hawkeye (`skills/project-setup/agent-files/shared-rules.md`) and sync it to the repos with `pnpm agent-files`.

### Memory

- Shared memory is **Basic Memory** (MCP server `basic-memory`, project `memory`), used by Claude Code, Codex, pi and Hermes on every machine, so work can move between agents.
- Before starting, search it for this repo (`bm_search`, then `bm_read` or `bm_context`). Recent sessions from other agents are there.
- Save durable facts, decisions and preferences with `bm_write` into `<repo>/notes/` (the git repo's name; a worktree counts as its repo), or `global/notes/` when they aren't tied to one repo. Read first and update an existing note instead of adding a near-duplicate. Session notes are captured automatically; don't write them by hand.
- Decisions and known gaps about this repo's own setup also go in `docs/setup-notes.md`.

### Project docs

Every repo has the same docs, and `AGENTS.md` links them under **Read before you change**:

- `PRODUCT.md`: what the product is, who it's for, what it must and must never do. Product truth; read it before changing behaviour.
- `docs/architecture.md`: how it's built: layers and where code goes, data flow, storage, integrations, and the decisions behind them.
- `docs/setup-notes.md`: decisions about tooling, the upkeep log, known gaps.
- `README.md`: how a person runs it.

When a change alters what one of these says, update it in the same PR. Keep `AGENTS.md` to what an agent needs every session and link the rest.

### How work is done

- A change that ends in a PR follows the `develop` skill. The development skills (`explorer`, `designer`, `design-reviewer`, `developer`, `code-reviewer`, `qa-tester`, `learner`) live in `ugudlado/agent-skills` (`~/code/agent-skills`); improve them there, not in a copy.
- New projects, setup gaps, security reviews and upkeep (PR triage, green checks, branch cleanup) follow Hawkeye's `skills/project-setup` skill.
- Keep the main checkout on `main` with no uncommitted changes. Do branch work in a worktree inside the repo's own `.tmp/` folder (`git worktree add .tmp/<slug> -b <branch>`; `.tmp/` is git-ignored). Repo scratch files go in `.tmp/` too.
- Commit, push, open or merge a PR only when asked. Run the repo's checks (the Commands above) before calling a PR ready; when the repo has no CI, paste the local results in the PR.
- After a merge, delete the branch locally and on `origin`. When cleaning up, compare a branch's content with `main`: `git branch --merged` misses squash merges.
- The repo is self-sufficient: the rules, plugins and MCP servers it needs are declared in it (`AGENTS.md`, `.claude/settings.json`, `.mcp.json`), not in user-global config. `AGENTS.md` is the one instruction file every agent reads; there is no `CLAUDE.md`.
- Skills are installed per repo with `npx skills` and pinned in `skills-lock.json` (committed); `.agents/skills/` and the `.claude/skills/<name>` links are git-ignored. After cloning, and in each new `.tmp/<slug>` worktree (both folders are git-ignored), restore them with `npx -y skills@1.10.0 install -a claude-code codex -y`. Never install skills globally (`-g`).

### Working rules

- When a constraint is ambiguous (units, types, API shape), state your assumption before building.
- Before a destructive or scope-expanding change (deleting files or branches, changing tracked config), say why and check there isn't a smaller fix.
- Check versions, libraries and external APIs in their docs or on the web, not from memory. Before planning tests, check the test tooling is actually installed.
- Secrets are never printed, logged or committed. Keep `.env*` ignored and an `.env.example` instead.
- Flag a security issue outside the task's scope; don't fix it silently.
- If you don't know, say so and say how you'd find out.
- In a sandbox, `gh` and `git push` can fail with a TLS error (`x509: OSStatus -26276`), and tests that bind a local port fail when port binding is blocked. Re-run those outside the sandbox before calling it a bug.

### Communication

- Short by default, conclusions first. No filler. Don't play down technical risk.
- Disagree when you have a reason, and say how sure you are. When something is unclear, ask one focused question.

### Models

- **Opus drives**: it orchestrates, plans, scopes, integrates and makes the decisions.
- **Fable reviews**: plans before implementation, and code and PRs before merge.
- **Smaller models execute**: Sonnet by default, Haiku for mechanical edits, Opus for judgment-heavy execution (cross-cutting refactors, tricky merges, subtle debugging). The driver checks their result (runs the checks, reads the diff) before committing.
<!-- shared-rules:end -->
