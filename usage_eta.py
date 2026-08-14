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

import re
import sys
from datetime import datetime, timedelta

SESSION_WINDOW = timedelta(hours=5)
WEEK_WINDOW = timedelta(days=7)

LINE_RE = re.compile(
    r"Current (?P<label>session|week[^:]*): (?P<pct>\d+)% used"
    r"\s*[·\-]\s*resets (?P<when>[A-Za-z]+ \d{1,2}, \d{1,2}:\d{2}[ap]m)",
    re.IGNORECASE,
)


def parse_usage(text):
    now = datetime.now()
    entries = []
    for m in LINE_RE.finditer(text):
        label = m.group("label").strip()
        pct = int(m.group("pct"))
        when_str = f"{m.group('when')} {now.year}"
        reset_dt = datetime.strptime(when_str, "%b %d, %I:%M%p %Y")
        # se a data de reset "ja passou" neste ano com o mes/dia informado,
        # mas o texto foi gerado ha pouco, o reset provavelmente e no futuro
        # (mesma semana/dia). Nao ajustamos ano pra manter simples.
        entries.append((label, pct, reset_dt))
    return now, entries


def project(label, pct, reset_dt, window, now):
    window_start = reset_dt - window
    elapsed = now - window_start

    print(f"--- {label} ---")
    print(f"Uso atual: {pct}%")
    print(f"Janela iniciou em: {window_start:%d/%m %H:%M}")
    print(f"Reset previsto em: {reset_dt:%d/%m %H:%M}")

    if elapsed.total_seconds() <= 0:
        print("Janela ainda nao comecou (dados inconsistentes). Pulando projecao.\n")
        return

    if pct <= 0:
        print("Uso em 0%, sem taxa para projetar.\n")
        return

    rate_per_hour = pct / (elapsed.total_seconds() / 3600)
    print(f"Taxa de consumo: {rate_per_hour:.2f}%/h "
          f"(baseado em {elapsed.total_seconds()/3600:.2f}h decorridas)")

    if pct >= 100:
        print("Ja atingiu 100%!\n")
        return

    hours_to_100 = (100 - pct) / rate_per_hour
    eta = now + timedelta(hours=hours_to_100)

    print(f"Ritmo atual esgota 100% em: {eta:%d/%m %H:%M} "
          f"(+{hours_to_100:.2f}h a partir de agora)")

    if eta < reset_dt:
        margin = reset_dt - eta
        print(f"[ALERTA] Vai esgotar ANTES do reset. Faltam {margin.total_seconds()/3600:.2f}h "
              f"de sobra negativa (estoure o limite antes de renovar).")
    else:
        margin = eta - reset_dt
        print(f"OK: reset chega antes de esgotar "
              f"(folga de {margin.total_seconds()/3600:.2f}h).")
    print()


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

    for label, pct, reset_dt in entries:
        window = SESSION_WINDOW if label.lower() == "session" else WEEK_WINDOW
        project(label, pct, reset_dt, window, now)


if __name__ == "__main__":
    main()
