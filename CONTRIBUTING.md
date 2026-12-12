# Contributing

The most valuable contribution right now is **data from other Alchemist cards** (A750, A580, A380,
A770 8 GB), other distros, and the xe driver.

## Submitting benchmark results
1. Follow [docs/methodology.md](docs/methodology.md).
2. Add a folder under `results/` named `YYYY-MM-<gpu>-<label>/` with `sysinfo.txt` (from
   `scripts/sysinfo.sh`) and the raw output.
3. Open a pull request, or an issue using the "Benchmark report" template.

Don't include hostnames, usernames, IP addresses or API keys. `sysinfo.sh` output is safe to share.

## Code
- Shell: bash with `set -uo pipefail`; check with `bash -n` (and `shellcheck` if available).
- Python: standard library only, Python 3.10+, runnable directly (`#!/usr/bin/env python3`).
- Performance claims need before/after numbers from the same session.
- Changes to llama.cpp itself belong upstream (ggml-org/llama.cpp); this repo tracks the patches,
  measurements and status.

## License
By contributing you agree your contributions are licensed under the MIT License.
