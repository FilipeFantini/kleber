#!/usr/bin/env python3
"""Phase 1: oMLX benchmark (stdlib only).

Measures TTFT, prefill and generation (tok/s) with streaming, and checks tool calling
(streaming and non-streaming) and vision. Prints JSON for docs/results/.
Prompts are in Brazilian Portuguese on purpose: that is the language the assistant serves.

Usage: bench_omlx.py [--image path.png] [--prefill 8000,32000]
"""
import argparse, base64, json, os, subprocess, time, urllib.request

BASE = os.environ.get("OMLX_URL", "http://127.0.0.1:8000/v1")
KEY = open(os.path.expanduser("~/.local-llm/omlx.key")).read().strip()
MODEL = os.environ.get("OMLX_MODEL", "gemma-4-26B-A4B-it-qat-4bit")

TOOLS = [{
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Weather forecast for a city on a given date.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "unit": {"type": "string", "enum": ["c", "f"]},
            },
            "required": ["city", "date"],
        },
    },
}]


def post(body, stream=False):
    req = urllib.request.Request(
        f"{BASE}/chat/completions",
        data=json.dumps({"model": MODEL, "stream": stream, **body}).encode(),
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"},
    )
    return urllib.request.urlopen(req, timeout=1800)


def rss_gb():
    """phys_footprint of the omlx-server process (includes Metal memory; RSS does not)."""
    pids = subprocess.run(["pgrep", "-x", "omlx-server"], capture_output=True, text=True).stdout.split()
    if not pids:
        return None
    out = subprocess.run(["footprint", "-p", pids[0]], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if "Footprint:" in line:
            num, unit = line.split("Footprint:")[1].split()[:2]
            return round(float(num) * {"KB": 1 / 1048576, "MB": 1 / 1024, "GB": 1}[unit], 2)
    return None


def stream_run(messages, max_tokens=256, **extra):
    t0 = time.perf_counter(); ttft = None; text = ""; usage = {}
    with post({"messages": messages, "max_tokens": max_tokens,
               "stream_options": {"include_usage": True}, **extra}, stream=True) as r:
        for raw in r:
            line = raw.decode().strip()
            if not line.startswith("data:") or line.endswith("[DONE]"):
                continue
            ev = json.loads(line[5:])
            if ev.get("usage"):
                usage = ev["usage"]
            for ch in ev.get("choices", []):
                d = ch.get("delta", {})
                piece = (d.get("content") or "") + (d.get("reasoning_content") or "")
                if piece and ttft is None:
                    ttft = time.perf_counter() - t0
                text += piece
    total = time.perf_counter() - t0
    gen = usage.get("completion_tokens") or 0
    pt = usage.get("prompt_tokens") or 0
    return {
        "prompt_tokens": pt, "completion_tokens": gen,
        "ttft_s": round(ttft or total, 2), "total_s": round(total, 2),
        "prefill_tok_s": round(pt / ttft, 1) if ttft else None,
        "gen_tok_s": round(gen / (total - ttft), 1) if ttft and gen and total > ttft else None,
        "rss_gb": rss_gb(), "sample": text[:160],
    }


def tool_check(stream):
    msgs = [{"role": "user", "content": "Vai chover em Campinas em 2026-12-24? Use a ferramenta, em Celsius."}]
    body = {"messages": msgs, "tools": TOOLS, "max_tokens": 300}
    calls = {}
    if not stream:
        with post(body) as r:
            res = json.load(r)
        for tc in res["choices"][0]["message"].get("tool_calls") or []:
            calls[tc["index"] if "index" in tc else 0] = tc["function"]
    else:
        with post(body, stream=True) as r:
            for raw in r:
                line = raw.decode().strip()
                if not line.startswith("data:") or line.endswith("[DONE]"):
                    continue
                for ch in json.loads(line[5:]).get("choices", []):
                    for tc in ch.get("delta", {}).get("tool_calls") or []:
                        f = calls.setdefault(tc.get("index", 0), {"name": "", "arguments": ""})
                        fn = tc.get("function", {})
                        f["name"] += fn.get("name") or ""
                        f["arguments"] += fn.get("arguments") or ""
    ok = False; args = None
    if calls:
        f = calls[min(calls)]
        try:
            args = json.loads(f["arguments"])
            ok = f["name"] == "get_weather" and "campinas" in args.get("city", "").lower() \
                and args.get("date") == "2026-12-24" and args.get("unit", "c") == "c"
        except json.JSONDecodeError:
            args = f["arguments"]
    return {"stream": stream, "ok": ok, "calls": calls}


def vision_check(path):
    b64 = base64.b64encode(open(path, "rb").read()).decode()
    msgs = [{"role": "user", "content": [
        {"type": "text", "text": "Descreva esta imagem em 2 frases, citando qualquer texto visível."},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
    ]}]
    return stream_run(msgs, max_tokens=200)


def filler(n_tokens):
    para = ("O relatório trimestral descreve receitas, custos operacionais, riscos regulatórios "
            "e iniciativas de produto em várias regiões. ")
    return para * max(1, n_tokens // 22)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image")
    ap.add_argument("--prefill", default="8000,32000")
    ap.add_argument("--think", action="store_true", help="liga thinking via chat_template_kwargs")
    a = ap.parse_args()
    kw = {"chat_template_kwargs": {"enable_thinking": a.think}}
    out = {"model": MODEL, "rss_idle_gb": rss_gb()}
    out["cold_short"] = stream_run([{"role": "user", "content": "Em uma frase: capital da Austrália?"}], 60, **kw)
    out["warm_short"] = stream_run([{"role": "user", "content": "Escreva 3 parágrafos sobre café."}], 400, **kw)
    out["prefill"] = []
    for n in [int(x) for x in a.prefill.split(",") if x]:
        msgs = [{"role": "user", "content": filler(n) + "\n\nResuma o texto acima em uma frase."}]
        out["prefill"].append(stream_run(msgs, 80, **kw))
    out["tools"] = [tool_check(False), tool_check(True)]
    if a.image:
        out["vision"] = vision_check(a.image)
    out["rss_after_gb"] = rss_gb()
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
