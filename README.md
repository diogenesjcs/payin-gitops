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

Nenhum segredo aqui: os valores vêm do OpenBao pelo External Secrets (ADR-0013).
