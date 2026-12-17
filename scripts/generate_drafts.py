import json
import os
from pathlib import Path
from typing import List

from google import genai
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parent.parent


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


def read_prompt_optional(rel_path: str, default_text: str) -> str:
    full_path = REPO_ROOT / rel_path
    if full_path.exists():
        content = full_path.read_text(encoding="utf-8").strip()
        if content:
            return content
    return default_text


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY belum terpasang di GitHub Secrets.")

    processed_dir = REPO_ROOT / "data" / "processed"
    latest_file = processed_dir / "latest_research.json"
    if not latest_file.exists():
        raise FileNotFoundError("data/processed/latest_research.json tidak ditemukan. Jalankan fetch_research.py dulu.")

    latest_info = json.loads(latest_file.read_text(encoding="utf-8"))
    research_file = REPO_ROOT / latest_info["processed_file"]
    research_data = json.loads(research_file.read_text(encoding="utf-8"))

    persona = read_prompt_optional(
        "prompts/system_persona.md",
        "Kamu adalah asisten komunikasi riset CEO-IDI ITB yang menerjemahkan riset ilmu teknologi dan kebumian ITB ke bahasa ringan, jelas, akurat secara ilmiah, dan menarik bagi masyarakat umum.",
    )
    ig_guide = read_prompt_optional("prompts/ig_carousel.md", "")
    x_guide = read_prompt_optional("prompts/x_thread.md", "")

    client = genai.Client(api_key=api_key)

    prompt = f"""
{persona}

Panduan Format IG Carousel (jika ada):
{ig_guide}

Panduan Format Thread / Caption (jika ada):
{x_guide}

Data Riset yang Diproses:
- ID Riset: {research_data.get("research_id")}
- DOI: {research_data.get("doi")}
- URL: {research_data.get("url")}
- Judul Asli: {research_data.get("title")}
- Materi Abstrak / Teks Sumber:
{research_data.get("source_text") or "(Abstrak/teks belum tersedia otomatis; gunakan judul & DOI untuk menyusun kerangka awal tanpa mengarang angka/fakta spesifik yang tidak ada.)"}

Tugas:
Susun paket draf konten media sosial CEO-IDI ITB yang mencakup:
1. Ringkasan inti & analogi sehari-hari yang tetap setia pada akurasi ilmiah.
2. Teks (caption & thread).
3. Gambar (rencana slide IG carousel + visual prompt).
4. Video (skrip narasi per scene + visual cue).
"""

    models_to_try = [
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3.1-pro-preview",
        "gemini-3-flash-preview",
        "gemini-4-hydrogen",
    ]
    last_error = None
    parsed_result = None

    for model_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": ContentDraftBundle,
                },
            )
            parsed_result = json.loads(response.text)
            parsed_result["model_used"] = model_name
            break
        except Exception as exc:
            last_error = exc
            print(f"Model {model_name} gagal/tidak tersedia ({exc}), mencoba model berikutnya...")

    if parsed_result is None:
        raise RuntimeError(f"Semua model gagal menghasilkan draf: {last_error}")

    slug = research_data["research_id"]
    draft_dir = REPO_ROOT / "outputs" / "drafts" / slug
    draft_dir.mkdir(parents=True, exist_ok=True)

    (draft_dir / "draft_bundle.json").write_text(
        json.dumps(parsed_result, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    markdown_lines = [
        f"# Draf Konten CEO-IDI ITB — {parsed_result.get('research_title_id', slug)}",
        "",
        f"- **Model:** `{parsed_result.get('model_used')}`",
        f"- **Status Review:** `pending_human_review`",
        "",
        "## Inti Riset & Analogi Publik",
        parsed_result.get("core_takeaway", ""),
        "",
        "**Analogi Sehari-hari:**",
        parsed_result.get("analogy_for_public", ""),
        "",
        "## Cabang Teks (Caption & Thread)",
        parsed_result.get("caption_and_x_thread", ""),
        "",
        "## Cabang Gambar (IG Carousel)",
    ]

    for slide in parsed_result.get("ig_carousel_slides", []):
        markdown_lines.extend([
            f"### Slide {slide.get('slide_number')}: {slide.get('headline')}",
            slide.get("body_text", ""),
            f"- *Visual Prompt:* {slide.get('visual_prompt', '')}",
            "",
        ])

    markdown_lines.append("## Cabang Video (Skrip & Scene)")
    for scene in parsed_result.get("video_script_scenes", []):
        markdown_lines.extend([
            f"### Scene {scene.get('scene_number')} ({scene.get('duration_sec')}s)",
            f"- **Narasi:** {scene.get('narration', '')}",
            f"- **Visual Cue:** {scene.get('visual_cue', '')}",
            "",
        ])

    review_md = draft_dir / "review_package.md"
    review_md.write_text("\n".join(markdown_lines), encoding="utf-8")
    print(f"Paket draf tersimpan di: {draft_dir.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
