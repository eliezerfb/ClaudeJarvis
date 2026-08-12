"""
Converte o CSV exportado por toggl_export_csv.py (formato padrao da
Reports API v3) para o formato de worklog usado em importacao no Jira:
Ticket No,Start Date,Timespent,Comment

Uso:
    python toggl_worklog_csv.py
    python toggl_worklog_csv.py entrada.csv saida.csv   (paths customizados)

Sem argumentos, le de reports/TogglTrack_Report_Detailed_report.csv
e grava (sobrescrevendo, se existir) em reports/worklog_jira.csv

Regras de conversao:
    - Ticket No: extraido do inicio da Description (padrao "XXXX-123").
      Entradas sem ticket no inicio da descricao (ex. "Reuniao") sao
      descartadas - nao ha o que lancar no Jira.
    - Start Date: "Start date" + "Start time" da entrada original.
    - Timespent: horas e minutos da Duration, arredondado para baixo
      (segundos descartados), no formato "Xh Ym".
    - Comment: "Logs H:MM:SS" com a duracao original completa.
"""

import csv
import os
import re
import sys

TICKET_RE = re.compile(r"^([A-Z][A-Z0-9]*-\d+)")

REPORTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
DEFAULT_INPUT = os.path.join(REPORTS_DIR, "TogglTrack_Report_Detailed_report.csv")
DEFAULT_OUTPUT = os.path.join(REPORTS_DIR, "worklog_jira.csv")


def parse_duration(duration_str):
    hours, minutes, seconds = duration_str.split(":")
    return int(hours), int(minutes), int(seconds)


def convert(input_path, output_path):
    with open(input_path, newline="", encoding="utf-8-sig") as f_in:
        reader = csv.DictReader(f_in)
        rows = []
        for row in reader:
            description = (row.get("Description") or "").strip()
            match = TICKET_RE.match(description)
            if not match:
                continue

            hours, minutes, seconds = parse_duration(row["Duration"])
            rows.append(
                [
                    match.group(1),
                    f'{row["Start date"]} {row["Start time"]}',
                    f"{hours}h {minutes}m",
                    f"Logs {hours}:{minutes:02d}:{seconds:02d}",
                ]
            )

    if os.path.exists(output_path):
        os.remove(output_path)
    with open(output_path, "w", newline="", encoding="utf-8") as f_out:
        writer = csv.writer(f_out)
        writer.writerow(["Ticket No", "Start Date", "Timespent", "Comment"])
        writer.writerows(rows)

    return len(rows)


def main():
    if len(sys.argv) == 1:
        input_path, output_path = DEFAULT_INPUT, DEFAULT_OUTPUT
    elif len(sys.argv) == 3:
        input_path, output_path = sys.argv[1], sys.argv[2]
    else:
        print("Uso: python toggl_worklog_csv.py [entrada.csv saida.csv]")
        sys.exit(1)

    total = convert(input_path, output_path)
    print(f"Convertido: {output_path} ({total} entries com ticket)")


if __name__ == "__main__":
    main()
