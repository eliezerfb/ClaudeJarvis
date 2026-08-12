# /sincronizar-horas-jira — Sincronizar horas do Toggl com worklog do Jira

Gera o CSV de horas do Toggl (via `C:\Workspace\ClaudeJarvis\toggl_export_csv.py` +
`toggl_worklog_csv.py`) e lança cada entry como worklog real no Jira via
`addWorklogToJiraIssue`, usando um arquivo de controle para nunca sincronizar
o mesmo dia duas vezes.

**Uso:**
- `/sincronizar-horas-jira` — sem argumentos, sincroniza do dia seguinte ao
  último dia registrado no controle até ontem.
- `/sincronizar-horas-jira 2026-08-10 2026-08-12` — sincroniza um intervalo
  específico (ainda respeita o controle — dias já sincronizados são pulados).
- `/sincronizar-horas-jira 2026-08-10 2026-08-12 --force` — mesmo intervalo,
  mas ignora o controle e ressincroniza os dias mesmo se já estiverem
  marcados (cria worklogs novos, não atualiza os antigos — usar só pra
  corrigir um dia que sincronizou errado, e apagar o worklog duplicado
  manualmente no Jira depois).

## Pré-requisitos

1. `C:\Workspace\ClaudeJarvis\.env` configurado (`TOGGL_API_TOKEN`, `TOGGL_WORKSPACE_ID`).
2. MCP Atlassian autenticado (cloudId disponível — usar `zucchettibr.atlassian.net`).

## Arquivo de controle

`C:\Workspace\ClaudeJarvis\toggl_sync_control.json` (fora do repo — path fixo, não
versionado). Formato:

```json
{
  "synced_dates": ["2026-08-03", "2026-08-04", "2026-08-05"]
}
```

Se o arquivo não existir, tratar como `{"synced_dates": []}` — criar o
arquivo (e o diretório `C:\Workspace\ClaudeJarvis`, se necessário) na primeira
gravação.

## Passo 1 — Determinar o intervalo de datas

- **Se o dev passou duas datas** no comando: usar esse intervalo
  (`YYYY-MM-DD` a `YYYY-MM-DD`).
- **Se não passou nenhuma:** ler `synced_dates` do controle.
  - Lista vazia (primeira execução) → perguntar ao dev a data de início
    (`AskUserQuestion`), fim = ontem.
  - Lista não vazia → início = dia seguinte à data mais recente do
    controle, fim = ontem. Se início > fim (nada pendente), informar
    "Já sincronizado até ontem." e encerrar.

## Passo 2 — Filtrar dias já sincronizados

Monte a lista de dias do intervalo (um por um, formato `YYYY-MM-DD`).
Remova da lista qualquer dia já presente em `synced_dates` — **exceto** se
o dev passou `--force`, caso em que nenhum dia é removido nesta etapa.

Se a lista ficar vazia: informar "Todos os dias do intervalo já foram
sincronizados." e encerrar.

## Passo 3 — Gerar e coletar as entries de cada dia

Para cada dia restante da lista (nesta ordem, um dia por vez):

```
python C:\Workspace\ClaudeJarvis\toggl_export_csv.py <dia> <dia>
python C:\Workspace\ClaudeJarvis\toggl_worklog_csv.py
```

Ler `C:\Workspace\ClaudeJarvis\reports\worklog_jira.csv` gerado (colunas `Ticket No`,
`Start Date`, `Timespent`, `Comment`). Guardar as linhas junto com o dia de
origem — inclusive se o CSV ficar **vazio** (sem entries com ticket nesse
dia: dia ainda conta como "processado", só não vai gerar nenhum worklog).

## Passo 4 — Confirmar antes de lançar

Apresentar ao dev uma tabela consolidada de **todas** as entries de
**todos** os dias coletados no Passo 3 (ticket, data/hora início, tempo).
Se algum dia não teve entries, listar como "sem entries com ticket".

Confirmar com `AskUserQuestion`: "Lançar N worklogs reais no Jira (dias:
<lista>)?" — opções "Sim, lança" / "Cancelar". Se cancelar, **não** grava
nada no controle (nenhum dia foi processado de verdade) e encerra.

## Passo 5 — Lançar os worklogs

Para cada entry, na ordem em que aparece no CSV, chamar
`addWorklogToJiraIssue`:

- `cloudId`: `zucchettibr.atlassian.net`
- `issueIdOrKey`: `Ticket No` da linha
- `started`: `<Start Date> da linha` formatado como
  `YYYY-MM-DDTHH:MM:SS.000-0300` (fuso fixo America/Sao_Paulo)
- `timeSpent`: `Timespent` da linha (ex.: `3h 9m`)
- `commentBody`: `Comment` da linha (ex.: `Logs 3:09:50`)
- `contentFormat`: `markdown`

Se uma chamada falhar, **não** marcar o dia correspondente como
sincronizado no Passo 6 — reportar o erro e continuar com as demais
entries/dias que não dependem dela.

## Passo 6 — Atualizar o controle

Para cada dia que teve **todas** as suas entries lançadas com sucesso (ou
que não tinha nenhuma entry pra lançar), adicionar a data a `synced_dates`
em `C:\Workspace\ClaudeJarvis\toggl_sync_control.json` e salvar o arquivo (criar
diretório/arquivo se ainda não existirem). Dias com alguma falha no Passo 5
**não** entram no controle — ficam pendentes pra próxima execução.

## Passo 7 — Resumo final

Reportar ao dev:

```
Sincronizado: <lista de dias com sucesso> — N worklogs lançados, TOTAL de horas.
Pendente (falha): <lista de dias com erro, se houver> — motivo.
```

## Restrições

- Nunca lança worklog sem a confirmação explícita do Passo 4.
- Nunca remove ou edita entradas existentes em `synced_dates` — só adiciona.
- `--force` cria worklogs novos, nunca atualiza/substitui os já lançados
  (a API do Jira não faz upsert por data — duplicata precisa ser apagada
  manualmente no Jira se for o caso).
