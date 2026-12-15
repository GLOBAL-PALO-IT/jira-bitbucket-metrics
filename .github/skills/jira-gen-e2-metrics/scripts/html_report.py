"""Self-contained HTML dashboard for the gen-e2 report (Singtel-themed, inline SVG/CSS charts, no external assets).

Used by `gen_e2_metrics.py report --format html`; not run on its own.
"""
import html
import math

import gen_e2_metrics as g

RED, SLATE, LINE = "#ED1C24", "#5B6270", "#E7E8EB"
COLORS = {"gen-e2": RED, "other": SLATE}
STATE_COLORS = {"done": "#1F9D55", "review": "#F2A900", "open": "#C9CDD3"}


def esc(v):
    return html.escape("" if v is None else str(v), quote=True)


def num(v, suffix=""):
    if v is None:
        return "–"
    if isinstance(v, (int, float)):
        return f"{round(v, 1):g}{suffix}"
    return esc(v) + suffix


# ---------- charts ----------

def donut(pct, label, sub="", color=RED):
    r, circ = 52, 2 * math.pi * 52
    dash = circ * max(0.0, min(100.0, pct or 0)) / 100
    return (f'<svg viewBox="0 0 140 140" class="donut" role="img" aria-label="{esc(label)}: {num(pct, "%")}">'
            f'<circle cx="70" cy="70" r="{r}" fill="none" stroke="{LINE}" stroke-width="14"/>'
            f'<circle class="arc" cx="70" cy="70" r="{r}" fill="none" stroke="{color}" stroke-width="14" '
            f'stroke-linecap="round" stroke-dasharray="{dash:.1f} {circ:.1f}" transform="rotate(-90 70 70)"/>'
            f'<text x="70" y="66" text-anchor="middle" class="donut-val">{num(pct, "%")}</text>'
            f'<text x="70" y="88" text-anchor="middle" class="donut-sub">{esc(sub)}</text></svg>')


def split_donut(parts, centre, sub):
    """Donut split into coloured parts: [(label, value, colour)]."""
    total = sum(v for _, v, _ in parts) or 0
    r, circ = 52, 2 * math.pi * 52
    arcs, offset = [], 0.0
    for label, v, colour in parts:
        if not total or not v:
            continue
        length = circ * v / total
        arcs.append(f'<circle class="arc" cx="70" cy="70" r="{r}" fill="none" stroke="{colour}" stroke-width="14" '
                    f'stroke-dasharray="{max(length - 2, 0.5):.1f} {circ:.1f}" stroke-dashoffset="{-offset:.1f}" '
                    f'transform="rotate(-90 70 70)"><title>{esc(label)}: {v}</title></circle>')
        offset += length
    return (f'<svg viewBox="0 0 140 140" class="donut" role="img" aria-label="{esc(sub)}">'
            f'<circle cx="70" cy="70" r="{r}" fill="none" stroke="{LINE}" stroke-width="14"/>{"".join(arcs)}'
            f'<text x="70" y="66" text-anchor="middle" class="donut-val">{esc(centre)}</text>'
            f'<text x="70" y="88" text-anchor="middle" class="donut-sub">{esc(sub)}</text></svg>')


def bar_chart(groups, series, unit=" d", height=230):
    """Grouped vertical bars. groups: labels; series: [(name, colour, [value per group])]."""
    W, top, bottom, left = 560, 28, 34, 36
    vals = [v for _, _, vs in series for v in vs if v is not None]
    if not vals:
        return '<p class="empty">No data in this period.</p>'
    lo, hi = min(0, min(vals)), max(0, max(vals))
    step = nice_step((hi - lo) or 1)
    hi, lo = math.ceil(hi / step) * step or step, math.floor(lo / step) * step
    plot_h = height - top - bottom
    y = lambda v: top + plot_h * (hi - v) / ((hi - lo) or 1)
    out = [f'<svg viewBox="0 0 {W} {height}" class="chart" role="img" aria-label="bar chart">']
    t = lo
    while t <= hi + 1e-9:
        out.append(f'<line x1="{left}" x2="{W}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="grid{" zero" if t == 0 else ""}"/>'
                   f'<text x="{left - 6}" y="{y(t) + 4:.1f}" text-anchor="end" class="axis">{num(t)}</text>')
        t += step
    gw = (W - left) / len(groups)
    bw = min(46, (gw - 24) / len(series))
    for gi, label in enumerate(groups):
        x0 = left + gi * gw + (gw - bw * len(series)) / 2
        for si, (name, colour, vs) in enumerate(series):
            v = vs[gi]
            if v is None:
                continue
            x, y0, y1 = x0 + si * bw, y(0), y(v)
            top_y, h = min(y0, y1), max(abs(y1 - y0), 1.5)
            out.append(f'<rect class="bar" x="{x + 3:.1f}" y="{top_y:.1f}" width="{bw - 6:.1f}" height="{h:.1f}" rx="5" '
                       f'fill="{colour}"><title>{esc(name)} · {esc(label)}: {num(v, unit)}</title></rect>'
                       f'<text x="{x + bw / 2:.1f}" y="{top_y - 7 if v >= 0 else top_y + h + 14:.1f}" '
                       f'text-anchor="middle" class="val">{num(v)}</text>')
        out.append(f'<text x="{left + gi * gw + gw / 2:.1f}" y="{height - 10}" text-anchor="middle" class="label">'
                   f'{esc(label)}</text>')
    out.append("</svg>")
    return "".join(out)


def nice_step(span):
    raw = span / 4
    mag = 10 ** math.floor(math.log10(raw))
    return next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)


def dot_strip(rows, unit=" d"):
    """One row of dots per cohort along a shared axis. rows: [(cohort, [(label, value)])]."""
    vals = [v for _, pts in rows for _, v in pts if v is not None]
    if not vals:
        return '<p class="empty">No epics with a story in To Do yet.</p>'
    W, left, right, row_h = 560, 74, 16, 46
    lo, hi = min(0, min(vals)), max(vals) or 1
    x = lambda v: left + (W - left - right) * (v - lo) / ((hi - lo) or 1)
    H = row_h * len(rows) + 30
    out = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="days per epic">']
    for ri, (cohort, pts) in enumerate(rows):
        cy = 22 + ri * row_h
        out.append(f'<line x1="{left}" x2="{W - right}" y1="{cy}" y2="{cy}" class="grid"/>'
                   f'<text x="0" y="{cy + 4}" class="label">{esc(cohort)}</text>')
        for label, v in pts:
            if v is not None:
                out.append(f'<circle class="dot" cx="{x(v):.1f}" cy="{cy}" r="7" fill="{COLORS[cohort]}" '
                           f'fill-opacity=".75"><title>{esc(label)}: {num(v, unit)}</title></circle>')
    for t in (lo, (lo + hi) / 2, hi):
        out.append(f'<text x="{x(t):.1f}" y="{H - 4}" text-anchor="middle" class="axis">{num(t, unit)}</text>')
    out.append("</svg>")
    return "".join(out)


def stack(parts, total):
    """Horizontal 100% stacked bar: [(label, value, colour)]."""
    if not total:
        return '<div class="stack empty-stack">no stories</div>'
    segs = "".join(f'<span style="flex:{v};background:{c}" title="{esc(label)}: {v}">'
                   f'{round(100 * v / total)}%</span>' for label, v, c in parts if v)
    return f'<div class="stack">{segs}</div>'


def meter(label, value, total, colour):
    p = round(100 * value / total) if total else 0
    return (f'<div class="meter"><div class="meter-head"><span>{esc(label)}</span><b>{value}'
            f'<small> / {total} · {p}%</small></b></div><div class="meter-track"><div class="meter-fill" '
            f'style="width:{p}%;background:{colour}"></div></div></div>')


def legend(items=None):
    items = items or [(c, COLORS[c]) for c in g.COHORTS]
    return '<div class="legend">' + "".join(f'<span><i style="background:{c}"></i>{esc(n)}</span>'
                                            for n, c in items) + "</div>"


def kpi(title, value, sub="", delta=None, lower_is_better=True):
    badge = ""
    if delta is not None:
        good = (delta < 0) == lower_is_better if delta else None
        arrow = "▼" if delta < 0 else "▲" if delta > 0 else "●"
        cls = "good" if good else "neutral" if good is None else "bad"
        badge = f'<span class="delta {cls}">{arrow} {abs(delta):g}% vs other</span>'
    return (f'<div class="kpi"><div class="kpi-title">{esc(title)}</div><div class="kpi-value">{value}</div>'
            f'<div class="kpi-sub">{sub}</div>{badge}</div>')


def rel(a, b):
    if a is None or not b:
        return None
    return round(100 * (a - b) / b)


def table(head, rows):
    return ('<div class="tbl"><table><thead><tr>' + "".join(f"<th>{esc(h)}</th>" for h in head) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table></div>")


def details(summary, body):
    return f"<details><summary>{esc(summary)}</summary>{body}</details>"


def card(title, body, wide=False, sub=""):
    return (f'<section class="card{" wide" if wide else ""}"><h3>{esc(title)}</h3>'
            + (f'<p class="card-sub">{sub}</p>' if sub else "") + body + "</section>")


def section(num_, title, body, sub=""):
    tag = f'<span class="tag">{esc(num_)}</span>' if num_ else ""
    return (f'<section class="metric" id="m{esc(num_)}"><header><h2>{tag}{esc(title)}</h2>'
            + (f"<p>{sub}</p>" if sub else "") + f'</header><div class="grid">{body}</div></section>')


def not_computed():
    return card("Not computed", '<p class="empty">See the notes at the end of the report.</p>', wide=True)


def avg_median_chart(rows):
    return bar_chart(["Average", "Median"], [(c, COLORS[c], [rows[c]["avg"], rows[c]["median"]]) for c in g.COHORTS])


def n_line(rows, extra=None):
    bits = [f"<b>{esc(c)}</b>: n = {rows[c]['n']}" + (f", {esc(extra[1])} {rows[c][extra[0]]}" if extra else "")
            for c in g.COHORTS]
    small = [c for c in g.COHORTS if 0 < rows[c]["n"] < 5]
    warn = f' <span class="warn">small sample ({", ".join(small)})</span>' if small else ""
    return " · ".join(bits) + warn


# ---------- metric sections ----------

def m1(r):
    rows = r["cohorts"]
    comp = "".join(
        f'<div class="stack-row"><div class="stack-label"><b>{esc(c)}</b><small>{rows[c]["created"]} created</small></div>'
        + stack([("Done", rows[c]["done"], STATE_COLORS["done"]), ("In Review", rows[c]["review"], STATE_COLORS["review"]),
                 ("Not Done or in Review", rows[c]["open"], STATE_COLORS["open"])], rows[c]["created"]) + "</div>"
        for c in g.COHORTS)
    comp += legend([("Done", STATE_COLORS["done"]), ("In Review", STATE_COLORS["review"]),
                    ("Not Done or in Review", STATE_COLORS["open"])])
    pct_cards = "".join(f'<div class="ring">{donut(rows[c]["pct_done_or_review"], c, "done or review", COLORS[c])}'
                        f'<b>{esc(c)}</b></div>' for c in g.COHORTS)
    body = card("Completion", comp + f'<div class="rings">{pct_cards}</div>', sub=f"Status as of {esc(r['as_of'])}")
    groups, series = ["Creation → Done"], [(c, COLORS[c], [rows[c]["to_done"]["avg"]]) for c in g.COHORTS]
    if all(rows[c]["to_review"] is not None for c in g.COHORTS):
        groups = ["Creation → Review", "Creation → Done"]
        series = [(c, COLORS[c], [rows[c]["to_review"]["avg"], rows[c]["to_done"]["avg"]]) for c in g.COHORTS]
    body += card("Lead time (average days)", bar_chart(groups, series) + legend()
                 + f'<p class="foot">{n_line({c: rows[c]["to_done"] for c in g.COHORTS})} (to Done)</p>')
    open_rows = []
    for c in g.COHORTS:
        o = rows[c]["open_stories"]
        by = ", ".join(f"{esc(s)} {n}" for s, n in o["by_status"].items()) or "–"
        open_rows.append([f'<i class="dot-c" style="background:{COLORS[c]}"></i>{esc(c)}', rows[c]["open"],
                          num(o["avg"]), num(o["median"]), num(o["oldest"]), by])
    lists = "".join(details(f"{c}: stories not Done or in Review",
                            table(["Story", "Status", "Age (days)"],
                                  [[esc(s["key"]), esc(s["status"]), num(s["age"])] for s in rows[c]["open_stories"]["stories"]]))
                    for c in g.COHORTS if rows[c]["open_stories"]["stories"])
    body += card("Stories not Done or in Review (age since creation)",
                 table(["Cohort", "Count", "Avg age", "Median age", "Oldest", "Current status"], open_rows) + lists, wide=True)
    return body


def m2(r):
    body = card("In Progress → Done", avg_median_chart(r["done"]) + legend()
                + f'<p class="foot">{n_line(r["done"], ("excluded", "never In Progress"))}</p>')
    if r["review"] is None:
        body += card("In Progress → Review", '<p class="empty">Not computed (no review status matched).</p>')
    else:
        body += card("In Progress → Review", avg_median_chart(r["review"]) + legend()
                     + f'<p class="foot">{n_line(r["review"], ("excluded", "excluded"))}</p>')
    return body


def m13(r):
    a = r["active_stories"]
    body = card("Epics with active stories",
                f'<div class="rings">{split_donut([(c, r[c], COLORS[c]) for c in g.COHORTS], r["total"], "epics")}</div>'
                + legend())
    body += card("Active stories in those epics",
                 bar_chart(["Epics", "Active stories"], [(c, COLORS[c], [r[c], a[c]]) for c in g.COHORTS], unit="")
                 + legend() + (f'<p class="foot">Active stories with no epic: {r["active_stories_without_epic"]}</p>'
                               if r["active_stories_without_epic"] else ""))
    if r["epics"]:
        body += card("Epics", details(f"{len(r['epics'])} epics", table(
            ["Epic", "Cohort", "Status", "Active stories"],
            [[esc(e["epic"]), esc(e["cohort"]), esc(e["status"]), e["active_stories"]] for e in r["epics"]])), wide=True)
    return body


def m14(r):
    share = donut(r["pct"], "gen-e2 share", f'{r["gen-e2"]} of {r["total"]} stories')
    return card("Stories created with gen-e2", f'<div class="rings">{share}</div>'
                + meter("gen-e2 stories", r["gen-e2"], r["total"], RED), wide=True)


def m15(r):
    body = card("Days from epic creation to first story in To Do", avg_median_chart(r) + legend()
                + f'<p class="foot">{n_line(r, ("epics_without_story_in_todo", "without a story in To Do"))}</p>')
    body += card("Each epic", dot_strip([(c, [(e["epic"], e["days"]) for e in r[c]["epics"]]) for c in g.COHORTS])
                 + '<p class="foot">Hover a dot for the epic key.</p>')
    return body


def m16(r):
    body = card("Epics reworked (description or attachment edited)",
                '<div class="rings">' + "".join(
                    f'<div class="ring">{donut(r[c]["pct_epics_reworked"], c, str(r[c]["epics"]) + " epics", COLORS[c])}'
                    f'<b>{esc(c)}</b></div>' for c in g.COHORTS) + "</div>")
    body += card("Edits per epic", bar_chart(
        ["Avg edits / epic", "Description edits", "Attachment changes"],
        [(c, COLORS[c], [r[c]["avg_edits_per_epic"], r[c]["description_edits"], r[c]["attachment_changes"]])
         for c in g.COHORTS], unit="") + legend())
    reworked = [p for p in r["gen-e2"]["per_epic"] if p["total"]]
    if reworked:
        body += card("gen-e2 epics with rework", table(["Epic", "Description", "Attachment", "Total"],
                     [[esc(p["epic"]), p["description"], p["Attachment"], p["total"]] for p in reworked]), wide=True)
    return body


def bitbucket(r):
    body = ""
    for c in g.COHORTS:
        s = r["cohorts"][c]
        body += card(f"{c}: from ticket to gen-e2 commit",
                     meter("Tickets with commits", s["with_commits"], s["tickets"], COLORS[c])
                     + meter("…with the story file updated", s["tickets_story"], s["with_commits"], COLORS[c])
                     + meter("…with the task list updated", s["tickets_tasks"], s["with_commits"], COLORS[c])
                     + f'<p class="foot">{s["commits"]} commits · {s["commits_story"]} touch the story file · '
                       f'{s["commits_tasks"]} change the task list · {s["tasks_ticked"]} tasks ticked</p>')
    e = r["engineers"]
    if e["total"]:
        body += card("Engineers pushing gen-e2 commits",
                     f'<div class="rings"><div class="ring">{donut(round(100 * e["gen_e2_commits"] / e["total"]), "all", str(e["gen_e2_commits"]) + " of " + str(e["total"]))}<b>all engineers</b></div>'
                     + (f'<div class="ring">{donut(round(100 * e["on_gen_e2_tickets_with_gen_e2_commits"] / e["on_gen_e2_tickets"]), "gen-e2 tickets", str(e["on_gen_e2_tickets_with_gen_e2_commits"]) + " of " + str(e["on_gen_e2_tickets"]))}<b>on gen-e2 tickets</b></div>'
                        if e["on_gen_e2_tickets"] else "") + "</div>")
    if r["repositories"]:
        body += card("Repositories with matching commits", table(["Repository", "Commits"],
                     [[esc(n), k] for n, k in r["repositories"]]))
    if r["tickets"]:
        body += card("Tickets with commits", details(f"{len(r['tickets'])} tickets", table(
            ["Ticket", "Cohort", "Status", "Commits", "Story file", "Task list", "Ticked"],
            [[esc(t["ticket"]), esc(t["cohort"]), esc(t["status"]), t["commits"], t["story"], t["tasks"], t["ticked"]]
             for t in r["tickets"]])), wide=True)
    return body


def code(r):
    t = r["traceability"]
    body = card("Done stories with linked code", '<div class="rings">' + "".join(
        f'<div class="ring">{donut(t[c]["pct"], c, str(t[c]["with_code"]) + " of " + str(t[c]["done"]), COLORS[c])}'
        f'<b>{esc(c)}</b></div>' for c in g.COHORTS) + "</div>")
    if "pickup" in r:
        body += card("Code flow (average days)", bar_chart(
            ["In Progress → 1st commit", "1st commit → merge", "Merge → Done"],
            [(c, COLORS[c], [r["pickup"][c]["avg"], r["commit_to_merge"][c]["avg"], r["merge_to_done"][c]["avg"]])
             for c in g.COHORTS]) + legend())
        v = r["volume"]
        body += card("Commits and pull requests", table(
            ["Cohort", "Stories", "Commits / story", "PRs / story", "% shared commits", "Declined PRs", "Commits after Done"],
            [[esc(c), v[c]["stories"], num(v[c]["commits_per_story"]), num(v[c]["prs_per_story"]),
              num(v[c]["pct_shared_commits"], "%"), v[c]["declined_prs"], v[c]["stories_with_commits_after_done"]]
             for c in g.COHORTS]), wide=True)
    return body


# ---------- page ----------

def headline(results, bb):
    cards = []
    r = results.get("14")
    if r:
        cards.append(kpi("Stories created with gen-e2", num(r["pct"], "%"), f'{r["gen-e2"]} of {r["total"]} stories'))
    r = results.get("2")
    if r:
        d = r["done"]
        cards.append(kpi("Cycle time · In Progress → Done", num(d["gen-e2"]["avg"], " d"),
                         f'gen-e2 average · other {num(d["other"]["avg"], " d")}', rel(d["gen-e2"]["avg"], d["other"]["avg"])))
    r = results.get("1")
    if r:
        x = r["cohorts"]
        cards.append(kpi("Done or in Review", num(x["gen-e2"]["pct_done_or_review"], "%"),
                         f'gen-e2 stories created · other {num(x["other"]["pct_done_or_review"], "%")}',
                         rel(x["gen-e2"]["pct_done_or_review"], x["other"]["pct_done_or_review"]), lower_is_better=False))
    r = results.get("13")
    if r:
        cards.append(kpi("Epics with active stories", f'{r["gen-e2"]}<small> / {r["total"]}</small>', "gen-e2 epics"))
    r = results.get("15")
    if r:
        cards.append(kpi("Epic → first story in To Do", num(r["gen-e2"]["avg"], " d"),
                         f'gen-e2 average · other {num(r["other"]["avg"], " d")}', rel(r["gen-e2"]["avg"], r["other"]["avg"])))
    r = results.get("16")
    if r:
        cards.append(kpi("BRD rework", num(r["gen-e2"]["pct_epics_reworked"], "%"),
                         f'gen-e2 epics edited · other {num(r["other"]["pct_epics_reworked"], "%")}'))
    if bb:
        s = bb["cohorts"]["gen-e2"]
        cards.append(kpi("gen-e2 tickets updating the task list",
                         num(round(100 * s["tickets_tasks"] / s["with_commits"]) if s["with_commits"] else None, "%"),
                         f'{s["tickets_tasks"]} of {s["with_commits"]} tickets with commits'))
    return '<div class="kpis">' + "".join(cards) + "</div>"


def render(meta, results, notes, code_result=None, bb=None):
    sections = []
    for m, r in results.items():
        body = not_computed() if r is None else {"1": m1, "2": m2, "13": m13, "14": m14, "15": m15, "16": m16}[m](r)
        sections.append(section(m, g.TITLES[m], body))
    if code_result is not None:
        sections.append(section("", "Code (Bitbucket via Jira development information)", code(code_result)))
    if bb is not None:
        sections.append(section("", "Bitbucket: commits and gen-e2 story-file updates", bitbucket(bb),
                                f"Story files: <code>{esc(bb['stories_dir'])}</code>"))
    projects = "".join(f'<span class="chip">{esc(p)}</span>' for p in meta["projects"]) or '<span class="chip">all projects</span>'
    notes_html = ("<ul>" + "".join(f"<li>{esc(n)}</li>" for n in notes) + "</ul>") if notes else "<p>None.</p>"
    statuses = (f'To Do: <b>{esc(", ".join(meta["todo_statuses"]))}</b> · In Progress: '
                f'<b>{esc(", ".join(meta["in_progress_statuses"]))}</b> · Review: '
                f'<b>{esc(", ".join(meta.get("review_statuses") or ["none"]))}</b>')
    late = {"other": " or given it only after work started",
            "exclude": " · issues given it only after work started are excluded"}.get(meta.get("late_label"), "")
    return PAGE.format(
        css=CSS, period=f'{esc(meta["from"])} → {esc(meta["to"])}', projects=projects, label=esc(meta["label"]),
        late=esc(late), generated=esc(meta["generated"]), statuses=statuses, kpis=headline(results, bb), legend=legend(),
        sections="".join(sections), notes=notes_html)


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gen-e2 delivery metrics · {period}</title><style>{css}</style></head>
<body>
<header class="hero"><div class="hero-inner">
  <div class="brand"><span class="brand-mark"></span>Singtel <span class="brand-sep">|</span> Gen-e2 AI-SDLC</div>
  <h1>Delivery metrics</h1>
  <div class="period">{period}</div>
  <div class="chips">{projects}</div>
  <p class="meta">Gen-e2 = label <b>{label}</b> · other = issues without it{late} · generated {generated}</p>
</div><svg class="wave" viewBox="0 0 1440 80" preserveAspectRatio="none"><path d="M0,48 C360,96 720,0 1080,32 C1260,48 1380,56 1440,48 L1440,80 L0,80 Z"/></svg></header>
<main>
  {kpis}
  <div class="statusbar">{legend}<span>{statuses}</span></div>
  {sections}
  <section class="metric notes"><header><h2>Notes</h2></header>{notes}</section>
</main>
<footer>Read-only report from Jira Cloud and Bitbucket Cloud. Averages over fewer than 5 issues are not meaningful.</footer>
</body></html>
"""

CSS = """
:root{--red:#ED1C24;--red-dark:#B0141B;--ink:#1D1D1F;--slate:#5B6270;--muted:#8A8F98;--line:#E7E8EB;--bg:#F6F6F8}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:400 15px/1.55 -apple-system,BlinkMacSystemFont,"Inter","Segoe UI",Roboto,Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale}
h1,h2,h3,b,strong{font-weight:600}
.hero{position:relative;background:radial-gradient(circle at 85% -20%,#FF5A5F 0,transparent 45%),linear-gradient(120deg,var(--red) 0%,var(--red-dark) 100%);color:#fff;padding:36px 0 70px;overflow:hidden}
.hero-inner{max-width:1180px;margin:0 auto;padding:0 28px}
.brand{display:flex;align-items:center;gap:10px;font-weight:500;letter-spacing:.3px;opacity:.95}
.brand-mark{width:22px;height:22px;border-radius:50%;background:#fff;box-shadow:inset 0 0 0 6px var(--red),0 0 0 2px #fff}
.brand-sep{opacity:.5;font-weight:300}
.hero h1{font-size:44px;line-height:1.1;margin:18px 0 4px;font-weight:600;letter-spacing:-.02em}
.period{font-size:20px;opacity:.95}
.chips{margin:14px 0 6px;display:flex;flex-wrap:wrap;gap:8px}
.chip{background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.35);padding:3px 12px;border-radius:999px;font-weight:500;font-size:13px}
.meta{opacity:.85;font-size:13px;margin:6px 0 0}
.wave{position:absolute;bottom:-1px;left:0;width:100%;height:60px;fill:var(--bg)}
main{max-width:1180px;margin:-34px auto 0;padding:0 28px 40px;position:relative}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px}
.kpi{background:#fff;border-radius:16px;padding:16px 18px;box-shadow:0 6px 24px rgba(20,20,30,.07);border-top:4px solid var(--red);animation:rise .6s ease-out both}
.kpi:nth-child(2){animation-delay:.05s}.kpi:nth-child(3){animation-delay:.1s}.kpi:nth-child(4){animation-delay:.15s}.kpi:nth-child(5){animation-delay:.2s}
.kpi-title{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-weight:500}
.kpi-value{font-size:32px;font-weight:600;letter-spacing:-.02em;margin:4px 0 2px;color:var(--ink);font-variant-numeric:tabular-nums}
.kpi-value small{font-size:15px;color:var(--muted);font-weight:400}
.kpi-sub{font-size:13px;color:var(--slate)}
.delta{display:inline-block;margin-top:8px;font-size:12px;font-weight:500;padding:2px 8px;border-radius:999px}
.delta.good{background:#E3F6EC;color:#1F7A45}.delta.bad{background:#FDE7E8;color:var(--red-dark)}.delta.neutral{background:#EEF0F3;color:var(--slate)}
.statusbar{display:flex;flex-wrap:wrap;justify-content:space-between;gap:10px;align-items:center;margin:22px 2px 6px;font-size:13px;color:var(--slate)}
.metric{margin-top:30px}
.metric>header h2{font-size:21px;margin:0 0 4px;display:flex;align-items:center;gap:10px}
.metric>header p{margin:0 0 6px;color:var(--slate);font-size:13px}
.tag{background:var(--red);color:#fff;border-radius:10px;font-size:12px;padding:2px 10px;font-weight:600}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:16px;margin-top:10px}
.card{background:#fff;border-radius:16px;padding:18px 20px;box-shadow:0 4px 18px rgba(20,20,30,.06);min-width:0}
.card.wide{grid-column:1/-1}
.card h3{margin:0 0 4px;font-size:15px}
.card-sub{margin:0 0 10px;color:var(--muted);font-size:12px}
.chart{width:100%;height:auto;display:block;margin-top:6px}
.grid line,.chart .grid{stroke:var(--line);stroke-width:1}
.chart .zero{stroke:#C9CDD3}
.axis{font-size:11px;fill:var(--muted)}
.label{font-size:12px;fill:var(--slate);font-weight:400}
.val{font-size:12px;font-weight:500;fill:var(--ink);font-variant-numeric:tabular-nums}
.bar{transform-box:fill-box;transform-origin:bottom;animation:grow .9s cubic-bezier(.2,.8,.2,1) both}
.bar:hover,.dot:hover{filter:brightness(1.12)}
.dot{animation:pop .6s ease-out both}
.donut{width:150px;height:150px}
.arc{animation:draw 1.2s ease-out both}
.donut-val{font-size:22px;font-weight:600;fill:var(--ink)}
.donut-sub{font-size:10px;fill:var(--muted)}
.rings{display:flex;flex-wrap:wrap;gap:18px;justify-content:center;margin-top:8px}
.ring{display:flex;flex-direction:column;align-items:center;font-size:13px}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:var(--slate);margin-top:8px}
.legend i,.dot-c{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:middle}
.stack-row{display:grid;grid-template-columns:110px 1fr;gap:12px;align-items:center;margin:10px 0}
.stack-label{display:flex;flex-direction:column;font-size:13px}.stack-label small{color:var(--muted)}
.stack{display:flex;height:30px;border-radius:10px;overflow:hidden;background:var(--line);animation:wipe 1s ease-out both}
.stack span{display:flex;align-items:center;justify-content:center;color:#fff;font-size:12px;font-weight:500;min-width:0;overflow:hidden;white-space:nowrap}
.empty-stack{align-items:center;justify-content:center;color:var(--muted);font-size:12px}
.meter{margin:12px 0}
.meter-head{display:flex;justify-content:space-between;font-size:13px}.meter-head small{color:var(--muted);font-weight:500}
.meter-track{height:12px;border-radius:999px;background:var(--line);overflow:hidden;margin-top:5px}
.meter-fill{height:100%;border-radius:999px;animation:wipe 1.1s ease-out both;transform-origin:left}
.foot{font-size:12px;color:var(--slate);margin:10px 0 0}
.warn{background:#FFF4D6;color:#8A6100;border-radius:6px;padding:1px 6px;font-weight:500}
.empty{color:var(--muted);font-style:italic}
.tbl{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px;font-variant-numeric:tabular-nums}
th{text-align:left;font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-weight:500;border-bottom:1px solid var(--line);padding:8px}
td{padding:8px;border-bottom:1px solid var(--line)}
tr:hover td{background:#FFF6F6}
details{margin-top:10px}summary{cursor:pointer;color:var(--red-dark);font-weight:500;font-size:13px}
.notes ul{background:#fff;border-radius:16px;padding:16px 16px 16px 36px;box-shadow:0 4px 18px rgba(20,20,30,.06);font-size:13px;color:var(--slate)}
code{background:#F1F1F4;border-radius:5px;padding:1px 5px}
footer{text-align:center;color:var(--muted);font-size:12px;padding:20px 0 34px}
@keyframes grow{from{transform:scaleY(0)}}
@keyframes draw{from{stroke-dasharray:0 400}}
@keyframes wipe{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}
@keyframes rise{from{opacity:0;transform:translateY(10px)}}
@keyframes pop{from{opacity:0;r:0}}
@media (max-width:720px){.grid{grid-template-columns:1fr}.hero h1{font-size:34px}}
@media print{*{animation:none!important}.hero{padding-bottom:30px}.wave{display:none}main{margin-top:10px}.card,.kpi{box-shadow:none;border:1px solid var(--line)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""
