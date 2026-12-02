# hopper: product

What hopper is, who it's for and the rules it must keep. Facts come from `spec/project.yaml` and the README unless marked inferred.

## What it does

Personal infrastructure for running large open-weight coding models cheaply. hopper rents a GPU by the hour on Vast.ai or RunPod, runs vLLM on it, gives it a stable Tailscale hostname (for example `vllm-qwen27b-vast:8000`) that any OpenAI-compatible client can use, and terminates the pod when the daily budget or hours cap is reached. Its contract is: give me a Tailscale hostname serving OpenAI-compatible inference, and don't let it cost more than $X a day. It also ships a course (`docs/course/`) that takes a reader from zero to a personal coding agent on a rented GPU.

## Users

- The owner, "just me, for now" (spec). Uses it from a laptop at a terminal, and from a phone through Termius, Tailscale and tmux.
- Anyone running expensive inference who wants reproducible per-vendor configs and a hard daily-spend cap (spec), including course readers.

## Must

- Offer one CLI with the same command surface across vendors: `gpu.sh <vendor> create|ssh|tunnel|terminate|status|health|logs|restart-vllm|spend|supervise`.
- Serve vLLM OpenAI-compatible at `:8000`, reachable by Tailscale hostname with no port-forward.
- Enforce `DAILY_BUDGET` ($/day) and optional `DAILY_HOURS`: the supervisor notifies, counts down `SUPERVISOR_GRACE_SECS` (default 60) so you can abort, then terminates.
- Keep model and GPU choices reproducible as profiles in `src/profiles/*.env`.
- Add a vendor with one file, `src/vendors/<name>.sh`.

## Must not

- Overspend: a pod must never outlive the cap unattended (inferred from the contract).
- Do health recovery. `supervise` is cost and hours only; auto-recreate and automatic vLLM restarts were deliberately dropped (the manual `restart-vllm` command stays).
- Grow into the agent harness, prompt routing or workflow tooling: that lives in `~/code/orchestrator` and consumes hopper's output over Tailscale.
- Commit secrets (`src/.env`: vendor API keys and the Tailscale auth key) or runtime state.
- Add a registry, plugin system or framework to the dispatcher.

## Not now

- Spot-interruption recovery and health checks (see Must not).
- Other inference servers or more vendors, until one is wanted: `src/legacy/setup-ollama.sh` is a leftover, not a supported path (inferred).
- Multi-user access or hosted use (inferred).
