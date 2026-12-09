import datetime
import pathlib

OUT = pathlib.Path("docs/defense/D3-agile/burndown")

W, H = 720, 420
L, R, T, B = 70, 30, 40, 60


def x_of(d, d0, d1):
    return L + (d - d0).days / max((d1 - d0).days, 1) * (W - L - R)


def y_of(v, vmax):
    return H - B - v / vmax * (H - T - B)


def chart(title, start, end, total, events, note, unit="故事点"):
    """events: [(date_str, remaining_after)]"""
    d0 = datetime.date.fromisoformat(start)
    d1 = datetime.date.fromisoformat(end)
    pts_actual = [(datetime.date.fromisoformat(d), v) for d, v in events]
    vmax = total

    s = []
    s.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'viewBox="0 0 {W} {H}" font-family="Microsoft YaHei, sans-serif">')
    s.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
    s.append(f'<text x="{W/2}" y="24" text-anchor="middle" font-size="15" '
             f'font-weight="600" fill="#17456b">{title}</text>')

    # grid + y labels
    steps = 5
    for i in range(steps + 1):
        v = vmax * i / steps
        y = y_of(v, vmax)
        s.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W-R}" y2="{y:.1f}" stroke="#e3e9ef" stroke-width="1"/>')
        s.append(f'<text x="{L-8}" y="{y+4:.1f}" text-anchor="end" font-size="11" '
                 f'fill="#5b6b7b">{v:.0f}</text>')

    # axes
    s.append(f'<line x1="{L}" y1="{T}" x2="{L}" y2="{H-B}" stroke="#9fb3c8"/>')
    s.append(f'<line x1="{L}" y1="{H-B}" x2="{W-R}" y2="{H-B}" stroke="#9fb3c8"/>')
    s.append(f'<text x="18" y="{(T+H-B)/2:.0f}" font-size="11" fill="#5b6b7b" '
             f'transform="rotate(-90 18 {(T+H-B)/2:.0f})" text-anchor="middle">剩余{unit}</text>')

    # x ticks (days)
    span = (d1 - d0).days
    tick_n = min(span, 12)
    for i in range(tick_n + 1):
        d = d0 + datetime.timedelta(days=round(span * i / tick_n))
        x = x_of(d, d0, d1)
        s.append(f'<line x1="{x:.1f}" y1="{H-B}" x2="{x:.1f}" y2="{H-B+4}" stroke="#9fb3c8"/>')
        s.append(f'<text x="{x:.1f}" y="{H-B+18}" text-anchor="middle" font-size="10" '
                 f'fill="#5b6b7b">{d.strftime("%m-%d")}</text>')

    # ideal line
    s.append(f'<line x1="{x_of(d0,d0,d1):.1f}" y1="{y_of(total,vmax):.1f}" '
             f'x2="{x_of(d1,d0,d1):.1f}" y2="{y_of(0,vmax):.1f}" stroke="#9aa7b4" '
             f'stroke-width="1.6" stroke-dasharray="6 4"/>')

    # actual step line
    path = [f'M {x_of(d0,d0,d1):.1f} {y_of(total,vmax):.1f}']
    for d, v in pts_actual:
        path.append(f'L {x_of(d,d0,d1):.1f} {y_of(vmax,vmax)*0+v if False else y_of(v,vmax):.1f}')
    path.append(f'L {x_of(d1,d0,d1):.1f} {y_of(pts_actual[-1][1],vmax):.1f}')
    s.append(f'<path d="{" ".join(path)}" fill="none" stroke="#2b5c8a" stroke-width="2.4"/>')

    for d, v in pts_actual:
        cx, cy = x_of(d, d0, d1), y_of(v, vmax)
        s.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.4" fill="#2b5c8a"/>')
        s.append(f'<text x="{cx:.1f}" y="{cy-9:.1f}" text-anchor="middle" font-size="10" '
                 f'fill="#2b5c8a">{v}</text>')

    # legend
    s.append(f'<line x1="{W-210}" y1="{T+6}" x2="{W-180}" y2="{T+6}" stroke="#9aa7b4" '
             f'stroke-width="1.6" stroke-dasharray="6 4"/>')
    s.append(f'<text x="{W-174}" y="{T+10}" font-size="10" fill="#5b6b7b">理想线</text>')
    s.append(f'<line x1="{W-120}" y1="{T+6}" x2="{W-90}" y2="{T+6}" stroke="#2b5c8a" stroke-width="2.4"/>')
    s.append(f'<text x="{W-84}" y="{T+10}" font-size="10" fill="#5b6b7b">实际线</text>')

    # note
    s.append(f'<text x="{L}" y="{H-18}" font-size="10" fill="#6b7b8b">{note}</text>')
    s.append("</svg>")
    return "\n".join(s)


charts = [
    dict(
        file="sprint-1.svg",
        title="Sprint 1 燃尽图（文档冲刺，按交付物计 4 项）",
        start="2026-09-02", end="2026-09-08", total=4,
        events=[("2026-09-04", 3), ("2026-09-06", 2), ("2026-09-07", 1), ("2026-09-08", 0)],
        note="说明：阶段 1 未接 GitHub Projects 迭代视图，无逐日留存；结项日按 4 项交付物登记日重建。",
        unit="任务",
    ),
    dict(
        file="sprint-2.svg",
        title="Sprint 2 燃尽图（Walking Skeleton，31 故事点）",
        start="2026-09-08", end="2026-09-14", total=31,
        events=[("2026-09-09", 24), ("2026-09-10", 8), ("2026-09-12", 3), ("2026-09-13", 0)],
        note="结项依据：2.1+2.7(09-09) → 2.2/2.3+2.4(09-10) → 2.5/2.6(09-12) → 2.8 契约(09-13)。",
        unit="故事点",
    ),
    dict(
        file="sprint-3.svg",
        title="Sprint 3 燃尽图（迭代 2–5，46 故事点）",
        start="2026-09-18", end="2026-09-30", total=46,
        events=[("2026-09-22", 34), ("2026-09-23", 24), ("2026-09-27", 19),
                ("2026-09-28", 12), ("2026-09-29", 3)],
        note="实际线停在 3：US-Q07（筛选，3 SP）经 2026-10-08 裁定顺延，不计入本迭代欠账，后由 F01/F02 收口。",
        unit="故事点",
    ),
    dict(
        file="sprint-4.svg",
        title="Sprint 4 燃尽图（上线收口，按功能项计 22 项）",
        start="2026-11-03", end="2026-12-05", total=22,
        events=[("2026-11-05", 21), ("2026-11-12", 19), ("2026-11-13", 15),
                ("2026-11-17", 13), ("2026-11-18", 10), ("2026-11-19", 9),
                ("2026-11-21", 8), ("2026-11-25", 4), ("2026-12-01", 2), ("2026-12-03", 0)],
        note="F01–F22 按各功能台账登记日结项；12-07 前端交付、12-08 四角色验收属上线收口，不重复计入功能项。",
        unit="功能项",
    ),
]

OUT.mkdir(parents=True, exist_ok=True)
for c in charts:
    (OUT / c["file"]).write_text(
        chart(c["title"], c["start"], c["end"], c["total"], c["events"], c["note"], c["unit"]),
        encoding="utf-8",
    )
    print("wrote", c["file"])
