# /daily-brief — Resumo do dia anterior por card via Toggl + Jira

Cruza time entries do Toggl Track de ontem com os cards Jira trackeados e com a
atividade local do intervalo (commits, alterações pendentes e docs SDD nos repos
`C:\Workspace\Small\small-commerce` e `D:\Workspace_alternativo\small-commerce`),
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
- **Se a lista ficar vazia** (só havia entries sem ticket) **e** a Etapa 4b
  também não encontrar nenhum card com atividade local no intervalo: informe o
  dev e encerre.

> **Intervalo de referência (`INTERVALO`)** das Etapas 4 e 4b = o intervalo que
> efetivamente teve entries na Etapa 2 (já considerando fallback e a regra de
> segunda-feira: sexta+sábado+domingo). Toda evidência local (commits, arquivos,
> docs) deve cair **dentro** desse intervalo — nada de hoje, nada de antes.

### Etapa 4 — Coletar contexto de cada card no Jira

Para **cada card único** da Etapa 3 (e os cards extras descobertos na Etapa 4b),
use `getJiraIssue` para obter:

- Título, descrição, status atual
- Comentários (histórico completo)

### Etapa 4b — Coletar atividade local (git + docs SDD) no intervalo

Somente leitura: nunca rodar `git fetch`, `checkout`, `stash`, `commit` ou
qualquer comando que altere o repositório.

**1. Repositórios a verificar.** Via Bash, teste cada um e use apenas os que existirem:

```bash
for r in /c/Workspace/Small/small-commerce /d/Workspace_alternativo/small-commerce; do
  [ -d "$r/.git" ] && echo "$r"
done
```

Se nenhum existir, registre "Nenhum repositório local encontrado" e pule para a Etapa 5
(o brief segue só com Jira).

**2. Commits do dev no intervalo** (para cada repo existente):

```bash
AUTHOR=$(git -C "$r" config user.email)
git -C "$r" log --all --author="$AUTHOR" --since="<start_date - 7 dias>" \
  --date=short --format='%H|%ad|%s'
```

- Filtre as linhas cuja **data de autoria** (`%ad`) esteja dentro de `INTERVALO`
  (o `--since` amplo + filtro por `%ad` evita perder commits rebaseados/amendados
  depois, cuja data de commit muda mas a de autoria não).
- **Dedupe por hash** entre os dois repos (podem ser clones do mesmo remoto).
- Extraia o card de cada commit com o padrão `#?([A-Z][A-Z0-9]*-\d+)` na mensagem.
- Para cada commit mantido, rode `git -C "$r" show --stat --format='' <hash>` para
  saber quais arquivos mudaram.
- Cards encontrados aqui que **não** vieram do Toggl entram na lista como cards
  extras (buscar no Jira na Etapa 4) e são marcados "(sem apontamento no Toggl)".

**3. Alterações não commitadas no intervalo** (para cada repo existente):

- `git -C "$r" branch --show-current` — extraia o card do nome da branch
  (ex.: `SMAL-2011_Cancelamento` → `SMAL-2011`). Se não houver card no nome, pule.
- Liste arquivos pendentes: `git -C "$r" status --porcelain` (modificados + untracked).
- Para cada arquivo, verifique a data de modificação (`stat -c %y "<arquivo>"`) e
  mantenha **somente** os modificados dentro de `INTERVALO`. Arquivos alterados hoje
  ou antes do intervalo são ignorados.
- Para os mantidos: `git -C "$r" diff --stat HEAD -- <arquivos>` (untracked: só o nome).
- Associe ao card da branch.

**4. Docs SDD do card** (para cada card da lista, em cada repo existente):

- Localize com Glob `*/docs/specs/<CARD>-*/**/*.md` na raiz do repo (ignorar
  `Cemetery/`, `Projeto-Ajusta-*`).
- Considere apenas docs que tiveram mudança dentro de `INTERVALO`: os que aparecem nos
  commits do passo 2 **ou** cuja data de modificação local está no intervalo.
- Para `todo.md` alterado no intervalo, descubra **o que foi concluído no intervalo**
  (não o estado acumulado):
  - commits do passo 2: `git -C "$r" diff <primeiro_hash>^ <ultimo_hash> -- <todo.md>`
  - pendente não commitado (se mtime no intervalo): `git -C "$r" diff HEAD -- <todo.md>`
  - Linhas que viraram `[x]` = tarefas concluídas; `[ ]` restantes = próximos passos.
- Para os demais docs alterados no intervalo (requirements, design, architecture,
  qa-report, security-report, changelog, ADR), leia só o necessário para dizer
  **que fase do SDD avançou** (ex.: "requirements gerado", "qa-report aprovado").

Todo resultado desta etapa é agrupado por card e usado apenas como insumo da Etapa 5.

### Etapa 5 — Gerar resumo por card

Para cada card, gere **no máximo um parágrafo** descrevendo o que foi feito
**no intervalo**, combinando:

- descrição e comentários do Jira (Etapa 4) — contexto e estado do card;
- commits do intervalo (Etapa 4b.2) — o que foi efetivamente entregue;
- alterações não commitadas do intervalo (Etapa 4b.3) — trabalho em andamento;
- avanço do SDD (Etapa 4b.4) — tarefas do todo.md concluídas, fase atual e próximos
  itens pendentes.

Priorize a evidência local (commits/diffs/docs) para dizer **o que foi feito** e use
o Jira para contexto. Não descreva como feito no intervalo nada que só tenha evidência
fora dele. Sem bullet points, sem repetir o título do card no corpo do parágrafo,
sem listar hashes nem nomes de arquivo um a um (cite módulos/units quando ajudar).

### Etapa 6 — Exibir resultado

Apresente o resumo consolidado:

```text
## Daily Brief — [data(s) do intervalo com entries]

### [CARD-ID] — [título do card]
[parágrafo de resumo]

### [CARD-ID-2] — [título do card 2] (sem apontamento no Toggl)
[parágrafo de resumo]

_Fontes locais: [repos verificados] · [N] commits · [M] arquivos pendentes no intervalo_
```

A linha "Fontes locais" aparece uma vez, no fim do brief. Se nenhum repo existir,
escreva `_Fontes locais: nenhum repositório encontrado — resumo só com Jira_`.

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
- Git é somente leitura (sem fetch/checkout/stash/commit). Só `log`, `show`, `diff`,
  `status`, `branch --show-current`, `config user.email`.
- Evidência local fora de `INTERVALO` (commits de hoje, arquivos modificados hoje) nunca
  entra no resumo.
- Não ler `.env` nem `uconstantes_chaves_privadas.pas`, mesmo que apareçam no diff.
