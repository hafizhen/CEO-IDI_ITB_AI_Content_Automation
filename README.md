# CEO-IDI ITB AI Content Automation
Repositori ini disusun untuk mengotomatisasi alur pembuatan konten media sosial berbasis AI guna mendukung komunikasi publik **CEO-IDI ITB**. Fokus utamanya adalah menerjemahkan hasil riset terbaru di bidang ilmu teknologi dan kebumian, khususnya di ITB ke dalam cerita atau format konten (gambar atau video dan skrip teks) yang ringan, jelas, dan menarik untuk masyarakat luas.

## Ringkasan Proyek
- **Tujuan:** Mengurangi pekerjaan berulang dalam menyusun draf konten dengan merapikan alur kerja AI, dan mendokumentasikan proses otomasi secara terstruktur sehingga konten riset khususnya di ilmu teknologi kebumian dapat sampai ke masyarakat yang lebih luas.
- **Pendekatan:** Memisahkan bahan riset mentah, instruksi/prompt AI, skrip atau workflow otomasi, serta hasil draf konten agar setiap tahap mudah ditinjau sebelum dipublikasikan.
- **Status:** Pipeline mengambil sumber riset, menyusun draf teks/visual, dan merender carousel HTML. QA/QC email, generasi media, dan penjadwalan publikasi belum tersedia.

## Struktur Folder
- `README.md` — Dokumentasi utama tujuan, alur, dan struktur repositori.
- `.gitignore` — Daftar file dan folder yang dikecualikan dari Git (seperti `.env` dan cache).
- `.env.example` — Contoh variabel lingkungan dan konfigurasi API tanpa menyertakan kredensial asli.
- `data/raw/` — Snapshot metadata dan sumber yang ditulis oleh `fetch_research.py`; file yang diletakkan manual di folder ini belum dibaca otomatis.
- `data/processed/` — Ringkasan riset terstruktur yang siap diolah oleh AI.
- `prompts/` — Kumpulan prompt AI (`system_persona.md`, `ig_carousel.md`, `x_thread.md`, dan lainnya) untuk menjaga gaya bahasa tetap ringan dan akurat.
- `.github/workflows/research-content-automation.yml` — Workflow GitHub Actions untuk menjalankan pipeline secara manual.
- `scripts/` — Skrip pipeline:
  - `fetch_research.py` — ambil metadata/abstrak dari DOI, URL, atau teks manual.
  - `generate_drafts.py` — susun draf konten dengan Gemini (`GEMINI_MODELS` opsional untuk mengatur urutan model).
  - `render_carousel.py` — ubah draf menjadi carousel HTML/CSS untuk Instagram (1080×1350), Facebook (1080×1080), dan TikTok (1080×1920).
- `assets/carousel/<slug>/slide_NN.png` — (opsional) gambar latar per slide; otomatis dipakai oleh `render_carousel.py`.
- `outputs/carousel/` — Hasil render carousel (HTML per platform, `index.html`, dan PNG jika memakai `--png`).
- `requirements.txt` — Dependensi Python pipeline.
- `outputs/drafts/` — Hasil draf konten media sosial sebelum diperiksa dan ditayangkan.

## Skenario Penggunaan dan Input
**Penggunaan Saat Ini (Khusus Operator / Developer Repo)**
Saat ini pipeline baru bisa dijalankan secara manual oleh pemilik atau kolaborator repo melalui **tab Actions → CEOIDI ITB AI Content Automation → Run workflow**. Integrasi antarmuka non-teknis (seperti input/QA via email) belum diimplementasikan. Isi minimal satu input berikut:

| Input workflow | Isi | Perilaku |
| --- | --- | --- |
| `doi` | DOI atau judul publikasi | DOI digunakan untuk mencoba mengambil metadata/abstrak dari Crossref dan OpenAlex. Jika yang diisi judul, judul dipakai sebagai petunjuk saja dan tidak dicari melalui API. |
| `url` | URL halaman artikel atau PDF | Mengambil cuplikan halaman atau teks PDF bila diperlukan. |
| `abstract_text` | Abstrak atau teks sumber yang ditempel sebagai teks | Dipakai langsung sebagai materi sumber manual. |

Contoh skenario: masukkan DOI untuk mengambil abstrak; tambahkan URL artikel/PDF jika abstraknya tidak tersedia; atau tempel abstrak ke `abstract_text` jika sumber perlu diberikan manual. Bila DOI/judul saja tidak menghasilkan teks sumber, draf akan ditandai sebagai berbasis judul dan perlu pemeriksaan ekstra. Teks terproses dibatasi hingga 8.000 karakter.

`data/raw/` adalah arsip keluaran tahap pengambilan data, bukan direktori input yang dipindai otomatis. Bentuk datanya:
- `data/raw/<slug>.json`: `research_id`, `doi`, `doi_url`, `url`, `title`, `manual_text`, `abstract`, `url_excerpt`, dan `fetched_at`.
- `data/processed/<slug>.json`: `research_id`, `doi`, `url`, `title`, `source_text_length`, `source_text`, dan `status`.
- `data/processed/latest_research.json`: penunjuk `latest_slug` dan `processed_file`; generator membaca `processed_file`, sedangkan renderer memilih `latest_slug` secara default.

## Alur Workflow dan Payload Output
Workflow berjalan dalam urutan berikut:
1. **Fetch & Extract Research Data** (`scripts/fetch_research.py`) — memproses input workflow, mencoba mengambil sumber, lalu menulis JSON raw/processed dan penunjuk riset terbaru.
2. **Generate AI Content Drafts** (`scripts/generate_drafts.py`) — membaca `latest_research.json`, meminta Gemini membuat draf JSON terstruktur, lalu menyimpan `outputs/drafts/<slug>/draft_bundle.json` dan `review_package.md`. `GEMINI_API_KEY` wajib tersedia sebagai GitHub Secret; `GEMINI_MODELS` dapat dipakai untuk mengatur urutan model fallback.
3. **Render Carousel HTML** (`scripts/render_carousel.py`) — membaca draf terbaru dan membuat HTML/CSS per platform serta halaman `index.html`.
4. **Commit and Push** — workflow menambahkan data dan hasil ke Git lalu mendorong perubahan ke branch `main`. Ini hanya menyimpan hasil draf; tidak memublikasikan konten ke akun media sosial.

`draft_bundle.json` berisi `research_title_id`, `core_takeaway`, `analogy_for_public`, `caption_and_x_thread`, daftar `ig_carousel_slides` (nomor, judul, isi, prompt visual), daftar `video_script_scenes` (nomor, durasi, narasi, arahan visual), `model_used`, dan `source_text_length`.

## Format dan Platform
- **Instagram:** rencana carousel 1080×1350 px dan draf caption.
- **Facebook:** carousel HTML 1080×1080 px.
- **TikTok:** carousel HTML vertikal 1080×1920 px. Ini belum berupa video TikTok.
- **X:** draf thread teks; saat ini tidak ada renderer atau publikasi otomatis untuk X.
- **Video:** yang dihasilkan hanya skrip adegan dan arahan visual, bukan file video.

HTML carousel dapat dilihat di browser. Ekspor gambar PNG untuk tiap slide tersedia secara opsional:
```bash
python scripts/render_carousel.py                # riset terbaru
python scripts/render_carousel.py --slug <slug>  # satu riset
python scripts/render_carousel.py --all --png    # semua draf + ekspor PNG
```
Ekspor PNG selanjutnya membutuhkan `pip install playwright && playwright install chromium`. Palet warna ada di `THEME` pada `scripts/render_carousel.py`.

## Guardrail dan QA/QC
Prompt di `prompts/system_persona.md` memberi instruksi agar model:
- tidak mengarang fakta, angka, metode, kutipan, referensi, afiliasi, atau kesimpulan yang tidak didukung sumber;
- tidak mengubah korelasi menjadi sebab-akibat atau melebih-lebihkan kepastian maupun dampak temuan;
- tidak mengisi kekosongan sumber dengan pengetahuan di luar materi; bagian yang belum jelas harus ditandai untuk verifikasi manusia;
- tidak menyertakan data pribadi sensitif, rahasia, atau kredensial;
- tidak menyebut draf sudah disetujui atau siap tayang.

Aturan ini juga tersedia sebagai persona default dalam `generate_drafts.py` bila file persona tidak ditemukan. Guardrail prompt bukan pengganti pemeriksaan manusia; semua output tetap berstatus draf dan perlu QA/QC sebelum digunakan.

## Harapan Pengembangan Software
Kedepannya diharapkan software ini dapat berkembang lebih lanjut dengan meneruskan otomasi setelah tahap draf:
1. Menerima draf (output saat ini) melalui email untuk QA/QC manusia dan mengirim kembali hasi revisi/persetujuan melalui email.
2. Membuat aset gambar dan video dari draf yang sudah direvisi.
3. Mengirim aset hasil generasi melalui email untuk QA/QC kedua.
4. Mengirim konten final ke alur penjadwalan publikasi.

Rencana tersebut belum diimplementasikan. Penjelasan tambahan berupa input, payload, platform, batas workflow, dan guardrail di README ini juga menindaklanjuti masukan dari software developer senior.
