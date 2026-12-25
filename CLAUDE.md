# How to work in this repo

- Conversation with the owner in Brazilian Portuguese; everything in the repo (docs, comments, identifiers, commit messages) in English.
- Docs and ADRs are written impersonally (third person or passive voice), never as personal notes.
- Phases and gates live in `docs/plan.md`. One phase at a time; when a phase closes, record the numbers in `docs/results/` and update the affected ADR.
- New decisions = a short ADR in `docs/adr/` (context, options, decision, consequences).
- Isolation: everything in `~/.local-llm` (uv runtime, oMLX, models, runs). No Homebrew for the project, no global `pip install`, no `npm -g`. One-off tools via `uvx` with the `UV_*`/`HF_HOME` variables from the Makefile.
- Secrets only in `~/.local-llm` (600/700). Never in the repo, never in logs.
- Explicit approval required for: any cost, subscription upgrades, OAuth scopes with write access, ports exposed beyond loopback/Tailscale, downloading any model other than the chosen one (Qwen4-35B-A3B oQ3e, ADR 0006).
- Claim compatibility only after testing; third-party docs are a hypothesis.
- Core goal: use the local LLM as much as possible; cloud is a justified exception.
- A quality number shows how many cases it comes from. No single score, and no lines or commits as merit (ADR 0008).
