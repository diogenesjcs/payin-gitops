# gitops

Estado desejado do cluster local `payin`, lido pelo Argo CD (ADR-0007) no padrão *app of apps*.
Mudanças entram por MR no GitLab (`payin/platform/gitops`); o espelho leva a `main` ao GitHub
(`payin-gitops`), de onde o projeto volta depois de um `task down:purge`.

| Pasta | Conteúdo |
|---|---|
| `bootstrap/root.yaml` | Aplicação `root`, aplicada pelo `scripts/cluster.sh` do `payin-infra` |
| `apps/` | Uma `Application` por peça, com versão fixada e onda de sincronização |
| `values/` | Valores dos charts |
| `platform/` | Emissor de certificados, `Gateway`, `ClusterSecretStore`s, rotas e segredos de plataforma |
| `environments/` | Namespaces `payin-dev` e `payin-hml` |
| `operators/`, `data/` | Operadores e dados de cada ambiente |
| `services/<nome>/<ambiente>/` | Serviços: `app.yaml` (versão do chart), `values.yaml` (pessoa) e `image.yaml` (pipeline). Pasta nova vira aplicação sozinha |
| `telemetry/signoz/` | Rota do SigNoz com login no Keycloak |
| `telemetry/config/` | Painéis, regras de alerta, canal e retenção do SigNoz, aplicados por um `Job` |

O SigNoz não confere credencial: quem chega à porta 8080 é administrador. A rota nunca pode existir sem o
`SecurityPolicy`, e as políticas de `platform/observability/` são a outra metade da proteção.

Nenhum segredo aqui: os valores vêm do OpenBao pelo External Secrets (ADR-0013).
