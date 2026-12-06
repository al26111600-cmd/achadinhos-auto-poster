#!/usr/bin/env python3
"""Narração em português, com fallback.

1ª tentativa: edge-tts (voz da Microsoft, gratuita, sem chave de API),
voz pt-BR-FranciscaNeural (feminina, brasileira), ritmo +8%.
2ª tentativa (se o edge-tts falhar — ex.: rede bloqueada): Kokoro
ONNX local, voz pf_dora (a mesma dos Reels de 06/12), lang='pt-br'.
O modelo (~325 MB) é baixado na primeira vez (cacheado entre
execuções no Actions) ou reaproveitado de ~/.cache/shortgen quando
existir.

Para forçar o Kokoro, defina TTS_ENGINE=kokoro.
"""
import os
import subprocess

VOICE = os.environ.get("TTS_VOICE", "pt-BR-FranciscaNeural")
RATE = os.environ.get("TTS_RATE", "+8%")
ENGINE = os.environ.get("TTS_ENGINE", "auto")
MODEL = os.environ.get("KOKORO_MODEL", os.path.expanduser("~/.cache/kokoro/kokoro-v1.0.onnx"))
VOICES = os.environ.get("KOKORO_VOICES", os.path.expanduser("~/.cache/kokoro/voices-v1.0.bin"))


MODEL_URL = ("https://github.com/thewh1teagle/kokoro-onnx/releases/"
              "download/model-files-v1.0/kokoro-v1.0.onnx")
VOICES_URL = ("https://github.com/thewh1teagle/kokoro-onnx/releases/"
              "download/model-files-v1.0/voices-v1.0.bin")


def _ffprobe_dur(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path], capture_output=True, text=True, check=True
    ).stdout.strip()
    return float(out)


def _narrate_edge(text, out, rate):
    import asyncio
    import edge_tts

    async def _speak():
        comm = edge_tts.Communicate(text, VOICE, rate=rate)
        await comm.save(out)

    asyncio.run(_speak())
    if not os.path.exists(out) or os.path.getsize(out) < 1000:
        raise RuntimeError("edge-tts não gerou áudio")
    return _ffprobe_dur(out)


def _ensure_model():
    """Baixa o modelo Kokoro se não existir (primeira execução)."""
    import requests

    for path, url in ((MODEL, MODEL_URL), (VOICES, VOICES_URL)):
        if os.path.exists(path) and os.path.getsize(path) > 1_000_000:
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        print(f"  baixando modelo Kokoro: {url}")
        with requests.get(url, stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(path, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        print(f"  modelo salvo: {path} ({os.path.getsize(path) / 1e6:.0f} MB)")


def _narrate_kokoro(text, out, rate):
    from kokoro_onnx import Kokoro
    import soundfile as sf

    _ensure_model()
    speed = 1.0 if rate in (None, "+8%") else 1.25
    kokoro = Kokoro(MODEL, VOICES)
    samples, sr = kokoro.create(text, voice="pf_dora", speed=speed, lang="pt-br")
    wav = os.path.splitext(out)[0] + ".wav"
    sf.write(wav, samples, sr)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav,
                    "-c:a", "libmp3lame", "-b:a", "192k", out],
                   check=True)
    os.remove(wav)
    return _ffprobe_dur(out)


def narrate(text, out, rate=None):
    rate = rate or RATE
    errors = []
    engines = ["kokoro"] if ENGINE == "kokoro" else ["edge", "kokoro"]
    for eng in engines:
        try:
            if eng == "edge":
                dur = _narrate_edge(text, out, rate)
            else:
                dur = _narrate_kokoro(text, out, rate)
            print(f"  narração: {out} ({dur:.1f}s, {eng}, voz "
                  f"{VOICE if eng == 'edge' else 'pf_dora'})")
            return dur
        except Exception as e:  # noqa: BLE001 - tenta o próximo motor
            errors.append(f"{eng}: {e}")
            print(f"  narração via {eng} falhou: {e}")
    raise RuntimeError("nenhum motor de TTS funcionou: " + " | ".join(errors))


if __name__ == "__main__":
    import sys
    narrate(sys.argv[1], sys.argv[2])
