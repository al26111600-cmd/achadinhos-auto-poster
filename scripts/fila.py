#!/usr/bin/env python3
"""Fila de produtos (produtos.json) e regras de validação.

A fila é a fonte da verdade: quem repõe a fila atesta preço, foto e
link de afiliado. O workflow NUNCA inventa nome, preço, desconto ou
estoque, e NUNCA posta um produto sem link de afiliado.

Regras de validação (um produto só posta se passar em todas):
  1. affiliate_link preenchido (meli.la gerado no painel de afiliados).
  2. Preço conferido há no máximo 3 dias (price_checked_at).
  3. photo_url presente e baixável (foto real do produto).
"""
import json
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUEUE_FILE = os.path.join(BASE, "produtos.json")
POSTED_FILE = os.path.join(BASE, "posted.json")
TZ = ZoneInfo("America/Sao_Paulo")
MAX_PRICE_AGE_DAYS = 3

# Horários de pico (Brasília): 1 produto por janela, Reels primeiro.
SLOTS = [(9, 0), (12, 30), (15, 0), (18, 30), (21, 0)]


def today_brt():
    return datetime.now(TZ)


def slot_for_now(now=None):
    """Índice do slot (0-4) da janela atual, ou None fora das janelas."""
    now = now or today_brt()
    for i, (h, m) in enumerate(SLOTS):
        start = now.replace(hour=h, minute=m, second=0, microsecond=0)
        end = start + timedelta(minutes=45)
        if start <= now < end:
            return i
    return None


def load_queue():
    with open(QUEUE_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_queue(queue):
    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump(queue, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_posted():
    if not os.path.exists(POSTED_FILE):
        return []
    with open(POSTED_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_posted(posted):
    with open(POSTED_FILE, "w", encoding="utf-8") as f:
        json.dump(posted, f, ensure_ascii=False, indent=2)
        f.write("\n")


def validate_product(p, today=None):
    """Devolve (ok, motivo)."""
    today = today or today_brt().date()
    if not (p.get("affiliate_link") or "").strip():
        return False, "sem link de afiliado (affiliate_link vazio) — gere o meli.la no painel de afiliados e preencha a fila"
    if not (p.get("photo_url") or "").strip():
        return False, "sem foto do produto (photo_url vazio) — coloque a URL da foto real do anúncio"
    checked = p.get("price_checked_at") or ""
    try:
        d = date.fromisoformat(checked)
    except ValueError:
        return False, f"price_checked_at inválido ({checked!r}) — use AAAA-MM-DD"
    age = (today - d).days
    if age < 0:
        return False, "price_checked_at no futuro — corrija a data"
    if age > MAX_PRICE_AGE_DAYS:
        return False, (
            f"preço desatualizado: conferido em {checked} ({age} dias atrás, "
            f"limite {MAX_PRICE_AGE_DAYS}) — reconfira no anúncio e atualize "
            "price_checked_at + price_source"
        )
    if not p.get("name") or not p.get("price"):
        return False, "nome ou preço vazio"
    return True, "ok"


def next_product(queue, today=None):
    """Próximo produto da fila com status 'fila' (em ordem)."""
    for p in queue:
        if p.get("status") == "fila":
            return p
    return None


def build_caption(p):
    """Legenda a partir do template, trocando [LINK] pelo afiliado."""
    tpl = p.get("caption_template") or ""
    link = (p.get("affiliate_link") or "").strip()
    caption = tpl.replace("[LINK]", link)
    if "[LINK]" in caption or not link:
        raise ValueError("legenda sem link de afiliado resolvido")
    if len(caption) > 1024:
        # Facebook limita a legenda de post de Página; corta as hashtags.
        caption = caption[:1024]
    return caption


def build_narration(p):
    """Texto da narração do Reels (~30s): hook + produto + preço + CTAs.
    Sempre diz 'Mercado Livre' e 'compra', e termina com o CTA de seguir."""
    feats = ", ".join(p.get("features") or []) or ""
    hook = p.get("hook") or p["name"]
    # O gancho já descreve o produto; só acrescenta as características
    # quando o gancho é curto, para não repetir a mesma coisa.
    body = hook if len(hook) >= 100 else f"{hook} {feats}".strip()
    if p.get("price_from"):
        price_txt = (f"De {p['price_from']} por apenas {p['price']} "
                     f"no Mercado Livre!")
        if p.get("discount_pct"):
            price_txt += f" São {p['discount_pct']}% de desconto!"
    else:
        price_txt = f"Por apenas {p['price']} no Mercado Livre!"
    body = (body or "").rstrip()
    sep = "" if body.endswith((".", "!", "?")) else "."
    text = (
        f"{body}{sep} {price_txt} "
        f"Compra no link da legenda! É no Mercado Livre, com entrega "
        f"rápida e compra garantida! Corre que acaba! "
        f"Segue a página Achadinhos do Mercado Livre pra não perder o "
        f"próximo achadinho! Compra!"
    )
    return " ".join(text.split())
