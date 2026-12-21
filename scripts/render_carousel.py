"""Render carousel Instagram / Facebook / TikTok (HTML + CSS) dari draf yang sudah ada.

Sumber data:
    outputs/drafts/<slug>/draft_bundle.json   slide, judul publik, caption
    data/processed/<slug>.json                judul asli, DOI/URL (untuk slide penutup), opsional
    assets/carousel/<slug>/slide_01.png       gambar latar per slide, opsional (png/jpg/webp)

Output:
    outputs/carousel/<slug>/index.html
    outputs/carousel/<slug>/{instagram,facebook,tiktok}.html
    outputs/carousel/<slug>/png/<platform>/slide_NN.png      (hanya dengan --png)

Contoh:
    python scripts/render_carousel.py                 # riset terbaru (latest_research.json)
    python scripts/render_carousel.py --slug <slug>   # satu riset tertentu
    python scripts/render_carousel.py --all --png     # semua draf + ekspor PNG

Hanya memakai pustaka standar. Ekspor PNG butuh: pip install playwright && playwright install chromium
Warna merek ada di THEME; ubah di sana untuk menyesuaikan identitas visual.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DRAFTS_DIR = REPO_ROOT / "outputs" / "drafts"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
OUT_DIR = REPO_ROOT / "outputs" / "carousel"
ASSETS_DIR = REPO_ROOT / "assets" / "carousel"

BRAND = "CEO-IDI ITB"
IMAGE_EXTS = ("png", "jpg", "jpeg", "webp")

# Palet awal (placeholder); sesuaikan dengan panduan identitas visual CEO-IDI ITB / IDEO.
THEME = {
    "bg_1": "#0a2540",
    "bg_2": "#12507b",
    "accent": "#ffc83d",
    "ink": "#ffffff",
    "muted": "rgba(255,255,255,.80)",
}


@dataclass(frozen=True)
class Platform:
    key: str
    label: str
    width: int
    height: int
    pad_top: int
    pad_right: int
    pad_bottom: int
    pad_left: int
    type_scale: float  # pengali ukuran huruf


# TikTok: bantalan atas/bawah/kanan lebih besar agar teks tidak tertutup UI aplikasi
# (caption, tombol suka/komentar). Angkanya perkiraan; sesuaikan setelah uji di aplikasi.
PLATFORMS = {
    "instagram": Platform("instagram", "Instagram", 1080, 1350, 96, 90, 110, 90, 1.0),
    "facebook": Platform("facebook", "Facebook", 1080, 1080, 80, 80, 90, 80, 0.88),
    "tiktok": Platform("tiktok", "TikTok", 1080, 1920, 230, 160, 420, 80, 1.05),
}

# (panjang teks maksimum, ukuran px) -> dipilih otomatis agar teks panjang tetap muat
HEADLINE_TIERS = [(38, 80), (60, 70), (90, 60), (10_000, 52)]
COVER_TIERS = [(38, 98), (60, 86), (90, 74), (10_000, 62)]
BODY_TIERS = [(100, 48), (170, 42), (250, 37), (10_000, 33)]

DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*(?:\s?(?:%|(?:km3|km²|km|mm|cm|m|ha)\b))?")
ANCHORS = [("100%", "0%"), ("0%", "100%"), ("100%", "100%"), ("0%", "0%")]


# ---------------------------------------------------------------- helpers
def pick_size(text: str, tiers: list[tuple[int, int]], scale: float) -> int:
    for limit, px in tiers:
        if len(text) <= limit:
            return round(px * scale)
    return round(tiers[-1][1] * scale)


def esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def rich(text: str) -> str:
    """Escape HTML, lalu tebalkan angka penting (berunit, desimal, atau >= 3 digit)."""

    def mark(m: re.Match) -> str:
        s = m.group(0)
        if re.search(r"[%a-z²]|[.,]|\d{3}", s):
            return f'<span class="num">{s.replace(" ", "&nbsp;")}</span>'
        return s

    return NUMBER_RE.sub(mark, html.escape(text or "", quote=False))


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def find_slide_image(slug: str, index: int, from_dir: Path) -> str:
    for ext in IMAGE_EXTS:
        candidate = ASSETS_DIR / slug / f"slide_{index:02d}.{ext}"
        if candidate.exists():
            return Path(os.path.relpath(candidate, from_dir)).as_posix()
    return ""


def source_info(processed: dict) -> dict:
    """Judul asli + tautan sumber. Data lama menyimpan judul di kolom 'doi', jadi cek polanya."""
    doi_field = (processed.get("doi") or "").strip()
    is_doi = bool(DOI_RE.match(doi_field))
    title = processed.get("title", "")
    if " " not in title:  # title berisi slug (data lama) -> pakai teks judul dari kolom doi jika ada
        title = doi_field if doi_field and not is_doi else ""
    if is_doi:
        ref = f"doi.org/{doi_field}"
    else:
        ref = re.sub(r"^https?://", "", processed.get("url", "") or "").rstrip("/")
    return {"title": title, "ref": ref}


# ---------------------------------------------------------------- rendering
def render_slide(slide: dict, index: int, total: int, p: Platform, ctx: dict) -> str:
    kind = "cover" if index == 1 else "cta" if index == total else "content"
    headline = (slide.get("headline") or "").strip()
    body = (slide.get("body_text") or "").strip()

    head_px = pick_size(headline, COVER_TIERS if kind == "cover" else HEADLINE_TIERS, p.type_scale)
    body_px = pick_size(body, BODY_TIERS, p.type_scale)

    ax, ay = ANCHORS[index % len(ANCHORS)]
    image = find_slide_image(ctx["slug"], index, ctx["html_dir"])
    style = f"--ax:{ax};--ay:{ay};"
    if image:
        style += f"--img:url('{esc(image)}');"

    dots = "".join(f'<i class="{"on" if i == index else ""}"></i>' for i in range(1, total + 1))

    kicker = ""
    if kind == "cover" and ctx["public_title"]:
        kicker = f'<p class="kicker">{esc(ctx["public_title"])}</p>'

    source = ""
    if kind == "cta" and (ctx["source"]["title"] or ctx["source"]["ref"]):
        parts = []
        if ctx["source"]["title"]:
            parts.append(f"<strong>{esc(ctx['source']['title'])}</strong>")
        if ctx["source"]["ref"]:
            parts.append(f"<span>{esc(ctx['source']['ref'])}</span>")
        source = f'<div class="source"><small>Sumber riset</small>{"".join(parts)}</div>'

    ghost = f'<span class="ghost">{index:02d}</span>' if kind == "content" else ""
    hint = "Simpan &amp; bagikan" if kind == "cta" else "Geser &rarr;"
    visual_prompt = esc(slide.get("visual_prompt", ""))

    return f"""
<section class="slide {kind}{' has-img' if image else ''}" data-slide="{index}" data-visual-prompt="{visual_prompt}" style="{style}">
  {ghost}
  <div class="top"><span class="brand">{esc(BRAND)}</span><span class="dots">{dots}</span></div>
  <div class="main">
    {kicker}
    <h2 style="font-size:{head_px}px">{rich(headline)}</h2>
    <p class="body" style="font-size:{body_px}px">{rich(body)}</p>
    {source}
  </div>
  <div class="foot"><span>{index:02d} / {total:02d}</span><span>{hint}</span></div>
</section>"""


def build_css(p: Platform) -> str:
    t = THEME
    return f"""
:root{{--bg1:{t['bg_1']};--bg2:{t['bg_2']};--accent:{t['accent']};--ink:{t['ink']};--muted:{t['muted']};
--w:{p.width}px;--h:{p.height}px;--pt:{p.pad_top}px;--pr:{p.pad_right}px;--pb:{p.pad_bottom}px;--pl:{p.pad_left}px}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#0d1117;color:#e6edf3;font-family:Inter,"Segoe UI","Helvetica Neue",Arial,"Noto Sans",sans-serif;padding:28px}}
.bar{{max-width:1200px;margin:0 0 20px}}
.bar h1{{font-size:20px;margin-bottom:6px}}
.bar p{{font-size:14px;color:#9da7b3}}
.bar .warn{{margin-top:10px;padding:10px 14px;border-left:4px solid var(--accent);background:#2a2411;color:#ffe9a6;border-radius:4px}}
.deck{{display:flex;flex-wrap:wrap;gap:28px;zoom:.34}}
.slide{{position:relative;flex:none;width:var(--w);height:var(--h);overflow:hidden;display:flex;flex-direction:column;
padding:var(--pt) var(--pr) var(--pb) var(--pl);color:var(--ink);
background:linear-gradient(160deg,var(--bg1),var(--bg2))}}
.slide.has-img{{background:linear-gradient(180deg,rgba(8,25,45,.55),rgba(8,25,45,.90)),var(--img) center/cover no-repeat}}
.slide::before{{content:"";position:absolute;width:1500px;height:1500px;border-radius:50%;
left:calc(var(--ax) - 750px);top:calc(var(--ay) - 750px);
background:repeating-radial-gradient(circle,transparent 0 34px,rgba(255,255,255,.07) 34px 37px)}}
.slide>*{{position:relative;z-index:1}}
.ghost{{position:absolute!important;right:60px;bottom:90px;font-size:420px;font-weight:800;line-height:1;color:rgba(255,255,255,.05);z-index:0!important}}
.top{{display:flex;justify-content:space-between;align-items:center;font-size:28px;font-weight:700;letter-spacing:.06em}}
.brand{{color:var(--accent)}}
.dots{{display:flex;gap:8px}}
.dots i{{display:block;width:34px;height:8px;border-radius:4px;background:rgba(255,255,255,.28)}}
.dots i.on{{background:var(--accent)}}
.main{{flex:1;min-height:0;overflow:hidden;display:flex;flex-direction:column;justify-content:center;gap:34px}}
.cover .main{{justify-content:flex-end}}
.kicker{{align-self:flex-start;font-size:28px;font-weight:600;padding:12px 24px;border-radius:999px;
background:rgba(255,200,61,.16);color:var(--accent);line-height:1.3}}
h2{{font-weight:800;line-height:1.1;letter-spacing:-.01em;text-wrap:balance}}
h2::after{{content:"";display:block;width:120px;height:10px;border-radius:5px;background:var(--accent);margin-top:34px}}
.body{{line-height:1.45;color:var(--muted)}}
.num{{color:var(--accent);font-weight:700}}
.source{{display:flex;flex-direction:column;gap:6px;padding:24px 28px;border-radius:20px;background:rgba(255,255,255,.10);
font-size:28px;line-height:1.35;word-break:break-word}}
.source small{{font-size:22px;letter-spacing:.12em;text-transform:uppercase;color:var(--accent)}}
.source span{{color:var(--muted)}}
.foot{{display:flex;justify-content:space-between;font-size:26px;color:var(--muted);padding-top:20px}}
"""


def build_page(platform: Platform, slides: list[dict], ctx: dict) -> str:
    total = len(slides)
    body = "".join(render_slide(s, i, total, platform, ctx) for i, s in enumerate(slides, 1))
    warn = (
        '<p class="warn">Teks sumber riset kosong: isi slide hanya berdasar judul. Verifikasi semua klaim sebelum tayang.</p>'
        if ctx["title_only"]
        else ""
    )
    title = esc(ctx["public_title"] or ctx["slug"])
    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(platform.label)} carousel · {title}</title>
<style>{build_css(platform)}</style>
</head>
<body>
<header class="bar">
  <h1>{esc(platform.label)} · {title}</h1>
  <p>{platform.width}×{platform.height}px · {total} slide · status: draf, perlu QA/QC manusia sebelum tayang</p>
  {warn}
</header>
<main class="deck">{body}
</main>
</body>
</html>
"""


def build_index(ctx: dict, platforms: list[Platform], caption: str, total: int) -> str:
    links = "".join(
        f'<li><a href="{p.key}.html">{esc(p.label)}</a> · {p.width}×{p.height}px</li>' for p in platforms
    )
    warn = (
        '<p class="warn">Teks sumber riset kosong: verifikasi semua klaim sebelum tayang.</p>'
        if ctx["title_only"]
        else ""
    )
    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Carousel · {esc(ctx['public_title'] or ctx['slug'])}</title>
<style>
body{{font-family:Inter,"Segoe UI",Arial,sans-serif;background:#0d1117;color:#e6edf3;max-width:760px;margin:40px auto;padding:0 20px;line-height:1.5}}
a{{color:#ffc83d}} .warn{{padding:10px 14px;border-left:4px solid #ffc83d;background:#2a2411;color:#ffe9a6;border-radius:4px}}
pre{{white-space:pre-wrap;background:#161b22;padding:16px;border-radius:8px;font:inherit}}
</style>
</head>
<body>
<h1>{esc(ctx['public_title'] or ctx['slug'])}</h1>
<p>{total} slide · draf, perlu QA/QC manusia sebelum tayang</p>
{warn}
<ul>{links}</ul>
<h2>Draf caption &amp; thread</h2>
<pre>{esc(caption)}</pre>
</body>
</html>
"""


# ---------------------------------------------------------------- PNG export
def export_png(html_path: Path, out_dir: Path, p: Platform) -> list[str]:
    """Simpan tiap slide sebagai PNG. Mengembalikan daftar slide yang teksnya terpotong."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Ekspor PNG butuh: pip install playwright && playwright install chromium")

    out_dir.mkdir(parents=True, exist_ok=True)
    clipped = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": p.width + 80, "height": p.height + 80})
        page.goto(html_path.resolve().as_uri())
        page.add_style_tag(content=".deck{zoom:1!important}")
        for i, el in enumerate(page.query_selector_all(".slide"), 1):
            if el.evaluate("e => { const m = e.querySelector('.main'); return m.scrollHeight > m.clientHeight + 2; }"):
                clipped.append(f"{p.key} slide {i}")
            el.screenshot(path=str(out_dir / f"slide_{i:02d}.png"))
        browser.close()
    return clipped


# ---------------------------------------------------------------- orchestration
def render_research(slug: str, platform_keys: list[str], png: bool) -> list[str]:
    bundle = read_json(DRAFTS_DIR / slug / "draft_bundle.json")
    slides = sorted(bundle.get("ig_carousel_slides") or [], key=lambda s: s.get("slide_number", 0))
    if not slides:
        sys.exit(f"Draf '{slug}' tidak punya ig_carousel_slides (cek outputs/drafts/{slug}/draft_bundle.json).")

    processed = read_json(PROCESSED_DIR / f"{slug}.json")
    title_only = (processed.get("source_text_length") if processed else bundle.get("source_text_length")) == 0

    out_dir = OUT_DIR / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    ctx = {
        "slug": slug,
        "html_dir": out_dir,
        "public_title": bundle.get("research_title_id", ""),
        "source": source_info(processed),
        "title_only": title_only,
    }

    chosen = [PLATFORMS[k] for k in platform_keys]
    clipped = []
    for p in chosen:
        page_path = out_dir / f"{p.key}.html"
        page_path.write_text(build_page(p, slides, ctx), encoding="utf-8")
        print(f"  {page_path.relative_to(REPO_ROOT)}")
        if png:
            clipped += export_png(page_path, out_dir / "png" / p.key, p)
    (out_dir / "index.html").write_text(
        build_index(ctx, chosen, bundle.get("caption_and_x_thread", ""), len(slides)), encoding="utf-8"
    )
    if title_only:
        print("  PERINGATAN: teks sumber kosong, verifikasi klaim sebelum tayang.")
    return [f"{slug}: {c}" for c in clipped]


def resolve_slugs(args: argparse.Namespace) -> list[str]:
    if args.all:
        return sorted(p.parent.name for p in DRAFTS_DIR.glob("*/draft_bundle.json"))
    if args.slug:
        return [args.slug]
    latest = read_json(PROCESSED_DIR / "latest_research.json").get("latest_slug")
    if not latest:
        sys.exit("data/processed/latest_research.json tidak ada. Pakai --slug <slug> atau --all.")
    return [latest]


def main() -> None:
    parser = argparse.ArgumentParser(description="Render carousel IG/Facebook/TikTok dari draf.")
    parser.add_argument("--slug", help="slug riset (nama folder di outputs/drafts)")
    parser.add_argument("--all", action="store_true", help="render semua draf yang ada")
    parser.add_argument("--platforms", nargs="+", choices=list(PLATFORMS), default=list(PLATFORMS))
    parser.add_argument("--png", action="store_true", help="ekspor tiap slide ke PNG (butuh Playwright)")
    args = parser.parse_args()

    all_clipped = []
    for slug in resolve_slugs(args):
        print(f"Render: {slug}")
        all_clipped += render_research(slug, args.platforms, args.png)

    if all_clipped:
        print("\nTeks terpotong (perpendek teks atau kecilkan ukuran huruf):")
        for item in all_clipped:
            print(f"  - {item}")


if __name__ == "__main__":
    main()
