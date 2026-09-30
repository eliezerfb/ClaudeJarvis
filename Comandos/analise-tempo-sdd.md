# /analise-tempo-sdd — SDD (com IA) vs. estimativa manual sênior

Busca cards Jira movidos para **Teste** por mim nos últimos dias (considerando
a data da **primeira vez** que cada card foi movido pra Teste) e pega o tempo
já **registrado no próprio card**.

- Card **com** o label `IA` (marca resolvido com ajuda de IA): mostra o
  tempo com IA registrado **e** gera uma **estimativa heurística** de
  quanto um dev sênior levaria pra resolver o mesmo card **sem IA**,
  comparando os dois.
- Card **sem** o label `IA`: foi um humano que resolveu — mostra **só** o
  tempo real registrado, como tempo humano. Sem estimativa, sem comparação
  (não tem o que comparar — já é o dado real de um humano).

Command pessoal — **não faz parte do pipeline SDD do repo** (não fica em
`.claude/commands/` do projeto, não é chamado por `/spec-init` nem por
nenhum subagente). Vive só em `~/.claude/commands/`, restrito a esta máquina.

**Uso:**
- `/analise-tempo-sdd` — sem argumentos, últimos 7 dias corridos, busca
  automática de cards movidos pra Teste, pula os já analisados no controle.
- `/analise-tempo-sdd 14` — últimos 14 dias corridos.
- `/analise-tempo-sdd 2026-08-10 2026-08-20` — intervalo específico.
- `/analise-tempo-sdd SMAL-1963 SMAL-1985` — lista explícita de cards. A
  intenção (analisar **somente** esses ou **excluir** esses por já terem
  sido analisados) é lida do contexto da mensagem do dev que acompanha o
  comando (ver Etapa 1).

## Pré-requisitos

1. MCP Atlassian autenticado (`cloudId` = `zucchettibr.atlassian.net`).
2. Working directory primário = repo do card (para `git log`/`git diff`).
3. Nome exato do status "Teste" no workflow do projeto SMAL confirmado
   (pode ser "Teste", "Em Teste", "QA" etc. — na primeira execução, checar
   o changelog de um card conhecido ou perguntar ao dev se o nome usado
   nas etapas abaixo não bater com nenhuma transição).

## Arquivo de controle

`C:\Workspace\ClaudeJarvis\sdd_time_analysis_control.json` (fora do repo,
não versionado). Formato:

```json
{
  "analyzed": {
    "SMAL-1963": {
      "date": "2026-09-05",
      "moved_to_teste_date": "2026-09-03",
      "resolvido_por_ia": true,
      "tempo_registrado_horas": 6.5,
      "manual_estimate_hours": "18-24"
    },
    "SMAL-2001": {
      "date": "2026-09-05",
      "moved_to_teste_date": "2026-09-04",
      "resolvido_por_ia": false,
      "tempo_registrado_horas": 20
    }
  }
}
```

Se não existir, tratar como `{"analyzed": {}}` — criar arquivo/diretório na
primeira gravação.

## Etapa 1 — Determinar escopo e intenção da lista de cards

O período abaixo se refere sempre à **data em que o card foi movido pra
Teste pela primeira vez** — não à data de criação, resolução ou última
atualização.

- **Sem argumentos:** período = últimos 7 dias corridos (rodar `date`/`Get-Date`
  pra pegar a data real do sistema, nunca confiar em data de contexto).
- **Um número como argumento:** período = últimos N dias corridos.
- **Duas datas:** período = intervalo literal.
- **Lista de card IDs (`SMAL-NNN` ...)** em vez de período: a lista pode
  significar duas coisas opostas — decidir pela mensagem do dev que
  acompanha o comando:
  - Frases como "já rodei esses", "ignora esses", "pula esses", "já foi
    analisado" → **excluir**: a lista vira exclusão sobre a busca automática
    (Etapa 2), independente do controle salvo.
  - Frases como "roda só esses", "quero análise desses", "analisa esses
    aqui" → **somente estes**: a busca automática da Etapa 2 é pulada, a
    lista passada é o escopo final direto (vai pra Etapa 3).
  - **Se a mensagem não deixar claro qual dos dois** (ex.: só os IDs, sem
    verbo), perguntar via `AskUserQuestion`: "Analisar somente esses cards"
    vs "Excluir esses cards da busca automática (já analisados)".

## Etapa 2 — Buscar candidatos (busca automática)

Pulada se a Etapa 1 resolveu escopo = "somente estes".

Escopo = **status atual** do card, não histórico de transição — pega todo
card que já entrou no funil de teste, esteja ele esperando teste, sendo
testado agora, ou já tenha terminado:

```
project = SMAL AND assignee = currentUser()
  AND status in ("Testando", "Ag. testes", "Concluído")
  AND updated >= "<data início do período, com folga>"
ORDER BY updated DESC
```

(nomes de status reais confirmados no workflow SMAL: `Testando`, `Ag. testes`,
`Concluído` — ajustar conforme Pré-requisito 3 se o board usar outros nomes.
Bound de `updated` é só pra não trazer card concluído há meses; a data exata
de entrada no funil de teste é sempre refinada via changelog na Etapa 3, com
folga generosa — ex. dobrar o período — nesse bound.)

Cards que **voltaram** pro dev depois de já terem passado por teste (ex.
status atual "Em desenvolvimento" após um "Retornou(Prioridade)") **não**
aparecem nessa busca por status atual — são pegos só se o dev citar
explicitamente o card na lista de IDs (Etapa 1, escopo "somente estes").

- Remover da lista qualquer card já presente em `analyzed` no controle
  (Etapa "arquivo de controle"), **exceto** se o dev pediu explicitamente
  para reanalisar (ex. "roda de novo o SMAL-1963").
- Se a Etapa 1 resolveu "excluir": remover também os cards da lista passada
  pelo dev.
- Lista vazia após os filtros → informar "Nenhum card novo pra analisar no
  período." e encerrar.

## Etapa 3 — Coletar dados de cada card

Para cada card candidato:

**Changelog Jira** (`getJiraIssue` com histórico de transições/changelog):
localizar a transição **mais antiga** de status para **"Ag. testes"**
(entrada no funil de teste, o dev terminou e mandou pra teste) →
`moved_to_teste_date`. Se o card nunca passou por "Ag. testes" (raro — foi
direto pra "Testando"), usar a mais antiga transição pra "Testando" no lugar.
Se essa data cair fora do período pedido na Etapa 1, **descartar o card**
(era só um card antigo pego pela folga do bound de `updated` na Etapa 2, não
uma primeira-vez-no-funil dentro do período).

**Jira** (`getJiraIssue`): título, tipo (Bug/Story/Task), descrição,
comentários, story points (se houver campo), **labels**.

**Resolvido por IA?** checar se `labels` contém `IA` (case-sensitive,
maiúsculo). Isso decide o resto do fluxo do card:
- **Com o label `IA`** → segue normalmente pra Etapa 4 (estimativa) e
  Etapa 5 no formato "com IA".
- **Sem o label `IA`** → pula a Etapa 4 pra esse card (não faz sentido
  estimar "tempo sem IA" de um card que já foi feito sem IA). Vai direto
  pra Etapa 5 no formato "humano".

**Tempo registrado:** usar o tempo **já registrado no próprio card** —
campo de time tracking do Jira (`timetracking.timeSpent` / soma dos
worklogs lançados, ex. via `/sincronizar-horas-jira`) — não recalcular via
Toggl. Se o campo estiver vazio/zerado, marcar
`tempo_registrado_horas: "sem registro"` e avisar no relatório que o dev
pode rodar `/sincronizar-horas-jira` primeiro pra popular o tempo do card
antes de reanalisar.

**Git** (Bash, no repo do card, só necessário pra cards **com** label `IA`
— pula pra cards sem o label): `git log --all --grep="<CARD-ID>" --oneline`
pra achar commits; para os commits encontrados, `git diff --stat <hash>^..<hash>`
somado, pra obter total de arquivos tocados e linhas +/-. Se nenhum commit
for encontrado pelo grep, registrar "sem commit rastreável" e seguir sem
esse dado (não bloqueia o card).

## Etapa 4 — Estimar tempo manual sênior (heurística, só cards com label `IA`)

**Isto é uma estimativa, não um dado medido — deixar isso explícito no
relatório.** Calcular usando os seguintes fatores, cada um citado no
relatório (não só o número final):

- **Tipo/complexidade:** bug simples < bug complexo < feature pequena <
  feature média < feature grande.
- **Volume de código:** linhas +/- e nº de arquivos tocados (Etapa 3).
- **Domínio sensível:** cards em `Small-NFe`, `Small-NFSe`, fiscal,
  legado (ver `CLAUDE.md` — Diretrizes para Código Legado) pesam mais —
  um sênior sem IA gasta mais tempo entendendo comportamento legado antes
  de tocar.
- **Incerteza/idas-e-voltas:** nº de comentários no card (proxy de
  quanto o escopo mudou ou precisou de esclarecimento).

Produzir uma **faixa** (ex. "18–24h"), nunca um número único falsamente
preciso. Se o card for atípico ou os sinais forem insuficientes pra uma
estimativa confiável, marcar `manual_estimate_hours: "indeterminado"` e
dizer por quê, em vez de forçar um número.

## Etapa 5 — Relatório

Saída é **só uma tabela**, sem prosa antes/depois (fatores da estimativa
heurística podem ir numa nota curta abaixo da tabela, não inline por card):

```text
| Data | Descrição | Tempo sem SDD | Tempo com SDD |
|---|---|---|---|
| DD/MM/AAAA | SMAL-XXXX — <título> | XX–YYh | X.Xh |
| DD/MM/AAAA | SMAL-YYYY — <título> | - | X.Xh |
```

- **Data** = `moved_to_teste_date` (primeira vez em Testando).
- **Tempo com SDD** = tempo registrado no card (todo card tem, com ou sem label `IA`).
- **Tempo sem SDD** = estimativa heurística manual sênior, só pra cards
  **com** label `IA`. Card **sem** label `IA` → `-` (não tem o que comparar,
  já é humano). Card com `IA` mas sinais insuficientes → `indeterminado`.
- Não perguntar confirmação da estimativa por card antes de gravar — só
  gravar direto no controle (Etapa 6). Se o dev discordar de alguma faixa
  depois de ver a tabela, ele corrige por mensagem e a regravação do
  controle é feita então.

## Etapa 6 — Atualizar controle

Gravar em `sdd_time_analysis_control.json`, para cada card processado com
sucesso: `date` (hoje), `moved_to_teste_date`, `resolvido_por_ia`,
`tempo_registrado_horas` e, só pra cards com label `IA`,
`manual_estimate_hours` (já com eventual ajuste manual do dev da Etapa 5).
Cards que falharam na coleta (Jira indisponível, etc.) não entram no
controle — ficam pendentes pra próxima execução.

## Restrições

- Não modifica nada no Jira (sem comentário, sem worklog, sem transição).
- Não commita nem versiona nada no repo — leitura via `git log`/`git diff`
  é só-leitura.
- Não roda `msbuild`/build do projeto.
- Output do relatório é só na conversa; único artefato persistido é o
  arquivo de controle (fora do repo).
- Estimativa manual é heurística e deve ser sempre apresentada como tal —
  nunca como fato medido.
