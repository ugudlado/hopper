# Lesson 0 — Running Hopper from VS Code on Windows with RunPod

This is the zero-to-working path if you're on **Windows**, want to drive everything from **VS Code** (including GitHub Copilot Chat in agent mode), and prefer **RunPod** over Vast.ai.

The rest of the course (lessons 01–06) is macOS + Vast.ai oriented. This lesson is a parallel on-ramp: by the end of it you will have a RunPod pod running vLLM, joined to your tailnet, and reachable from VS Code via the Ollama-compatible bridge.

If you already use macOS, skip this and go to [the course README](README.md).

## What you'll have at the end

- A Windows machine that can run `./src/gpu.sh runpod create` from a Git Bash terminal in VS Code.
- A RunPod pod running vLLM (OpenAI-compatible) on port `8000`, plus the in-pod Ollama bridge on `11434`.
- Both reachable privately over Tailscale by hostname — no public ports, no SSH tunnel for everyday use.
- GitHub Copilot Chat configured to use your pod as an Ollama provider in agent mode.

## Prerequisites

- Windows 10 or 11 with admin rights to install software.
- A GitHub account (for VS Code + Copilot Chat).
- A credit card with **$5–$10** for RunPod top-up.
- A Tailscale account (free tier is enough).

## 1. Install the toolbelt

You need: Git Bash (shell + ssh + scp + curl), jq, Tailscale for Windows, runpodctl, and VS Code. The easiest path is [winget](https://learn.microsoft.com/windows/package-manager/winget/), bundled with Windows 11 and recent Windows 10.

Open **PowerShell as Administrator** and run:

```powershell
winget install --id Git.Git -e
winget install --id stedolan.jq -e
winget install --id tailscale.tailscale -e
winget install --id Microsoft.VisualStudioCode -e
winget install --id Microsoft.OpenSSH.Beta -e   # only if `ssh` is missing
```

`runpodctl` is not in winget. Install it from the official release into a folder on `PATH`:

```powershell
$dest = "$env:USERPROFILE\bin"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Invoke-WebRequest -Uri "https://github.com/runpod/runpodctl/releases/latest/download/runpodctl-windows-amd64.exe" `
  -OutFile "$dest\runpodctl.exe"
# Add to PATH for new shells:
setx PATH "$env:PATH;$dest"
```

Close PowerShell. Open a **new** Git Bash terminal (Start menu → "Git Bash") and verify:

```bash
git --version
bash --version
ssh -V
jq --version
tailscale version
runpodctl version
code --version
```

If any command is "not found", fix the install before continuing. PATH changes only apply to **new** terminals — close and reopen if needed.

> **Why Git Bash, not WSL or PowerShell?** `gpu.sh` is bash and uses POSIX tools (`awk`, `sed`, `scp`, `mktemp`). Git Bash ships all of them and stays out of WSL's filesystem-translation issues. If you already live in WSL, that works too — just clone the repo inside WSL so paths are Linux-native.

## 2. Open VS Code with the right defaults

Install these extensions (in VS Code or via the command line):

```powershell
code --install-extension GitHub.copilot
code --install-extension GitHub.copilot-chat
code --install-extension ms-vscode-remote.remote-ssh
```

Set Git Bash as the default integrated terminal so every terminal you open in VS Code is the same shell `gpu.sh` runs in. In VS Code:

1. `Ctrl+Shift+P` → **Terminal: Select Default Profile** → **Git Bash**.
2. Open a new terminal (`Ctrl+\``) and confirm the prompt looks like `user@host MINGW64 ~`.

## 3. Set up Tailscale

1. Sign in to the Tailscale tray app on Windows (`Tailscale → Log in`). Your laptop joins your tailnet.
2. In the [admin console](https://login.tailscale.com/admin/dns), turn on **MagicDNS**. This lets you reach pods by hostname (e.g. `vllm-qwen27b:8000`) instead of IP.
3. Create a reusable auth key at [`/admin/settings/keys`](https://login.tailscale.com/admin/settings/keys):
   - **Reusable**: ON
   - **Ephemeral**: ON (so destroyed pods leave no stale device entries)
   - **Pre-approved**: ON
4. Copy the key. You'll paste it into `src/.env` in step 5.

## 4. Set up RunPod

1. Create an account at [runpod.io](https://www.runpod.io/) and add credit ($5–$10 is fine to start).
2. In **Console → Settings → API Keys**, create a key with read/write access. Copy it.
3. In a Git Bash terminal, configure `runpodctl`:

   ```bash
   runpodctl config --apiKey <paste-your-key>
   runpodctl pod list   # should return an empty list (or your existing pods), not an auth error
   ```

   This writes `~/.runpod/config.toml` and generates an SSH key at `~/.runpod/ssh/RunPod-Key-Go`. Hopper auto-detects that key, so you don't need to copy it anywhere.

## 5. Clone the repo and configure `.env`

In Git Bash:

```bash
mkdir -p ~/code && cd ~/code
git clone https://github.com/ugudlado/hopper.git
cd hopper
cp src/.env.example src/.env
```

Open `src/.env` in VS Code (`code src/.env`) and set:

```env
TAILSCALE_AUTHKEY=tskey-auth-...        # from step 3
RUNPOD_API_KEY=...                       # from step 4

# Daily caps. The supervisor terminates the pod when either is hit.
DAILY_BUDGET=5
DAILY_HOURS=5

# Enable the in-pod Ollama-compatible bridge for VS Code Copilot Chat agent mode.
OLLAMA_SHIM_ENABLED=1
```

Leave `VLLM_API_KEY` and `RUNPOD_EXPOSE_HTTP` empty — Tailscale is the access path, and public RunPod ports are not needed.

Save the file. `.env` is gitignored; double-check before any `git add`.

## 6. Create the pod

Still in Git Bash, from the repo root:

```bash
PROFILE=qwen3.6-27b-4b ./src/gpu.sh runpod create
```

What this does, in order:

1. Picks an A100 80GB on RunPod, attaches a 60GB network volume named `vllm-cache` (created on first run).
2. SSHs in, copies `setup-vllm.sh` and `vscode-ollama-bridge.py` to the pod.
3. Installs vLLM, joins Tailscale as `vllm-qwen27b`, starts vLLM on `:8000` and the bridge on `:11434`.
4. Records spend start and, if `tmux` is installed, launches the supervisor in a tmux session named `guard`. Git for Windows has no tmux, so on Git Bash the supervisor is off (you'll see an `AUTO_SUPERVISE` warning): run `./src/gpu.sh runpod terminate` yourself before your daily cap, or run Hopper inside WSL where tmux is available.

First boot takes 8–15 minutes (model download + JIT compile). On reruns with the network volume attached, it's 1–2 minutes.

Watch progress in another Git Bash terminal:

```bash
PROFILE=qwen3.6-27b-4b ./src/gpu.sh runpod logs
```

When it's serving, this works from your Windows machine:

```bash
curl http://vllm-qwen27b:8000/v1/models
curl http://vllm-qwen27b:11434/api/tags
```

If the curl fails: see the [recovery section](#recovery-from-a-broken-create) below.

## 7. Wire VS Code Copilot Chat to your pod

Copilot Chat's agent mode supports BYOK via the Ollama API. The in-pod bridge speaks Ollama and proxies to vLLM, so VS Code treats your pod like a local Ollama install.

1. In VS Code, open the Copilot Chat side panel.
2. Click the **model picker** at the bottom of the chat box → **Manage Models** → **Ollama**.
3. Set the Ollama endpoint to:

   ```text
   http://vllm-qwen27b:11434
   ```

4. VS Code lists the available models (you'll see whatever `VLLM_MODEL` resolves to in the profile, e.g. `cyankiwi/Qwen3.6-27B-AWQ-INT4`). Tick it.
5. Switch the chat to **Agent** mode and pick that model.

Sanity check: ask Copilot Chat to "list the files in this repo." It should pick up the workspace and call its filesystem tool against your pod-served model.

## 8. Tear it down

When you're done for the day:

```bash
PROFILE=qwen3.6-27b-4b ./src/gpu.sh runpod terminate
```

The network volume survives, so the next `create` reuses the downloaded model. Where the supervisor runs (WSL or macOS/Linux with tmux; not Git Bash), it also terminates the pod automatically once `DAILY_BUDGET` or `DAILY_HOURS` is hit.

## Recovery from a broken create

If `runpod create` exits after the pod is created but before setup finishes (network blip, SSH timeout, etc.) — the pod is still billing, but vLLM and the bridge are not running. Re-run setup in place instead of recreating:

```bash
PROFILE=qwen3.6-27b-4b ./src/gpu.sh runpod restart-vllm
```

This re-copies the setup script and bridge, re-joins Tailscale, restarts vLLM, and (re)starts the supervisor. See [`gpu-runbook.md`](../gpu-runbook.md) for the underlying behavior and known RunPod-on-Git-Bash quirks (CRLF in `runpodctl` output, SSH endpoint lag, etc.).

## Where to go next

You now have the same architecture lessons 01–06 build up to, just from a Windows + VS Code starting point. Skim these if you want the conceptual background:

- [Lesson 01 — tmux](01-tmux.md): why the agent loop survives terminal closes (needs WSL on Windows; Git Bash has no tmux, so the budget supervisor stays off there).
- [Lesson 02 — Tailscale](02-tailscale.md): how MagicDNS turns `vllm-qwen27b` into a routable hostname.
- [Lesson 04 — `gpu.sh`](04-gpu-sh.md): the dispatcher, profiles, and supervisor in detail.

The Pi lesson ([05](05-pi.md)) is optional on Windows — Copilot Chat agent mode covers the same "agent talks to vLLM" loop without installing Pi.
