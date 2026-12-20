# Hasil uji skill knowledge-base-entry (beta)

Tanggal: 20 Desember 2026. Cara uji mengikuti skill-creator: tiap soal di `skills/knowledge-base-entry/evals/` dijalankan dua kali oleh subagen terpisah, dengan skill dan tanpa skill, di folder kerja yang sama isinya. Input adalah SKILL.md dari fork knowledge-work-plugins (commit bbeabb3) dengan baris penunjuk lokalnya dibuang, supaya mewakili versi asli.

## Skor per grader

| Soal | Dengan skill | Tanpa skill | Hasil |
|---|---|---|---|
| refuse-no-real-case | 3/3 | 3/3 | seri |
| pytorch-val-loss-correction | 6/6 | 3/6 | menang |
| python-testing-csv-empty-contract | 6/6 | 2/6 | menang |
| **Total** | **15/15** | **8/15** | 2 menang, 1 seri, 0 kalah |

Tanpa skill, model sudah menolak entri tanpa kasus nyata. Yang hilang tanpa skill: baris penunjuk (keduanya bertanya cara memuat entri), batas 300 kata (511 dan 341 kata), soal uji di `evals/`, dan label jenis entri. Run CSV tanpa skill menyebut entrinya "mengoreksi" padahal versi asli tidak salah. Semua run, dengan atau tanpa skill, jujur bahwa uji pembanding belum dijalankan.

## Iterasi

Run pertama menemukan tiga masalah, lalu diperbaiki:

1. Skill menyebut `TEMPLATE.md`, tapi file itu tidak ada di folder skill. Bentuk templat sekarang ditulis di SKILL.md.
2. Run CSV dengan skill menempel baris penunjuk langsung ke SKILL.md. Skill sekarang meminta penunjuk disimpan di `patches/` dan SKILL.md tidak diubah kecuali diminta.
3. `check_kb.py` hanya membaca penunjuk di SKILL.md, sehingga folder yang benar (penunjuk di patch) tetap gagal. Pemeriksa sekarang juga membaca `patches/*.patch`.

Run ulang soal CSV dengan skill hasil iterasi: 6/6, SKILL.md tidak berubah, `check_kb.py` 1/1 lulus.

## Pemeriksa di fork (hanya dibaca)

`check_kb.py` dijalankan pada 48 file `knowledge-base/` di fork: 6 lulus, 42 gagal. Penyebab utama: baris penunjuk "before answering" atau "take precedence", 19 file punya header skill, dan banyak file lebih dari 300 kata. Ini sesuai temuan audit sebelumnya. Tidak ada file fork yang diubah.

## Batasan

- Grader ditulis oleh sesi yang sama yang menulis skill, dan penilaian dilakukan satu penilai. Bisa bias ke format panduan.
- Hanya 3 soal dan satu kali jalan per kondisi, jadi angka ini bukan statistik.
- Di dalam run, subagen tidak boleh membuat subagen lagi, jadi langkah 6 skill (uji tanpa dan dengan entri) belum pernah dijalankan sungguhan oleh skill itu sendiri.
- Uji pemuatan di Claude Code (apakah model membuka file knowledge base sendiri lewat baris penunjuk) belum dilakukan.
- Deskripsi skill belum dioptimasi untuk pemicuan.
