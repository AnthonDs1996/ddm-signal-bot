# Aturan adaptasi bot (opsi 3)

## Otomatis penuh (tanpa intervensi, berjalan di GitHub)
- Pemilihan mode harian fade / searah tren oleh shadow K=10 (terbukti di backtest).
- Pencatatan, penilaian hasil, pelajaran per usulan, statistik per kondisi, alarm, ringkasan mingguan.

## Otomatis lewat gerbang uji (dijalankan Claude dalam tinjauan mingguan)
Perubahan KECIL yang boleh langsung diterapkan tanpa menunggu pemilik:
- menambah atau mengeluarkan satu pasangan dari `config.json`.
Syarat gerbang (semua wajib):
1. Diuji pada data harga historis minimal 2 tahun dengan mesin `analysis/sim5.py` (keputusan jam 05 UTC, biaya 2 pip).
2. Profit factor membaik di KEDUA periode (data latih dan data uji), dan drawdown tidak naik lebih dari 10%.
3. Minimal 30 trade per periode.
4. Hasil, alasan, dan cara membatalkan dicatat di bagian Riwayat di bawah, lalu dikabarkan ke Telegram.
Aturan "matikan pasangan karena sedang rugi" sudah diuji dan GAGAL (lihat `../HASIL_ADAPTASI.md`), jadi tidak dipakai.

## Perlu persetujuan pemilik
Mengubah metode: SL/TP, offset, jam keputusan, mode, syarat entry, filter baru, sumber data, atau kode bot.
Claude menulis usulan beserta hasil ujinya di `reviews/`, lalu menunggu persetujuan.

## Batas tetap
Bot tidak pernah menaruh order. Eksekusi di akun pribadi selalu oleh pemilik.

## Riwayat perubahan
| Tanggal | Perubahan | Hasil uji | Cara membatalkan |
|---|---|---|---|
| 2026-12-22 | Bot mati 21-12 14:30 WIB s/d 22-12 11:44 WIB karena jatah gratis GitHub Actions (2.000 menit per bulan untuk semua repo private) habis dan budget tambahan $0. Atas persetujuan pemilik, repo dijadikan publik supaya menit Actions gratis. Kode, config, dan metode trading tidak berubah | riwayat dan 36 sampel log bebas token/chat ID; run normal sukses dan jurnal menyusul otomatis | GitHub > repo > Settings > Danger Zone > Change visibility > Private (jatah gratis berlaku lagi) |
| 2026-12-19 | Alarm Telegram kini tetap terkirim bila checkout GitHub gagal (run 18-12 20:00 UTC gagal karena jaringan GitHub, dan alarmnya ikut gagal karena kode bot belum terunduh). Metode trading tidak berubah | YAML valid, kedua jalur alarm lolos uji tiruan, dry-run biasa dan simulasi lolos | `git revert` commit "Alarm tetap terkirim saat checkout gagal" |
| 2026-12-07 | Perbaikan alarm palsu "MASALAH DATA" tiap pembukaan pekan: Yahoo baru punya bar baru sekitar Senin 07:00 WIB, jadi Senin 05:00-08:00 WIB bar Jumat dianggap wajar (`waiting_for_week_open` di ddm/main.py). Metode trading tidak berubah | dry-run biasa dan simulasi lolos; alarm tetap muncul untuk data basi di luar jeda itu | `git revert` commit "Perbaiki alarm palsu data saat pembukaan pekan" |
| 2026-12-04 | Alarm Telegram sekali saat siklus mulai gagal; tugas Mac harian `ddm-cek-perbaiki-harian` (07:30 WIB) memperbaiki bug operasional setelah lolos uji, tanpa mengubah metode | run normal sukses | hapus langkah "Alarm Telegram" di scan.yml; matikan tugas di Claude > Terjadwal |
| 2026-12-04 | Mode `cron` untuk pemicu luar (cron-job.org) karena jadwal GitHub tidak pernah jalan; kabar Telegram sekali per jenis pemicu | uji lokal | hapus mode cron di scan.yml dan blok "Kabar sekali per jenis pemicu" di ddm/main.py |
| 2026-12-03 | Kabar otomatis ke Telegram saat run terjadwal GitHub pertama berhasil (penanda uji mandiri) | uji lokal | hapus blok first_schedule di ddm/main.py |
| 2026-12-03 | Versi awal: GBPJPY, EURJPY, CADJPY, CHFJPY, USDJPY | lihat HASIL_PERLUASAN.md | - |
