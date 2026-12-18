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
- `scripts/` — Skrip pendukung untuk memproses data, memanggil API, atau merapikan keluaran.
- `outputs/drafts/` — Hasil draf konten media sosial sebelum diperiksa dan ditayangkan.

## Catatan Penggunaan
Rincian konfigurasi lingkungan, cara menjalankan skrip atau workflow, serta contoh hasil draf akan ditambahkan bertahap seiring berjalannya pengembangan.
