# ADR 0001 — Deploy: Mac primeiro, alvo final híbrido com VPS dedicada

Status: **aceito** · 2026-12-06 (revisado em 2026-12-08)

## Contexto

O hardware disponível é um MacBook Air M5 com 32 GB, fanless, que também é o computador pessoal do dia a dia. Ou seja, o assistente divide memória e bateria com todo o resto.

Do lado do agente, o Hermes exige no mínimo 64K de contexto e roda bem em container (`nousresearch/hermes-agent`, arm64). A documentação recomenda 1 GB de RAM no mínimo e 2–4 GB no geral, sendo 2 GB o mínimo quando o browser é usado.

O gateway do Telegram funciona por long-polling, isto é, só abre conexões de saída. Sendo assim, nada precisa ser exposto publicamente.

O objetivo inicial era ter o agente "na palma da mão" mesmo com o Mac desligado. Caso uma VPS seja usada, ela será nova, barata (~2 GB) e dedicada ao projeto; servidores já existentes ficam fora.

## Opções

**A — tudo no Mac.** Hermes em Docker e oMLX nativo. Não tem custo nenhum, mas com a tampa fechada o Mac dorme e, com isso, Telegram e cron param. Não atende o objetivo de disponibilidade.

**B — Hermes na VPS, oMLX no Mac via Tailscale.**
- (+) Telegram e cron ficam disponíveis 24/7, com memória e skills centralizadas num lugar só.
- (−) Com o Mac fora, só sobra o modelo cloud (a política está na ADR 0003).
- (−) Memória, tokens OAuth e histórico passam a ficar na VPS, o que exige disco cifrado, permissões bem configuradas e patching.
- (−) Arquivos do Mac não ficam acessíveis sem uma montagem ou sync extra.

## Decisão

1. **Fases 1–6 rodam no Mac (opção A)**, já empacotadas para migrar sem retrabalho: o mesmo `compose.yaml`, os dados num único diretório (`~/.local-llm/hermes`), a URL do oMLX configurável e o container limitado a `mem_limit: 2g`.
2. **O alvo final é a opção B**, com uma VPS nova e dedicada de 2 GB, contratada somente após aprovação e quando:
   - o pico do Hermes medido no container ficar abaixo de ~1,4 GB sem browser (o resto é margem para o SO e o Docker);
   - a política "Mac fora → cloud" da ADR 0003 estiver implementada e testada.
3. Automação de browser **não** roda na VPS de 2 GB. Se for necessária, ela roda no Mac.

## Consequências

- O Docker Desktop no Mac é apenas o ambiente de desenvolvimento. Na VPS, roda Docker Engine nativo com o mesmo compose, então o limite de memória da VM do Docker Desktop não afeta a portabilidade.
- Na migração, o oMLX precisará escutar no IP Tailscale do Mac, com API key e ACL restrita à VPS.
- Teste de disponibilidade: com o Mac dormindo, a VPS responde pelo cloud dentro da política, ou recusa os pedidos marcados como local-only.

## Revisão 2026-12-08

Na fase Mac, o assistente passou a ser ligado e desligado manualmente (`make on` / `make off`): nada sobe sozinho no login, porque o Mac também é usado para trabalhos sem relação com o projeto. As mensagens enviadas ao bot com tudo desligado ficam guardadas no Telegram e são respondidas no próximo `make on`.
