#!/usr/bin/env python3
"""Orquestra a rotina do Achadinhos no GitHub Actions.

  python3 scripts/run.py --mode reel [--slot N] [--product ID] [--dry-run]
  python3 scripts/run.py --mode poster [--dry-run]

--mode reel (09h, 12h30, 15h, 18h30, 21h BRT):
  escolhe o próximo produto da fila, valida (link de afiliado, preço
  conferido há no máximo 3 dias, foto), baixa as fotos, gera narração,
  monta o pôster e o Reels, publica o REELS e registra em posted.json
  + produtos.json. O pôster sai 15 min depois, no workflow de pôster.

--mode poster (09h15, 12h45, 15h15, 18h45, 21h15 BRT):
  pega o último Reels de hoje sem pôster, remonta o pôster a partir da
  fila e publica a foto na Página.

Saída 0 em sucesso e em pulo gracioso (fila vazia, produto sem link,
preço desatualizado): o workflow registra o motivo e não falha, para
não gerar alerta falso. Erro inesperado sai 1.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from build_reel import build_reel  # noqa: E402
from make_poster import make_poster  # noqa: E402
from narrate import narrate  # noqa: E402
from photos import download_photo  # noqa: E402
from price_check import try_check  # noqa: E402
from publish import publish_photo, publish_reel  # noqa: E402
from fila import (SLOTS, build_caption, build_narration, load_posted,  # noqa: E402
                  load_queue, next_product, save_posted, save_queue,
                  slot_for_now, today_brt, validate_product)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(BASE, "work")


def _skip(msg):
    print(f"SKIP: {msg}")
    return 0


def _prepare_photos(product):
    """Baixa foto do produto (obrigatória) e de pessoa (opcional)."""
    os.makedirs(WORK, exist_ok=True)
    photo = download_photo(product["photo_url"],
                           os.path.join(WORK, "produto"))
    people = None
    if product.get("people_photo_url"):
        try:
            people = download_photo(product["people_photo_url"],
                                    os.path.join(WORK, "pessoa"))
        except Exception as e:  # noqa: BLE001 - foto de pessoa é opcional
            print(f"  aviso: foto de pessoa falhou ({e}); Reels sem ela")
    return photo, people


def _narrate(product):
    """Narração de ~30s; se passar de 29s, refaz mais rápida."""
    text = build_narration(product)
    out = os.path.join(WORK, "narracao.mp3")
    dur = narrate(text, out)
    if dur > 29:
        print(f"  narração longa ({dur:.1f}s), refazendo mais rápida...")
        dur = narrate(text, out, rate="+20%")
        print(f"  narração refeita: {dur:.1f}s")
    return out


def run_reel(slot, product_id=None, dry_run=False):
    now = today_brt()
    if slot is None:
        slot = slot_for_now(now)
        if slot is None:
            return _skip("fora das janelas de postagem "
                         f"(agora são {now:%H:%M} BRT)")
    queue = load_queue()
    product = None
    if product_id:
        product = next((p for p in queue if p["id"] == product_id), None)
        if not product:
            print(f"ERRO: produto {product_id} não está na fila")
            return 1
    else:
        product = next_product(queue)
    if not product:
        return _skip("fila vazia — reponha produtos.json com novos produtos")
    print(f"slot {slot} ({SLOTS[slot][0]:02d}:{SLOTS[slot][1]:02d} BRT) — "
          f"produto: {product['name']} ({product['id']})")

    ok, reason = validate_product(product)
    if not ok:
        return _skip(f"produto {product['id']} não pode postar: {reason}")

    # Checagem de preço é best-effort (o ML bloqueia robôs); o controle
    # real é o price_checked_at da fila (validado acima).
    check = try_check(product["url"])
    print(f"  checagem de preço no anúncio: {check['reason']}")

    photo, people = _prepare_photos(product)
    narration = _narrate(product)
    poster = make_poster(product, photo, os.path.join(WORK, "poster.jpg"))
    reel = build_reel(product, photo, people, poster, narration,
                      os.path.join(WORK, "reel.mp4"), WORK)
    caption = build_caption(product)

    if dry_run:
        print(f"DRY-RUN: Reels {reel} e pôster {poster} prontos, sem publicar")
        print(f"legenda ({len(caption)} caracteres):\n{caption}")
        return 0

    result = publish_reel(reel, caption)
    product["status"] = "postado"
    product["posted_at"] = now.strftime("%Y-%m-%d %H:%M")
    product["reel_url"] = result["url"]
    save_queue(queue)
    posted = load_posted()
    posted.append({
        "data": now.strftime("%Y-%m-%d"),
        "hora": now.strftime("%H:%M"),
        "slot": slot,
        "produto": product["id"],
        "titulo": product["name"],
        "preco": product["price"],
        "fonte": product.get("price_source"),
        "reel_url": result["url"],
        "poster_url": None,
    })
    save_posted(posted)
    print(f"OK: Reels publicado {result['url']}")
    return 0


def run_poster(dry_run=False):
    now = today_brt()
    posted = load_posted()
    today = now.strftime("%Y-%m-%d")
    entry = None
    for e in reversed(posted):
        if e.get("data") == today and e.get("reel_url") and not e.get("poster_url"):
            entry = e
            break
    if not entry:
        return _skip("nenhum Reels de hoje aguardando pôster")
    queue = load_queue()
    product = next((p for p in queue if p["id"] == entry["produto"]), None)
    if not product:
        print(f"ERRO: produto {entry['produto']} não está mais na fila")
        return 1
    print(f"pôster do produto: {product['name']} ({product['id']})")
    photo, _ = _prepare_photos(product)
    poster = make_poster(product, photo, os.path.join(WORK, "poster.jpg"))
    caption = build_caption(product)
    if dry_run:
        print(f"DRY-RUN: pôster {poster} pronto, sem publicar")
        return 0
    result = publish_photo(poster, caption)
    entry["poster_url"] = result["url"]
    save_posted(posted)
    print(f"OK: pôster publicado {result['url']}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["reel", "poster"], required=True)
    ap.add_argument("--slot", type=int, default=None)
    ap.add_argument("--product", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.mode == "reel":
        return run_reel(args.slot, args.product, args.dry_run)
    return run_poster(args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
