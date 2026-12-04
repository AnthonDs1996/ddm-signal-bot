# Panduan: memasang pemicu otomatis di cron-job.org (dikerjakan pemilik akun)

Kenapa perlu: jadwal bawaan GitHub tidak pernah berjalan untuk repo ini. cron-job.org (gratis) akan
"menekan tombol Run workflow" tiap 30 menit. Bot tetap berjalan di server GitHub; Mac tidak perlu menyala.

Token dan kata sandi selalu Anda yang memasukkan. Jangan tempel token di chat Claude.

## Bagian A - token GitHub (formulirnya sudah diisi Claude di tab Chrome)
1. Di tab GitHub "New fine-grained personal access token", periksa: nama `ddm-cron-trigger`,
   repo hanya `ddm-signal-bot`, izin `Actions: Read and write`.
   (Kalau tab tertutup: buat ulang di https://github.com/settings/personal-access-tokens/new dengan isi yang sama.)
2. Klik **Generate token** (hijau, paling bawah), lalu konfirmasi bila diminta.
3. Klik ikon salin di sebelah token `github_pat_...`, tempel sementara di Notes.

## Bagian B - akun cron-job.org
1. Buka https://console.cron-job.org/signup dan daftar (email + kata sandi Anda sendiri), lalu konfirmasi email.
2. Login ke https://console.cron-job.org

## Bagian C - membuat job
1. Klik **CREATE CRONJOB**.
2. Tab **COMMON**:
   - Title: `ddm-signal-bot`
   - URL: `https://api.github.com/repos/AnthonDs1996/ddm-signal-bot/actions/workflows/scan.yml/dispatches`
   - Execution schedule: pilih **Every 30 minutes** (cukup; bot sendiri diam saat pasar tutup).
3. Tab **ADVANCED**:
   - Request method: **POST**
   - Headers (klik "Add header" tiga kali):
     | Key | Value |
     |---|---|
     | `Authorization` | `Bearer ` lalu tempel token Anda (ada spasi setelah Bearer) |
     | `Accept` | `application/vnd.github+json` |
     | `Content-Type` | `application/json` |
   - Request body: `{"ref":"main","inputs":{"mode":"cron"}}`
4. Klik **TEST RUN**. Hasil yang benar: status **204 No Content**.
   - 401 atau 403: token salah atau izinnya bukan "Actions: Read and write".
   - 404: URL salah ketik, atau token tidak diberi akses ke repo ddm-signal-bot.
   - 422: body salah ketik.
5. Klik **CREATE** / **SAVE**.

## Tanda berhasil
Telegram Anda menerima (sekali saja):
"KABAR BOT: pemicu otomatis cron-job.org BERHASIL menjalankan bot sendiri ...".
Catatan: TEST RUN di langkah C4 sudah ikut memicu pesan ini. Bukti bahwa jadwalnya benar-benar jalan sendiri
adalah run baru yang muncul tiap 30 menit di GitHub > Actions > ddm-scan (Claude bisa mengeceknya untuk Anda).

## Mematikan
Nonaktifkan job di cron-job.org, atau hapus token di GitHub > Settings > Developer settings > Fine-grained tokens.
