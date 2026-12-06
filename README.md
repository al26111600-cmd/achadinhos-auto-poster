# Achadinhos do Mercado Livre — postagem automática

Publica **5 produtos afiliados do Mercado Livre por dia** na Página
[Achadinhos do Mercado Livre](https://www.facebook.com/791054324097482)
pela **API oficial do Meta**, direto do GitHub Actions — sem cartão de
aprovação e sem servidor ligado 24h. Repositório público = Actions
grátis e ilimitado.

## Cronograma (horário de Brasília)

| Janela | Reels | Pôster |
|---|---|---|
| 09h00 | 09h00 | 09h15 |
| 12h30 | 12h30 | 12h45 |
| 15h00 | 15h00 | 15h15 |
| 18h30 | 18h30 | 18h45 |
| 21h00 | 21h00 | 21h15 |

O Reels sai primeiro e o pôster do mesmo produto 15 min depois.
(Horários aproximados: o cron do GitHub Actions pode atrasar alguns
minutos.)

## Como funciona

1. O workflow lê a fila em `produtos.json` e pega o próximo produto
   com `status: "fila"`.
2. Valida o produto: **link de afiliado preenchido**, **preço
   conferido há no máximo 3 dias** e **foto do produto** (URL).
   Produto fora da regra é pulado, com o motivo no log — nunca posta
   preço inventado nem post sem link.
3. Baixa a foto do produto (e a foto de pessoa, quando houver), gera
   a narração (edge-tts; se falhar, Kokoro local com a voz pf_dora —
   a mesma dos Reels de 06/12), monta o pôster
   (1080x1350) e o Reels (1080x1920, ~30s, zoom, manchetes na tela,
   marca Mercado Livre) com ffmpeg + Pillow.
4. Publica o Reels no endpoint `/video_reels` da Página e o pôster
   em `/photos`, com a legenda pronta. Registra tudo em `posted.json`
   e marca o produto como `"postado"` em `produtos.json` (commit
   automático de volta ao repo).
5. **Nada de grupos e nada no perfil pessoal**: a API de Página não
   permite postar em grupo como página; o compartilhamento em grupos
   continua manual.

## A fila (`produtos.json`) — o ponto mais importante

O Mercado Livre **bloqueia leitura direta do site por robôs**
(devolve um muro de captcha, testado em 2026-12-06). Por isso não há
busca automática de produtos nem reconfirmação automática de preço:
**a fila é a fonte da verdade**. Quem repõe a fila confere o preço no
anúncio (no app ou no navegador), gera o link `meli.la` no painel de
afiliados e preenche:

| Campo | Obrigatório | O que é |
|---|---|---|
| `id` | sim | identificador único, ex. `secador-taiff-20261206` |
| `name` | sim | nome do produto (igual ao do anúncio) |
| `price` | sim | preço de venda, ex. `"R$ 197,10"` |
| `price_from` | não | preço antigo, ex. `"R$ 349,88"` |
| `discount_pct` | não | % OFF, ex. `44` |
| `price_checked_at` | sim | data da conferência `AAAA-MM-DD` (máx. 3 dias) |
| `price_source` | sim | onde conferiu, ex. `"anúncio ML 06/12"` |
| `photo_url` | sim | URL da foto **real** do produto |
| `people_photo_url` | não | foto de licença livre de pessoa real usando o produto |
| `affiliate_link` | sim | link `meli.la` (tag `luan2931459`) |
| `caption_template` | sim | legenda pronta, com `[LINK]` no lugar do link |
| `hook`, `features` | sim | gancho + 3 características para a narração |
| `headline1`, `headline2` | sim | manchetes do Reels (trechos 0–10s e 10–20s) |
| `claim`, `rating`, `reviews` | não | ex. `"NOTA 4,9 • +100 MIL VENDIDOS"` |
| `url` | sim | URL do anúncio no Mercado Livre |
| `status` | sim | `"fila"` ou `"postado"` |

A fila inicial traz os 5 produtos de 06/12/2026. Atenção ao estado
dela: **árvore e panelas** têm foto e preço conferido em 06/12 — só
falta o link de afiliado. **Dolce Gusto, micro-ondas e Taiff** estão
com preço de 27/11–01/12 (vencido) e sem `photo_url` — precisam de
preço reconfirmado, foto real e link antes de postar. Enquanto a fila
não tiver 5 produtos válidos, o workflow posta só os válidos e avisa
no log o que falta. Fila vazia = nada postado, sem erro.

> O script `scripts/price_check.py` tenta reconfirmar o preço no
> anúncio, mas o ML bloqueia; ele só registra a tentativa. O controle
> real é o `price_checked_at` da fila.

## Como subir o código no GitHub (primeira vez)

O app do Muse **não consegue criar repositórios** (a API devolve 403) e
também não consegue enviar os arquivos de workflow
(`.github/workflows/*`) — então a primeira subida é manual:

1. No GitHub, crie o repositório **`achadinhos-auto-poster`**, público,
   **sem README** (para não conflitar com o deste projeto).
2. Envie os arquivos desta pasta para o repo (um a um, pela interface
   do GitHub: *Add file → Upload files* — ou via `git push` do seu
   computador, se preferir).
3. Os dois arquivos de workflow (`.github/workflows/post-reels.yml` e
   `.github/workflows/post-poster.yml`) precisam subir pela interface
   do GitHub mesmo (o conector do Muse não tem permissão de workflows).
4. Depois da primeira subida, edições futuras de `produtos.json` e
   `posted.json` podem ser feitas direto na interface do GitHub
   (botão ✏️ no arquivo) — cada commit na branch `main` já dispara o
   workflow do próximo horário.

## Segredos (o que só o Andre faz)

Em `Settings → Secrets and variables → Actions → New repository secret`:

| Segredo | Valor |
|---|---|
| `FB_PAGE_ID` | `791054324097482` |
| `FB_PAGE_ACCESS_TOKEN` | token da Página (veja abaixo) |

### Gerar o token da Página (uma vez)

1. Acesse [Meta for Developers](https://developers.facebook.com/apps)
   e crie um app (tipo **Negócios**). É grátis.
2. No app, adicione o produto **API do Facebook** (ou **Login do
   Facebook**) e marque a permissão `pages_manage_posts`.
3. **Recomendado — System User (não expira):** no
   [Meta Business Suite](https://business.facebook.com/) → Configurações
   → Usuários do sistema → crie um usuário do sistema com acesso total
   à Página Achadinhos, gere o token e use-o como
   `FB_PAGE_ACCESS_TOKEN`. O token de System User na prática não expira.
4. **Alternativa — token de longa duração:** no
   [Graph API Explorer](https://developers.facebook.com/tools/explorer/)
   gere um token de usuário com `pages_manage_posts`, troque por token
   de longa duração (60 dias) e depois pelo token da Página em
   `GET /me/accounts`. Renove a cada 60 dias — o workflow **não**
   renova sozinho.
5. Nunca coloque o token no código nem no chat — só como segredo do
   repositório.

## Estilo dos Reels (definido pelo Andre)

Amarelo do Mercado Livre bem chamativo, fotos de pessoas reais com a
mão no produto usando e fazendo funcionar (sem falar para a câmera),
narração por trás, zoom, textos grandes e preço em destaque, narração
dizendo "compra" e terminando com o CTA de seguir a página. O
gerador `claude-short-video-generator` **não** é usado (proibido pelo
Andre) — o Reels é montado com ffmpeg + Pillow, no mesmo estilo do
pipeline da Babado da Fama.

## Testar

- **Sem postar:** `python3 scripts/run.py --mode reel --dry-run`
  monta Reels e pôster e mostra a legenda, sem publicar.
- **Um produto específico:** na aba Actions, rode `post-reels` com
  `workflow_dispatch` e informe o `product` (o `id` da fila).
- **Com postagem:** só com os segredos configurados.

## Limitações honestas

- Preço e foto dependem da fila: sem fila reposta, o fluxo para.
- O Mercado Livre bloqueia robôs: preço e foto do anúncio não são
  reconfirmados automaticamente.
- Stories da Página **não** entram aqui (a API oficial não publica
  stories de Página; continuam manuais ou pelo Muse).
- Grupos não entram aqui (a API não posta em grupo como página).
- O cron do GitHub pode atrasar alguns minutos; não há garantia de
  horário exato.
- O token de longa duração expira em 60 dias (use System User para
  não expirar).
