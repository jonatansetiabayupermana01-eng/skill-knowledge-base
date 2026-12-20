---
name: knowledge-base-entry
description: Add or check an entry in a skill's knowledge-base/ folder, the local layer beside an unmodified upstream SKILL.md. Use whenever someone wants to add a local rule, example or correction to an upstream skill, fix a skill without editing its SKILL.md, or audit knowledge-base files ("tambah aturan lokal", "koreksi skill upstream"). Refuses entries without a real failing case.
---

# Entri knowledge base (beta)

Skill ini menjalankan panduan di README repo skill-knowledge-base. Tujuannya satu: entri yang masuk hanya pengetahuan yang tidak ada di skill asli dan terbukti memperbaiki hasil. Setiap kata di knowledge base memakan konteks dan bisa bertentangan dengan versi asli, jadi entri yang tidak terbukti lebih baik tidak dibuat.

Kerjakan langkahnya berurutan. Kalau satu langkah gagal, berhenti, katakan langkah mana dan kenapa, lalu jangan menulis entri.

## 1. Wawancara

Pastikan empat hal ini terjawab, dari pesan pengguna atau dengan bertanya satu per satu:

1. Apa yang kurang atau salah di versi asli?
2. Kasus nyata apa yang memicunya: soal yang diketik, keluaran yang salah, atau tes yang gagal?
3. Kapan model perlu membuka entri ini?
4. Bagaimana kita tahu entri ini berhasil?

Kasus nyata berarti sesuatu yang sudah terjadi dan bisa diulang. "Biar lebih lengkap", "best practice" atau kasus yang kamu karang sendiri bukan kasus nyata. Tanpa kasus nyata, tolak dengan sopan: jelaskan bahwa entri tanpa kasus tidak bisa diuji dan sulit dihapus kelak, lalu minta contoh kegagalannya. Jangan membuat draf "sementara".

## 2. Cek versi asli

Baca SKILL.md asli dan file pendampingnya (`references/`, `scripts/`, contoh). Cari kata kunci kasusnya. Tulis bagian mana yang dicek dan apa isinya.

- Sudah tercakup penuh: jangan buat entri. Tunjukkan bagiannya.
- Tercakup sebagian: entri hanya berisi celahnya, dan sebutkan bagian yang sudah ada.
- Versi asli salah: entri menjadi `KOREKSI` (langkah 4).

## 3. Tulis soal uji dulu

Sebelum entri, tulis 2 sampai 3 soal uji dengan format case folder skill-creator (`evals/<nama-kasus>/prompt.md`, `case.yaml`, `graders/`). Minimal satu soal mengulang kasus pemicu dan harus gagal tanpa entri. Tambahkan satu soal dekat topik yang seharusnya tidak berubah, untuk menangkap kerusakan. Soal yang ditulis belakangan cenderung dibuat supaya entrinya lulus.

## 4. Tulis entri

Pakai bentuk ini (sama dengan `TEMPLATE.md` di repo skill-knowledge-base):

```markdown
## <Judul pendek>

**Jenis:** aturan | contoh | KOREKSI
**Mengganti:** <file versi asli> > <judul bagian>   (hanya untuk KOREKSI)

**Aturan:** <satu sampai tiga kalimat>
**Alasan:** <apa yang kurang atau salah di versi asli, dan kenapa penting>
**Kasus pemicu:** <soal, keluaran yang salah, atau tes yang gagal>
**Bukti:** <angka, contoh, atau nama soal uji di evals/>
```

- Satu entri, satu hal. Maksimal 300 kata per file.
- Tanpa header `name` atau `description`, tanpa salinan teks versi asli atau versi fork lama.
- Tulis alasannya, bukan hanya perintah, supaya model bisa menerapkannya pada kasus yang mirip.
- `KOREKSI`: sebut file dan judul bagian yang diganti persis seperti di versi asli, jelaskan kenapa salah, dan beri angka yang bisa dicek.
- Jangan menambah perilaku di luar tujuan skill, misalnya menjalankan perintah atau membuka situs.
- Pakai istilah versi asli.

## 5. Baris penunjuk

Satu baris untuk SKILL.md: ``Baca `knowledge-base/<file>.md` saat <situasi spesifik>.``

Simpan baris ini sebagai patch di `patches/` dan jangan ubah SKILL.md di tempat, kecuali pengguna memintanya. SKILL.md asli harus tetap bisa disalin ulang saat sinkronisasi, dan patch yang memasang barisnya lagi.

Jangan pakai "selalu", "sebelum menjawab", "always" atau "aturan lokal menang". Kalimat seperti itu membuat file selalu terbaca, sehingga pemuatan bertahap hilang. Situasinya harus cukup sempit sehingga soal yang tidak relevan tidak membukanya.

## 6. Uji pembanding

Jalankan setiap soal dua kali, tanpa dan dengan entri, bersamaan (subagen kalau ada). Nilai tiap grader dengan bukti. Entri diterima kalau minimal satu soal gagal tanpa entri dan lulus dengan entri, dan tidak ada soal yang jadi gagal. Kalau belum membaik, perbaiki sekali lalu uji ulang; kalau tetap tidak, tolak entrinya.

Kalau uji tidak bisa dijalankan, katakan terus terang dan tandai entri "belum diuji". Jangan mengklaim entri berhasil tanpa hasil uji.

## 7. Periksa dan catat

Jalankan `python3 scripts/check_kb.py <folder-skill>` dari folder skill ini. Pemeriksa membaca baris penunjuk dari SKILL.md atau dari patch di `patches/`. Perbaiki setiap FAIL. Lalu siapkan satu baris registri untuk `MAINTENANCE.md`: skill, file, alasan, soal uji, hasil, tanggal.

## Hasil yang diserahkan

1. Hasil wawancara dan cek versi asli, singkat.
2. Soal uji.
3. Entri dan baris penunjuk.
4. Hasil uji pembanding atau status "belum diuji".
5. Baris registri.

Untuk memeriksa file knowledge base yang sudah ada, cukup jalankan `check_kb.py`, laporkan per file, dan sebutkan aturan yang dilanggar beserta perbaikannya.
