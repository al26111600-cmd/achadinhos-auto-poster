#!/usr/bin/env python3
"""Tentativa de reconfirmar o preço no anúncio do Mercado Livre.

HONESTIDADE: o Mercado Livre devolve um muro de captcha
("Segurança — Mercado Livre") para qualquer fetch automatizado —
testado em 2026-12-06, com user-agent de navegador. Por isso esta
checagem é só um registro: ela NÃO bloqueia a postagem. O controle
real é a fila: quem repõe a fila confere o preço no anúncio (no app
ou no navegador) e registra price_checked_at + price_source. O
workflow só posta produto com preço conferido há no máximo 3 dias
(regra em queue.py).
"""
import re

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0 Safari/537.36"}


def try_check(url, timeout=30):
    """Devolve dict com checked=False/True e o motivo."""
    try:
        r = requests.get(url, headers=UA, timeout=timeout)
    except Exception as e:  # noqa: BLE001 - rede pode falhar de vários jeitos
        return {"checked": False, "reason": f"erro de rede: {e}"}
    html = r.text
    if "captcha" in html.lower() or "Segurança — Mercado Livre" in html:
        return {"checked": False,
                "reason": "ML devolveu muro de captcha (bloqueia robôs)"}
    m = re.search(r'"price"\s*:\s*"?([\d.,]+)"?', html)
    if m:
        return {"checked": True, "reason": f"preço lido na página: {m.group(1)}",
                "price_hint": m.group(1)}
    return {"checked": False,
            "reason": f"página abriu (HTTP {r.status_code}) mas o preço não foi encontrado no HTML"}


if __name__ == "__main__":
    import sys
    print(try_check(sys.argv[1]))
