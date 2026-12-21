"""Ambil metadata & teks sumber riset (Crossref / OpenAlex / URL / PDF).

Input (environment variable):
    DOI_INPUT   DOI atau judul publikasi
    URL_INPUT   URL artikel / PDF
    TEXT_INPUT  abstrak manual

Output: data/raw/<slug>.json, data/processed/<slug>.json, data/processed/latest_research.json
"""

import json
import os
import re
import sys
from datetime import datetime, timezone
from html import unescape
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import requests
from pypdf import PdfReader

REPO_ROOT = Path(__file__).resolve().parent.parent
MAX_SOURCE_CHARS = 8000
API_HEADERS = {"User-Agent": "CEOIDI-ITB-Automation/1.0 (GitHub Actions)"}
WEB_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; CEOIDI-ITB-Automation/1.0)"}
DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$")


def normalize_doi(raw: str) -> str:
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", (raw or "").strip(), flags=re.IGNORECASE).strip()


def make_slug(identifier: str, url: str, fallback_text: str) -> str:
    seed = identifier or url or (fallback_text[:40] if fallback_text else "ceoidi_riset")
    return re.sub(r"[^a-z0-9]+", "_", seed.lower()).strip("_") or "ceoidi_riset"


def clean_html_text(raw_html: str) -> str:
    text = re.sub(
        r"<(script|style|noscript|head)[^>]*>.*?</\1>",
        " ",
        raw_html or "",
        flags=re.IGNORECASE | re.DOTALL,
    )
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def reconstruct_openalex_abstract(inverted_index: dict) -> str:
    positions = {i: word for word, idxs in (inverted_index or {}).items() for i in idxs}
    return " ".join(positions[i] for i in sorted(positions)).strip()


def extract_pdf_text(pdf_bytes: bytes, max_chars: int = MAX_SOURCE_CHARS) -> str:
    chunks, total = [], 0
    for page in PdfReader(BytesIO(pdf_bytes)).pages:
        page_text = (page.extract_text() or "").strip()
        if page_text:
            chunks.append(page_text)
            total += len(page_text)
            if total >= max_chars:
                break
    return re.sub(r"[ \t]+", " ", "\n\n".join(chunks)).strip()[:max_chars]


def fetch_crossref(doi: str) -> dict:
    resp = requests.get(
        f"https://api.crossref.org/works/{quote(doi, safe='')}",
        headers=API_HEADERS,
        timeout=20,
    )
    resp.raise_for_status()
    message = resp.json().get("message", {}) or {}
    titles = message.get("title") or []
    return {
        "title": titles[0] if titles else "",
        "abstract": clean_html_text(message.get("abstract") or ""),
    }


def fetch_openalex(doi: str) -> dict:
    resp = requests.get(
        f"https://api.openalex.org/works/https://doi.org/{quote(doi, safe='/')}",
        headers=API_HEADERS,
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json() or {}
    return {
        "title": data.get("title") or "",
        "abstract": reconstruct_openalex_abstract(data.get("abstract_inverted_index") or {}),
    }


def fetch_webpage_or_pdf_excerpt(url: str) -> str:
    resp = requests.get(url, headers=WEB_HEADERS, timeout=30, allow_redirects=True)
    resp.raise_for_status()
    content_type = (resp.headers.get("Content-Type") or "").lower()
    is_pdf = (
        "application/pdf" in content_type
        or (resp.url or url).lower().split("?")[0].endswith(".pdf")
        or resp.content[:4] == b"%PDF"
    )
    if is_pdf:
        print(f"Terdeteksi dokumen PDF dari: {resp.url}")
        return extract_pdf_text(resp.content)
    return clean_html_text(resp.text)[:4000]


def fetch_metadata(fetcher, doi: str, label: str) -> dict:
    try:
        return fetcher(doi)
    except Exception as exc:
        print(f"Peringatan: gagal mengambil metadata {label} ({exc})")
        return {}


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    # Kolom "doi" di workflow juga dipakai untuk judul; hanya string berpola DOI yang dikirim ke API.
    doi_or_title = normalize_doi(os.environ.get("DOI_INPUT", ""))
    url = (os.environ.get("URL_INPUT", "") or "").strip()
    manual_text = (os.environ.get("TEXT_INPUT", "") or "").strip()

    if not (doi_or_title or url or manual_text):
        sys.exit("Tidak ada input: isi minimal salah satu dari DOI/judul, URL, atau teks abstrak.")

    is_doi = bool(DOI_PATTERN.match(doi_or_title))
    doi = doi_or_title if is_doi else ""
    title_hint = "" if is_doi else doi_or_title
    slug = make_slug(doi_or_title, url, manual_text)

    crossref = fetch_metadata(fetch_crossref, doi, "Crossref") if doi else {}
    openalex = {}
    if doi and not (crossref.get("title") and crossref.get("abstract")):
        openalex = fetch_metadata(fetch_openalex, doi, "OpenAlex")

    title = crossref.get("title") or openalex.get("title") or title_hint or slug
    abstract = crossref.get("abstract") or openalex.get("abstract") or ""

    doi_url = f"https://doi.org/{doi}" if doi else ""
    target_url = url or doi_url
    page_excerpt = ""
    if target_url and (not abstract or target_url.lower().endswith(".pdf")):
        try:
            page_excerpt = fetch_webpage_or_pdf_excerpt(target_url)
        except Exception as exc:
            print(f"Peringatan: gagal mengambil cuplikan URL {target_url} ({exc})")

    source_text = "\n\n".join(p for p in (manual_text, abstract, page_excerpt) if p).strip()
    if not source_text:
        print("Peringatan: teks sumber kosong. Draf hanya akan berdasar judul; isi URL atau abstrak manual.")

    raw_dir = REPO_ROOT / "data" / "raw"
    processed_dir = REPO_ROOT / "data" / "processed"
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    raw_path = raw_dir / f"{slug}.json"
    write_json(
        raw_path,
        {
            "research_id": slug,
            "doi": doi,
            "doi_url": doi_url,
            "url": url,
            "title": title,
            "manual_text": manual_text,
            "abstract": abstract,
            "url_excerpt": page_excerpt,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        },
    )

    processed_path = processed_dir / f"{slug}.json"
    write_json(
        processed_path,
        {
            "research_id": slug,
            "doi": doi,
            "url": target_url,
            "title": title,
            "source_text_length": len(source_text),
            "source_text": source_text[:MAX_SOURCE_CHARS],
            "status": "ready_for_draft_generation" if source_text else "missing_source_text",
        },
    )

    write_json(
        processed_dir / "latest_research.json",
        {"latest_slug": slug, "processed_file": str(processed_path.relative_to(REPO_ROOT))},
    )

    print(f"Tersimpan: {raw_path.relative_to(REPO_ROOT)}")
    print(f"Tersimpan: {processed_path.relative_to(REPO_ROOT)}")
    print(f"Judul: {title}")
    print(f"Panjang teks sumber: {len(source_text)} karakter")


if __name__ == "__main__":
    main()
