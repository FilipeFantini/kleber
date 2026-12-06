# ADR 0001 — Deploy: Mac primeiro, alvo final híbrido com VPS dedicada

Status: **aceito** · 2026-12-06 (revisado no mesmo dia após decisão do Filipe)

## Contexto

- MacBook Air M5, 32 GB, fanless, é também o computador pessoal.
- Hermes exige ≥ 64K de contexto, roda bem em container (`nousresearch/hermes-agent`, arm64), recomenda 1 GB mín. / 2–4 GB (2 GB mín. com browser).
- Gateway do Telegram usa long-polling (só conexões de saída) → nada exposto publicamente.
- **Objetivo declarado:** ter o agente "na palma da mão" mesmo com o Mac desligado.
- `servidor-existente` está **fora**: se houver VPS, será uma nova, barata (~2 GB), dedicada.

## Opções

**A — tudo no Mac.** Hermes (Docker) + oMLX (nativo). Zero custo, mas com a tampa fechada o Mac dorme → Telegram e cron param. Não atende o objetivo.

**B — Hermes na VPS, oMLX no Mac via Tailscale.**
- (+) Telegram/cron 24/7; memória/skills centralizadas.
- (−) com o Mac fora, só sobra o modelo cloud (ver ADR 0003 para a política).
- (−) memória, tokens OAuth e histórico ficam na VPS → disco cifrado/permissões, patching.
- (−) arquivos do Mac não ficam acessíveis sem montagem/sync extra.

## Decisão

1. **Fases 1–6 no Mac (opção A)**, empacotado para migrar sem retrabalho: mesmo `compose.yaml`, dados num único diretório (`~/.local-llm/hermes`), URL do oMLX configurável, container já limitado a `mem_limit: 2g`.
2. **Alvo final: opção B** com VPS nova e dedicada de 2 GB, contratada só após aprovação, quando:
   - o Hermes medido no container tiver pico < ~1,4 GB sem browser (o resto é margem do SO/Docker);
   - a política "Mac fora → cloud" do ADR 0003 estiver implementada e testada.
3. Browser automation **não** roda na VPS de 2 GB; se for necessária, roda no Mac.

## Consequências

- Docker Desktop no Mac é só o ambiente de desenvolvimento; na VPS roda Docker Engine nativo com o mesmo compose (o limite de memória da VM do Docker Desktop não afeta a portabilidade).
- O oMLX precisará escutar no IP Tailscale do Mac (com API key + ACL restrita à VPS) na migração.
- Teste "Availability fallback": Mac dormindo → VPS responde pelo cloud dentro da política, ou recusa pedidos marcados como local-only.
