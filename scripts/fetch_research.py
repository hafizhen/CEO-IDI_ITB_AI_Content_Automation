from datetime import datetime, timezone
from html import unescape
from io import BytesIO
import json
import os
from pathlib import Path
import re
from urllib.parse import quote

from pypdf import PdfReader
import requests

REPO_ROOT = Path(__file__).resolve().parent.parent


def normalize_doi(raw_doi: str) -> str:
  cleaned = (raw_doi or "").strip()
  cleaned = re.sub(
      r"^https?://(dx\.)?doi\.org/", "", cleaned, flags=re.IGNORECASE
  )
  return cleaned.strip()


def make_slug(doi: str, url: str, fallback_text: str) -> str:
  seed = doi or url or (fallback_text[:40] if fallback_text else "ceoidi_riset")
  slug = re.sub(r"[^a-z0-9]+", "_", seed.lower()).strip("_")
  return slug or "ceoidi_riset"


def clean_html_text(raw_html: str) -> str:
  text = re.sub(
      r"<(script|style|noscript|head)[^>]*>.*?</\1>",
      " ",
      raw_html or "",
      flags=re.IGNORECASE | re.DOTALL,
  )
  without_tags = re.sub(r"<[^>]+>", " ", text)
  unescaped = unescape(without_tags)
  return re.sub(r"\s+", " ", unescaped).strip()


def reconstruct_openalex_abstract(inverted_index: dict) -> str:
  if not inverted_index:
    return ""
  positions = {}
  for word, idxs in inverted_index.items():
    for i in idxs:
      positions[i] = word
  return " ".join(positions[i] for i in sorted(positions.keys())).strip()


def extract_pdf_text(pdf_bytes: bytes, max_chars: int = 8000) -> str:
  reader = PdfReader(BytesIO(pdf_bytes))
  chunks = []
  total_len = 0
  for page in reader.pages:
    page_text = (page.extract_text() or "").strip()
    if page_text:
      chunks.append(page_text)
      total_len += len(page_text)
      if total_len >= max_chars:
        break
  combined = "\n\n".join(chunks)
  return re.sub(r"[ \t]+", " ", combined).strip()[:max_chars]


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


def fetch_openalex(doi: str) -> dict:
  if not doi:
    return {}
  endpoint = f"https://api.openalex.org/works/https://doi.org/{quote(doi, safe='/')}"
  headers = {"User-Agent": "CEOIDI-ITB-Automation/1.0 (GitHub Actions)"}
  resp = requests.get(endpoint, headers=headers, timeout=20)
  resp.raise_for_status()
  data = resp.json() or {}
  title = data.get("title") or ""
  abstract = reconstruct_openalex_abstract(
      data.get("abstract_inverted_index") or {}
  )
  return {
      "title": title,
      "abstract": abstract,
  }


def fetch_webpage_or_pdf_excerpt(url: str) -> str:
  if not url:
    return ""
  headers = {"User-Agent": "Mozilla/5.0 (compatible; CEOIDI-ITB-Automation/1.0)"}
  resp = requests.get(url, headers=headers, timeout=30, allow_redirects=True)
  resp.raise_for_status()

  content_type = (resp.headers.get("Content-Type") or "").lower()
  final_url = (resp.url or url).lower()
  is_pdf = (
      "application/pdf" in content_type
      or final_url.split("?")[0].endswith(".pdf")
      or resp.content[:4] == b"%PDF"
  )

  if is_pdf:
    print(f"Terdeteksi dokumen PDF dari: {resp.url}")
    return extract_pdf_text(resp.content, max_chars=8000)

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

  openalex_data = {"title": "", "abstract": ""}
  if doi and (not crossref_data["abstract"] or not crossref_data["title"]):
    try:
      openalex_data = fetch_openalex(doi)
    except Exception as exc:
      print(f"Peringatan: gagal mengambil metadata OpenAlex ({exc})")

  title = crossref_data["title"] or openalex_data["title"] or slug
  abstract = crossref_data["abstract"] or openalex_data["abstract"]

  target_url = url or (f"https://doi.org/{doi}" if doi else "")
  page_excerpt = ""
  if target_url and (not abstract or target_url.lower().endswith(".pdf")):
    try:
      page_excerpt = fetch_webpage_or_pdf_excerpt(target_url)
    except Exception as exc:
      print(f"Peringatan: gagal mengambil cuplikan URL {target_url} ({exc})")

  combined_source_text = "\n\n".join(
      part for part in [manual_text, abstract, page_excerpt] if part
  ).strip()

  raw_dir = REPO_ROOT / "data" / "raw"
  processed_dir = REPO_ROOT / "data" / "processed"
  raw_dir.mkdir(parents=True, exist_ok=True)
  processed_dir.mkdir(parents=True, exist_ok=True)

  raw_payload = {
      "research_id": slug,
      "doi": doi,
      "doi_url": (
          crossref_data["doi_url"] or (f"https://doi.org/{doi}" if doi else "")
      ),
      "url": url,
      "title": title,
      "manual_text": manual_text,
      "abstract": abstract,
      "url_excerpt": page_excerpt,
      "combined_text": combined_source_text,
      "fetched_at": datetime.now(timezone.utc).isoformat(),
  }

  raw_path = raw_dir / f"{slug}.json"
  raw_path.write_text(
      json.dumps(raw_payload, indent=2, ensure_ascii=False), encoding="utf-8"
  )

  processed_payload = {
      "research_id": slug,
      "doi": doi,
      "url": url or target_url,
      "title": title,
      "source_text_length": len(combined_source_text),
      "source_text": combined_source_text[:8000],
      "status": (
          "ready_for_draft_generation"
          if combined_source_text
          else "missing_source_text"
      ),
  }

  processed_path = processed_dir / f"{slug}.json"
  processed_path.write_text(
      json.dumps(processed_payload, indent=2, ensure_ascii=False),
      encoding="utf-8",
  )

  latest_path = processed_dir / "latest_research.json"
  latest_path.write_text(
      json.dumps(
          {
              "latest_slug": slug,
              "processed_file": str(processed_path.relative_to(REPO_ROOT)),
          },
          indent=2,
      ),
      encoding="utf-8",
  )

  print(f"Tersimpan: {raw_path.relative_to(REPO_ROOT)}")
  print(f"Tersimpan: {processed_path.relative_to(REPO_ROOT)}")
  print(f"Judul: {title}")
  print(f"Panjang teks sumber: {len(combined_source_text)} karakter")


if __name__ == "__main__":
  main()
