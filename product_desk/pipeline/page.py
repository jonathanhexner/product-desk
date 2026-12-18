"""index.html for a run: the stage DAG with live status, the product lead's summary, one tab per persona,
all diagrams on one tab. Plain HTML, mermaid from the CDN; refreshes itself while the run is going."""

from __future__ import annotations

import html

from product_desk.pipeline.runner import Run

COLORS = {  # status -> mermaid class
    "pending": "pending", "running": "running", "done": "done", "cached": "done", "failed": "failed", "skipped": "skipped",
}
VERDICT_TONE = {"like": "good", "go": "good", "pass": "good", "info": "neutral", "merge": "warn", "concerns": "warn",
                "park": "warn", "block": "bad", "drop": "bad", "fail": "bad"}


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def dag(run: Run) -> str:
    lines = ["flowchart LR"]
    for s in run.config.stages:
        st = run.state["stages"][s.id]
        label = (s.title or s.id).replace('"', "'")
        extra = st.get("verdict") or st["status"]
        gate = " ⏸" if s.gate else ""
        cls = COLORS[st["status"]]
        if st.get("verdict") in ("fail", "block", "drop"):
            cls = "failed"
        elif st.get("verdict") in ("park", "concerns", "merge"):
            cls = "warned"
        lines.append(f'  {s.id.replace("-", "_")}["{label}{gate}<br/><small>{extra}</small>"]:::{cls}')
        for n in s.needs:
            lines.append(f"  {n.replace('-', '_')} --> {s.id.replace('-', '_')}")
    lines += [
        "  classDef pending fill:#f3f4f6,stroke:#9aa1ad,color:#2b2f36,stroke-dasharray:5 4",
        "  classDef running fill:#fdf0d5,stroke:#9a6200,color:#3a2600,stroke-width:2px",
        "  classDef done fill:#e3f3e7,stroke:#2e7d46,color:#14321d",
        "  classDef failed fill:#fde8e6,stroke:#b42318,color:#4a0f0a,stroke-width:2px",
        "  classDef skipped fill:#eceef1,stroke:#c3c8d0,color:#6b7280",
        "  classDef warned fill:#fdf0d5,stroke:#9a6200,color:#3a2600",
    ]
    return "\n".join(lines)


def card(run: Run, sid: str) -> str:
    stage = run.config.stage(sid)
    st = run.state["stages"][sid]
    out = run.output(sid) if st["status"] in ("done", "cached") else None
    tests = f'<p class="small"><b>Tests run by the desk:</b> {esc(st["tests"])}</p>' if st.get("tests") else ""
    head = f'<header><h3>{esc(stage.title or sid)}</h3><span class="chip {VERDICT_TONE.get(st.get("verdict", ""), "neutral")}">{esc(st.get("verdict") or st["status"])}</span></header>'
    if out is None:
        why = st.get("error") or st.get("reason") or ("running now" if st["status"] == "running" else "not run yet")
        return f'<article class="card" id="s-{esc(sid)}">{head}<p class="muted">{esc(why)}</p></article>'
    bullets = "".join(f"<li>{esc(b)}</li>" for b in out.bullets)
    qs = "".join(f"<li>{esc(q)}</li>" for q in out.questions)
    dia = "".join(f'<figure><figcaption>{esc(d.title)}</figcaption><pre class="mermaid">{esc(d.mermaid)}</pre></figure>'
                  for d in out.diagrams)
    note = '<p class="muted small">Cut to the length limit after one retry.</p>' if st.get("trimmed") else ""
    return (f'<article class="card" id="s-{esc(sid)}">{head}<p class="summary">{esc(out.summary)}</p>'
            f'<ul class="bullets">{bullets}</ul>'
            + (f'<h4>Questions for you</h4><ul class="qs">{qs}</ul>' if qs else "") + tests + dia + note
            + f'<p class="muted small">cost ~${st.get("cost_usd", 0):.2f} (estimate)</p></article>')


def render(run: Run) -> str:
    cfg, state = run.config, run.state
    live = state["status"] == "running"
    personas = [s.id for s in cfg.stages if s.id not in ("map", "integrate")]
    tabs = [("overview", "Overview"), ("map", "Project map")] + [(p, cfg.stage(p).title or p) for p in personas] + [("pictures", "All diagrams")]
    nav = "".join(f'<button role="tab" data-tab="{esc(t)}">{esc(label)}</button>' for t, label in tabs)
    integ = card(run, "integrate")
    waiting = ""
    if state["status"] == "waiting":
        gates = ", ".join(state.get("waiting_on", []))
        qs = []
        for g in state.get("waiting_on", []):
            out = run.output(g)
            qs += out.questions if out else []
        qlist = "".join(f"<li>{esc(q)}</li>" for q in qs)
        cmd = "python -m product_desk.pipeline"
        waiting = (f'<div class="gate"><b>Waiting for you after: {esc(gates)}</b>'
                   + (f"<ul>{qlist}</ul>" if qlist else "")
                   + f'<p>Approve, then continue: <code>{cmd} approve "{esc(run.folder)}" {esc(gates.split(",")[0])} '
                   f'--answer "..."</code> then <code>{cmd} run "{esc(run.folder)}"</code></p></div>')
    if state["status"] == "needs-approval":
        diff = "".join(f"<li><code>{esc(d)}</code></li>" for d in state.get("pending_safety", []))
        waiting += (f'<div class="gate bad"><b>Not started: safety settings changed since you approved them.</b>'
                    f'<ul>{diff}</ul><p>If that is what you want: <code>python -m product_desk.pipeline approve-plan '
                    f'"{esc(run.folder)}"</code></p></div>')
    stops = run.stopped_by()
    stop_note = (f'<div class="gate bad"><b>Stopped by {esc(", ".join(stops))}.</b> Later stages were skipped. '
                 f'Answer its questions and it runs again: <code>python -m product_desk.pipeline answer "{esc(run.folder)}" "..."</code>'
                 f' · or go ahead anyway: <code>python -m product_desk.pipeline override "{esc(run.folder)}" {esc(stops[0])}</code>'
                 f' (then <code>run</code> it)</div>') if stops else ""
    pictures = "".join(card_pictures(run, s.id) for s in cfg.stages)
    panels = (
        f'<section role="tabpanel" data-panel="overview">{waiting}{stop_note}'
        f'{integ}<details class="card" open><summary>How this run went: the stage graph</summary>'
        f'<div class="dia"><pre class="mermaid">{esc(dag(run))}</pre></div></details></section>'
        f'<section role="tabpanel" data-panel="map">{card(run, "map")}</section>'
        + "".join(f'<section role="tabpanel" data-panel="{esc(p)}">{card(run, p)}</section>' for p in personas)
        + f'<section role="tabpanel" data-panel="pictures">{pictures or "<p class=muted>No diagrams yet.</p>"}</section>'
    )
    done = sum(1 for s in state["stages"].values() if s["status"] in ("done", "cached"))
    return PAGE.format(
        refresh='<meta http-equiv="refresh" content="4">' if live else "",
        title=esc(cfg.request[:60]), request=esc(cfg.request), template=esc(cfg.template), reason=esc(cfg.reason),
        status=esc(state["status"]), done=done, total=len(cfg.stages), cost=state.get("cost_usd", 0.0),
        project=esc(cfg.project), nav=nav, panels=panels,
    )


def card_pictures(run: Run, sid: str) -> str:
    out = run.output(sid) if run.state["stages"][sid]["status"] in ("done", "cached") else None
    if out is None or not out.diagrams:
        return ""
    who = esc(run.config.stage(sid).title or sid)
    return "".join(f'<figure class="card"><figcaption>{who}: {esc(d.title)}</figcaption><pre class="mermaid">{esc(d.mermaid)}</pre></figure>'
                   for d in out.diagrams)


def write(run: Run) -> None:
    (run.folder / "index.html").write_text(render(run), encoding="utf-8")


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">{refresh}
<title>Run: {title}</title>
<style>
:root{{--bg:#f4f5f7;--surface:#fff;--line:#dde1e8;--fg:#171a21;--muted:#5a6272;--accent:#2f55c8;
--good:#2e7d46;--good-bg:#e3f3e7;--warn:#9a6200;--warn-bg:#fdf0d5;--bad:#b42318;--bad-bg:#fde8e6;--n-bg:#eef0f3}}
@media (prefers-color-scheme:dark){{:root{{--bg:#12151b;--surface:#1a1e26;--line:#2c323d;--fg:#e8eaef;--muted:#a3abba;--accent:#8fa8f2;
--good:#7cd096;--good-bg:#183022;--warn:#f0c674;--warn-bg:#3a2f17;--bad:#f2a49d;--bad-bg:#3d1f1c;--n-bg:#252a33;color-scheme:dark}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,"Segoe UI",sans-serif;padding-inline:16px}}
main{{max-width:1000px;margin:0 auto;padding-block:20px 48px;display:flex;flex-direction:column;gap:16px}}
h1{{font-size:22px;margin:0;text-wrap:balance}}h3{{margin:0;font-size:16px}}h4{{margin:4px 0 0;font-size:13px;color:var(--muted)}}
.meta{{display:flex;flex-wrap:wrap;gap:8px;font-size:13px;color:var(--muted)}}.meta b{{color:var(--fg)}}
.tabs{{display:flex;flex-wrap:wrap;gap:6px;border-bottom:1px solid var(--line);padding-bottom:8px}}
.tabs button{{font:inherit;font-size:13px;color:var(--fg);background:var(--surface);border:1px solid var(--line);border-radius:999px;padding:4px 12px;cursor:pointer}}
.tabs button[aria-selected=true]{{background:var(--accent);border-color:var(--accent);color:var(--bg)}}
[role=tabpanel]{{display:flex;flex-direction:column;gap:14px}}[role=tabpanel][hidden]{{display:none}}
.card{{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 16px;display:flex;flex-direction:column;gap:8px;min-width:0;margin:0}}
.card header{{display:flex;justify-content:space-between;align-items:center;gap:8px}}
.summary{{margin:0;font-weight:500}}.bullets,.qs{{margin:0;padding-left:20px;display:flex;flex-direction:column;gap:4px}}
.qs li{{color:var(--bad)}}.muted{{color:var(--muted);margin:0}}.small{{font-size:12px}}
.chip{{font-size:12px;border-radius:999px;padding:1px 10px;font-weight:600}}.chip.good{{color:var(--good);background:var(--good-bg)}}
.chip.warn{{color:var(--warn);background:var(--warn-bg)}}.chip.bad{{color:var(--bad);background:var(--bad-bg)}}.chip.neutral{{color:var(--muted);background:var(--n-bg)}}
.dia,figure{{overflow-x:auto}}figure{{margin:0}}figcaption{{font-size:13px;color:var(--muted);margin-bottom:6px}}
pre.mermaid{{background:transparent;margin:0;display:flex;justify-content:safe center;min-width:max-content}}
.gate{{border:2px solid var(--warn);background:var(--warn-bg);border-radius:12px;padding:12px 16px}}.gate.bad{{border-color:var(--bad);background:var(--bad-bg)}}
.gate code{{overflow-wrap:anywhere;font-size:12px}}
details.card summary{{cursor:pointer;color:var(--muted);font-size:13px}}
</style></head><body><main>
<header><div class="meta">product-desk run · <b>{template}</b> · {status} · {done}/{total} stages · ~${cost:.2f} (estimate)</div>
<h1>{request}</h1><div class="meta">Project: <code>{project}</code> · Why this template: {reason}</div></header>
<nav class="tabs" role="tablist">{nav}</nav>
{panels}
</main>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>
(function(){{
  var tabs=[].slice.call(document.querySelectorAll('[role=tab]')),panels=[].slice.call(document.querySelectorAll('[role=tabpanel]'));
  function show(id){{tabs.forEach(function(t){{t.setAttribute('aria-selected',String(t.dataset.tab===id))}});
    panels.forEach(function(p){{p.hidden=p.dataset.panel!==id}});
    if(window.mermaid){{try{{mermaid.run({{nodes:[].slice.call(document.querySelectorAll('[data-panel="'+id+'"] pre.mermaid:not([data-processed])'))}})}}catch(e){{}}}}
    try{{sessionStorage.setItem('run-tab',id)}}catch(e){{}}}}
  tabs.forEach(function(t){{t.addEventListener('click',function(){{show(t.dataset.tab)}})}});
  var dark=matchMedia('(prefers-color-scheme: dark)').matches;
  if(window.mermaid)mermaid.initialize({{startOnLoad:false,theme:dark?'dark':'default',securityLevel:'strict',flowchart:{{useMaxWidth:false}},class:{{useMaxWidth:false}}}});
  var start='overview';try{{start=location.hash.slice(1)||sessionStorage.getItem('run-tab')||'overview'}}catch(e){{}}
  show(tabs.some(function(t){{return t.dataset.tab===start}})?start:'overview');
}})();
</script></body></html>"""
