"""Leva para o SigNoz o que está nesta pasta: retenção, canal, regras e painéis (spec 006, research R8).

Cria ou atualiza pelo nome. Remove o que tem o prefixo da plataforma e saiu do Git; o resto não é tocado.
Com --verify, também executa cada consulta dos painéis e falha se alguma continuar vazia.
Só biblioteca padrão.
"""
import glob
import json
import os
import sys
import time
import urllib.error
import urllib.request

URL = os.environ.get("SIGNOZ_URL", "http://signoz:8080")
DIR = os.path.dirname(os.path.abspath(__file__))
VERIFY_SECONDS = int(os.environ.get("VERIFY_SECONDS", "300"))


def call(method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(URL + path, data, {"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            raw, kind = res.read(), res.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path}: HTTP {e.code}: {e.read()[:500].decode(errors='replace')}") from None
    if not raw:
        return None
    # Rota inexistente devolve a página da interface com 200.
    if "json" not in kind:
        raise RuntimeError(f"{method} {path}: resposta não é JSON (a rota existe nesta versão?)")
    return json.loads(raw)


def load(name):
    with open(os.path.join(DIR, name), encoding="utf-8") as f:
        return json.load(f)


def wait_ready():
    for _ in range(60):
        try:
            return call("GET", "/api/v2/dashboards")
        except (OSError, RuntimeError) as e:
            last = e
            time.sleep(5)
    raise RuntimeError(f"SigNoz não respondeu em 5 min: {last}")


def same(want, have):
    """O que o Git define está igual no SigNoz? Campos que só o SigNoz preenche não contam."""
    if isinstance(want, dict):
        return isinstance(have, dict) and all(same(v, have.get(k)) for k, v in want.items())
    if isinstance(want, list):
        return len(want) == len(have or []) and all(map(same, want, have or []))
    return want == have or (not want and not have)


def reconcile(kind, list_path, path, items, key, prefix, create_only=()):
    current, offset = [], 0
    while True:
        page = call("GET", f"{list_path}?limit=100&offset={offset}")["data"]
        rows = page[kind]
        current += rows
        offset += len(rows)
        if not rows or offset >= page["total"]:
            break
    by_name = {}
    for row in current:
        by_name.setdefault(row[key], []).append(row["id"])
    for item in items:
        name = item[key]
        ids = by_name.pop(name, [])
        if not ids:
            call("POST", path, item)
            print(f"criado: {name}")
            continue
        for extra in ids[1:]:
            call("DELETE", f"{path}/{extra}")
            print(f"duplicata removida: {name}")
        if same(item, call("GET", f"{path}/{ids[0]}")["data"]):
            print(f"igual: {name}")
        else:
            call("PUT", f"{path}/{ids[0]}", {k: v for k, v in item.items() if k not in create_only})
            print(f"atualizado: {name}")
    for name, ids in by_name.items():
        if name.startswith(prefix):
            for i in ids:
                call("DELETE", f"{path}/{i}")
                print(f"removido: {name}")


def retention(days):
    """Logs usam a rota v2; traces e métricas, a v1. A v2 responde pelos logs seja qual for o tipo pedido."""
    for signal, n in days.items():
        if signal == "logs":
            now = call("GET", "/api/v2/settings/ttl?type=logs").get("default_ttl_days")
        else:
            now = call("GET", f"/api/v1/settings/ttl?type={signal}").get(f"{signal}_ttl_duration_hrs", 0) / 24
        if now == n:
            print(f"igual: retenção de {signal}")
            continue
        if signal == "logs":
            call("POST", "/api/v2/settings/ttl", {"type": signal, "defaultTTLDays": n, "ttlConditions": []})
        else:
            # O SigNoz altera as tabelas em segundo plano e recusa outro pedido enquanto isso (409).
            try:
                call("POST", f"/api/v1/settings/ttl?type={signal}&duration={n * 24}h")
            except RuntimeError as e:
                if "TTL is already running" not in str(e):
                    raise
                print(f"retenção de {signal}: alteração em andamento")
                continue
        print(f"retenção de {signal}: {n} dias")


def has_data(query):
    now = int(time.time() * 1000)
    out = call("POST", "/api/v5/query_range", {
        "schemaVersion": "v1", "start": now - 15 * 60 * 1000, "end": now, "requestType": "time_series",
        "compositeQuery": {"queries": [{"type": "builder_query", "spec": query}]}})
    return any(s.get("values") for r in out["data"]["data"]["results"] or []
               for a in r.get("aggregations") or [] for s in a.get("series") or [])


def verify(dashboards, may_be_empty):
    pending = {f"{d['name']}/{k}": q["spec"]["plugin"]["spec"]
               for d in dashboards for k, p in d["spec"]["panels"].items() for q in p["spec"]["queries"]}
    total, limit = len(pending), time.time() + VERIFY_SECONDS
    while True:
        pending = {k: q for k, q in pending.items() if not has_data(q)}
        missing = [k for k in pending if k not in may_be_empty]
        if not missing or time.time() > limit:
            break
        time.sleep(15)
    print(f"consultas com dados: {total - len(pending)} de {total}")
    for k in pending:
        print(f"sem dados{' (permitido)' if k in may_be_empty else ''}: {k}")
    return not missing


def main():
    settings = load("settings.json")
    dashboards = [load(os.path.basename(p)) for p in sorted(glob.glob(os.path.join(DIR, "dashboard-*.json")))]
    wait_ready()
    retention(settings["retentionDays"])
    reconcile("channels", "/api/v2/notification_channels", "/api/v2/notification_channels", load("channels.json"), "name", "payin-",
              create_only=("name", "displayName"))  # a atualização só aceita config
    # As regras são listadas na v3 e alteradas na v2.
    reconcile("rules", "/api/v3/rules", "/api/v2/rules", load("rules.json"), "alert", "payin: ")
    reconcile("dashboards", "/api/v2/dashboards", "/api/v2/dashboards", dashboards, "name", "payin-")
    if "--verify" in sys.argv and not verify(dashboards, settings["mayBeEmpty"]):
        sys.exit("há painel sem dados")


if __name__ == "__main__":
    main()
