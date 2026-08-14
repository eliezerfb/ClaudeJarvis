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

## Sincronizar com planilha de horas (Google Sheets)

`toggl_sheets_sync.py` preenche a planilha "Controle de Horas 2026" com os horários
de início/fim detectados no Toggl (colunas Período 1-4 de cada aba de mês). É o
único script deste repo com dependência externa. Use um ambiente virtual isolado
(`requirements.txt` já tem as duas libs necessárias):

```
python -m venv .venv
.venv\Scripts\activate          # Windows (cmd/PowerShell)
pip install -r requirements.txt
```

`.venv/` não é versionado (ver `.gitignore`). Com o venv ativado, `python toggl_sheets_sync.py ...` usa essas libs automaticamente.

### Setup (uma vez)

1. Crie um projeto em https://console.cloud.google.com/projectcreate
2. Ative a Sheets API: https://console.cloud.google.com/apis/library/sheets.googleapis.com (com o projeto certo selecionado)
3. APIs & Services → Credentials → Create Credentials → Service Account → dê um nome (ex. `toggl-sync`) → Create and continue → Done
4. Abra a service account criada → aba "Keys" → Add Key → Create new key → JSON → baixa o arquivo
5. Salve o arquivo como `credentials.json` neste diretório (não versionado, já no `.gitignore`)
6. Abra o JSON e copie o `client_email` (algo como `toggl-sync@SEU_PROJETO.iam.gserviceaccount.com`)
7. Na planilha "Controle de Horas 2026" → Compartilhar → cole esse e-mail → permissão **Editor**
8. Preencha no `.env`:
   ```
   GOOGLE_SHEETS_SPREADSHEET_ID=<id da planilha, da URL .../d/ID/edit>
   GOOGLE_SERVICE_ACCOUNT_FILE=credentials.json
   ```

### Uso

```
python toggl_sheets_sync.py                                 # auto: detecta o ultimo dia
                                                              # sincronizado e preenche até ontem
python toggl_sheets_sync.py 2026-08-05 2026-08-12            # intervalo explicito
python toggl_sheets_sync.py 2026-08-05 2026-08-12 --dry-run  # so mostra o que faria
```

Sem argumentos, o script lê a planilha, acha a última data com linha preenchida
(aba do mês atual ou meses anteriores, se o mês atual ainda estiver vazio) e
sincroniza automaticamente do dia seguinte até **ontem** — não precisa lembrar de
rodar todo dia, só de vez em quando.

**Hoje nunca é sincronizado** (nem no modo auto, nem passando datas explícitas —
a data final é sempre limitada a ontem): o dia em andamento no Toggl pode ter
timer aberto ou período incompleto, e sincronizar um dia parcial geraria Total
Diário errado na planilha.

Dias sem time entry no Toggl são ignorados (não cria linha em branco — mesma
convenção de dias não trabalhados já usada na planilha). A aba de mês é escolhida
pela data (`Jan`...`Dez`, note-se `Sep` em vez de `Set`). Total Diário e Saldo são
fórmulas já existentes na planilha e não são sobrescritas.

**Virada de mês:** quando a aba do mês novo ainda não tem nenhuma linha de dia
preenchida, o script copia a última linha de dia do mês anterior (fórmulas e
formatação) para a primeira linha do mês novo, e copia o valor de Saldo dessa
linha para "Saldo Anterior" (K3) do mês novo — automático, sem precisar digitar
nada à mão. Só falha se as duas abas (mês novo e mês anterior) estiverem vazias.

## Quanto falta trabalhar hoje

`toggl_ate_que_horas.py` lê o último Saldo (banco de horas) da planilha, soma o
que já foi trabalhado hoje no Toggl e calcula o horário de saída necessário pra
zerar o saldo ao final do dia:

```
python toggl_ate_que_horas.py
```

Saída, exemplo:

```
Saldo atual ('Ago', linha 10): -0:02
Jornada diaria: 8:30
Trabalhado hoje até agora: 8:11
Falta trabalhar: 0:21
Sem novas pausas a partir de agora, saindo às 17:20 o saldo zera.
```

Se a meta do dia já foi atingida, informa isso em vez de um horário (e quanto de
banco positivo sobra). Mesma configuração/venv do `toggl_sheets_sync.py`.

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
- `toggl_sheets_sync.py` — sincroniza Toggl para a planilha "Controle de Horas 2026" (Google Sheets)
- `toggl_ate_que_horas.py` — calcula o horário de saída pra zerar o saldo de horas do dia
- `tracking_enabled.flag` — chave `true`/`false` lida por outro script para ativar/desativar o tracking
