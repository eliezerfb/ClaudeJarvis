"""
Inicia um timer no Toggl Track via API v9.

Uso:
    python toggl_start.py "SMAL-1947 29042 - Opcao Pedido e Item pedido sempre visivel"

Configuracao (DevUtils/.env, nao versionado):
    TOGGL_API_TOKEN=<token da pagina de perfil do Toggl>
    TOGGL_WORKSPACE_ID=<id do workspace>
"""

import datetime
import sys

from toggl_common import load_credentials, toggl_request


def start_timer(api_token, workspace_id, description, project_id=None):
    payload = {
        "created_with": "devutils-toggl-start",
        "description": description,
        "workspace_id": int(workspace_id),
        "start": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00"),
        "duration": -1,
    }
    if project_id:
        payload["project_id"] = int(project_id)
    return toggl_request("POST", f"/workspaces/{workspace_id}/time_entries", api_token, payload)


def main():
    if len(sys.argv) < 2:
        print('Uso: python toggl_start.py "SMAL-1947 29042 - Titulo da tarefa"')
        sys.exit(1)

    description = " ".join(sys.argv[1:])
    api_token, workspace_id, project_id = load_credentials(__file__)

    entry = start_timer(api_token, workspace_id, description, project_id)
    print(f"Timer iniciado: \"{entry.get('description')}\" (id={entry.get('id')})")


if __name__ == "__main__":
    main()
