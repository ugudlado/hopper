# GPU Runbook

Operational notes for creating, serving, debugging, and shutting down rented GPU pods. The course uses Vast.ai by default, but the same harness also supports RunPod.

## Vast.ai Search And Provisioning

Use the harness search instead of raw `vastai search offers` queries:

```bash
PROFILE=qwen3.6-27b-4b-vast ./src/gpu.sh vast search
```

The Vast CLI has returned false zero-result searches for `gpu_ram>=N` filters. `gpu.sh vast search` asks Vast for a broader raw list, then filters GPU name and VRAM locally. Defaults are `VAST_GPU_NAME=A100_SXM4` and `VAST_MIN_VRAM_MB=80000`.

Common Vast create failures:

| Symptom                                 | Likely cause                                          | Fix                                                                      |
| --------------------------------------- | ----------------------------------------------------- | ------------------------------------------------------------------------ |
| Pod stays in `loading`                  | Fresh host is pulling a large image                   | Wait up to 15 minutes before retrying.                                   |
| `manifest unknown` or invalid image     | Bad Docker image tag                                  | Use the known-good Vast profile image.                                   |
| SSH permission denied                   | Key missing from Vast account                         | Run `vastai show ssh-keys`; register `~/.ssh/id_ed25519.pub` if missing. |
| Instance created but never starts       | Vast `create instance --ssh` does not start instances | Harness calls `vastai start instance <id>` after create.                 |
| Destroy hangs                           | Vast prompts interactively                            | Harness pipes confirmation for destroy.                                  |
| SSH proxy logs remote forwarding errors | Vast platform proxy issue                             | Retry later or consider a direct-port refactor if it becomes frequent.   |

When a create attempt fails, check the provider state before layering on local fixes:

```bash
vastai show instances --raw | jq '.[0] | {id, actual_status, status_msg, ssh_host, ssh_port}'
```

## vLLM Runtime Fixes

## RunPod SSH On Git Bash

RunPod creates public ingress for pod `ports` entries beyond `22/tcp`, including
`*.proxy.runpod.net` URLs for `*/http` ports. Hopper defaults to `22/tcp` only,
so vLLM is reached via Tailscale or an explicit SSH tunnel.

Public RunPod ports are blocked unless both conditions are true:

```env
RUNPOD_PUBLIC_PORTS_ACK=I_UNDERSTAND_THIS_IS_PUBLIC
VLLM_API_KEY=<strong random token>
```

Generate the API key from Git Bash with OpenSSL:

```bash
openssl rand -hex 32
```

With `VLLM_API_KEY` set, `setup-vllm.sh` starts vLLM with `--api-key`, and
clients must send `Authorization: Bearer <VLLM_API_KEY>`. `RUNPOD_EXPOSE_HTTP=1`
and custom `RUNPOD_PORTS` are for short manual tests only.

On Windows Git Bash, `runpodctl pod get ... | jq -r ...` can leave a trailing
carriage return on the parsed SSH port. That turns `22008` into `$'22008\r'`,
so the harness fails with `Bad port` even though the same endpoint works when
typed manually from `runpodctl` output. `get_pod_endpoint` strips `\r` from the
parsed IP and port before calling `ssh`.

RunPod can also publish a pod as `RUNNING` before the SSH endpoint is usable.
The harness waits for `runpodctl pod get <id>` to expose `.ssh.ip` and
`.ssh.port` before connecting.

## VS Code Ollama Agent Mode

Hopper's primary contract is still an OpenAI-compatible vLLM endpoint on `:8000`.
For VS Code clients that only speak the Ollama API, enable the in-pod shim:

```env
OLLAMA_SHIM_ENABLED=1
OLLAMA_SHIM_VERSION=0.6.4
OLLAMA_SHIM_PORT=11434
```

This keeps vLLM as the only model server and starts a sibling compatibility
process inside the pod that proxies Ollama requests to `http://127.0.0.1:8000/v1`.
Use Tailscale to reach it privately:

```text
http://<tailnet-host>:11434
```

Do not route this through OpenRouter unless you explicitly want a third-party
broker in the path. The intended Hopper pattern is local vLLM + local shim,
both private to the tailnet.

If a create command exits after the pod is created but before setup completes,
the pod may be reachable by SSH with an empty `/workspace` and no vLLM or
Tailscale process yet. Recover in place instead of recreating:

```bash
PROFILE=qwen3.6-27b-4b ./src/gpu.sh runpod restart-vllm
```

That command re-copies `src/setup-vllm.sh`, joins Tailscale if configured, and
starts vLLM on the existing pod. It also records an active spend-log entry and
starts the budget supervisor if the original create command exited before those
steps ran.

### Qwen3.x GDN On CUDA < 12.6

Qwen3.5/Qwen3.6 can fail on first inference when flashinfer tries to JIT Gated Delta Net kernels against CUDA 12.4:

```text
namespace "cuda::ptx" has no member "n32_t"
fence_proxy_tensormap_generic
```

Current fix:

```env
VLLM_EXTRA_ARGS="--gdn-prefill-backend triton"
```

This is slower than the flashinfer path, but works on RunPod's CUDA 12.4 image. Prefer CUDA 12.6+ images when you want to remove this workaround.

### Tailscale State On Shared Volumes

Do not let multiple pods share one Tailscale state file. Each pod should write state and logs per hostname:

```sh
TAILSCALE_STATE_FILE="${TAILSCALE_STATE_FILE:-$VOLUME_MOUNT_PATH/tailscale-${TAILSCALE_HOSTNAME}.state}"
TAILSCALE_LOG="${TAILSCALE_LOG:-$VOLUME_MOUNT_PATH/tailscaled-${TAILSCALE_HOSTNAME}.log}"
VLLM_LOG="${VLLM_LOG:-$VOLUME_MOUNT_PATH/vllm-${TAILSCALE_HOSTNAME}.log}"
```

If a pod disappears from the tailnet after sharing a volume, remove only the old shared `/workspace/tailscale.state` and rerun setup with the intended hostname.

### Disk Space

Large model caches plus vLLM installs can fill small container disks. If startup logs show `No space left on device`, verify disk usage and recreate with a larger disk or network volume.

## Spend Tracking

The spend log is vendor-agnostic and append-only. Default path is `src/.spend-log`, overrideable with `SPEND_LOG`.

Format:

```text
<epoch> <pod_id> <rate_or_STOP>
```

Do not change this format without updating `compute_spend_today` and `compute_hours_today`.

## Recovery Checklist

1. Run `PROFILE=qwen3.6-27b-4b-vast ./src/gpu.sh vast status`.
2. Check `tailscale status` for the pod hostname.
3. Check vLLM logs with `PROFILE=qwen3.6-27b-4b-vast ./src/gpu.sh vast logs`.
4. Check provider state with `vastai show instances --raw`.
5. If billing is active and you are done debugging, terminate first: `PROFILE=qwen3.6-27b-4b-vast ./src/gpu.sh vast terminate`.

## Historical Notes

Detailed session notes live in the archive:

- [Vast automation lessons](archive/vast-automation-lessons.md)
- [H100/A100 fixes](archive/h100-a100-fixes.md)
- [80B experiment](archive/experiment-80b.md)
- [Vast spike test scenarios](archive/vast-spike-test-scenarios.md)
