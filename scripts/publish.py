#!/usr/bin/env python3
"""Publica na Página Achadinhos do Mercado Livre pela API oficial do
Meta (Graph API v21.0). Só posta na Página (page_id do segredo). Nunca
no perfil pessoal e nunca em grupos — a API de Página nem permite
postar em grupo como página.

- Pôster: POST /{page-id}/photos (multipart, legenda = message).
- Reels: POST /{page-id}/video_reels em 3 fases (start/upload/finish),
  igual ao repo babado-da-fama-auto-poster.
"""
import os
import time

import requests

GRAPH = "https://graph.facebook.com/v21.0"
# Lido com .get (não no import): o dry-run e a validação da fila não
# precisam de segredos; só a publicação exige.
PAGE_ID = os.environ.get("FB_PAGE_ID", "")
TOKEN = os.environ.get("FB_PAGE_ACCESS_TOKEN", "")


def _require_secrets():
    if not PAGE_ID or not TOKEN:
        raise RuntimeError(
            "segredos FB_PAGE_ID / FB_PAGE_ACCESS_TOKEN não definidos "
            "(coloque em Settings → Secrets and variables → Actions)")


def _post(url, **kw):
    r = requests.post(url, timeout=120, **kw)
    try:
        data = r.json()
    except Exception:
        data = {"raw": r.text[:500]}
    if r.status_code >= 400 or "error" in data:
        raise RuntimeError(f"Graph API {r.status_code}: {data}")
    return data


def publish_photo(photo_path, caption):
    _require_secrets()
    size = os.path.getsize(photo_path)
    print(f"  publicando pôster {photo_path} ({size / 1e6:.1f} MB) "
          f"na página {PAGE_ID}...")
    with open(photo_path, "rb") as f:
        data = _post(f"{GRAPH}/{PAGE_ID}/photos",
                     files={"source": (os.path.basename(photo_path), f,
                                      "image/jpeg")},
                     data={"message": caption, "access_token": TOKEN})
    post_id = data.get("post_id") or data.get("id")
    print(f"  pôster publicado: {post_id}")
    return {"post_id": post_id,
            "url": f"https://www.facebook.com/photo/?fbid={data.get('id')}"}


def publish_reel(video_path, caption, timeout_s=600):
    _require_secrets()
    size = os.path.getsize(video_path)
    print(f"  publicando Reels {video_path} ({size / 1e6:.1f} MB) "
          f"na página {PAGE_ID}...")
    start = _post(f"{GRAPH}/{PAGE_ID}/video_reels",
                  data={"upload_phase": "start", "access_token": TOKEN})
    video_id, upload_url = start["video_id"], start["upload_url"]
    print(f"  video_id {video_id}")
    with open(video_path, "rb") as f:
        up = requests.post(
            upload_url,
            headers={"Authorization": f"OAuth {TOKEN}"},
            files={"file": (os.path.basename(video_path), f, "video/mp4")},
            data={"offset": "0", "file_size": str(size)},
            timeout=300,
        )
    if up.status_code >= 400:
        raise RuntimeError(f"upload falhou {up.status_code}: {up.text[:500]}")
    print("  upload OK")
    fin = _post(f"{GRAPH}/{PAGE_ID}/video_reels",
                data={"upload_phase": "finish", "video_id": video_id,
                      "video_state": "PUBLISHED", "description": caption,
                      "access_token": TOKEN})
    print(f"  finish: {fin}")
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        st = requests.get(f"{GRAPH}/{video_id}",
                          params={"fields": "status", "access_token": TOKEN},
                          timeout=30).json()
        status = (st.get("status") or {}).get("video_status")
        print(f"  status do vídeo: {status}")
        if status in ("ready", "published"):
            return {"video_id": video_id,
                    "url": f"https://facebook.com/reel/{video_id}"}
        if status == "error":
            raise RuntimeError(f"vídeo com erro no processamento: {st}")
        time.sleep(20)
    print("  aviso: tempo de processamento estourou, mas o finish retornou OK")
    return {"video_id": video_id,
            "url": f"https://facebook.com/reel/{video_id}"}


if __name__ == "__main__":
    import sys
    if sys.argv[1] == "photo":
        print(publish_photo(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""))
    else:
        print(publish_reel(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""))
