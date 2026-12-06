#!/usr/bin/env python3
"""Baixa as fotos da fila (photo_url / people_photo_url) e valida que
são imagens de verdade. As fotos NÃO ficam no repo: o workflow baixa
na hora, do endereço que está na fila.
"""
import os

import requests
from PIL import Image

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0 Safari/537.36"}


def download_photo(url, dest, timeout=60):
    parent = os.path.dirname(os.path.abspath(dest))
    os.makedirs(parent, exist_ok=True)
    r = requests.get(url, headers=UA, timeout=timeout)
    r.raise_for_status()
    with open(dest, "wb") as f:
        f.write(r.content)
    # Confere que é imagem válida e converte para JPEG (o ffmpeg e o
    # pôster trabalham melhor com JPEG do que com WebP).
    im = Image.open(dest).convert("RGB")
    jpg = os.path.splitext(dest)[0] + ".jpg"
    im.save(jpg, "JPEG", quality=92)
    if jpg != dest:
        os.remove(dest)
    print(f"  foto: {url} -> {jpg} ({im.size[0]}x{im.size[1]})")
    return jpg
