# /ate-que-horas — Horário de saída pra zerar o saldo de horas

Roda `toggl_ate_que_horas.py`: lê o último Saldo da planilha "Controle de
Horas 2026", soma o que já foi trabalhado hoje no Toggl e calcula o
horário de saída necessário para zerar o saldo ao final do dia.

**Uso:** `/ate-que-horas` (sem argumentos).

## Pré-requisitos

1. `C:\Workspace\ClaudeJarvis\.env` configurado (`TOGGL_API_TOKEN`,
   `TOGGL_WORKSPACE_ID`, `GOOGLE_SHEETS_SPREADSHEET_ID`,
   `GOOGLE_SERVICE_ACCOUNT_FILE`).
2. Ambiente virtual criado em `C:\Workspace\ClaudeJarvis\.venv` com as
   dependências de `requirements.txt` instaladas (o script usa
   `google-api-python-client` e `google-auth`, que não são stdlib).

## Instruções para o agente orquestrador

Execute via Bash, no diretório `C:\Workspace\ClaudeJarvis`:

```
.venv\Scripts\activate
python toggl_ate_que_horas.py
```

Apresente a saída do script ao dev tal como veio (já é texto pronto pra
leitura — não precisa reformatar, resumir ou reprocessar os números).

Se o script falhar (ex.: credencial expirada, planilha sem acesso, nenhuma
aba com linha preenchida), mostre a mensagem de erro e não invente um
horário de saída.

Depois, rode também `usage-check.bat` (raiz do projeto) e mostre a saída
completa — informa quanto de tokens/uso Claude ainda resta e o ETA.

```
C:\Workspace\ClaudeJarvis\usage-check.bat skip-html
```

(o argumento `skip-html` evita abrir o navegador nesse fluxo)

Se esse script falhar, mostre o erro mas não bloqueia a resposta do
horário de saída (que já foi apresentado antes).

## Restrições

- Não escreve nada na planilha — o script é só leitura (Toggl + Sheets).
- Não modifica nada no Jira.
