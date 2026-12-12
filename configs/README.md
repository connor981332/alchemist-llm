# Configs

Templates matching the setups in `docs/findings/`. Replace `/home/YOU/` and model paths.

| File | Purpose |
|---|---|
| `systemd/llama-qwen4.service` | user unit for Qwen4-35B-A3B (auto-fit hybrid offload, MTP) |
| `systemd/llama-inkling.service` | user unit for Inkling 2 Mini (looped-layer-aware offload, auto-fit off) |
| `llama-server/*.env.example` | per-model settings read by the units (`EnvironmentFile`) |
| `bin/llama-model` | `start/stop/status/logs/code` helper; symlink it as `qwen4`, `inkling`, ... |
| `opencode/llamacpp-provider.example.json` | OpenCode provider for both models |

The two units conflict (`Conflicts=`), so starting one stops the other: only one fits in 16 GB.
Units aren't enabled at login by default; `systemctl --user enable` if you want that.
Note: systemd strips backslashes from unquoted `EnvironmentFile` values, so the `OFFLOAD` regex
uses plain dots (they still match correctly).
