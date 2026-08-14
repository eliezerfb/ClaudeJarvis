"""
Sincroniza horas do Toggl Track para a planilha "Controle de Horas 2026"
(Google Sheets), preenchendo as colunas de Periodo 1-4 (Inicio/Fim) de
cada dia. As colunas Total Diario / Saldo sao formulas ja existentes na
planilha e nao sao tocadas por este script.

Uso:
    python toggl_sheets_sync.py                          (auto: do dia seguinte
                                                            ao ultimo sincronizado até ontem)
    python toggl_sheets_sync.py 2026-08-05 2026-08-12    (intervalo explicito)
    python toggl_sheets_sync.py 2026-08-05 2026-08-12 --dry-run

Sem argumentos, o script le a planilha pra achar a ultima data preenchida
(aba do mes atual, ou meses anteriores se o mes atual ainda estiver vazio)
e sincroniza automaticamente dali +1 dia até ontem.

Hoje NUNCA e sincronizado (nem no modo auto, nem em intervalo explicito - a
data final e sempre limitada a ontem): o dia em andamento no Toggl pode ter
timer aberto ou periodo incompleto, e sincronizar um dia parcial geraria
Total Diario errado na planilha.

Dias sem nenhum time entry no Toggl sao ignorados (nao cria linha em
branco na planilha - mesma convencao de dias nao trabalhados/fim de
semana que ja existe nela).

Deteccao de periodo: entries do dia sao ordenadas por horario e
agrupadas; um intervalo sem atividade maior que --gap-minutes (default
20min) separa um Periodo do proximo. Se houver mais grupos que colunas
de Periodo disponiveis (4), o excesso e' mesclado no ultimo periodo.

Virada de mes: quando a aba do mes novo ainda nao tem nenhuma linha de dia
preenchida, o script copia a ultima linha de dia da aba do mes anterior
(formulas e formatacao) para a primeira linha da aba nova, e copia o valor
de Saldo dessa ultima linha para "Saldo Anterior" (K3) da aba nova. E' um
valor estatico (nao uma formula entre abas), igual ao padrao que ja existia
na planilha antes deste script.

Configuracao (.env, nao versionado, ver .env.example):
    TOGGL_API_TOKEN=<token da pagina de perfil do Toggl>
    TOGGL_WORKSPACE_ID=<id do workspace>
    GOOGLE_SHEETS_SPREADSHEET_ID=<id da planilha, da URL /d/<id>/edit>
    GOOGLE_SERVICE_ACCOUNT_FILE=<path para o JSON da service account>

Dependencias externas (unico script deste repo que precisa; os demais
sao stdlib puro):
    pip install google-api-python-client google-auth
"""

import sys
from datetime import datetime, timedelta, timezone

from google.oauth2 import service_account
from googleapiclient.discovery import build

from toggl_common import load_credentials, load_google_config
from toggl_list import list_entries

sys.stdout.reconfigure(encoding="utf-8")

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
TZ_OFFSET = timedelta(hours=-3)  # America/Sao_Paulo, sem horario de verao desde 2019

MONTH_TABS = {
    1: "Jan", 2: "Fev", 3: "Mar", 4: "Abr", 5: "Mai", 6: "Jun",
    7: "Jul", 8: "Ago", 9: "Sep", 10: "Out", 11: "Nov", 12: "Dez",
}

MAX_PERIODS = 4
DATA_FIRST_ROW = 4  # linha 1=cabecalho, 2=sub-cabecalho, 3=Saldo Anterior, 4=primeiro dia
DATA_LAST_ROW = 200  # limite de leitura por aba (bem acima de 31 dias)


def parse_iso(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def compute_periods(entries, gap_minutes=20, max_periods=MAX_PERIODS):
    now = datetime.now(timezone.utc)
    intervals = []
    for entry in entries:
        start = parse_iso(entry["start"])
        duration = entry.get("duration", 0)
        if duration is not None and duration < 0:
            stop = now
        elif entry.get("stop"):
            stop = parse_iso(entry["stop"])
        else:
            stop = start + timedelta(seconds=duration or 0)
        if stop > start:
            intervals.append((start, stop))

    intervals.sort(key=lambda i: i[0])

    merged = []
    gap = timedelta(minutes=gap_minutes)
    for start, stop in intervals:
        if merged and (start - merged[-1][1]) <= gap:
            merged[-1] = (merged[-1][0], max(merged[-1][1], stop))
        else:
            merged.append((start, stop))

    if len(merged) > max_periods:
        head = merged[: max_periods - 1]
        tail = merged[max_periods - 1 :]
        tail_start = tail[0][0]
        tail_stop = max(s for _, s in tail)
        merged = head + [(tail_start, tail_stop)]

    return merged


def to_local_hhmm(dt_utc):
    local = dt_utc + TZ_OFFSET
    return f"{local.hour}:{local.minute:02d}"


def periods_to_row_values(periods):
    """8 valores (B..I): Inicio1,Fim1,Inicio2,Fim2,Inicio3,Fim3,Inicio4,Fim4."""
    values = []
    for i in range(MAX_PERIODS):
        if i < len(periods):
            start, stop = periods[i]
            values.extend([to_local_hhmm(start), to_local_hhmm(stop)])
        else:
            values.extend(["", ""])
    return values


def build_sheets_service(service_account_file):
    creds = service_account.Credentials.from_service_account_file(service_account_file, scopes=SCOPES)
    return build("sheets", "v4", credentials=creds)


def find_date_row(service, spreadsheet_id, tab, date_str_ddmmyyyy):
    range_ = f"'{tab}'!A{DATA_FIRST_ROW}:A{DATA_LAST_ROW}"
    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=range_, valueRenderOption="FORMATTED_VALUE"
    ).execute()
    rows = result.get("values", [])
    last_filled_row = DATA_FIRST_ROW - 1
    for offset, row in enumerate(rows):
        row_number = DATA_FIRST_ROW + offset
        cell = (row[0] if row else "").strip()
        if not cell:
            continue
        last_filled_row = row_number
        if cell == date_str_ddmmyyyy:
            return row_number, last_filled_row
    return None, last_filled_row


def append_new_row(service, spreadsheet_id, source_sheet_id, dest_sheet_id, source_row, target_row):
    body = {
        "requests": [
            {
                "copyPaste": {
                    "source": {
                        "sheetId": source_sheet_id,
                        "startRowIndex": source_row - 1,
                        "endRowIndex": source_row,
                        "startColumnIndex": 0,
                        "endColumnIndex": 11,
                    },
                    "destination": {
                        "sheetId": dest_sheet_id,
                        "startRowIndex": target_row - 1,
                        "endRowIndex": target_row,
                        "startColumnIndex": 0,
                        "endColumnIndex": 11,
                    },
                    "pasteType": "PASTE_NORMAL",
                }
            }
        ]
    }
    service.spreadsheets().batchUpdate(spreadsheetId=spreadsheet_id, body=body).execute()


def get_last_filled_row(service, spreadsheet_id, tab):
    range_ = f"'{tab}'!A{DATA_FIRST_ROW}:A{DATA_LAST_ROW}"
    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=range_, valueRenderOption="FORMATTED_VALUE"
    ).execute()
    rows = result.get("values", [])
    last_row = None
    for offset, row in enumerate(rows):
        cell = (row[0] if row else "").strip()
        if cell:
            last_row = DATA_FIRST_ROW + offset
    return last_row


def get_last_entry_date(service, spreadsheet_id, tab):
    last_row = get_last_filled_row(service, spreadsheet_id, tab)
    if last_row is None:
        return None
    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=f"'{tab}'!A{last_row}", valueRenderOption="FORMATTED_VALUE"
    ).execute()
    date_str = result.get("values", [[""]])[0][0].strip()
    return datetime.strptime(date_str, "%d/%m/%Y").date()


def get_cell_value(service, spreadsheet_id, tab, row, col):
    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=f"'{tab}'!{col}{row}", valueRenderOption="UNFORMATTED_VALUE"
    ).execute()
    values = result.get("values")
    return values[0][0] if values and values[0] else 0


def previous_month_tab(month):
    return MONTH_TABS[12 if month == 1 else month - 1]


def find_last_synced_date(service, spreadsheet_id, today, lookback_months=6):
    year, month = today.year, today.month
    for _ in range(lookback_months):
        tab = MONTH_TABS[month]
        last_date = get_last_entry_date(service, spreadsheet_id, tab)
        if last_date:
            return last_date
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return None


def get_sheet_id(service, spreadsheet_id, tab):
    meta = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
    for sheet in meta.get("sheets", []):
        if sheet["properties"]["title"] == tab:
            return sheet["properties"]["sheetId"]
    raise SystemExit(f"Aba '{tab}' nao encontrada na planilha.")


def write_row(service, spreadsheet_id, tab, row_number, date_str, period_values, write_date):
    if write_date:
        service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range=f"'{tab}'!A{row_number}",
            valueInputOption="USER_ENTERED",
            body={"values": [[date_str]]},
        ).execute()
    service.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range=f"'{tab}'!B{row_number}:I{row_number}",
        valueInputOption="USER_ENTERED",
        body={"values": [period_values]},
    ).execute()


def daterange(start_date, end_date):
    current = start_date
    while current <= end_date:
        yield current
        current += timedelta(days=1)


def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry_run = "--dry-run" in sys.argv[1:]

    if len(args) not in (0, 2):
        print("Uso: python toggl_sheets_sync.py [YYYY-MM-DD YYYY-MM-DD] [--dry-run]")
        sys.exit(1)

    api_token, _, _ = load_credentials(__file__)
    spreadsheet_id, service_account_file = load_google_config(__file__)
    service = build_sheets_service(service_account_file)

    today = (datetime.now(timezone.utc) + TZ_OFFSET).date()
    yesterday = today - timedelta(days=1)  # hoje nunca e sincronizado (dia em andamento no Toggl)

    if len(args) == 2:
        start_date = datetime.strptime(args[0], "%Y-%m-%d").date()
        end_date = datetime.strptime(args[1], "%Y-%m-%d").date()
        if end_date > yesterday:
            print(
                f"Data final ajustada de {end_date.strftime('%d/%m/%Y')} para "
                f"{yesterday.strftime('%d/%m/%Y')} (hoje nunca e sincronizado)."
            )
            end_date = yesterday
        if start_date > end_date:
            print("Intervalo vazio depois do ajuste (hoje nao e sincronizado). Nada a fazer.")
            return
    else:
        last_synced = find_last_synced_date(service, spreadsheet_id, yesterday)
        if last_synced is None:
            print(
                "Nao foi possivel detectar a ultima data sincronizada (nenhuma aba dos "
                "ultimos meses tem linha de dia preenchida). Rode com datas explicitas."
            )
            return
        start_date = last_synced + timedelta(days=1)
        end_date = yesterday
        if start_date > end_date:
            print(f"Ja sincronizado até {last_synced.strftime('%d/%m/%Y')}. Nada a fazer.")
            return
        print(
            f"Auto: ultimo dia sincronizado {last_synced.strftime('%d/%m/%Y')}, "
            f"sincronizando até ontem ({yesterday.strftime('%d/%m/%Y')})."
        )

    sheet_id_cache = {}
    last_row_cache = {}

    for day in daterange(start_date, end_date):
        date_iso = day.strftime("%Y-%m-%d")
        entries = list_entries(api_token, date_iso, date_iso)
        entries = [e for e in entries if (e.get("duration") or 0) != 0]
        if not entries:
            print(f"{date_iso}  sem time entries, ignorado")
            continue

        periods = compute_periods(entries)
        period_values = periods_to_row_values(periods)
        tab = MONTH_TABS[day.month]
        date_str = day.strftime("%d/%m/%Y")

        if dry_run:
            pretty = ", ".join(f"{s}-{e}" for s, e in zip(period_values[0::2], period_values[1::2]) if s)
            print(f"{date_iso}  aba={tab}  periodos: {pretty}  [dry-run, nada escrito]")
            continue

        if tab not in sheet_id_cache:
            sheet_id_cache[tab] = get_sheet_id(service, spreadsheet_id, tab)

        row_number, last_filled_row = find_date_row(service, spreadsheet_id, tab, date_str)
        last_filled_row = max(last_filled_row, last_row_cache.get(tab, DATA_FIRST_ROW - 1))

        if row_number:
            write_row(service, spreadsheet_id, tab, row_number, date_str, period_values, write_date=False)
            print(f"{date_iso}  aba={tab}  linha {row_number} atualizada")
            last_row_cache[tab] = max(last_filled_row, row_number)
        else:
            if last_filled_row < DATA_FIRST_ROW:
                prev_tab = previous_month_tab(day.month)
                prev_last_row = get_last_filled_row(service, spreadsheet_id, prev_tab)
                if prev_last_row is None:
                    raise SystemExit(
                        f"Aba '{tab}' esta vazia e a aba anterior '{prev_tab}' tambem esta vazia. "
                        "Crie a primeira linha de uma das duas manualmente antes de rodar o sync."
                    )
                if prev_tab not in sheet_id_cache:
                    sheet_id_cache[prev_tab] = get_sheet_id(service, spreadsheet_id, prev_tab)
                saldo_anterior = get_cell_value(service, spreadsheet_id, prev_tab, prev_last_row, "K")
                append_new_row(
                    service, spreadsheet_id, sheet_id_cache[prev_tab], sheet_id_cache[tab],
                    prev_last_row, DATA_FIRST_ROW,
                )
                service.spreadsheets().values().update(
                    spreadsheetId=spreadsheet_id,
                    range=f"'{tab}'!K3",
                    valueInputOption="USER_ENTERED",
                    body={"values": [[saldo_anterior]]},
                ).execute()
                print(f"Virada de mes: Saldo de '{prev_tab}' (linha {prev_last_row}) copiado para '{tab}'!K3.")
                target_row = DATA_FIRST_ROW
            else:
                target_row = last_filled_row + 1
                append_new_row(service, spreadsheet_id, sheet_id_cache[tab], sheet_id_cache[tab], last_filled_row, target_row)
            write_row(service, spreadsheet_id, tab, target_row, date_str, period_values, write_date=True)
            print(f"{date_iso}  aba={tab}  linha {target_row} criada")
            last_row_cache[tab] = target_row


if __name__ == "__main__":
    main()
