# Como trabalhar neste repo

- Conversa em português; docs em português, identificadores/código em inglês.
- Fases e gates em `docs/plan.md`. Uma fase por vez; ao fechar, registrar números em `docs/results/` e atualizar o ADR afetado.
- Decisões novas = ADR curto em `docs/adr/` (contexto, opções, decisão, consequências).
- Isolamento: tudo em `~/.local-llm` (runtime uv, oMLX, modelos, dados) ou em Docker (Hermes). Sem Homebrew para o projeto, sem `pip install` global, sem `npm -g`. Ferramentas pontuais via `uvx` com as variáveis `UV_*`/`HF_HOME` do Makefile.
- Segredos só em `~/.local-llm` (600/700). Nunca no repo, nunca em log.
- Precisa de aprovação explícita: qualquer custo, upgrade de assinatura, escopo OAuth com escrita, porta exposta fora de loopback/Tailscale, download de modelo além do Gemma escolhido.
- Afirmar compatibilidade só depois de testar; doc de terceiro é hipótese.
- Objetivo central: máximo de uso do LLM local; cloud é exceção justificada (ADR 0003).
