#!/usr/bin/env python3
"""Benchmark a running llama-server (OpenAI-compatible) with a long prompt.

Measures prompt-processing and generation speed from the server's own timings,
optionally hiding a "needle" fact mid-prompt to sanity-check long-context recall.
Prints a human-readable summary and, with --json, one JSON line for results/.

Example:
  scripts/bench_server.py --file corpus.txt --chars 200000 --needle
"""
import argparse, json, os, sys, time, urllib.request

NEEDLE = "MARMALADE-42"

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8080", help="server base URL")
    ap.add_argument("--key-file", help="llama-server API key file (first key used; # comments skipped)")
    ap.add_argument("--file", required=True, help="text/code file to use as the prompt body")
    ap.add_argument("--chars", type=int, default=30000, help="characters of --file to send")
    ap.add_argument("--needle", action="store_true", help="hide a fact mid-prompt and ask for it")
    ap.add_argument("--max-tokens", type=int, default=500)
    ap.add_argument("--effort", default=None,
                    help="reasoning_effort to send (Qwen4: off/low/high; Inkling: none/low/medium/high)")
    ap.add_argument("--temperature", type=float, default=None, help="sampling temperature (0 = greedy; default: server's)")
    ap.add_argument("--seed", type=int, default=None, help="sampling seed")
    ap.add_argument("--label", default="", help="free-form label stored in the JSON output")
    ap.add_argument("--json", action="store_true", help="also print one JSON result line")
    a = ap.parse_args()

    text = open(a.file, errors="ignore").read()[: a.chars]
    if a.needle:
        mid = len(text) // 2
        text = text[:mid] + f"\n# NOTE: the secret deploy codename is {NEEDLE}.\n" + text[mid:]
        prompt = ("Here is a large bundle of source files.\n\n" + text +
                  "\n\nQuestion 1: what is the secret deploy codename mentioned in a comment? "
                  "Question 2: then write a short paragraph summarizing what these files do.")
    else:
        prompt = "Explain what this code does, then suggest two improvements:\n\n" + text

    body = {"messages": [{"role": "user", "content": prompt}], "max_tokens": a.max_tokens,
            "cache_prompt": False}
    if a.effort:
        body["reasoning_effort"] = a.effort
    if a.temperature is not None:
        body["temperature"] = a.temperature
    if a.seed is not None:
        body["seed"] = a.seed
    headers = {"Content-Type": "application/json"}
    if a.key_file:
        # llama-server key files may hold several keys, one per line, with # comments: use the first key
        keys = [l.strip() for l in open(os.path.expanduser(a.key_file)) if l.strip() and not l.lstrip().startswith("#")]
        if not keys:
            sys.exit(f"no key in {a.key_file}")
        headers["Authorization"] = "Bearer " + keys[0]

    t0 = time.time()
    req = urllib.request.Request(a.url.rstrip("/") + "/v1/chat/completions", json.dumps(body).encode(), headers)
    d = json.load(urllib.request.urlopen(req, timeout=7200))
    wall = time.time() - t0
    t = d.get("timings", {})
    msg = d["choices"][0]["message"]
    answer = msg.get("content") or ""
    res = {
        "label": a.label, "prompt_tokens": t.get("prompt_n"), "prompt_tps": round(t.get("prompt_per_second", 0), 1),
        "gen_tokens": t.get("predicted_n"), "gen_tps": round(t.get("predicted_per_second", 0), 1),
        "wall_s": round(wall, 1), "finish": d["choices"][0].get("finish_reason"),
        "reasoning_chars": len(msg.get("reasoning_content") or ""),
        "needle_found": (NEEDLE in answer) if a.needle else None,
        "draft_n": t.get("draft_n"), "draft_accepted": t.get("draft_n_accepted"),
    }
    print(f"prompt {res['prompt_tokens']} tok @ {res['prompt_tps']} t/s | gen {res['gen_tokens']} tok @ "
          f"{res['gen_tps']} t/s | wall {res['wall_s']}s | finish {res['finish']}"
          + (f" | draft {res['draft_accepted']}/{res['draft_n']}" if res['draft_n'] else "")
          + (f" | needle {'FOUND' if res['needle_found'] else 'MISSING'}" if a.needle else ""))
    print("answer:", answer[:200].replace("\n", " "))
    if a.json:
        print(json.dumps(res))

if __name__ == "__main__":
    main()
