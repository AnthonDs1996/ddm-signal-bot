# Bot usulan sinyal "diam diam merayap" (paper)

Bot ini berjalan sendiri di GitHub Actions setiap 30 menit selama pasar forex buka (Senin pagi sampai Sabtu pagi WIB).
Mac tidak perlu menyala. Bot **tidak pernah menaruh order**: ia mengirim usulan ke Telegram dan menilai hasilnya secara paper.
Keputusan dan eksekusi di akun pribadi selalu oleh pemilik akun.

## Cara kerja satu siklus
1. Ambil harga H1 (1 tahun) dan M15 (5 hari) dari Yahoo Finance; cadangan Twelve Data bila kuncinya ada. M30 dibentuk dari M15.
2. Nilai usulan yang masih aktif: terisi, kena SL, kena TP, atau kedaluwarsa. Kirim kabarnya ke Telegram.
3. Hanya di jendela 05:00-07:00 UTC (12:00-14:00 WIB), sekali per pasangan per hari:
   - tren D1 (close vs SMA20 harian dan kemiringannya),
   - mode rezim shadow K=10 (fade atau searah; diam bila keduanya negatif),
   - order limit 26 pip dari harga jam 05 UTC, SL 50, TP 100, kedaluwarsa 48 jam,
   - konteks D1/H1/M30/M15 dicatat dan ditampilkan sebagai informasi (belum jadi syarat).
4. Saat usulan selesai, tulis pelajaran otomatis (kondisi, jalannya harga, dugaan sebab).
5. Perbarui laporan statistik; kirim alarm bila 20 usulan terakhir memburuk (PF < 0,9),
   dan kabar "temuan baru" bila suatu kondisi berbeda jauh dengan sampel cukup (>= 30 per sisi).
6. Jumat malam: ringkasan mingguan.

Kenapa keputusan hanya jam 05 UTC: pemicu intraday sudah diuji dan hasilnya lebih buruk (lihat `../HASIL_PERLUASAN.md`).

## Struktur
| Path | Isi |
|---|---|
| `config.json` | Pasangan, SL/TP, offset, jendela keputusan, batas alarm |
| `ddm/data.py` | Ambil harga (Yahoo, Twelve Data) |
| `ddm/strategy.py` | Metode: tren D1, mode shadow, susun usulan, konteks multi-timeframe |
| `ddm/journal.py` | Jurnal, penilaian hasil, pelajaran otomatis, laporan |
| `ddm/telegram.py` | Kirim pesan |
| `ddm/main.py` | Satu siklus |
| `state/signals.csv` | Semua usulan dan hasilnya |
| `state/LAPORAN.md` | Statistik terbaru |
| `state/PELAJARAN_OTOMATIS.md` | Pelajaran per usulan yang selesai |
| `state/runtime.json` | Catatan kecil antar-run |
| `ADAPTASI.md` | Aturan belajar/adaptasi (apa yang otomatis, apa yang perlu persetujuan) dan riwayat perubahan |
| `reviews/` | Tinjauan mingguan oleh Claude (Sabtu pagi) |
| `tools/setup_telegram.py` | Menghubungkan bot Telegram (dijalankan pemilik di Mac) |
| `.github/workflows/scan.yml` | Jadwal GitHub Actions |

## Perintah lokal
```
python3 -m ddm.main --dry-run                              # satu siklus tanpa menyimpan/mengirim
python3 -m ddm.main --now "2026-12-03 05:10" --dry-run     # simulasi waktu tertentu
python3 -m ddm.main --test-telegram                        # tes kirim (butuh token di environment)
```

## Menyalakan dan mematikan
- Menyala terus selama workflow aktif. Mematikan: GitHub > Actions > ddm-scan > Disable workflow.
- Tes manual: GitHub > Actions > ddm-scan > Run workflow (mode `normal` atau `test-telegram`).

## Pemicu luar (cron-job.org)
Jadwal bawaan GitHub (`schedule`) tidak pernah berjalan untuk repo private di akun ini (dicek 3-4 Des 2026, juga di repo xauusd-signal-bot),
jadi bot dipicu dari luar. Terpasang 4 Des 2026: job `ddm-signal-bot` di console.cron-job.org, tiap 30 menit (zona Asia/Jakarta), uji coba 204.
cron-job.org memanggil GitHub tiap 30 menit dengan token `ddm-cron-trigger` (fine-grained, hanya repo ini, izin Actions read/write).
- URL: `https://api.github.com/repos/AnthonDs1996/ddm-signal-bot/actions/workflows/scan.yml/dispatches`, metode POST
- Header: `Authorization: Bearer <token>`, `Accept: application/vnd.github+json`, `Content-Type: application/json`
- Body: `{"ref":"main","inputs":{"mode":"cron"}}`
- Kalau jadwal GitHub ternyata ikut jalan, tidak masalah: concurrency membuat run antre, dan keputusan dibatasi sekali per pasangan per hari.
- Repo ini publik sejak 22 Des 2026 supaya menit Actions gratis. Jangan pernah menulis token, chat ID, atau data akun di file, pesan commit, atau log.
- Mematikan: nonaktifkan job di cron-job.org, atau hapus token di GitHub > Settings > Developer settings > Fine-grained tokens.

## Perawatan otomatis
- Bila satu siklus gagal, GitHub langsung mengirim "ALARM BOT" ke Telegram (sekali per rangkaian gagal).
- Tugas Claude di Mac `ddm-cek-perbaiki-harian` (tiap hari 07:30 WIB) memeriksa run 24 jam terakhir,
  memperbaiki bug operasional setelah lolos uji, mencatatnya di `ADAPTASI.md`, dan melapor ke Telegram.
  Metode trading tidak pernah diubah oleh tugas ini. Tugas ini hanya jalan saat Mac dan aplikasi Claude menyala;
  bila terlewat, ia berjalan saat aplikasi dibuka lagi.
- Pengguna memilih agar bot tidak pernah dimatikan (4 Des 2026).

## Batas
- Hasil backtest masih indikasi dan bergantung rezim pasar. Tahap ini paper trading.
- Data Yahoo tidak resmi dan bisa tertunda; selalu cek harga di platform sebelum memasang order.
- Jadwal GitHub bisa telat beberapa menit.
