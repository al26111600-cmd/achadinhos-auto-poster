#!/usr/bin/env python3
"""Pôster 1080x1350 do Achadinhos — versão genérica (vale para qualquer
produto da fila). Mesmo layout dos pôsteres de 06/12 (make_poster_*.py):
faixa amarela 'mercado livre / OFERTA!', cartão branco com a foto do
produto, nome, claim, preço DE riscado + % OFF, preço POR gigante e
faixa vermelha 'CORRE QUE ACABA!'. A marca Mercado Livre aparece em
todo pôster, como o Andre exige.
"""
import os

from PIL import Image, ImageDraw, ImageFont, ImageOps

BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

YELLOW = (255, 230, 0)
BLUE = (45, 50, 119)
RED = (227, 6, 19)
DARK = (15, 15, 18)
WHITE = (255, 255, 255)
GRAY = (200, 200, 200)


def font(path, size):
    return ImageFont.truetype(path, size)


def fit_text(draw, text, fnt, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def rounded_bg(size, color, radius=36):
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, size[0], size[1]], radius=radius, fill=255)
    bg = Image.new("RGBA", size, color + (255,))
    bg.putalpha(m)
    return bg


def make_poster(product, photo_path, out):
    W, H = 1080, 1350
    img = Image.new("RGB", (W, H), DARK)
    d = ImageDraw.Draw(img)

    # faixa amarela topo
    d.rectangle([0, 0, W, 150], fill=YELLOW)
    d.text((48, 38), "mercado livre", font=font(BOLD, 74), fill=BLUE)
    d.text((W - 48 - d.textlength("OFERTA!", font=font(BOLD, 74)), 38),
           "OFERTA!", font=font(BOLD, 74), fill=RED)

    # cartão branco com a foto do produto
    photo = Image.open(photo_path).convert("RGB")
    pw, ph = 880, 480
    photo = ImageOps.fit(photo, (pw, ph), method=Image.LANCZOS)
    card = rounded_bg((pw + 40, ph + 40), WHITE, 36)
    img.paste(card, (80, 170), card)
    img.paste(photo, (100, 190))

    y = 720
    # nome do produto
    f_name = font(BOLD, 58)
    for line in fit_text(d, product["name"].upper(), f_name, W - 96):
        d.text((48, y), line, font=f_name, fill=WHITE)
        y += 70
    y += 6
    # claim (nota, avaliações, vendidos)
    if product.get("claim"):
        f_claim = font(BOLD, 42)
        d.text((48, y), product["claim"], font=f_claim, fill=YELLOW)
        y += 62
    # preço DE (riscado) + % OFF
    if product.get("price_from"):
        f_de = font(BOLD, 44)
        de_txt = f"DE {product['price_from']}"
        d.text((48, y), de_txt, font=f_de, fill=GRAY)
        tw = d.textlength(de_txt, font=f_de)
        d.line([(48, y + 24), (48 + tw, y + 24)], fill=GRAY, width=4)
        if product.get("discount_pct"):
            d.text((48 + tw + 24, y), f"{product['discount_pct']}% OFF",
                   font=f_de, fill=RED)
        y += 58
    # preço POR gigante
    f_price = font(BOLD, 108)
    d.text((48, y), f"POR {product['price']}", font=f_price, fill=YELLOW)

    # faixa vermelha inferior
    d.rectangle([0, H - 190, W, H - 100], fill=RED)
    f_cta = font(BOLD, 52)
    cta = "CORRE QUE ACABA!"
    d.text(((W - d.textlength(cta, font=f_cta)) // 2, H - 178), cta,
           font=f_cta, fill=WHITE)
    f_foot = font(REG, 34)
    foot = "Link na legenda  •  Achadinhos do Mercado Livre"
    d.text(((W - d.textlength(foot, font=f_foot)) // 2, H - 88), foot,
           font=f_foot, fill=GRAY)

    img.save(out, "JPEG", quality=92)
    print(f"  pôster: {out}")
    return out


if __name__ == "__main__":
    import json
    import sys
    with open(sys.argv[1], encoding="utf-8") as f:
        product = json.load(f)
    make_poster(product, sys.argv[2], sys.argv[3])
