#!/usr/bin/env python3
"""Monta o Reels do Achadinhos (1080x1920, 30s) com ffmpeg, no mesmo
estilo do pipeline da Babado (build.sh): 6 segmentos de 5s com zoom
in/out alternando as fotos, manchetes grandes na tela por trecho,
selo no topo e fonte/CTA no rodapé, narração por trás.

Diferenças para a Babado: as manchetes são renderizadas com PIL em
PNGs transparentes (evita os escapes do drawtext do ffmpeg) e o
segmento final usa o pôster do produto. A marca Mercado Livre aparece
no topo, nas manchetes e na narração. O gerador
claude-short-video-generator NÃO é usado (proibido pelo Andre).
"""
import os
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

YELLOW = (255, 230, 0)
BLUE = (45, 50, 119)
RED = (227, 6, 19)
WHITE = (255, 255, 255)

W, H = 1080, 1920
SEG = 5
NSEG = 6
DUR = 30


def _font(size, bold=True):
    return ImageFont.truetype(BOLD if bold else REG, size)


def _wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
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


def _draw_centered(img, lines, y, fnt, fill, stroke=6):
    d = ImageDraw.Draw(img)
    for line in lines:
        tw = d.textlength(line, font=fnt)
        d.text(((W - tw) // 2, y), line, font=fnt, fill=fill,
               stroke_width=stroke, stroke_fill=(0, 0, 0))
        y += int(fnt.size * 1.15)
    return y


def text_overlay(lines, y, size, fill, out):
    """PNG transparente 1080x1920 com as linhas de texto centralizadas."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fnt = _font(size)
    d = ImageDraw.Draw(img)
    wrapped = []
    for line in lines:
        wrapped += _wrap(d, line, fnt, W - 80)
    _draw_centered(img, wrapped, y, fnt, fill)
    img.save(out)
    return out


def bar_top(out):
    img = Image.new("RGBA", (W, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 110], fill=YELLOW + (255,))
    fnt = _font(48)
    txt = "ACHADINHOS DO MERCADO LIVRE"
    tw = d.textlength(txt, font=fnt)
    d.text(((W - tw) // 2, 28), txt, font=fnt, fill=BLUE)
    img.save(out)
    return out


def bar_bottom(out):
    img = Image.new("RGBA", (W, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 110], fill=(0, 0, 0, 217))
    fnt = _font(36, bold=False)
    txt = "Link na legenda  •  Mercado Livre"
    tw = d.textlength(txt, font=fnt)
    d.text(((W - tw) // 2, 34), txt, font=fnt, fill=WHITE)
    img.save(out)
    return out


def poster_frame(poster_path, out):
    """Encaixa o pôster 1080x1350 num quadro 1080x1920 com fundo
    desfocado do próprio pôster."""
    poster = Image.open(poster_path).convert("RGB")
    bg = poster.resize((W, H))
    bg = bg.filter(ImageFilter.GaussianBlur(30))
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    bg = Image.blend(bg, dark, 0.35)
    fit = poster.copy()
    fit.thumbnail((W, 1350))
    bg.paste(fit, ((W - fit.size[0]) // 2, (H - fit.size[1]) // 2))
    bg.save(out, "JPEG", quality=92)
    return out


def _run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg falhou: {' '.join(cmd)}\n{r.stderr[-2000:]}")
    return r


def _segment(img_path, out, zoom_in):
    zoom = "1.0+0.0015*on" if zoom_in else "1.12-0.0015*on"
    _run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-loop", "1",
          "-t", str(SEG), "-i", img_path, "-filter_complex",
          f"[0:v]scale=1620:2880:force_original_aspect_ratio=increase,"
          f"crop=1620:2880,zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':"
          f"y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,setsar=1,"
          f"format=yuv420p[v]",
          "-map", "[v]", "-c:v", "libx264", "-preset", "medium",
          "-crf", "20", "-pix_fmt", "yuv420p", out])


def build_reel(product, photo_path, people_photo_path, poster_path,
               narration_mp3, out, workdir):
    os.makedirs(workdir, exist_ok=True)
    # Imagens dos 6 segmentos: produto e pessoa alternando; o último é
    # o pôster (CTA). Sem foto de pessoa, repete a foto do produto.
    person = people_photo_path if people_photo_path else photo_path
    poster_jpg = poster_frame(poster_path, os.path.join(workdir, "seg-poster.jpg"))
    imgs = [photo_path, person, photo_path, person, photo_path, poster_jpg]
    segs = []
    for i, img_path in enumerate(imgs):
        seg = os.path.join(workdir, f"seg{i + 1}.mp4")
        _segment(img_path, seg, zoom_in=(i % 2 == 0))
        segs.append(seg)
    with open(os.path.join(workdir, "concat.txt"), "w") as f:
        for s in segs:
            # Caminhos relativos ao concat.txt (que está no workdir).
            f.write(f"file '{os.path.basename(s)}'\n")

    # Overlays de texto (PNGs transparentes).
    top = bar_top(os.path.join(workdir, "bar-top.png"))
    bottom = bar_bottom(os.path.join(workdir, "bar-bottom.png"))
    beat1 = text_overlay([product["headline1"]], 150, 78, WHITE,
                         os.path.join(workdir, "beat1.png"))
    beat2 = text_overlay([product["headline2"]], 150, 72, YELLOW,
                         os.path.join(workdir, "beat2.png"))
    beat3 = text_overlay(["COMPRA AGORA!", "LINK NA LEGENDA"], 150, 96, WHITE,
                         os.path.join(workdir, "beat3.png"))
    beat3b = text_overlay(["SEGUE A PÁGINA!"], 1560, 56, YELLOW,
                          os.path.join(workdir, "beat3b.png"))

    fc = (
        "[0:v][1:v]overlay=0:0[top];"
        "[top][2:v]overlay=0:1810[bot];"
        "[bot][3:v]overlay=0:0:enable='between(t,0,10)'[b1];"
        "[b1][4:v]overlay=0:0:enable='between(t,10,20)'[b2];"
        "[b2][5:v]overlay=0:0:enable='between(t,20,30)'[b3];"
        "[b3][6:v]overlay=0:0:enable='between(t,24,30)'[v];"
        "[7:a]loudnorm=I=-16:TP=-1.5:LRA=11,apad=whole_dur=30,atrim=0:30[a]"
    )
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
          "-i", os.path.join(workdir, "concat.txt"),
          "-i", top, "-i", bottom, "-i", beat1, "-i", beat2,
          "-i", beat3, "-i", beat3b, "-i", narration_mp3,
          "-filter_complex", fc,
          "-map", "[v]", "-map", "[a]", "-t", str(DUR), "-r", "30",
          "-c:v", "libx264", "-preset", "medium", "-crf", "20",
          "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
          "-movflags", "+faststart", out])
    size = os.path.getsize(out)
    print(f"  reels: {out} ({size / 1e6:.1f} MB)")
    return out


if __name__ == "__main__":
    import json
    import sys
    with open(sys.argv[1], encoding="utf-8") as f:
        product = json.load(f)
    build_reel(product, sys.argv[2],
               sys.argv[3] if sys.argv[3] != "-" else None,
               sys.argv[4], sys.argv[5], sys.argv[6], sys.argv[7])
