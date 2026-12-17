import json
import os
import re
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from urllib.parse import quote

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent


def normalize_doi(raw_doi: str) -> str:
    cleaned = (raw_doi or "").strip()
    cleaned = re.sub(r"^https?://(dx\.)?doi\.org/", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def make_slug(doi: str, url: str, fallback_text: str) -> str:
    seed = doi or url or (fallback_text[:40] if fallback_text else "ceoidi_riset")
    slug = re.sub(r"[^a-z0-9]+", "_", seed.lower()).strip("_")
    return slug or "ceoidi_riset"


def clean_html_text(raw_html: str) -> str:
    without_tags = re.sub(r"<[^>]+>", " ", raw_html or "")
    unescaped = unescape(without_tags)
    return re.sub(r"\s+", " ", unescaped).strip()


def fetch_crossref(doi: str) -> dict:
    if not doi:
        return {}
    endpoint = f"https://api.crossref.org/works/{quote(doi, safe='')}"
    headers = {"User-Agent": "CEOIDI-ITB-Automation/1.0 (GitHub Actions)"}
    resp = requests.get(endpoint, headers=headers, timeout=20)
    resp.raise_for_status()
    message = resp.json().get("message", {}) or {}
    titles = message.get("title") or []
    title = titles[0] if titles else ""
    abstract = clean_html_text(message.get("abstract") or "")
    return {
        "title": title,
        "abstract": abstract,
        "doi_url": f"https://doi.org/{doi}",
    }


def fetch_webpage_excerpt(url: str) -> str:
    if not url:
        return ""
    headers = {"User-Agent": "CEOIDI-ITB-Automation/1.0 (GitHub Actions)"}
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    text = clean_html_text(resp.text)
    return text[:4000]


def main() -> None:
    doi = normalize_doi(os.environ.get("DOI_INPUT", ""))
    url = (os.environ.get("URL_INPUT", "") or "").strip()
    manual_text = (os.environ.get("TEXT_INPUT", "") or "").strip()

    slug = make_slug(doi, url, manual_text)

    crossref_data = {"title": "", "abstract": "", "doi_url": ""}
    if doi:
        try:
            crossref_data = fetch_crossref(doi)
        except Exception as exc:
            print(f"Peringatan: gagal mengambil metadata Crossref ({exc})")

    page_excerpt = ""
    if url:
        try:
            page_excerpt = fetch_webpage_excerpt(url)
        except Exception as exc:
            print(f"Peringatan: gagal mengambil cuplikan URL {url} ({exc})")

    combined_source_text = "\n\n".join(
        part for part in [manual_text, crossref_data["abstract"], page_excerpt] if part
    ).strip()

    raw_dir = REPO_ROOT / "data" / "raw"
    processed_dir = REPO_ROOT / "data" / "processed"
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    raw_payload = {
        "research_id": slug,
        "doi": doi,
        "doi_url": crossref_data["doi_url"] or (f"https://doi.org/{doi}" if doi else ""),
        "url": url,
        "title": crossref_data["title"],
        "manual_text": manual_text,
        "abstract": crossref_data["abstract"],
        "url_excerpt": page_excerpt,
        "combined_text": combined_source_text,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }

    raw_path = raw_dir / f"{slug}.json"
    raw_path.write_text(json.dumps(raw_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    processed_payload = {
        "research_id": slug,
        "doi": doi,
        "url": url,
        "title": crossref_data["title"] or slug,
        "source_text_length": len(combined_source_text),
        "source_text": combined_source_text[:8000],
        "status": "ready_for_draft_generation",
    }

    processed_path = processed_dir / f"{slug}.json"
    processed_path.write_text(
        json.dumps(processed_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Simpan pointer riset terakhir agar generate_drafts.py tahu file mana yang diproses
    latest_path = processed_dir / "latest_research.json"
    latest_path.write_text(
        json.dumps({"latest_slug": slug, "processed_file": str(processed_path.relative_to(REPO_ROOT))}, indent=2),
        encoding="utf-8",
    )

    print(f"Tersimpan: {raw_path.relative_to(REPO_ROOT)}")
    print(f"Tersimpan: {processed_path.relative_to(REPO_ROOT)}")
    print(f"Panjang teks sumber: {len(combined_source_text)} karakter")


if __name__ == "__main__":
    main()
