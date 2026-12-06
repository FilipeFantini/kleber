# Como trabalhar neste repo

- Conversa em português; docs em português, identificadores/código em inglês.
- Fases e gates em `docs/plan.md`. Uma fase por vez; ao fechar, registrar números em `docs/results/` e atualizar o ADR afetado.
- Decisões novas = ADR curto em `docs/adr/` (contexto, opções, decisão, consequências).
- Isolamento: nada instalado fora de Homebrew (oMLX), Docker (Hermes) e `~/.local-llm` / `~/.omlx`. Sem `pip install` global, sem `npm -g`. Ferramentas pontuais via `uvx`/`docker run --rm`.
- Segredos só em `~/.local-llm` (600/700). Nunca no repo, nunca em log.
- Precisa de aprovação explícita: qualquer custo, upgrade de assinatura, escopo OAuth com escrita, porta exposta fora de loopback/Tailscale, download de modelo além do Gemma escolhido.
- Afirmar compatibilidade só depois de testar; doc de terceiro é hipótese.
