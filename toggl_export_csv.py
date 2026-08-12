"""
Exporta um relatorio detalhado do Toggl Track em CSV (Reports API v3),
no mesmo formato do export manual do site.

Uso:
    python toggl_export_csv.py 2026-08-10 2026-08-16

Datas no formato YYYY-MM-DD. Gera sempre o mesmo arquivo (sobrescreve o
anterior, se existir):
    reports/TogglTrack_Report_Detailed_report.csv

Configuracao (.env, nao versionado):
    TOGGL_API_TOKEN=<token da pagina de perfil do Toggl>
    TOGGL_WORKSPACE_ID=<id do workspace>
"""

import os
import sys

from toggl_common import REPORTS_API_BASE, load_credentials, toggl_request_raw

REPORTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
OUTPUT_FILENAME = "TogglTrack_Report_Detailed_report.csv"


def export_csv(api_token, workspace_id, start_date, end_date):
    path = f"/workspace/{workspace_id}/search/time_entries.csv"
    payload = {
        "start_date": start_date,
        "end_date": end_date,
        "order_by": "date",
        "order_dir": "ASC",
    }
    return toggl_request_raw("POST", path, api_token, payload, base_url=REPORTS_API_BASE)


def main():
    if len(sys.argv) != 3:
        print("Uso: python toggl_export_csv.py YYYY-MM-DD YYYY-MM-DD")
        sys.exit(1)

    start_date, end_date = sys.argv[1], sys.argv[2]
    api_token, workspace_id, _ = load_credentials(__file__)

    csv_bytes = export_csv(api_token, workspace_id, start_date, end_date)

    os.makedirs(REPORTS_DIR, exist_ok=True)
    output_path = os.path.join(REPORTS_DIR, OUTPUT_FILENAME)
    if os.path.exists(output_path):
        os.remove(output_path)
    with open(output_path, "wb") as f:
        f.write(csv_bytes)

    print(f"Relatorio salvo em: {output_path}")


if __name__ == "__main__":
    main()
