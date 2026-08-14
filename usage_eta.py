#!/usr/bin/env python3
"""
Estima quando a sessao/semana do Claude Code vai esgotar (100% de uso),
com base no usage.txt gerado por `claude -p "/usage"`.

Regras do Claude Code consideradas:
- Janela de sessao: 5 horas (reseta no horario indicado em "resets ...").
- Janela semanal: 7 dias (reseta no horario indicado em "resets ...").

Uso:
    python usage_eta.py [caminho_para_usage.txt]

Se nenhum caminho for passado, usa "usage.txt" no diretorio atual.
"""

import html
import os
import re
import sys
from datetime import datetime, timedelta

SESSION_WINDOW = timedelta(hours=5)
WEEK_WINDOW = timedelta(days=7)

LINE_RE = re.compile(
    r"Current (?P<label>session|week[^:]*): (?P<pct>\d+)% used"
    r"\s*[·\-]\s*resets (?P<when>[A-Za-z]+ \d{1,2}, \d{1,2}(?::\d{2})?[ap]m)",
    re.IGNORECASE,
)


def parse_usage(text):
    now = datetime.now()
    entries = []
    for m in LINE_RE.finditer(text):
        label = m.group("label").strip()
        pct = int(m.group("pct"))
        when_str = f"{m.group('when')} {now.year}"
        fmt = "%b %d, %I:%M%p %Y" if ":" in m.group("when") else "%b %d, %I%p %Y"
        reset_dt = datetime.strptime(when_str, fmt)
        # se a data de reset "ja passou" neste ano com o mes/dia informado,
        # mas o texto foi gerado ha pouco, o reset provavelmente e no futuro
        # (mesma semana/dia). Nao ajustamos ano pra manter simples.
        entries.append((label, pct, reset_dt))
    return now, entries


def fmt_hm(hours_float):
    total_minutes = round(hours_float * 60)
    sign = "-" if total_minutes < 0 else ""
    total_minutes = abs(total_minutes)
    h, m = divmod(total_minutes, 60)
    return f"{sign}{h}h{m:02d}"


def project(label, pct, reset_dt, window, now):
    window_start = reset_dt - window
    elapsed = now - window_start
    window_hours = window.total_seconds() / 3600
    elapsed_pct = max(0.0, min(100.0, elapsed.total_seconds() / window.total_seconds() * 100))

    lines = []
    lines.append(f"--- {label} ---")
    lines.append(f"Uso atual: {pct}%")
    lines.append(f"Janela iniciou em: {window_start:%d/%m %H:%M}")
    lines.append(f"Reset previsto em: {reset_dt:%d/%m %H:%M}")

    alert = False
    status = "good"

    if elapsed.total_seconds() <= 0:
        lines.append("Janela ainda nao comecou (dados inconsistentes). Pulando projecao.")
    elif pct <= 0:
        lines.append("Uso em 0%, sem taxa para projetar.")
    else:
        rate_per_hour = pct / (elapsed.total_seconds() / 3600)
        lines.append(f"Taxa de consumo: {rate_per_hour:.2f}%/h "
                      f"(baseado em {fmt_hm(elapsed.total_seconds()/3600)} decorridas)")

        if pct >= 100:
            lines.append("Ja atingiu 100%!")
            alert = True
            status = "critical"
        else:
            hours_to_100 = (100 - pct) / rate_per_hour
            eta = now + timedelta(hours=hours_to_100)

            lines.append(f"Ritmo atual esgota 100% em: {eta:%d/%m %H:%M} "
                          f"(+{fmt_hm(hours_to_100)} a partir de agora)")

            if eta < reset_dt:
                margin = reset_dt - eta
                lines.append(f"[ALERTA] Vai esgotar ANTES do reset. Faltam {fmt_hm(margin.total_seconds()/3600)} "
                              f"de sobra negativa (estoure o limite antes de renovar).")
                alert = True
                status = "critical"
            else:
                margin = eta - reset_dt
                lines.append(f"OK: reset chega antes de esgotar "
                              f"(folga de {fmt_hm(margin.total_seconds()/3600)}).")
                status = "warning" if margin.total_seconds() / 3600 < 0.15 * window_hours else "good"

    for line in lines:
        print(line)
    print()

    return {
        "label": label,
        "lines": lines,
        "alert": alert,
        "pct": pct,
        "elapsed_pct": elapsed_pct,
        "status": status,
    }


STATUS_COLOR = {
    "good": "#0ca30c",
    "warning": "#fab219",
    "critical": "#d03b3b",
}
STATUS_LABEL = {
    "good": "dentro do ritmo",
    "warning": "ritmo apertado",
    "critical": "vai estourar antes do reset",
}
TRACK_COLOR = "#383835"
MARKER_COLOR = "#c3c2b7"


def svg_meter(pct, elapsed_pct, status, width=560, height=20):
    r = 4
    fill_w = max(0.0, min(width, width * pct / 100))
    marker_x = max(0.0, min(width, width * elapsed_pct / 100))
    color = STATUS_COLOR[status]

    def rounded_right_rect(w, h):
        if w <= 0:
            return ""
        if w <= r:
            return f"M0,0 H{w:.1f} V{h} H0 Z"
        return (f"M0,0 H{w - r:.1f} Q{w:.1f},0 {w:.1f},{r} "
                f"V{h - r} Q{w:.1f},{h} {w - r:.1f},{h} H0 Z")

    track_path = rounded_right_rect(width, height)
    fill_path = rounded_right_rect(fill_w, height)

    return f"""<svg viewBox="0 0 {width} {height + 18}" width="100%" height="{height + 18}"
     preserveAspectRatio="xMinYMin meet" role="img" aria-label="Uso {pct}%, ritmo neutro {elapsed_pct:.0f}%">
  <path d="{track_path}" fill="{TRACK_COLOR}" />
  <path d="{fill_path}" fill="{color}" />
  <line x1="{marker_x:.1f}" y1="-3" x2="{marker_x:.1f}" y2="{height + 3}"
        stroke="{MARKER_COLOR}" stroke-width="2" />
  <text x="{fill_w + 8 if fill_w < width - 40 else fill_w - 8}" y="{height / 2 + 4}"
        font-size="12" fill="#ffffff"
        text-anchor="{'start' if fill_w < width - 40 else 'end'}">{pct}%</text>
  <text x="{marker_x:.1f}" y="{height + 15}" font-size="10" fill="{MARKER_COLOR}"
        text-anchor="middle">ritmo {elapsed_pct:.0f}%</text>
</svg>"""


def render_html(now, results):
    blocks = []
    for r in results:
        css_class = "alert" if r["alert"] else "ok"
        body = "\n".join(f"<p>{html.escape(line)}</p>" for line in r["lines"])
        meter = svg_meter(r["pct"], r["elapsed_pct"], r["status"])
        status_dot = STATUS_COLOR[r["status"]]
        status_text = STATUS_LABEL[r["status"]]
        blocks.append(
            f'<section class="{css_class}"><h2>{html.escape(r["label"])}</h2>'
            f'<div class="meter">{meter}</div>'
            f'<p class="status"><span class="dot" style="background:{status_dot}"></span>{html.escape(status_text)}</p>'
            f'{body}</section>'
        )

    return f"""<!DOCTYPE html>
<html lang="pt-br">
<head>
<meta charset="utf-8">
<title>Uso Claude Code</title>
<style>
body {{ font-family: Consolas, monospace; background: #1e1e1e; color: #ddd; padding: 2rem; }}
h1 {{ font-size: 1.2rem; color: #9cdcfe; }}
section {{ border-left: 4px solid #444; padding: 0.5rem 1rem; margin-bottom: 1rem; }}
section.alert {{ border-color: #e06c75; }}
section.ok {{ border-color: #98c379; }}
h2 {{ margin: 0 0 0.5rem 0; font-size: 1rem; color: #e5c07b; }}
p {{ margin: 0.2rem 0; }}
.meter {{ max-width: 560px; margin: 0.4rem 0 0.2rem; }}
.status {{ display: flex; align-items: center; gap: 0.4rem; font-size: 0.85rem; color: #c3c2b7; margin-bottom: 0.6rem; }}
.dot {{ width: 10px; height: 10px; border-radius: 50%; display: inline-block; }}
.legend {{ font-size: 0.8rem; color: #898781; margin-bottom: 1.2rem; }}
.legend span {{ margin-right: 1rem; }}
</style>
</head>
<body>
<h1>Agora: {now:%d/%m %H:%M}</h1>
<p class="legend">
<span><span class="dot" style="background:{STATUS_COLOR['good']};display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:4px;"></span>dentro do ritmo</span>
<span><span class="dot" style="background:{STATUS_COLOR['warning']};display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:4px;"></span>ritmo apertado</span>
<span><span class="dot" style="background:{STATUS_COLOR['critical']};display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:4px;"></span>vai estourar antes do reset</span>
<span>| linha vertical = % da janela ja decorrido (ritmo neutro)</span>
</p>
{"".join(blocks)}
</body>
</html>
"""


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "usage.txt"
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        print(f"Arquivo nao encontrado: {path}")
        sys.exit(1)

    now, entries = parse_usage(text)
    if not entries:
        print("Nenhuma linha de uso reconhecida no arquivo.")
        sys.exit(1)

    print(f"Agora: {now:%d/%m %H:%M}\n")

    results = []
    for label, pct, reset_dt in entries:
        window = SESSION_WINDOW if label.lower() == "session" else WEEK_WINDOW
        results.append(project(label, pct, reset_dt, window, now))

    html_path = os.path.join(os.path.dirname(os.path.abspath(path)), "usage.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(render_html(now, results))


if __name__ == "__main__":
    main()
