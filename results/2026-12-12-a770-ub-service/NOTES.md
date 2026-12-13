# `-ub 1024` vs `-ub 2048` at the services' real settings (prebuilt b13171)

Written up in [finding 10](../../docs/findings/10-ub-service-and-coopmat-decode.md). Official prebuilt b13171
(the binary the services run), each service's exact arguments from its unit and `.env`, only `--ubatch-size`
changed. No API key (temporary server on 127.0.0.1). Order per model: 1024, 2048, 2048, 1024 (`-p1`/`-p2`).
No other GPU users (ollama running with no model loaded). No machine-check errors.

- Qwen4 UD-Q4_K_XL: `--ctx-size 262144 --fit on --fit-target 1024 --flash-attn on --batch-size 2048
  --ubatch-size N --threads 8 --parallel 1 --jinja --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0
  --spec-type draft-mtp --spec-draft-n-max 3 -ctk q8_0 -ctv q8_0`, `--effort off`.
- Inkling 2 Mini UD-IQ4_XS: `--ctx-size 196608 --fit off -ngl 99 --override-tensor
  blk.(0|1|2|3|4|5|18|19|20|21|22|23).ffn_.*_exps.=CPU --flash-attn on -ctk q8_0 -ctv q8_0 --batch-size 2048
  --ubatch-size N --threads 8 --parallel 1 --jinja --temp 1.0 --top-p 1.0 --top-k 0 --min-p 0.0`, `--effort none`.

## Files
- `<model>-ub<N>-p<pass>.server.{txt,jsonl}`: `bench_server.py` short (~9-11K tokens) and deep (~62-81K tokens,
  needle) runs; `.server.log` is llama-server's own log (new in `bench.sh` this session; it has the MTP draft
  acceptance and Inkling's compute buffer size, but not the `--fit` placement at default verbosity).
- `qwen4-fit-params.txt`: `llama-fit-params` with the Qwen4 service arguments (minus MTP, which the tool
  rejects) for both `-ub` values: the expert placement `--fit` chooses.

## Notes
- Generation runs at temperature 1.0 as in the services, so Qwen4's MTP acceptance varies (0.50-0.57); it
  was not lower with `-ub 2048`.
- Inkling reasons even at effort `none` (1.7-2.2K reasoning characters). Two of four deep runs (one per `-ub`)
  spent the 500-token budget before answering, so "needle MISSING" there means "no answer yet", not a recall
  failure.
