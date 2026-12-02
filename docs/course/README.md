# Build Your Own Personal Coding Assistant

I have been using Claude on my laptop via CLI or the mobile app’s remote control for over a year. Whether for cost savings or curiosity, I wondered: **How can we set up the same on a self-hosted stack, usable from both my Mac and my phone?**

More on breaking down above question into smaller problems in this blog post: <https://www.maheshblog.in/blog/dev/2026-04-28-personal-coding-assistant-setup/>

And thus created this hands-on course for anyone who wants to try the same for themselves.

## What you'll learn at the end of this course

By the end, you'll have a coding assistant session you can start at your desk, pick up on your phone, and resume on your laptop without losing context. It is the same basic workflow I like in Claude's remote control: start on one device, continue on another. The difference is that the model, GPU, network, and agent are all pieces you can inspect and replace.

## What you're building

![personal-coding-assistant](images/personal-coding-assistant.png)

### Three machines, two paths

- **The agent loop.** You prompt Pi in tmux on your laptop. Pi calls vLLM on the GPU over HTTP. The model decides on a tool call; Pi runs it against your local repo and continues the loop.

- **The device handoff.** Your phone reattaches to the same tmux session over Tailscale. It only talks to your laptop — never to the GPU directly. It's just a second window into the same Pi process.

That's the whole architecture. Three components, two flows: agent ↔ model, and laptop ↔ phone.

## The slot table

Every box in the diagram is a _slot_. The course fills each slot with one specific tool, but the boundaries between tools are real.

| Slot          | Default     | Why                                                                 |
| ------------- | ----------- | ------------------------------------------------------------------- |
| Network       | Tailscale   | Mesh VPN that connects Mac, phone, and GPU pod with no public ports |
| Agent host    | Your laptop | The Mac you're already coding on                                    |
| GPU vendor    | Vast.ai     | Cheapest verified H100 / A100 supply I've found                     |
| Model server  | vLLM        | OpenAI-compatible, faster than Ollama out of the box                |
| Coding agent  | Pi          | CLI-native, runs inside tmux                                        |
| Mobile client | Termius     | Mobile SSH client that handles keys gracefully on iOS/Android       |

This table is not meant to lock you into these exact tools forever. Vast can become RunPod, Pi can become another CLI agent, and vLLM can become any OpenAI-compatible model server. The point is to keep the boundaries clean enough that swapping one layer does not force a rewrite of the others. [Lesson 06](06-capstone.md)'s capstone exercises every row of this table at once.

The default model is **Qwen3.6-27B at AWQ-INT4 quantization, served at 65K context** — about 14GB of weights plus 10–15GB of KV cache, which is why the harness keeps an 80GB VRAM floor. [Lesson 03](03-vast-ai.md) has the sizing math if you want to swap in a different model.

## Design principles

The slot table is what the system _is_. These are the rules I kept coming back to while building it.

- **Separation of concerns.** Pi runs the agent loop, vLLM serves the model, and the supervisor watches the budget. If one piece starts doing two jobs, the setup gets harder to debug.

- **Open contracts between tools.** Pi talks to vLLM over the OpenAI HTTP API. The dispatcher talks to vendors through named bash functions (`vast_create`, `runpod_create`). That is what makes the pieces swappable instead of tangled together.

- **Failure isolation.** Close the terminal, tmux survives. Lose the GPU, Pi keeps the conversation. When something breaks, you should know which layer to restart.

- **Cost as a first-class concern.** Per-second billing, one-command provisioning, and automatic termination keep cost visible and bounded.

When a design choice feels questionable, ask which rule it serves. If the answer is "none of them", it probably does not belong in the first version.

## Prerequisites

- **A Mac.** This course is written for macOS. Every install command assumes Homebrew. The same architecture applies on Linux or Windows. Tailscale, Vast.ai, vLLM, tmux, and Pi all run elsewhere but you'll need to translate the install steps yourself. That translation is currently out of scope.
- **Comfortable in a shell.** You've used `cd`, `ls`, `ssh`, edited a file in a terminal editor.
- **Helpful, but not required: prior agent experience.** The course teaches you to run your own coding agent, but it helps if you have used tools like Cline, Cursor, Claude Code, aider, Pi, or OpenCode before.
- **A credit card with $5–$10 on it.** Vast.ai's minimum top-up is usually around $5. Budget closer to $10 if you expect retries, slower downloads, or extra experimentation.

## Toolbelt

Install everything before [lesson 01](01-tmux.md). Each command should print a version when you're done.

```bash
# Homebrew (skip if you have it).
which brew || /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Shell tools.
brew install tmux jq git

# Tailscale — the network.
brew install --cask tailscale

# Vast.ai CLI.
brew install vast

# Pi — the coding agent.
brew install pi-coding-agent
```

Verify:

```bash
tmux -V && jq --version && git --version && tailscale version && vastai --version && pi --version
```

If any of those fail, fix it before starting the course.

### Clone the repo and add a shortcut

The lessons reference `~/code/hopper/src/...` throughout. Clone the repo there and symlink the session launcher onto your `PATH` so later lessons (and your phone) can just type `remote-session` instead of the full path:

```bash
mkdir -p ~/code && cd ~/code
git clone https://github.com/ugudlado/hopper.git   # or the upstream URL

mkdir -p ~/.local/bin
ln -sf ~/code/hopper/src/remote-session.sh ~/.local/bin/remote-session

# Confirm it's on PATH:
command -v remote-session
```

If `command -v remote-session` prints nothing, add `export PATH="$HOME/.local/bin:$PATH"` to your shell profile (`~/.zshrc` on macOS) and open a new terminal.

**Ready?** [**Start with lesson 01 — tmux →**](01-tmux.md)

> **On Windows, or want to drive everything from VS Code with RunPod?** Take the parallel on-ramp first: [**Lesson 0 — Running Hopper from VS Code on Windows with RunPod**](00-vscode-runpod.md). It installs every Windows prerequisite (Git Bash, jq, Tailscale, runpodctl) and ends with Copilot Chat agent mode pointed at your pod.

## Lessons

1. **[tmux](01-tmux.md)**: Sessions that outlive the terminal you started them in. _This is what makes the device handoff possible._
2. **[Tailscale](02-tailscale.md)**: A private network connecting your laptop, your phone, and your GPU pod. _No public ports anywhere._
3. **[Vast.ai](03-vast-ai.md)**: Account, credit, CLI, API key. _H100s by the hour instead of by the year._
4. **[`gpu.sh`](04-gpu-sh.md)**: One command to provision a pod from a profile. _You'll do this dozens of times; it has to be boring._
5. [**Pi**](05-pi.md): Register your vLLM pod with Pi via `~/.pi/agent/models.json`, run it inside tmux. _CLI-native, which is what makes the handoff work._
6. [**Capstone project**](06-capstone.md): Practice laptop ↔ phone handoff, then run self-test scenarios.

## Time and cost expectations

**Plan on roughly $1/hr** for a verified A100 SXM4 80GB on Vast with a recent driver (CUDA 12.6+). It can be a bit less or more depending on the day and what's available. With `DAILY_HOURS=5`, that's about $5/day, or ~$100/month if you run the daily envelope every weekday.

| Lesson         | Time      | GPU cost                       | Device needed    |
| -------------- | --------- | ------------------------------ | ---------------- |
| 01 — tmux      | 15–20 min | $0                             | Laptop           |
| 02 — Tailscale | 20–30 min | $0                             | Laptop + phone   |
| 03 — Vast.ai   | 20–30 min | $0 until you rent              | Laptop           |
| 04 — `gpu.sh`  | 30–45 min | ~$1 for a create + idle window | Laptop + GPU pod |
| 05 — Pi        | 30–45 min | GPU running while you test     | Laptop + phone   |
| 06 — Capstone  | 20–30 min | GPU running during handoff     | Laptop + phone   |

The main cost risk is not the course itself; it is forgetting to terminate the pod. Keep the supervisor running whenever the GPU is up.

## References

- Qwen models: [https://qwenlm.github.io/](https://qwenlm.github.io/)
- Qwen3.6-27B-AWQ-INT4: [https://huggingface.co/cyankiwi/Qwen3.6-27B-AWQ-INT4](https://huggingface.co/cyankiwi/Qwen3.6-27B-AWQ-INT4)
- vLLM: [https://docs.vllm.ai/](https://docs.vllm.ai/)
- Ollama: [https://ollama.com/](https://ollama.com/)
- RunPod: [https://www.runpod.io/](https://www.runpod.io/)
- Vast.ai: [https://vast.ai/](https://vast.ai/)
- Tailscale (Magic DNS): [https://tailscale.com/kb/1081/magicdns](https://tailscale.com/kb/1081/magicdns)
- tmux: [https://github.com/tmux/tmux/wiki](https://github.com/tmux/tmux/wiki)
- Termius: [https://termius.com/](https://termius.com/)
- Claude Code: [https://www.anthropic.com/claude-code](https://www.anthropic.com/claude-code)
- Pi Coding Agent: [https://pi.dev](https://pi.dev)
- Cline (VS Code extension): [https://cline.bot/](https://cline.bot/)

---

|     |     | **[Lesson 01 — tmux →](01-tmux.md)** |
| :-- | :-: | -----------------------------------: |
