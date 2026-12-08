# Tiket: backend lokal AI Clipping

Sumber: [SPEC-local-backend.md](SPEC-local-backend.md). Dikerjakan berurutan. Selesai berarti semua kriteria terpenuhi dan **dibuktikan dengan dijalankan**, bukan dibaca. `[ ]` belum · `[~]` berjalan · `[x]` selesai.

Catatan lingkungan: kode inti (T2–T6, T8) dibangun dan dites di macOS dengan `pytest` tanpa ComfyUI. Yang menyangkut Windows hanya bisa dibuktikan oleh pengguna di PC Windows; tiket yang bergantung padanya ditandai **[Windows]**.

## Fondasi

### [~] T1. Skrip pemeriksa prasyarat dan spike Windows **[Windows]** (skrip selesai dan teruji di macOS 2026-12-08; menunggu hasil dari PC Windows)
- `scripts/check_env.py` mencetak lulus/gagal per item: ffmpeg ada dan punya filter `subtitles`; `faster-whisper` bisa diimpor dan memuat model `small` serta mentranskripsi 5 detik audio uji; `claude -p --tools "" --setting-sources ""` menjawab `[1,2]` dari prompt sederhana; OpenCV memuat Haar cascade bawaan; versi Python dan ada tidaknya CUDA.
- Keluaran satu blok teks yang bisa ditempel kembali ke sini.
- Hasil macOS: ffmpeg OK, faster-whisper OK (model `small` dimuat 0,9 s di CPU), claude OK (`[1,2]`), opencv PERINGATAN (tanpa Haar). Dua temuan nyata (av 19 dan opencv 5) sudah dicatat di spec.
- **Selesai bila:** skrip jalan di macOS dengan hasil yang benar, dan pengguna menempelkan hasilnya dari PC Windows. Bagian SPEC §7 yang bertanda (verifikasi) diperbarui sesuai hasilnya.

### [x] T2. Parser jawaban LLM dan pemilih klip (pure Python)
Bergantung pada: tidak ada.
- Paket `local_backend/` dengan `lines.py` (kata → kalimat), `prompt.py`, `parse.py` (SPEC §6 butir 3–5).
- Tes `pytest`: jawaban dibungkus prosa berkurung siku; jawaban bukan array; waktu `"x"`, `null`, `""`; klip < 5 s dan > 180 s diukur sebelum snap; klip tumpang-tindih (skor tertinggi bertahan); snap ke batas kalimat; banyak kurung siku tidak membuat parse tanpa batas; pembatasan sesuai `num_clips`.
- **Selesai bila:** semua tes lulus.

### [x] T3. Adapter LLM
Bergantung pada: T2.
- `local_backend/llm.py`: `claude-cli` (SPEC §6 butir 6) dan `openai-compatible` (`POST {LLM_BASE_URL}/chat/completions`). Prompt lewat stdin, argumen array, batas waktu, galat bermakna.
- Tes dengan proses tiruan: batas waktu mematikan proses, kode keluar non-nol dilaporkan, jawaban kosong dilaporkan.
- **Selesai bila:** tes lulus, dan di macOS `claude` nyata mengembalikan JSON yang lolos parser T2 untuk satu transkrip contoh.

### [x] T4. Transkripsi
Bergantung pada: T1.
- `local_backend/transcribe.py`: ekstraksi audio dengan ffmpeg ke WAV 16 kHz mono, dibaca sebagai array `float32` (**jangan** memberi path ke `transcribe`: lihat temuan av 19 di spec §7), `faster-whisper` dengan timestamp per kata, segmen kosong dibuang, model dimuat sekali per proses. Perangkat: CUDA bila terdeteksi (`float16`), selain itu CPU (`int8`).
- **Selesai bila:** audio uji berbahasa Indonesia dan Inggris menghasilkan kata bertimestamp yang monoton naik; jalan di macOS, dan dikonfirmasi pengguna di Windows **[Windows]**.

### [x] T5. Caption ASS
Bergantung pada: tidak ada.
- `local_backend/captions.py` (SPEC §6 butir 8): tiga kata per layar, highlight kata aktif, kata di tepi klip tetap tampil dengan waktu dijepit, karakter kontrol dibuang, validasi gaya (ukuran, warna `#RRGGBB`, nama font aman).
- Tes `pytest`: kata di tepi klip, kata di luar klip, injeksi `{\b1}` dan baris baru, format waktu (`0:01:01.50`).
- **Selesai bila:** tes lulus.

### [x] T6. Render klip (crop tengah)
Bergantung pada: T1, T5.
- `local_backend/render.py`: perintah ffmpeg sebagai array, crop tengah 9:16, caption, batas waktu, nama file berurutan di `ai_clipping/`.
- **Selesai bila:** satu klip 30 detik dari video uji berformat 1080×1920 dengan caption terlihat di frame sampel (diperiksa dengan gambar), di macOS; di Windows dikonfirmasi pengguna **[Windows]**.

## Integrasi

### [~] T7. Integrasi node dan kompatibilitas mundur
Bergantung pada: T2–T6.
- Input baru di **akhir** `optional` pada `AiClipping` (SPEC §5.1); cabang `backend=local`; `highlights_json` sesuai §5.2; galat jelas bila `video_path` kosong atau `video_url` diisi.
- `AiClippingVideoSaver`, `AiClippingPickClip`, dan `_first_frame` menerima path lokal (SPEC §5.3).
- Tes: memuat `AiClipping_Example.json` dan `AiClipping_FanOut_Example.json` tetap memetakan nilai widget ke input yang sama; mode `muapi` tidak berubah perilakunya (tes dengan `requests` ditiru).
- Pemeriksa prasyarat dari T1 dipanggil pada eksekusi lokal pertama.
- **Selesai bila:** tes lulus, dan di ComfyUI pengguna **[Windows]** satu video pendek menghasilkan klip yang bisa dilihat lewat node Save Video.

### [x] T8. Reframe wajah dengan OpenCV
Bergantung pada: T6.
- `local_backend/reframe.py`: sampel frame 2 fps, deteksi wajah, pilih wajah terbesar, penghalusan, lompatan pindah-kamera, ekspresi `x` ffmpeg; fallback crop tengah dengan `reframe` tercatat.
- Tes pada fungsi perencana (pure): tanpa wajah → kosong; wajah di tepi tidak melewati bingkai; satu sampel nyasar diabaikan; pindah kamera yang bertahan menjadi lompatan.
- KEPUTUSAN: (b) `opencv-python<5` + Haar, tanpa unduhan; diuji pada video contoh (wajah tetap di bingkai). Pilihan semula (diubah oleh temuan T1): `opencv-python` 5.x tidak menyertakan Haar. Pilihan: (a) `FaceDetectorYN` (YuNet) dengan model ONNX yang diunduh sekali ke folder cache node dan diverifikasi checksum-nya, atau (b) menyematkan `opencv-python<5` agar Haar tersedia. Diputuskan saat T8 dimulai, setelah mencoba keduanya pada video contoh berwajah; reframe tetap opsional (`face_tracking=false` atau gagal → crop tengah).
- **Selesai bila:** tes lulus, dan pada video contoh berwajah (disediakan pengguna) wajah tetap di dalam bingkai pada frame sampel.

## Penutup

### [~] T9. README dan contoh workflow lokal **[Windows]**
- Bagian "Backend lokal": prasyarat Windows langkah demi langkah (ffmpeg, `claude`, `pip install` ke Python milik ComfyUI, bukan pip sistem), pernyataan privasi dan batas langganan (SPEC §8), batasan (hanya path file; ComfyUI memblokir selama proses).
- `AiClipping_Local_Example.json` yang memakai `backend=local`.
- **Selesai bila:** pengguna mengikuti README di PC Windows bersih sampai klip pertama tanpa bantuan lain.

### [ ] T10. Set evaluasi dan angka dasar
- Lembar penilaian markdown (`post` / `edit` / `buang` + catatan) dan skrip penghitung persentase, dengan tes.
- 10 video uji dari pengguna (Indonesia dan Inggris); penilai manusia mengisi lembar.
- **Selesai bila:** angka dasar tercatat beserta tiga penyebab kegagalan terbanyak.

## Ditunda
Unduh dari URL, posting sosmed, editor klip, template brand, deteksi pembicara aktif, kontribusi balik ke upstream. Tiketnya ditulis saat pemicunya muncul.

## Peta dari SPEC ke tiket
Antarmuka node §5 → T7 · perilaku §6 → T2–T6, T8 · prasyarat §7 → T1, T9 · keamanan §8 → T3, T5, T9 · struktur kode §9 → semua · risiko R1–R5 → T1, T7, T4, T10.
