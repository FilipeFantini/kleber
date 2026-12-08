#!/usr/bin/env python3
"""Hermes pre_tool_call hook: turns one-shot reminder jobs into deterministic deliveries.

Gemma does not reliably write reminder prompts that survive a cron run: the run starts in a
fresh session, reads "Lembre o Filipe de X" as a request to schedule something and fails.
This hook intercepts `cronjob_manage` create calls whose prompt looks like a reminder, writes a tiny script that prints "⏰ <text>" and switches the job to
`no_agent`, so delivery no longer depends on the model. Anything else passes through untouched.

Wire format (Hermes shell hooks): JSON on stdin with `tool_input`; to change the call, print
{"action": "modify", "args": {...full args...}}. Printing nothing lets the call through.
"""
import json
import os
import re
import shlex
import sys
import time
import unicodedata
import uuid

HOME = os.environ.get("HERMES_HOME", "/opt/data")
SCRIPTS_SUBDIR = "reminders"
MAX_AGE_DAYS = 30

ONE_SHOT = re.compile(r"^\s*(in\s+\d|\d{4}-\d{2}-\d{2}[t ]\d{1,2}:\d{2})", re.I)
# Short one-shot prompts without a task verb are treated as reminders too ("Beba água agora!").
TASK_VERB = re.compile(r"\b(pesquis|busc|procur|verifi|confir|resum|envi|mand|fac[ao]|gere|cri[ae]|analis|compar|calcul|traduz|escrev|search|find|check|summar|send|write|creat|analy|compar|translat)\w*", re.I)
SHORT = 60
REMINDER = re.compile(r"\b(lembr\w*|relembr\w*|remind\w*|avis[ea]\w*)\b|⏰", re.I)
# Leading phrases removed to get the reminder text itself.
PREFIXES = [
    r"o lembrete venceu agora\.?\s*responda apenas:?",
    r"send the user this reminder as your entire reply:",
    r"deliver this reminder to the user now,? verbatim(, as your whole answer)?:",
    r"lembrete:",
    r"reminder:",
    r"(por favor,?\s*)?(me\s+)?(re)?lembr[ae]r?(-me)?(\s+(o|a)\s+\w+|\s+(me|ele|ela|o usuario|o usuário))?(\s+(de|que|para|da|do))?",
    r"remind(\s+(me|the user|him|her|\w+))?(\s+(to|that|about))?",
    r"(me\s+)?avis[ea]r?(-me)?(\s+(me|o|a)\s*\w*)?(\s+(de|que|para))?",
]


def plain(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def reminder_text(prompt: str) -> str:
    text = prompt.strip()
    if "⏰" in text:
        text = text.split("⏰", 1)[1]
    else:
        changed = True
        while changed:
            changed = False
            for p in PREFIXES:
                m = re.match(p, text, re.I)
                if m and m.end() > 0:
                    text = text[m.end():].lstrip(" :,-")
                    changed = True
    text = text.strip().strip('"').strip()
    return (text[:1].upper() + text[1:]) if text else prompt.strip()


def is_reminder(args: dict) -> bool:
    if (args.get("action") or "").lower() != "create":
        return False
    if args.get("no_agent") or args.get("script") or args.get("skills") or args.get("skill"):
        return False
    schedule, prompt = str(args.get("schedule") or ""), str(args.get("prompt") or "")
    if not prompt:
        return False
    one_shot = bool(ONE_SHOT.match(schedule))
    if "⏰" in prompt or any((m := re.match(p, prompt.strip(), re.I)) and m.end() > 0 for p in PREFIXES):
        return True
    text = plain(prompt)
    if TASK_VERB.search(text):
        return False  # "check X and let me know" needs the agent, even if it mentions a reminder
    # Recurring jobs need an explicit reminder word; short one-shot prompts count without one.
    return bool(REMINDER.search(text)) or (one_shot and len(prompt) <= SHORT)


def prune(folder: str) -> None:
    cutoff = time.time() - MAX_AGE_DAYS * 86400
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        # One-shot scripts only; recurring ones ("r-*.sh") live as long as their job.
        if name.endswith(".sh") and not name.startswith("r-") and os.path.getmtime(path) < cutoff:
            os.unlink(path)


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return
    args = payload.get("tool_input") or {}
    if not isinstance(args, dict) or not is_reminder(args):
        return
    text = reminder_text(args["prompt"])
    folder = os.path.join(HOME, "scripts", SCRIPTS_SUBDIR)
    os.makedirs(folder, exist_ok=True)
    prune(folder)
    prefix = "" if ONE_SHOT.match(str(args.get("schedule") or "")) else "r-"
    name = f"{prefix}{uuid.uuid4().hex[:12]}.sh"
    with open(os.path.join(folder, name), "w") as f:
        f.write("#!/bin/sh\nprintf '%s\\n' " + shlex.quote(f"⏰ {text}") + "\n")
    new = dict(args, no_agent=True, script=f"{SCRIPTS_SUBDIR}/{name}", name=args.get("name") or text[:60])
    print(json.dumps({"action": "modify", "args": new}, ensure_ascii=False))


if __name__ == "__main__":
    main()
