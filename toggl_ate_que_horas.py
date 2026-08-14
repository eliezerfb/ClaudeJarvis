"""
Calcula até que horario trabalhar hoje para zerar o saldo de horas
(banco de horas) da planilha "Controle de Horas 2026".

Uso:
    python toggl_ate_que_horas.py

Le o ultimo Saldo (coluna K) e a Jornada diaria (celula L2) da aba do mes
atual na planilha (ou de um mes anterior, se o mes atual ainda nao tiver
nenhuma linha preenchida - mesma logica de fallback do toggl_sheets_sync.py).
Soma o que ja foi trabalhado hoje no Toggl (mesma deteccao de periodos do
sync) e calcula:

    necessario_hoje = jornada_diaria - saldo_atual
    falta           = necessario_hoje - trabalhado_hoje
    horario_saida   = agora + falta

Se "falta" for zero ou negativo, informa que a meta do dia ja foi
atingida (e quanto de banco positivo sobra), em vez de um horario de saida.

Configuracao (.env, ver .env.example): mesma do toggl_sheets_sync.py
(TOGGL_API_TOKEN, TOGGL_WORKSPACE_ID, GOOGLE_SHEETS_SPREADSHEET_ID,
GOOGLE_SERVICE_ACCOUNT_FILE). Mesma dependencia externa (venv):
    pip install google-api-python-client google-auth
"""

import sys
from datetime import datetime, timedelta, timezone
from datetime import time as dtime

from toggl_common import load_credentials, load_google_config
from toggl_list import list_entries
from toggl_sheets_sync import (
    MONTH_TABS,
    TZ_OFFSET,
    build_sheets_service,
    compute_periods,
    get_cell_value,
    get_last_filled_row,
)

sys.stdout.reconfigure(encoding="utf-8")

JORNADA_CELL_ROW = 2  # L2 = "Horas diarias" (rotulo em L1)
INTERVALO_ALMOCO = timedelta(hours=1, minutes=30)
JANELA_ALMOCO_INICIO = dtime(12, 0)
JANELA_ALMOCO_FIM = dtime(13, 0)


def houve_intervalo_almoco(periods):
    for (_, stop), (start2, _) in zip(periods, periods[1:]):
        stop_local = stop + TZ_OFFSET
        start2_local = start2 + TZ_OFFSET
        if stop_local.time() < JANELA_ALMOCO_FIM and start2_local.time() > JANELA_ALMOCO_INICIO:
            return True
    return False


def format_timedelta(td):
    total_minutes = round(td.total_seconds() / 60)
    sign = "-" if total_minutes < 0 else ""
    total_minutes = abs(total_minutes)
    return f"{sign}{total_minutes // 60}:{total_minutes % 60:02d}"


def find_saldo_e_jornada(service, spreadsheet_id, today, lookback_months=6):
    year, month = today.year, today.month
    for _ in range(lookback_months):
        tab = MONTH_TABS[month]
        last_row = get_last_filled_row(service, spreadsheet_id, tab)
        if last_row:
            saldo = get_cell_value(service, spreadsheet_id, tab, last_row, "K")
            jornada = get_cell_value(service, spreadsheet_id, tab, JORNADA_CELL_ROW, "L")
            return tab, last_row, saldo, jornada
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return None


def main():
    api_token, _, _ = load_credentials(__file__)
    spreadsheet_id, service_account_file = load_google_config(__file__)
    service = build_sheets_service(service_account_file)

    now = datetime.now(timezone.utc) + TZ_OFFSET
    today_iso = now.strftime("%Y-%m-%d")

    found = find_saldo_e_jornada(service, spreadsheet_id, now.date())
    if found is None:
        print(
            "Nao foi possivel achar nenhum Saldo na planilha (nenhuma aba dos "
            "ultimos meses tem linha de dia preenchida)."
        )
        return
    tab, last_row, saldo_dias, jornada_dias = found
    saldo = timedelta(days=saldo_dias)
    jornada = timedelta(days=jornada_dias)

    entries = list_entries(api_token, today_iso, today_iso)
    entries = [e for e in entries if (e.get("duration") or 0) != 0]
    periods = compute_periods(entries)
    trabalhado_hoje = sum((stop - start for start, stop in periods), timedelta())

    necessario_hoje = jornada - saldo
    falta = necessario_hoje - trabalhado_hoje

    print(f"Saldo atual ('{tab}', linha {last_row}): {format_timedelta(saldo)}")
    print(f"Jornada diaria: {format_timedelta(jornada)}")
    print(f"Trabalhado hoje até agora: {format_timedelta(trabalhado_hoje)}")

    if falta <= timedelta(0):
        sobra = -falta
        print(f"Meta do dia já atingida — pode parar agora (sobra {format_timedelta(sobra)} de banco positivo).")
        return

    print(f"Falta trabalhar: {format_timedelta(falta)}")

    if houve_intervalo_almoco(periods):
        saida = now + falta
        print(f"Intervalo entre 12h-13h já detectado hoje, sem almoço adicional, saindo às {saida.strftime('%H:%M')} o saldo zera.")
    else:
        saida = now + falta + INTERVALO_ALMOCO
        print(f"Considerando 1h30 de almoço ainda pela frente, saindo às {saida.strftime('%H:%M')} o saldo zera.")


if __name__ == "__main__":
    main()
