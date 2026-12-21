# CEO-IDI-ITB AI Automation
Repositori ini disusun untuk mengotomatisasi alur pembuatan konten media sosial berbasis AI guna mendukung komunikasi publik **CEO-IDI ITB**. Fokus utamanya adalah menerjemahkan hasil riset terbaru di bidang ilmu teknologi dan kebumian ITB ke dalam cerita atau format konten (gambar atau video dan skrip teks) yang ringan, jelas, dan menarik untuk masyarakat luas.

## Ringkasan Proyek
- **Tujuan:** Mengurangi pekerjaan berulang dalam menyusun draf konten dengan merapikan alur kerja AI, dan mendokumentasikan proses otomasi secara terstruktur sehingga konten riset khususnya di ilmu teknologi kebumian dapat sampai ke masyarakat yang lebih luas.
- **Pendekatan:** Memisahkan bahan riset mentah, instruksi/prompt AI, skrip atau workflow otomasi, serta hasil draf konten agar setiap tahap mudah ditinjau sebelum dipublikasikan.
- **Status:** Tahap awal pengembangan (penyiapan struktur folder, prompt dasar, dan alur kerja).

## Struktur Folder
- `README.md` — Dokumentasi utama tujuan, alur, dan struktur repositori.
- `.gitignore` — Daftar file dan folder yang dikecualikan dari Git (seperti `.env` dan cache).
- `.env.example` — Contoh variabel lingkungan dan konfigurasi API tanpa menyertakan kredensial asli.
- `data/raw/` — Bahan riset mentah, abstrak, atau catatan awal dari topik ilmu kebumian.
- `data/processed/` — Ringkasan riset terstruktur yang siap diolah oleh AI.
- `prompts/` — Kumpulan prompt AI (`system_persona.md`, `ig_carousel.md`, `x_thread.md`, dan lainnya) untuk menjaga gaya bahasa tetap ringan dan akurat.
- `workflows/` — Definisi alur otomasi (misalnya workflow n8n atau konfigurasi alur proses).
- `scripts/` — Skrip pipeline:
  - `fetch_research.py` — ambil metadata/abstrak dari DOI, URL, atau teks manual.
  - `generate_drafts.py` — susun draf konten dengan Gemini (`GEMINI_MODELS` opsional untuk mengatur urutan model).
  - `render_carousel.py` — ubah draf menjadi carousel HTML/CSS untuk Instagram (1080×1350), Facebook (1080×1080), dan TikTok (1080×1920).
- `assets/carousel/<slug>/slide_NN.png` — (opsional) gambar latar per slide; otomatis dipakai oleh `render_carousel.py`.
- `outputs/carousel/` — Hasil render carousel (HTML per platform, `index.html`, dan PNG jika memakai `--png`).
- `requirements.txt` — Dependensi Python pipeline.
- `outputs/drafts/` — Hasil draf konten media sosial sebelum diperiksa dan ditayangkan.

## Render Carousel
```bash
python scripts/render_carousel.py                # riset terbaru
python scripts/render_carousel.py --slug <slug>  # satu riset
python scripts/render_carousel.py --all --png    # semua draf + ekspor PNG
```
Ekspor PNG membutuhkan `pip install playwright && playwright install chromium`. Palet warna ada di `THEME` pada `scripts/render_carousel.py`.

## Catatan Penggunaan
Rincian konfigurasi lingkungan, cara menjalankan skrip atau workflow, serta contoh hasil draf akan ditambahkan bertahap seiring berjalannya pengembangan.
