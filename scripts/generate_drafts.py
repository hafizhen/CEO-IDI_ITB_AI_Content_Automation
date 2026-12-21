"""Susun paket draf konten (teks, IG carousel, video) dari riset terbaru memakai Gemini.

Input : data/processed/latest_research.json -> data/processed/<slug>.json, prompts/*.md
Output: outputs/drafts/<slug>/draft_bundle.json dan review_package.md
Env   : GEMINI_API_KEY (wajib), GEMINI_MODELS (opsional, daftar model dipisah koma)
"""

import json
import os
from pathlib import Path
from typing import List

from google import genai
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parent.parent

# Urutan fallback: model pertama yang berhasil dipakai. Ubah lewat env GEMINI_MODELS tanpa edit kode.
DEFAULT_MODELS = (
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.1-pro-preview",
    "gemini-3-flash-preview",
    "gemini-4-hydrogen",
)

DEFAULT_PERSONA = (
    "Kamu adalah asisten komunikasi riset CEO-IDI ITB yang menerjemahkan riset ilmu teknologi "
    "dan kebumian ITB ke bahasa ringan, jelas, akurat secara ilmiah, dan menarik bagi masyarakat umum.\n\n"
    "Guardrail wajib:\n"
    "- Jangan mengarang fakta, angka, metode, kutipan, referensi, afiliasi, atau "
    "kesimpulan yang tidak didukung sumber.\n"
    "- Jangan mengubah korelasi menjadi sebab-akibat atau melebih-lebihkan "
    "kepastian dan dampak temuan.\n"
    "- Jangan memakai pengetahuan di luar materi sumber untuk mengisi informasi "
    "yang hilang; tandai bagian yang perlu diverifikasi manusia.\n"
    "- Jangan menyertakan data pribadi sensitif, rahasia, atau kredensial.\n"
    "- Jangan menyatakan draf sudah disetujui atau siap dipublikasikan; semua "
    "keluaran wajib ditinjau manusia."
)
NO_SOURCE_NOTE = (
    "(Abstrak/teks belum tersedia otomatis; gunakan judul & DOI untuk menyusun kerangka awal "
    "tanpa mengarang angka/fakta spesifik yang tidak ada.)"
)


class CarouselSlide(BaseModel):
    slide_number: int
    headline: str
    body_text: str
    visual_prompt: str


class VideoScene(BaseModel):
    scene_number: int
    duration_sec: int
    narration: str
    visual_cue: str


class ContentDraftBundle(BaseModel):
    research_title_id: str = Field(description="Judul ramah publik dalam bahasa Indonesia")
    core_takeaway: str = Field(description="Ringkasan temuan utama secara jelas dan akurat")
    analogy_for_public: str = Field(description="Analogi sehari-hari untuk istilah teknis riset")
    caption_and_x_thread: str = Field(description="Draf caption dan thread dengan bahasa ringan & edukatif")
    ig_carousel_slides: List[CarouselSlide] = Field(description="Rencana slide IG carousel dan arahan visual")
    video_script_scenes: List[VideoScene] = Field(description="Skrip narasi video per adegan dan visual cue")


def read_prompt(rel_path: str, default: str = "") -> str:
    path = REPO_ROOT / rel_path
    content = path.read_text(encoding="utf-8").strip() if path.exists() else ""
    return content or default


def load_research() -> dict:
    latest_file = REPO_ROOT / "data" / "processed" / "latest_research.json"
    if not latest_file.exists():
        raise FileNotFoundError(
            "data/processed/latest_research.json tidak ditemukan. Jalankan fetch_research.py dulu."
        )
    latest = json.loads(latest_file.read_text(encoding="utf-8"))
    return json.loads((REPO_ROOT / latest["processed_file"]).read_text(encoding="utf-8"))


def build_prompt(research: dict) -> str:
    persona = read_prompt("prompts/system_persona.md", DEFAULT_PERSONA)
    ig_guide = read_prompt("prompts/ig_carousel.md")
    x_guide = read_prompt("prompts/x_thread.md")
    return f"""
{persona}

Panduan Format IG Carousel (jika ada):
{ig_guide}

Panduan Format Thread / Caption (jika ada):
{x_guide}

Data Riset yang Diproses:
- ID Riset: {research.get("research_id")}
- DOI: {research.get("doi")}
- URL: {research.get("url")}
- Judul Asli: {research.get("title")}
- Materi Abstrak / Teks Sumber:
{research.get("source_text") or NO_SOURCE_NOTE}

Tugas:
Susun paket draf konten media sosial CEO-IDI ITB yang mencakup:
1. Ringkasan inti & analogi sehari-hari yang tetap setia pada akurasi ilmiah.
2. Teks (caption & thread).
3. Gambar (rencana slide IG carousel + visual prompt).
4. Video (skrip narasi per scene + visual cue).
"""


def generate_bundle(client: genai.Client, prompt: str) -> dict:
    env_models = os.environ.get("GEMINI_MODELS", "")
    models = [m.strip() for m in env_models.split(",") if m.strip()] or list(DEFAULT_MODELS)
    last_error = None
    for model_name in models:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": ContentDraftBundle,
                },
            )
            result = json.loads(response.text)
            result["model_used"] = model_name
            return result
        except Exception as exc:
            last_error = exc
            print(f"Model {model_name} gagal/tidak tersedia ({exc}), mencoba model berikutnya...")
    raise RuntimeError(f"Semua model gagal menghasilkan draf: {last_error}")


def build_review_markdown(bundle: dict, slug: str, source_length: int) -> str:
    lines = [
        f"# Draf Konten CEO-IDI ITB — {bundle.get('research_title_id', slug)}",
        "",
        f"- **Model:** `{bundle.get('model_used')}`",
        "- **Status Review:** `pending_human_review`",
        "",
    ]
    if source_length == 0:
        lines += [
            "> ⚠️ **Teks sumber kosong** — draf disusun hanya dari judul. "
            "Semua angka/klaim wajib diverifikasi ke publikasi asli sebelum tayang.",
            "",
        ]
    lines += [
        "## Inti Riset & Analogi Publik",
        bundle.get("core_takeaway", ""),
        "",
        "**Analogi Sehari-hari:**",
        bundle.get("analogy_for_public", ""),
        "",
        "## Cabang Teks (Caption & Thread)",
        bundle.get("caption_and_x_thread", ""),
        "",
        "## Cabang Gambar (IG Carousel)",
    ]
    for slide in bundle.get("ig_carousel_slides", []):
        lines += [
            f"### Slide {slide.get('slide_number')}: {slide.get('headline')}",
            slide.get("body_text", ""),
            f"- *Visual Prompt:* {slide.get('visual_prompt', '')}",
            "",
        ]
    lines.append("## Cabang Video (Skrip & Scene)")
    for scene in bundle.get("video_script_scenes", []):
        lines += [
            f"### Scene {scene.get('scene_number')} ({scene.get('duration_sec')}s)",
            f"- **Narasi:** {scene.get('narration', '')}",
            f"- **Visual Cue:** {scene.get('visual_cue', '')}",
            "",
        ]
    return "\n".join(lines)


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY belum terpasang di GitHub Secrets.")

    research = load_research()
    source_length = len(research.get("source_text") or "")

    bundle = generate_bundle(genai.Client(api_key=api_key), build_prompt(research))
    bundle["source_text_length"] = source_length

    slug = research["research_id"]
    draft_dir = REPO_ROOT / "outputs" / "drafts" / slug
    draft_dir.mkdir(parents=True, exist_ok=True)
    (draft_dir / "draft_bundle.json").write_text(
        json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (draft_dir / "review_package.md").write_text(
        build_review_markdown(bundle, slug, source_length), encoding="utf-8"
    )
    print(f"Paket draf tersimpan di: {draft_dir.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
