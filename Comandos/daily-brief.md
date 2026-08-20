# /daily-brief — Resumo do dia anterior por card via Toggl + Jira

Cruza time entries do Toggl Track de ontem com os cards Jira trackeados,
gerando um resumo curto (1 parágrafo) do que foi feito em cada card.

**Uso:**
- `/daily-brief` — sem argumentos, usa o dia anterior à data atual real.
- `/daily-brief 2026-08-14` — uma data específica.
- `/daily-brief 2026-08-10 2026-08-12` — intervalo específico.

## Pré-requisitos

1. `C:\Workspace\ClaudeJarvis\.env` configurado (`TOGGL_API_TOKEN`, `TOGGL_WORKSPACE_ID`,
   `GOOGLE_SHEETS_SPREADSHEET_ID`, `GOOGLE_SERVICE_ACCOUNT_FILE`).
2. MCP Atlassian autenticado (cloudId disponível).
3. Ambiente virtual criado em `C:\Workspace\ClaudeJarvis\.venv` com as dependências
   de `requirements.txt` instaladas (`toggl_sheets_sync.py` usa `google-api-python-client`
   e `google-auth`, que não são stdlib).

## Instruções para o agente orquestrador

### Etapa 0 — Sincronizar planilha de horas

Antes de gerar o brief, ative o ambiente virtual e rode o sync do Toggl pra
planilha "Controle de Horas 2026" (via Bash, no diretório `C:\Workspace\ClaudeJarvis`):

```
.venv\Scripts\activate
python toggl_sheets_sync.py
```

Sem argumentos, o script detecta sozinho o último dia sincronizado e preenche
até ontem (nunca sincroniza hoje). Essa etapa é best-effort: se falhar (ex.:
credencial expirada, planilha sem acesso), registre o erro e siga para a
Etapa 1 normalmente — a sincronização da planilha não bloqueia o daily brief.

### Etapa 1 — Determinar intervalo de datas

- **Se o dev passou data(s) como argumento do comando:** use exatamente o que
  foi passado — uma data única vira `start_date = end_date = <data>`; duas
  datas viram o intervalo literal. Pule o restante desta etapa (sem cálculo
  de "ontem", sem regra de segunda-feira) e vá direto para a Etapa 2.
- **Sem argumento:** nunca confie em uma data de contexto/memória da sessão —
  ela pode estar desatualizada, especialmente em sessões longas ou que
  atravessam a virada do dia. Rode `date` via Bash (ou `Get-Date` via
  PowerShell) para obter a data real do sistema operacional **neste momento**,
  e calcule "ontem" a partir desse valor.
  - **Se hoje (real) for segunda-feira:** intervalo = última sexta-feira até domingo (3 dias corridos).
  - **Qualquer outro dia:** intervalo = ontem (1 dia).

### Etapa 2 — Buscar time entries (com fallback de até 3 dias)

Execute (via Bash) `python C:\Workspace\ClaudeJarvis\toggl_list.py <start_date> <end_date>` com o
intervalo da Etapa 1 (formato `YYYY-MM-DD`, mesma data em start/end quando é 1 dia só).

- **Se o dev passou data(s) explícita(s) na Etapa 1:** sem fallback — se não
  houver entries, informe "Nenhum time entry encontrado no período informado."
  e encerre. Não volte dias automaticamente sobre uma data pedida pelo dev.
- **Sem data explícita (intervalo calculado automaticamente):**
  - **Se retornar "Nenhum time entry encontrado no periodo":** volte um dia (subtraia 1
    dia de `start_date` e `end_date`) e tente novamente.
  - Repita o retrocesso no máximo **3 vezes** (não contando a tentativa inicial da Etapa 1).
- **Se mesmo após as 3 tentativas extras não houver entries:** informe o dev
  "Nenhum time entry encontrado nos últimos 4 dias verificados." e encerre o comando.

### Etapa 3 — Extrair cards únicos das descrições

Para cada linha retornada por `toggl_list.py`, extraia o card Jira do início da
descrição usando o padrão `^([A-Z][A-Z0-9]*-\d+)` (mesma regra usada em
`C:\Workspace\ClaudeJarvis\toggl_worklog_csv.py`).

- Descarte entries sem card no início da descrição (ex.: "Reunião", "Daily").
- Monte a lista de **cards únicos** (dedupe por ID) encontrados no intervalo
  que efetivamente teve resultado (Etapa 2).
- **Se a lista ficar vazia** (só havia entries sem ticket): informe o dev e encerre.

### Etapa 4 — Coletar contexto de cada card no Jira

Para **cada card único** da Etapa 3, use `getJiraIssue` para obter:

- Título, descrição, status atual
- Comentários (histórico completo)

### Etapa 5 — Gerar resumo por card

Para cada card, gere **no máximo um parágrafo** descrevendo o que foi feito,
com base nos comentários e na descrição do card (o que mudou, o que foi
implementado/corrigido, estado atual). Sem bullet points, sem repetir o
título do card no corpo do parágrafo.

### Etapa 6 — Exibir resultado

Apresente o resumo consolidado:

```text
## Daily Brief — [data(s) do intervalo com entries]

### [CARD-ID] — [título do card]
[parágrafo de resumo]

### [CARD-ID-2] — [título do card 2]
[parágrafo de resumo]
```

Não posta em Jira nem em nenhum outro sistema — apenas exibe na conversa.

### Etapa 7 — Horário de saída de hoje

Rode `python C:\Workspace\ClaudeJarvis\toggl_ate_que_horas.py` (mesmo venv da Etapa 0)
e mostre a saída logo abaixo do brief, tal como veio (sem reformatar). Best-effort:
se falhar, registre o erro e não invente horário — não bloqueia o restante do comando.

### Etapa 8 — Perguntar sobre sincronização de horas com Jira

Após exibir o brief e o horário de saída, pergunte ao dev se deseja sincronizar
as horas trackeadas com o worklog do Jira (skill `sincronizar-horas-jira`).

- **Se sim:** execute o comando `/sincronizar-horas-jira` (mesmo intervalo de
  datas usado nas Etapas 1/2 do brief).
- **Se não:** encerre o comando sem executar nada.

## Restrições

- Não modifica cards Jira (sem comentário, sem transição de status) — exceto
  pelo worklog lançado na Etapa 8, e somente se o dev confirmar.
- Não versiona nem salva o resumo em arquivo — output é só para a conversa.
- Fallback de datas é sequencial (dia a dia), nunca pula direto para o limite de 3 dias.
