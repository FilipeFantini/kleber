"""The report as one HTML file: no script to download, no request to any server."""

from __future__ import annotations

from datetime import date, datetime
from html import escape
from typing import Any

from history import Pull

STYLE = """
:root{--ink:var(--foreground,light-dark(#191919,#efefef));
--soft:var(--muted-foreground,light-dark(#666,#9c9c9c));
--line:var(--border,light-dark(#e4e4e4,#333));--ok:light-dark(#257de0,#338ced);
--bad:light-dark(#f47230,#e76624);--wait:light-dark(#c9c9c9,#555)}
body{color:var(--ink);font:14px/1.5 var(--font-sans,system-ui,sans-serif);max-width:960px;
margin:0 auto;padding:8px}
h2{font-size:15px;margin:32px 0 4px}p{margin:0 0 12px}.soft{color:var(--soft)}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:20px;
margin:16px 0}
.tile b{display:block;font-size:28px;font-weight:600;line-height:1.3}
.tile span{display:block;color:var(--soft);font-size:13px}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%}
th{font-weight:500;color:var(--soft);font-size:13px}
th,td{text-align:left;padding:7px 12px 7px 0;border-bottom:1px solid var(--line);
vertical-align:top}
td:first-child{min-width:210px}td.n{white-space:nowrap}
a{color:inherit;text-decoration-color:var(--soft);text-underline-offset:3px}
.key i{display:inline-block;width:10px;height:10px;border-radius:2px;margin:0 6px 0 0}
.key span{margin-right:16px;font-size:13px;color:var(--soft)}
svg{display:block;width:100%;height:auto}svg text{fill:var(--soft);font-size:12px}
.col:hover rect{opacity:.8}
.areas{display:grid;grid-template-columns:minmax(120px,max-content) 1fr;gap:8px 12px;
align-items:center}
.areas div:nth-child(even){display:flex;align-items:center;gap:8px}
.areas i{height:12px;background:var(--ok);border-radius:0 4px 4px 0}
summary{cursor:pointer;color:var(--soft);font-size:13px;margin-top:8px}li{margin:4px 0}
"""
STATES = [("clean", "No fix needed so far", "--ok"), ("fixed", "Fixed later", "--bad"),
          ("young", "Too early to tell", "--wait")]  # fmt: skip


def percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "–"


def tile(value: str, label: str, note: str) -> str:
    return f'<div class="tile">{label}<b>{value}</b><span>{note}</span></div>'


def tiles(n: dict[str, Any]) -> str:
    low, high = n["escaped_range"]
    fix = n["days_to_fix"]
    return '<div class="tiles">' + "".join([
        tile(percent(n["escaped"], n["judged"]), f"Needed a fix within {n['horizon']} days",
             f"{n['escaped']} of {n['judged']} changes; likely between {low:.0%} and {high:.0%}"
             if n["judged"] else "no change is old enough yet"),
        tile("–" if fix is None else f"{fix:.0f} days" if fix >= 1 else "same day",
             "Time until the fix", f"median of {n['days_to_fix_of']} fixed changes"),
        tile(percent(n["ci_first"], n["ci_known"]), "CI passed the first time",
             f"{n['ci_first']} of {n['ci_known']} pull requests"),
        tile(percent(n["gated"], n["changes"]), "Checked by the gate",
             f"{n['gated']} of {n['changes']} changes have evidence"),
    ]) + "</div>"  # fmt: skip


def weeks(n: dict[str, Any]) -> str:
    """Changes merged per week, split by what happened to them."""
    data = n["weeks"]
    if not data:
        return "<p>No change was merged in this period.</p>"
    top = max(sum(w.values()) for w in data.values())
    step = next(s for s in (1, 2, 5, 10, 20, 50, 100, 200) if top / s <= 4)
    ceiling = -(-top // step) * step
    width, height, left, bottom = 720, 210, 30, 180
    scale, slot = (bottom - 12) / ceiling, (width - left) / len(data)
    bar = min(24.0, slot * 0.7)
    parts = []
    for tick in range(0, ceiling + 1, step):
        y = bottom - tick * scale
        parts.append(f'<line x1="{left}" x2="{width}" y1="{y:.1f}" y2="{y:.1f}" '
                     f'stroke="var(--line)"/><text x="{left - 8}" y="{y + 4:.1f}" '
                     f'text-anchor="end">{tick}</text>')  # fmt: skip
    every = -(-len(data) // 8)
    rows = []
    for i, (monday, counts) in enumerate(data.items()):
        day = date.fromisoformat(monday)
        x, y = left + slot * i + (slot - bar) / 2, float(bottom)
        said = [f"{counts[k]} {label.lower()}" for k, label, _ in STATES if counts.get(k)]
        parts.append(f'<g class="col"><title>Week of {day:%b %-d}: {", ".join(said)}</title>')
        shown = [(k, colour) for k, _, colour in STATES if counts.get(k)]
        for j, (key, colour) in enumerate(shown):
            tall, last = counts[key] * scale, j == len(shown) - 1
            y -= tall
            gap = 0 if j == 0 else 2  # the surface shows between two parts
            r = min(4.0, bar / 2, (tall - gap) / 2) if last else 0
            parts.append(
                f'<path fill="var({colour})" d="M{x:.1f} {y + tall - gap:.1f}V{y + r:.1f}'
                f"q0 {-r:.1f} {r:.1f} {-r:.1f}H{x + bar - r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}"
                f'V{y + tall - gap:.1f}z"/>'
            )
        parts.append(f'<rect x="{left + slot * i:.1f}" y="0" width="{slot:.1f}" '
                     f'height="{bottom}" fill="transparent"/></g>')  # fmt: skip
        if i % every == 0:
            parts.append(f'<text x="{x + bar / 2:.1f}" y="{bottom + 20}" '
                         f'text-anchor="middle">{day:%b %-d}</text>')  # fmt: skip
        cells = "".join(f'<td class="n">{counts.get(k, 0)}</td>' for k, _, _ in STATES)
        rows.append(f'<tr><td class="n">{day:%b %-d}</td>{cells}</tr>')
    key = "".join(f'<span><i style="background:var({c})"></i>{label}</span>'
                  for _, label, c in STATES)  # fmt: skip
    heads = "".join(f"<th>{label}</th>" for _, label, _ in STATES)
    return (
        f'<p class="key">{key}</p><svg viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="Changes merged per week">{"".join(parts)}</svg>'
        f"<details><summary>Numbers by week</summary><table><tr><th>Week of</th>{heads}</tr>"
        f"{''.join(rows)}</table></details>"
    )


def areas(n: dict[str, Any]) -> str:
    if not n["areas"]:
        return "<p>No fix was merged in this period.</p>"
    top = n["areas"][0][1]
    rows = "".join(f"<div>{escape(name)}</div><div><i style=\"width:{85 * count / top:.0f}%\">"
                   f"</i>{count}</div>" for name, count in n["areas"])  # fmt: skip
    return f'<div class="areas">{rows}</div>'


def evidence(gate: dict[str, Any] | None) -> tuple[str, str, str]:
    """The gate's verdict, the share of changed lines that a test ran, and what it flagged."""
    if gate is None:
        return '<span class="soft">not run</span>', "–", "–"
    checks = {c["id"]: c for c in gate["checks"]}
    lines = checks.get("changed-coverage", {}).get("lines")
    raised = [i.replace("-", " ") for i, c in checks.items() if c["status"] not in ("pass",)]
    word = {"pass": "✓ pass", "fail": "✕ fail"}.get(gate["verdict"], "? incomplete")
    return word, "–" if lines is None else f"{lines:.0f}%", ", ".join(raised) or "nothing"


def after(p: Pull, now: datetime, urls: dict[int, str]) -> str:
    if p.fixed_by:
        links = ", ".join(f'<a href="{escape(urls[n])}">#{n}</a>' for n in p.fixed_by)
        return f"✕ fixed by {links}"
    days = (now - p.merged).days
    return f'<span class="soft">{days} d, too early</span>' if p.state(now) == "young" else "✓ held"


def table(pulls: list[Pull], now: datetime, rows: int) -> str:
    urls = {p.number: p.url for p in pulls}
    ci = {"pass": "✓ passed", "fail": "✕ failed", "unknown": "–"}
    body = ""
    for p in [p for p in pulls if p.files][:rows]:
        verdict, lines, raised = evidence(p.gate)
        body += (f'<tr><td><a href="{escape(p.url)}">#{p.number}</a> {escape(p.title)}</td>'
                 f'<td class="n">{verdict}</td><td class="n">{lines}</td><td>{escape(raised)}</td>'
                 f'<td class="n">{ci[p.first_ci]}</td>'
                 f"<td>{after(p, now, urls)}</td></tr>")  # fmt: skip
    return ('<div class="wrap"><table><tr><th>Change</th><th>Gate</th><th>New lines tested</th>'
            "<th>To look at</th><th>First CI</th><th>After the merge</th></tr>"
            f"{body}</table></div>")  # fmt: skip


def render(name: str, n: dict[str, Any], pulls: list[Pull], now: datetime, rows: int) -> str:
    how = n["fixes"]
    total = sum(how.values())
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="color-scheme" content="light dark">
<meta name="viewport" content="width=device-width">
<title>Pull request quality: {escape(name)}</title>
<style>{STYLE}</style></head><body>
<p class="soft">{escape(name)} · {n["pulls"]} pull requests merged in {n["days"]} days, \
{n["changes"]} of them changed the product · {now:%Y-%m-%d}</p>
{tiles(n)}
<h2>Did the changes hold?</h2>
<p class="soft">Changes merged per week, by what happened to them afterwards</p>
{weeks(n)}
<h2>Where the fixes land</h2>
<p class="soft">Fixes that touched each folder</p>
{areas(n)}
<h2>Latest changes</h2>
{table(pulls, now, rows)}
<h2>How to read this</h2>
<ul>
<li>A fix is a pull request titled <code>fix</code> or <code>revert</code>, or labelled bug.</li>
<li><b>The first number can be too low:</b> of {total} fixes, {how.get("unknown", 0)} could not be \
traced to the change that introduced the defect. {how.get("traced", 0)} were traced through the \
lines they replaced, which is an estimate, and {how.get("declared", 0)} named it. Writing \
<code>Introduced in #123</code> in a fix makes it exact.</li>
<li><b>It can also be too high:</b> some fixes raise a limit before anything breaks.</li>
<li>A change counts as held after {n["horizon"]} days without a fix.</li>
<li>Changes to documentation, tests or lock files only are left out. Size in lines is not used.</li>
</ul></body></html>
"""
