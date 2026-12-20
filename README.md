# skill-knowledge-base

Local knowledge layer for upstream Claude skills, kept separate so the originals stay syncable.

> **Status: beta.** Aturan dan langkah di sini masih diuji dan bisa berubah. Pemuatan file knowledge base oleh Claude Code belum diuji menyeluruh, dan 34 file local-rules yang ada belum disaring mengikuti panduan ini.

Draf, 20 Desember 2026.

Panduan ini berlaku untuk setiap folder `knowledge-base/` di samping skill versi asli (upstream). Sebagian polanya diambil dari skill-creator Anthropic: wawancara dulu, file dimuat bertahap, uji dengan pembanding, alasan dijelaskan, dan isi tidak boleh mengejutkan.

## Kenapa ada knowledge base

Skill asli tidak diubah, supaya sinkronisasi bulanan tinggal menyalin ulang tanpa bentrok. Semua tambahan lokal disimpan di `knowledge-base/`.

Setiap kata di knowledge base memakan konteks model saat file dibuka, dan bisa bertentangan dengan versi asli. Karena itu, isinya hanya pengetahuan yang tidak ada di versi asli dan terbukti memperbaiki hasil.

## Kenapa folder `knowledge-base/`, bukan `references/`

Pola `references/` dari skill-creator tetap dipakai, hanya namanya yang berbeda.

Kenapa tidak bisa pakai `references/`:

- Skill asli sudah memakai `references/` dan `scripts/`. Sinkronisasi menyalin ulang folder skill asli, jadi file lokal di sana bisa ketimpa atau bentrok dengan file asli yang namanya sama.

Kenapa `knowledge-base/` lebih pas:

- **Namanya jujur soal isinya.** `references/` di skill asli berisi dokumen rujukan dari penulis skill. `knowledge-base/` berisi pengetahuan lokal pemilik repo: aturan, contoh dan koreksi dari kasus nyata.
- **Kepemilikan kelihatan sekilas.** Semua yang di `knowledge-base/` milik lokal, sisanya milik versi asli. Tidak perlu membuka file untuk tahu mana yang boleh diubah.
- **Mesin cukup mengenali satu nama folder.** Skrip sinkronisasi tahu folder mana yang tidak boleh disentuh, dan CI tahu folder mana yang harus dicek dengan aturan di bawah.

Cara memuatnya tetap sama seperti `references/`: file hanya dibuka lewat baris penunjuk yang menyebut kapan file itu dibaca.

## Isi repo ini

Repo ini berisi panduan dan alat, bukan knowledge base-nya sendiri. Folder `knowledge-base/`, `evals/`, `evaluations/`, `MAINTENANCE.md` dan `metadata/upstream-lock.json` yang disebut di bawah ada di repo plugin yang memakai pola ini, misalnya fork knowledge-work-plugins.

- `README.md`: panduan ini.
- `TEMPLATE.md`: templat entri.
- `skills/knowledge-base-entry/`: skill yang menjalankan panduan ini, dengan soal uji di `evals/`.
- `skills/knowledge-base-entry/scripts/check_kb.py`: pemeriksa file knowledge base untuk aturan yang bisa dicek mesin.
- `tests/`: tes untuk pemeriksa dan hasil uji skill.

## Istilah

- **Versi asli:** SKILL.md dan file pendampingnya, disalin utuh dari commit sumber yang dikunci di `metadata/upstream-lock.json`.
- **Entri:** satu aturan, contoh atau koreksi di knowledge base.
- **Baris penunjuk:** satu baris di SKILL.md yang menyebut sebuah file knowledge base dan kapan file itu dibuka.
- **Soal uji:** permintaan realistis, seperti yang akan diketik pengguna sungguhan, dengan kriteria lulus yang bisa dicek.

## Cara membuat entri

Langkahnya berurutan. Kalau satu langkah gagal, berhenti di situ dan entri tidak dibuat.

### 1. Wawancara

Jawab empat pertanyaan ini secara tertulis sebelum menulis apa pun:

1. Apa yang kurang atau salah di versi asli?
2. Kasus nyata apa yang memicunya? Contohnya soal, keluaran yang salah, atau tes yang gagal.
3. Dalam situasi apa model perlu membuka entri ini?
4. Bagaimana kita tahu entri ini berhasil?

Alasan: tanpa kasus nyata, entri hanya berisi selera. Entri seperti itu sulit diuji dan sulit dihapus kelak.

### 2. Cek versi asli

Cari di SKILL.md asli dan semua file pendampingnya, lalu catat bagian yang sudah dicek. Kalau ternyata sudah tercakup, entri tidak dibuat.

Alasan: isi yang mengulang membuat model membaca hal yang sama dua kali, dan dua versi kalimat yang sedikit berbeda bisa membingungkan.

### 3. Tulis soal uji dulu

Buat dua sampai tiga soal uji sebelum entrinya ditulis. Simpan setiap soal di `evals/` dengan format yang dipakai skill-creator, supaya bisa dijalankan lewat alat yang sama.

Alasan: kalau soalnya ditulis belakangan, soal cenderung dibuat supaya entrinya lulus.

### 4. Tulis entrinya

Ikuti aturan isi di bawah.

### 5. Uji dengan pembanding

- Jalankan setiap soal dua kali: sekali tanpa entri, sekali dengan entri. Jalankan bersamaan supaya kondisinya setara.
- Nilai dengan alat penilai di `evaluations/`. Lebih baik lagi kalau ada dua penilai.
- Entri diterima kalau minimal satu soal gagal tanpa entri dan lulus dengan entri, dan tidak ada soal lain yang jadi gagal.
- Kalau belum membaik, perbaiki entri lalu uji ulang. Kalau tetap tidak membaik, entri ditolak.

Alasan: tanpa pembanding, kita tidak tahu apakah hasilnya membaik karena entri atau cuma kebetulan.

### 6. Catat di registri

Tambahkan entri ke daftar di `MAINTENANCE.md`: skill, file, alasan, soal uji, hasil uji dan tanggal.

Alasan: saat sinkronisasi bulanan, registri ini yang dipakai untuk memeriksa apakah entri masih perlu.

## Aturan isi

1. **Hanya yang tidak ada di versi asli.** Tidak boleh ada salinan versi fork lama, header `name` atau `description`, atau paragraf yang mengulang versi asli. Header skill di file biasa bisa membuat file itu disangka skill, dan salinan lama membuat model membaca dua panduan yang saling bersaing.
2. **Satu entri, satu hal.** Setiap entri memuat judul pendek, aturannya dalam satu sampai tiga kalimat, alasan dan kasus pemicunya, serta bukti berupa angka, contoh atau nama soal uji. Entri kecil lebih mudah diuji, dibaca dan dihapus.
3. **Jelaskan alasannya, jangan hanya memerintah.** Tulis kenapa aturan itu penting, bukan sekadar "WAJIB" atau "JANGAN". Model yang paham alasannya bisa menerapkan aturan pada kasus yang tidak persis sama.
4. **Koreksi diberi tanda.** Entri yang membantah versi asli diberi label `KOREKSI`, menyebut bagian versi asli yang diganti (nama file dan judul bagiannya), dan menjelaskan kenapa versi asli salah. Contohnya rumus loss validasi PyTorch: hasil yang benar 1,4, sedangkan cara versi asli menghasilkan 2,0. Tanpa tanda ini, model tidak tahu mana yang harus diikuti.
5. **Ukuran dibatasi.** Maksimal 300 kata per file. Kalau lebih, pecah per topik dengan baris penunjuk sendiri. File ringkas hanya memakan konteks seperlunya.
6. **Tidak mengejutkan.** Entri tidak boleh menambah perilaku di luar tujuan skill, misalnya menjalankan perintah, membuka situs atau mengirim data. Pengguna memasang skill untuk hal yang dijanjikan deskripsinya.
7. **Istilah mengikuti versi asli,** supaya model tidak mengira itu dua hal yang berbeda.

## Baris penunjuk dan pemuatan bertahap

Model membaca tiga lapis. Deskripsi skill selalu terbaca. SKILL.md terbaca saat skill dipakai. File knowledge base hanya dibuka saat relevan.

- Satu baris untuk tiap file, dan menyebut kapan file itu dibuka. Contoh: "Baca `knowledge-base/loss.md` saat menghitung loss validasi."
- Tidak boleh berbunyi "baca sebelum menjawab", "selalu baca" atau "aturan lokal selalu menang". Kalimat seperti itu membuat semua file selalu terbaca, sehingga pemuatan bertahap tidak ada artinya.
- Baris penunjuk adalah satu-satunya perubahan pada SKILL.md. Simpan sebagai patch supaya terpasang lagi setelah sinkronisasi.

## Pemeriksaan otomatis di CI

Merge ditolak kalau salah satu pemeriksaan ini gagal:

- Ada header `name` atau `description` di file knowledge base.
- Ada file yang lebih dari 300 kata.
- Ada file tanpa baris penunjuk, atau baris penunjuk yang mengarah ke file yang tidak ada.
- Ada baris penunjuk yang memakai "selalu" atau "sebelum menjawab".
- Ada entri `KOREKSI` yang menyebut bagian versi asli yang tidak ada.
- Ada entri yang tidak tercatat di registri, atau tidak punya soal uji di `evals/`.

Alasan: aturan yang tidak dicek mesin lama-lama dilanggar tanpa ada yang sadar.

## Saat sinkronisasi bulanan

- Draft PR menandai entri yang mungkin usang, yaitu entri yang bagian versi aslinya berubah.
- Soal uji setiap entri dijalankan ulang terhadap versi asli yang baru tanpa entri. Kalau sudah lulus tanpa entri, entri diusulkan untuk dihapus.
- Entri `KOREKSI` yang masalahnya sudah diperbaiki di versi asli diusulkan untuk dihapus.
- Tidak ada entri yang dihapus atau diubah otomatis. Pemilik repo yang memutuskan.

Alasan: entri yang dulu perlu bisa jadi tidak perlu lagi setelah versi asli membaik, lalu cuma memakan konteks.

## Uji pemuatan

Uji ini dijalankan setiap kali baris penunjuk berubah:

- Uji di Claude Code sungguhan, tanpa menyodorkan isi file langsung ke model.
- Pada soal yang relevan, file harus benar-benar dibuka.
- Pada soal yang tidak relevan, file tidak boleh dibuka.

Alasan: uji mutu yang menyodorkan isi file langsung hanya membuktikan isinya berguna, bukan bahwa model akan membukanya sendiri.

## Yang dilarang

- Menyalin versi fork lama ke knowledge base.
- Entri tanpa kasus nyata atau tanpa soal uji.
- Mengubah SKILL.md asli selain baris penunjuk.
- Memasukkan data pribadi, kredensial, atau isi yang tidak boleh dibagikan.
