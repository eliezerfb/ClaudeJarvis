"""
Lista time entries do Toggl Track em um periodo.

Uso:
    python toggl_list.py 2026-08-01 2026-08-12
    python toggl_list.py                          (padrao: ultimos 9 dias, conforme API)

Datas no formato YYYY-MM-DD (fuso do dia inteiro, 00:00:00 a 23:59:59 UTC).

Configuracao (.env, nao versionado):
    TOGGL_API_TOKEN=<token da pagina de perfil do Toggl>
"""

import sys
from urllib.parse import urlencode

from toggl_common import load_credentials, toggl_request

sys.stdout.reconfigure(encoding="utf-8")


def format_duration(seconds):
    if seconds < 0:
        return "em andamento"
    hours, remainder = divmod(int(seconds), 3600)
    minutes = remainder // 60
    return f"{hours}h{minutes:02d}m"


def list_entries(api_token, start_date=None, end_date=None):
    params = {}
    if start_date:
        params["start_date"] = f"{start_date}T00:00:00Z"
    if end_date:
        params["end_date"] = f"{end_date}T23:59:59Z"
    path = "/me/time_entries"
    if params:
        path = f"{path}?{urlencode(params)}"
    return toggl_request("GET", path, api_token) or []


def main():
    if len(sys.argv) not in (1, 3):
        print("Uso: python toggl_list.py [YYYY-MM-DD YYYY-MM-DD]")
        sys.exit(1)

    start_date = sys.argv[1] if len(sys.argv) == 3 else None
    end_date = sys.argv[2] if len(sys.argv) == 3 else None

    api_token, _, _ = load_credentials(__file__)
    entries = list_entries(api_token, start_date, end_date)

    if not entries:
        print("Nenhum time entry encontrado no periodo.")
        return

    entries.sort(key=lambda e: e.get("start") or "")

    total_seconds = 0
    for entry in entries:
        duration = entry.get("duration", 0)
        if duration >= 0:
            total_seconds += duration
        date = (entry.get("start") or "")[:10]
        print(f"{date}  {format_duration(duration):>12}  {entry.get('description') or '(sem descricao)'}")

    print(f"\nTotal: {format_duration(total_seconds)} ({len(entries)} entries)")


if __name__ == "__main__":
    main()
