# ADR 0001 — Deploy: Mac primeiro, VPS só com ganho medido

Status: **aceito (revisar no fim da Fase 4)** · 2026-12-06

## Contexto

- MacBook Air M5, 32 GB, fanless, é também o computador pessoal.
- Hermes exige ≥ 64K de contexto, roda bem em container (`nousresearch/hermes-agent`, arm64), recomenda 1 GB mín. / 2–4 GB (2 GB mín. com browser).
- Gateway do Telegram usa long-polling (só conexões de saída) → não precisa expor nada publicamente em nenhuma das opções.
- VPS existente `servidor-existente` tem ~3,4 GB livres, mas é infraestrutura compartilhada.

## Opções

**A — tudo no Mac.** Hermes (Docker) + oMLX (nativo).
- (+) zero custo, menos superfície de ataque, dados pessoais não saem do Mac.
- (−) com a tampa fechada o Mac dorme → Telegram e cron param.

**B — Hermes na VPS, oMLX no Mac via Tailscale.**
- (+) Telegram/cron 24/7.
- (−) quando o Mac dorme, a VPS só tem o modelo cloud → todo pedido nesse período vira tráfego cloud (decisão de privacidade, não só técnica).
- (−) memória, tokens OAuth (Gmail, Calendar, Codex) e histórico ficam na VPS.
- (−) arquivos locais não ficam acessíveis sem sync/montagem extra.
- (−) custo mensal + manutenção/patching.

## Decisão

Começar em **A**, já empacotado de forma portátil (mesmo compose, dados num único diretório, oMLX acessível por URL configurável).

Contratar VPS **só se**, após 2–3 semanas de uso real:
1. a indisponibilidade com o Mac dormindo incomodar de fato (cron perdido, Telegram sem resposta), **e**
2. o Hermes medido no container com `mem_limit: 2g` tiver pico < ~1,4 GB sem browser, **e**
3. for aceitável que, com o Mac fora, os pedidos rodem no cloud (ou sejam recusados).

Se as três valerem, a ordem é: (a) VPS ARM pequena dedicada (2–4 GB; preço de 4 GB costuma ser próximo ao de 2 GB — conferir na hora); (b) `servidor-existente` só se for aceitável misturar dados pessoais com essa infra.

## Consequências

- Mac precisa ficar acordado para o assistente responder; documentar `pmset`/ajustes de energia na Fase 4.
- O teste "Availability fallback" passa a significar: Mac dormindo → nada responde (A) ou cloud com política explícita (B).
