"""Helpers compartilhados pelos scripts toggl_start.py / toggl_stop.py."""

import base64
import json
import os
import urllib.error
import urllib.request

API_BASE = "https://api.track.toggl.com/api/v9"
REPORTS_API_BASE = "https://api.track.toggl.com/reports/api/v3"


def load_env(env_path):
    values = {}
    if not os.path.isfile(env_path):
        return values
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def load_credentials(script_file):
    env_path = os.path.join(os.path.dirname(os.path.abspath(script_file)), ".env")
    env = load_env(env_path)
    api_token = os.environ.get("TOGGL_API_TOKEN") or env.get("TOGGL_API_TOKEN")
    workspace_id = os.environ.get("TOGGL_WORKSPACE_ID") or env.get("TOGGL_WORKSPACE_ID")
    project_id = os.environ.get("TOGGL_PROJECT_ID") or env.get("TOGGL_PROJECT_ID")
    if not api_token or not workspace_id:
        raise SystemExit(
            "TOGGL_API_TOKEN e TOGGL_WORKSPACE_ID precisam estar definidos em "
            "DevUtils/.env (veja .env.example) ou como variaveis de ambiente."
        )
    return api_token, workspace_id, project_id or None


def load_google_config(script_file):
    env_path = os.path.join(os.path.dirname(os.path.abspath(script_file)), ".env")
    env = load_env(env_path)
    spreadsheet_id = os.environ.get("GOOGLE_SHEETS_SPREADSHEET_ID") or env.get("GOOGLE_SHEETS_SPREADSHEET_ID")
    service_account_file = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE") or env.get("GOOGLE_SERVICE_ACCOUNT_FILE")
    if not spreadsheet_id or not service_account_file:
        raise SystemExit(
            "GOOGLE_SHEETS_SPREADSHEET_ID e GOOGLE_SERVICE_ACCOUNT_FILE precisam estar "
            "definidos em .env (veja .env.example) ou como variaveis de ambiente."
        )
    if not os.path.isfile(service_account_file):
        raise SystemExit(f"Arquivo de service account nao encontrado: {service_account_file}")
    return spreadsheet_id, service_account_file


def _build_request(method, url, api_token, body=None):
    auth = base64.b64encode(f"{api_token}:api_token".encode("utf-8")).decode("ascii")
    headers = {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}
    data = json.dumps(body).encode("utf-8") if body is not None else None
    return urllib.request.Request(url, data=data, method=method, headers=headers)


def toggl_request(method, path, api_token, body=None, base_url=API_BASE):
    request = _build_request(method, f"{base_url}{path}", api_token, body)
    try:
        with urllib.request.urlopen(request) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as error:
        error_body = error.read().decode("utf-8", errors="replace")
        if error.code == 402:
            raise SystemExit("Limite de requisicoes da API Toggl excedido (HTTP 402).")
        raise SystemExit(f"Erro Toggl HTTP {error.code}: {error_body}")


def toggl_request_raw(method, path, api_token, body=None, base_url=API_BASE):
    """Como toggl_request, mas retorna bytes crus (para respostas nao-JSON, ex. CSV)."""
    request = _build_request(method, f"{base_url}{path}", api_token, body)
    try:
        with urllib.request.urlopen(request) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        error_body = error.read().decode("utf-8", errors="replace")
        if error.code == 402:
            raise SystemExit("Limite de requisicoes da API Toggl excedido (HTTP 402).")
        raise SystemExit(f"Erro Toggl HTTP {error.code}: {error_body}")
