# Toggl Track — scripts de timer

Scripts utilitários para iniciar/parar timer no [Toggl Track](https://track.toggl.com/) via API v9, sem dependências externas (só Python stdlib).

## Setup

1. Gere um token em `track.toggl.com/profile` → seção "API Token".
2. Copie `.env.example` para `.env` neste mesmo diretório e preencha:

```
TOGGL_API_TOKEN=seu_token
TOGGL_WORKSPACE_ID=id_do_workspace
TOGGL_PROJECT_ID=id_do_projeto
```

`TOGGL_PROJECT_ID` é opcional — se definido, todo timer criado por `toggl_start.py` é vinculado a esse projeto. Pra achar o id de um projeto: `GET /workspaces/{workspace_id}/projects` na API.

`.env` não é versionado (ver `.gitignore` na raiz do repo). Nunca commitar o token.

## Uso

Iniciar timer:

```
python toggl_start.py "SMAL-1947 29042 - Opcao Pedido e Item pedido sempre visivel"
```

Parar o timer ativo:

```
python toggl_stop.py
```

Listar time entries de um período:

```
python toggl_list.py 2026-08-01 2026-08-12
python toggl_list.py                          # sem args: últimos 9 dias (padrão da API)
```

Datas no formato `YYYY-MM-DD`. Mostra data, duração e descrição de cada entry (ordenado por início), timer em andamento aparece como "em andamento", e soma o total no fim.

Exportar relatório detalhado em CSV (mesmo formato do export manual do site):

```
python toggl_export_csv.py 2026-08-10 2026-08-16
```

Gera `reports/TogglTrack_Report_Detailed_report.csv` (Reports API v3) — sempre o mesmo nome, sobrescrevendo o anterior a cada execução. Esse CSV contém dados pessoais (nome, email).

Converter esse CSV para o formato de worklog de importação no Jira (`Ticket No,Start Date,Timespent,Comment`):

```
python toggl_worklog_csv.py
```

Sem argumentos, lê `reports/TogglTrack_Report_Detailed_report.csv` e grava (sobrescrevendo) em `reports/worklog_jira.csv`. Aceita paths customizados como `python toggl_worklog_csv.py entrada.csv saida.csv`.

O diretório `reports/` inteiro não é versionado (ver `.gitignore`).

Regras da conversão:
- `Ticket No`: extraído do início da `Description` (padrão `XXXX-123`). Entradas sem ticket no começo da descrição (ex. "Reunião") são descartadas.
- `Start Date`: `Start date` + `Start time` da entrada original.
- `Timespent`: horas/minutos da `Duration`, arredondado para baixo (segundos descartados), formato `"Xh Ym"`.
- `Comment`: `"Logs H:MM:SS"` com a duração original completa.

## Chave de ativação

`tracking_enabled.flag` contém `true` ou `false` — é a chave que outro script/integração usa para decidir se deve trackear o tempo. Trocar pra `false` desativa o recurso sem precisar remover configuração ou credenciais.

## Limites da API (plano free)

- 30 requisições/hora por usuário, por workspace
- 30 requisições/hora por usuário em endpoints pessoais (`/me`)
- Excedeu o limite → HTTP 402 (tratado nos scripts com mensagem clara)

## Arquivos

- `toggl_common.py` — helpers compartilhados (leitura de `.env`, chamada HTTP autenticada)
- `toggl_start.py` — cria time entry em execução (`duration: -1`)
- `toggl_stop.py` — busca timer ativo (`GET /me/time_entries/current`) e para (`PATCH .../stop`)
- `toggl_list.py` — lista time entries em um período (`GET /me/time_entries?start_date=...&end_date=...`, limite de 1000 entries pela API)
- `toggl_export_csv.py` — exporta relatório detalhado em CSV via Reports API v3 (`POST /reports/api/v3/workspace/{id}/search/time_entries.csv`)
- `toggl_worklog_csv.py` — converte o CSV de `toggl_export_csv.py` para formato de worklog de importação no Jira
- `tracking_enabled.flag` — chave `true`/`false` lida por outro script para ativar/desativar o tracking
