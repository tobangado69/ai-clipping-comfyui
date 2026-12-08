# Spec: backend lokal untuk node AI Clipping

Status: draf, menunggu persetujuan · Tanggal: 2026-12-08 · Tiket: [TICKETS.md](TICKETS.md)
Basis: fork dari `Anil-matcha/ai-clipping-comfyui` (MIT). Kode asli dibaca penuh: `ai_clipping_nodes.py` (361 baris) dan `ai_clipping_video_saver.py` (95 baris).

## 1. Masalah

Node ini hanya pembungkus API berbayar muapi.ai: transkripsi, pemilihan momen, dan face-crop berjalan di server mereka, video diunggah ke pihak ketiga, dan kreditnya berbayar per pemakaian. Pemilik fork ingin menjalankannya di PC Windows sendiri, memakai langganan Claude yang sudah ada, dan menjaga video tetap di mesin sendiri.

## 2. Tujuan

Node `AiClipping` mendapat pilihan **backend lokal**: file video lokal → N klip vertikal 9:16 ber-caption, tanpa API berbayar. Backend muapi tetap ada dan tidak berubah perilakunya.

Ukuran sukses:
1. Pada PC Windows bersih, mengikuti README sampai klip pertama selesai tanpa mengedit kode.
2. Dari video ucapan 1 jam, minimal 60% klip dinilai manusia "posting apa adanya" (diukur pada 10 video uji; lembar penilaian dikerjakan di T10).
3. Workflow contoh bawaan repo (`AiClipping_Example.json`, `AiClipping_FanOut_Example.json`) tetap berjalan tanpa diubah dalam mode muapi.

## 3. Di luar lingkup v1

- Unduh dari URL (YouTube dll). Backend lokal hanya menerima path file. Alasan: butuh `yt-dlp` dan urusan hak cipta; ditunda sampai diminta.
- Posting/jadwal ke sosmed, editor klip, template brand, layout multi-pembicara.
- Mengubah, menghapus, atau mengganti backend muapi.
- Membundel ffmpeg atau model apa pun di repo (pengguna memasangnya sendiri).
- Kontribusi balik ke repo asal (belum diputuskan; lihat §10).

## 4. Pengguna

Pengguna ComfyUI di Windows yang nyaman dengan terminal, punya langganan Claude (CLI `claude` sudah login) atau API key LLM, dan mengolah video berbasis ucapan.

## 5. Antarmuka node

### 5.1 `AiClipping` (diperluas, kompatibel mundur)
- Output (`RETURN_TYPES`/`RETURN_NAMES`) **tidak berubah**.
- Input baru ditambahkan **di akhir daftar `optional`**. ComfyUI menyimpan nilai widget berdasarkan urutan di JSON workflow; menyisipkan di tengah akan merusak workflow tersimpan, termasuk dua contoh bawaan.
- Input baru:

| Input | Nilai | Bawaan |
|---|---|---|
| `backend` | `muapi` · `local` | `muapi` |
| `llm_provider` | `claude-cli` · `openai-compatible` | `claude-cli` |
| `llm_model` | teks bebas, kosong = bawaan penyedia | kosong |
| `whisper_model` | `small` · `base` · `medium` | `small` |
| `captions` | boolean | true |
| `face_tracking` | boolean | true |

- Pada `backend=local`: `video_url` diabaikan, `video_path` wajib dan harus file yang ada; `api_key` tidak dipakai. Bila `video_url` terisi dan `video_path` kosong, kembalikan galat yang jelas ("backend lokal hanya menerima path file").
- Kunci/URL untuk `openai-compatible` dibaca dari variabel lingkungan (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`), bukan dari widget, karena nilai widget ikut tersimpan di file workflow yang mungkin dibagikan.

### 5.2 Skema `highlights_json` (lokal)
Mengikuti kunci yang sudah dibaca kode lama: `title`, `score`, `hook_sentence`, `start_time`, `end_time`, `clip_url`. Pada mode lokal `clip_url` berisi **path file absolut**, bukan URL, dan tambahan `reason` serta `reframe` (`"face"`/`"center"`). `score` adalah perkiraan model, bukan prediksi terukur.

### 5.3 Node lain yang harus menerima path lokal
- `AiClippingVideoSaver` saat ini menolak apa pun yang tidak berawalan `http` (baris 37). Ia harus menerima path file (salin ke folder output ComfyUI).
- `AiClippingPickClip` dan `_first_frame` memakai `requests.get(url)`. Keduanya harus membaca file langsung bila yang diberikan path.

### 5.4 Keluaran file
Klip ditulis ke `folder_paths.get_output_directory()/ai_clipping/`, dengan nama berurutan seperti pola Saver. Hanya satu frame pertama yang dikembalikan sebagai `IMAGE`; video tidak pernah dimuat sebagai tensor (video panjang tidak muat di memori).

## 6. Perilaku backend lokal

Urutan: audio → transkrip per kata → kalimat → LLM memilih momen → validasi → render per klip.

1. **Audio:** ffmpeg mengekstrak WAV 16 kHz mono.
2. **Transkripsi:** `faster-whisper` dengan timestamp per kata, bahasa terdeteksi otomatis. Segmen kosong dibuang.
3. **Kalimat:** kata digabung menjadi baris bertimestamp (jeda > 0,8 detik atau tanda akhir kalimat memutus baris).
4. **Pemilihan momen:** satu prompt berisi transkrip bertimestamp, meminta array JSON `{start, end, title, score, reason, hook_sentence}` dengan klip 20–75 detik. Jumlah dari `num_clips`.
5. **Validasi jawaban LLM** (dibuktikan perlu pada prototipe macOS sebelumnya):
   - toleran terhadap teks sebelum/sesudah array dan kurung siku di dalamnya (batas 500 percobaan parse);
   - buang entri dengan waktu bukan angka (jangan jadikan 0);
   - buang klip di luar 5–180 detik, **diukur sebelum snap** ke batas kalimat dan sesudahnya;
   - dari klip yang tumpang-tindih hanya yang berskor tertinggi bertahan; batasi sebanyak `num_clips`.
6. **LLM `claude-cli`:** perintah `claude -p --tools "" --setting-sources ""`, prompt lewat stdin. Jangan pakai `--bare` (ia hanya membaca `ANTHROPIC_API_KEY`, tidak login langganan; terbukti di macOS). Dijalankan dari folder temporer. Batas waktu 5 menit.
7. **Transkrip adalah masukan tak tepercaya:** ucapan dalam video bisa berisi perintah untuk LLM. Itu sebabnya tanpa tool dan tanpa pengaturan pengguna (hook, CLAUDE.md). Jawaban hanya diparse sebagai data.
8. **Caption:** file ASS, tiga kata per layar, kata aktif diberi warna highlight. Kata yang terpotong batas klip tetap tampil dengan waktu dijepit ke klip. Teks dibersihkan dari karakter kontrol ASS. Dibakar oleh ffmpeg (filter `subtitles`, butuh libass).
9. **Reframe:** sampel frame 2 fps, deteksi wajah dengan OpenCV (detektor ditentukan di T8: Haar bila tersedia, YuNet bila tidak), wajah terbesar dipilih, posisi crop dihaluskan (zona mati kecil, lompatan > 25% lebar dianggap pindah kamera dan hanya diikuti bila bertahan di sampel berikutnya). Tanpa wajah, atau bila deteksi gagal: crop tengah, dan `reframe` mencatat `"center"`.
10. **Render:** `ffmpeg -ss/-to` → crop → 1080×1920 → caption → H.264 + AAC, `+faststart`. Semua argumen sebagai array (tanpa string shell). Setiap pemanggilan program luar punya batas waktu; proses yang melewatinya dimatikan dan node melaporkan galat.
11. **Kegagalan:** galat berhenti dengan pesan yang menyebut langkah dan penyebab (mis. "ffmpeg tidak punya filter subtitles"), bukan mengembalikan frame hitam diam-diam seperti `_first_frame` lama.

## 7. Prasyarat (pengguna memasang sendiri)

| Kebutuhan | Catatan |
|---|---|
| ffmpeg dengan filter `subtitles` | Terbukti di macOS: build `ffmpeg` Homebrew lama tidak punya filter ini, `ffmpeg-full` punya. Di Windows, build "full" dari gyan.dev diperkirakan punya libass **(verifikasi, T1)**. Lokasi bisa diatur lewat `FFMPEG_PATH`. |
| `claude` CLI, sudah login | Hanya untuk `llm_provider=claude-cli`. Ketersediaan dan flag di Windows **(verifikasi, T1)**. |
| `faster-whisper` | `pip` ke Python milik ComfyUI. Terbukti di macOS/Python 3.12 (CPU). **Temuan:** `faster-whisper` 1.2.1 mendecode path audio lewat `av.open(..., metadata_errors=...)` yang ditolak `av` 19 (versi terbaru yang di-pip), sehingga `transcribe(path)` gagal dengan `TypeError`. Solusi di spec: audio selalu diberikan sebagai array `float32` hasil decode ffmpeg kita sendiri, bukan path. GPU NVIDIA (PC Windows pengguna): butuh pustaka CUDA untuk CTranslate2, belum diuji **(verifikasi, T1 di Windows)**. |
| `opencv-python` | Sudah ada di `requirements.txt` (`>=4.7.0`, jadi pip memasang 5.x). **Temuan:** `opencv-python` 5.1 tidak menyertakan file Haar cascade (`cv2/data` kosong), sedangkan `cv2.FaceDetectorYN` (YuNet) ada tetapi butuh file model ONNX kecil yang harus diunduh. Keputusan reframe ada di T8. |

Pemeriksa prasyarat dijalankan saat node dieksekusi pertama kali pada `backend=local` dan memberi pesan pemasangan per item yang kurang.

## 8. Keamanan dan privasi

- Mode lokal tidak mengirim video ke mana pun. Hanya **teks transkrip** dikirim ke penyedia LLM yang dipilih; README harus menyatakannya.
- Aplikasi memanggil CLI `claude` atas nama pengguna yang sedang login dan tidak membaca atau menyimpan token mereka.
- Langganan konsumen punya batas pemakaian; satu video panjang memakan sebagian kuota. README menyatakannya.
- Kunci API tidak boleh masuk widget (ikut tersimpan di workflow). Catatan: kode muapi lama memang menyimpan `api_key` sebagai widget; itu di luar lingkup tetapi dicatat sebagai risiko.

## 9. Struktur kode (supaya mudah di-rebase dari upstream)

Logika baru berada di paket `local_backend/` yang tidak mengimpor ComfyUI (pure Python, bisa dites dengan `pytest` tanpa ComfyUI). Perubahan pada file asli dibatasi: `ai_clipping_nodes.py` (cabang `backend` dan input baru di akhir), `ai_clipping_video_saver.py` (terima path), `__init__.py` bila perlu, `requirements.txt`, README. Remote `upstream` dipertahankan.

## 10. Risiko dan pertanyaan terbuka

- **R1 (verifikasi di Windows):** semua butir pada §7 yang bertanda verifikasi. Saya tidak punya mesin Windows; T1 berupa skrip yang pengguna jalankan di PC Windows dan laporannya menentukan apakah rancangan berubah.
- **R2:** eksekusi node ComfyUI sinkron; video 1 jam menahan antrean selama beberapa menit sampai puluhan menit. Penggunaan `comfy.utils.ProgressBar` untuk laporan progres **(verifikasi API)**.
- **R3:** repo asal bisa berubah. Rebase manual saat perlu; perubahan pada file asli dijaga kecil.
- **R4:** `faster-whisper` menambah dependensi besar (CTranslate2) dan bisa berbenturan dengan paket di ComfyUI portable.
- **R5:** kualitas pemilihan momen bergantung pada prompt dan model; tanpa set evaluasi (T10) target 60% tidak terbukti.
- **Q1:** Apakah PC Windows punya GPU NVIDIA? (menentukan model Whisper bawaan dan kecepatan.)
- **Q2:** Pengujian di mesin pengembangan macOS membutuhkan memasang ulang ffmpeg-full dan model Whisper (baru saja dihapus). Apakah diizinkan?
- **Q3:** Mau mengirim kembali ke upstream (issue atau PR) setelah jadi, atau tetap fork pribadi?
