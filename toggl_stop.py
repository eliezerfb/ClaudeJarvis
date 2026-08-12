"""
Para o timer ativo no Toggl Track via API v9.

Uso:
    python toggl_stop.py

Configuracao (DevUtils/.env, nao versionado):
    TOGGL_API_TOKEN=<token da pagina de perfil do Toggl>
    TOGGL_WORKSPACE_ID=<id do workspace>
"""

from toggl_common import load_credentials, toggl_request


def get_current_entry(api_token):
    return toggl_request("GET", "/me/time_entries/current", api_token)


def stop_timer(api_token, workspace_id, entry_id):
    return toggl_request("PATCH", f"/workspaces/{workspace_id}/time_entries/{entry_id}/stop", api_token)


def main():
    api_token, _, _ = load_credentials(__file__)

    current = get_current_entry(api_token)
    if not current:
        print("Nenhum timer ativo no momento.")
        return

    entry = stop_timer(api_token, current["workspace_id"], current["id"])
    print(f"Timer parado: \"{entry.get('description')}\" (id={entry.get('id')})")


if __name__ == "__main__":
    main()
