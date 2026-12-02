# hopper: architecture

How hopper is built. Keep it short and current; update it in the PR that changes it.

## Overview

A small bash harness with no build step. `gpu.sh <vendor> <command>` runs on the owner's Mac; `setup-vllm.sh` runs on the rented pod.

| Path | Role |
| --- | --- |
| `src/gpu.sh` | Dispatcher: resolves `<vendor>`, sources `src/vendors/<vendor>.sh` and calls `<vendor>_<command>` by function indirection |
| `src/lib/gpu-common.sh` | Shared primitives: env loading, spend log, the supervise loop, tunnel management |
| `src/vendors/vast.sh`, `runpod.sh` | One file per vendor (Vast via the `vastai` CLI, RunPod via `runpodctl` and GraphQL) |
| `src/profiles/*.env` | Per-model and per-GPU configs, selected with `PROFILE=<name>` |
| `src/setup-vllm.sh` | Runs on the pod: installs vLLM (uv, cu128 backend), joins Tailscale, serves the model |
| `src/remote-session.sh` | Mac-side tmux helper for phone sessions over Tailscale |
| `docs/` | Course, cost analysis, GPU runbook, issue log, archived spike notes; index in [docs/README.md](README.md) |
| `spec/project.yaml` | Vision, contract, gotchas and learnings, kept as structured project context |

Flow: `gpu.sh vast create` provisions the pod, runs `setup-vllm.sh` on it, the pod joins the tailnet, and clients call `http://<hostname>:8000/v1`. `gpu.sh vast supervise` polls (default every 30 s) and terminates at the cap.

## Layers and where code goes

- Dispatcher (`gpu.sh`) knows only the verbs. `KNOWN_COMMANDS` there is the canonical command surface; add a verb to it when a vendor needs one.
- Vendor code stays in `src/vendors/<name>.sh`. Anything vendor-agnostic goes in `src/lib/gpu-common.sh`. Vendors never call each other.
- Vendor contract: required `create`, `terminate`, `ssh`, `status`, `logs`; optional `tunnel`, `restart_vllm`, `health`. `supervise` and `spend` are one-liners delegating to `supervise_loop` and `compute_spend_today` in `gpu-common.sh`.
- Model or GPU variants are a new profile in `src/profiles/`, not a code change.
- Pod-side code is `setup-vllm.sh` only; Mac-side code must not assume it runs on the pod.

## Data

No database. Flat files, all git-ignored:

- `SPEND_LOG` (default `src/.spend-log`, override with the `SPEND_LOG` env var): lines of `<epoch> <pod_id> <rate_or_STOP>`. `record_spend_start <rate>` takes an explicit rate so Vast's `dph_total` and RunPod's `costPerHr` share one log, and `compute_spend_today` (an awk parser, keyed by pod id) sums it. Changing the format breaks that parser.
- `src/.vast-instance-id-*`, `src/.runpod-pod-id-*`, `src/.last-pod-id`, `src/.tunnel-pid`: the active instance and tunnel. (`spec/project.yaml` also mentions `~/.workflows/-/.last-pod-id`, which no script uses.)
- Secrets in `src/.env` (template `src/.env.example`).

## Integrations

- Vast.ai (`vastai` CLI) and RunPod (`runpodctl`, GraphQL API), authenticated by `VAST_API_KEY` and `RUNPOD_API_KEY`.
- Tailscale: the pod joins with `TAILSCALE_AUTHKEY` (reusable, ephemeral, pre-approved) and gets a stable hostname.
- vLLM, Hugging Face models, tmux, and optionally Pi, Cline and Termius on the client side (taught in the course).
- Consumers (`~/code/orchestrator` and others) use the Tailscale hostname only.

## Decisions

- Name-based dispatch with no registry or plugin manifest: it scales without a framework, so keep it.
- `supervise` is cost and hours only. Health recovery complicates the loop and isn't always wanted, so it was dropped.
- The spend log is vendor-agnostic via an explicit rate argument, so mixed-vendor logs work.
- Vendor CLI quirks are documented and worked around, not hidden behind guardrails: see `gotchas:` in `spec/project.yaml` and [gpu-runbook.md](gpu-runbook.md) (for example the broken Vast `gpu_ram` filter, `create --ssh` not starting the instance, and interactive `destroy`).
- Tailscale instead of per-session SSH tunnels (`tunnel` stays as a fallback).
