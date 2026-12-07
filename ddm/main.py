"""Satu siklus bot (dijalankan GitHub Actions tiap 30 menit saat pasar forex buka).

Pakai:
  python3 -m ddm.main                  siklus normal
  python3 -m ddm.main --dry-run        cetak saja, tidak menyimpan dan tidak mengirim
  python3 -m ddm.main --now "2026-12-03 05:10" --dry-run   simulasi waktu tertentu (memakai data sampai waktu itu)
  python3 -m ddm.main --test-telegram  kirim pesan tes
Bot ini TIDAK PERNAH menaruh order. Ia hanya mengirim usulan dan menilai hasilnya secara paper."""
import argparse, json, os, sys, datetime as dt
from . import data, strategy, journal, telegram

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIB = dt.timedelta(hours=7)
DAYS_ID = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']


def wib(t):
    t = t + WIB
    return '%s %s WIB' % (DAYS_ID[t.weekday()], t.strftime('%d-%m %H:%M'))


def market_open(now):
    wd = now.weekday()
    return wd in (0, 1, 2, 3) or (wd == 4 and now.hour < 22) or (wd == 6 and now.hour >= 22)


def waiting_for_week_open(now, last_bar):
    """Yahoo baru punya bar pekan baru sekitar Senin 00:00 UTC, padahal pasar buka Minggu 22:00 UTC.
    Selama jeda itu bar terakhir masih bar Jumat: wajar, bukan masalah data."""
    reopening = (now.weekday() == 6 and now.hour >= 22) or (now.weekday() == 0 and now.hour < 1)
    return reopening and now - last_bar < dt.timedelta(hours=60)


def yn(v):
    return 'ya' if v else 'tidak'


def msg_proposal(p, cfg, rows):
    pair = p['pair']; f = lambda x: journal.fmt_price(pair, x)
    side = 1 if p['side'] == 'BUY' else -1
    same = [r for r in rows if r['status'] in ('pending', 'filled') and r['pair'].endswith('JPY')
            and ((1 if r['side'] == 'BUY' else -1) == side) and r['pair'] != pair]
    notes = ('Mode %s, tren D1 %s. Harga di %s SMA50 H1, RSI H1 %s. Dekat swing 24j: %s, swing 72j: %s, Bollinger: %s. '
             'M30 ke arah limit: %s (RSI %s), M15: %s (RSI %s).') % (
        'fade (melawan tren)' if p['mode'] == 'fade' else 'searah tren', p['trend_d1'], p['vs_sma50_h1'], p['rsi_h1'],
        yn(p['near_swing24']), yn(p['near_swing72']), yn(p['near_bollinger']),
        yn(p['m30_align']), p['rsi_m30'], yn(p['m15_align']), p['rsi_m15'])
    warn = []
    if p['near_yday_hl']:
        warn.append('entry dekat high/low kemarin (data channel: win rate 33% vs 50%)')
    if p['rsi_stretched']:
        warn.append('plus: RSI H1 jenuh searah order (data channel: win rate 67%, n=33)')
    if same:
        warn.append('sudah ada %d usulan JPY aktif searah (%s): risiko berkorelasi' % (len(same), ', '.join(r['pair'] for r in same)))
    L = ['USULAN SINYAL (PAPER) - %s' % pair, '',
         'Akun: %s' % cfg['account_label'],
         'Symbol/Pair: %s' % pair,
         'Pending Order: %s' % p['order_type'],
         'Price: %s' % f(p['price']),
         'Stop Loss: %s (%d pip)' % (f(p['sl']), p['sl_pips']),
         'Take Profit: %s (%d pip)' % (f(p['tp']), p['tp_pips']),
         'Expired After: %d jam (sampai %s)' % (cfg['expiry_hours'], wib(p['expiry_utc'])),
         'Notes: ' + notes, '',
         'Catatan sistem (bukan kolom TF):',
         '- Backtest pasangan: %s' % cfg['pairs'][pair]['backtest']]
    L += ['- ' + w for w in warn]
    L += ['- Dibuat %s. Cek harga di platform sebelum memasang; keputusan di tangan Anda.' % wib(p['created_utc'])]
    return '\n'.join(L)


def msg_event(r, event, rows):
    head = '%s %s %s' % (r['pair'], r['order_type'], r['price'])
    if event == 'filled':
        return 'TERISI (PAPER) - %s\nOrder terisi %s. Menunggu SL %s / TP %s.' % (
            head, wib(dt.datetime.strptime(r['fill_utc'], journal.T)), r['sl'], r['tp'])
    if event == 'expired':
        return 'KEDALUWARSA - %s\nHarga tidak menyentuh limit sampai %s. Batalkan order jika sudah dipasang.' % (
            head, wib(dt.datetime.strptime(r['expiry_utc'], journal.T)))
    status = 'PROFIT %+d pip (TP)' % int(r['result_pips']) if r['status'] == 'win' else 'LOSS %+d pip (SL)' % int(r['result_pips'])
    return 'HASIL (PAPER) - %s\n%s\n\n%s' % (head, status, journal.lesson(rows, r).split('\n', 1)[1])


def run(args):
    cfg = json.load(open(os.path.join(ROOT, 'config.json')))
    now = dt.datetime.strptime(args.now, '%Y-%m-%d %H:%M') if args.now else dt.datetime.utcnow().replace(second=0, microsecond=0)
    if not market_open(now) and not args.force:
        print('Pasar tutup (%s). Tidak ada yang dikerjakan.' % wib(now))
        return
    rows = journal.load(); rt = journal.runtime(); out = []; errors = []
    today = now.date().isoformat()
    in_window = cfg['decision_window_utc'][0] <= now.hour < cfg['decision_window_utc'][1] and now.weekday() < 5
    for pair in cfg['pairs']:
        try:
            h1, m15, src = data.get_bars(pair)
        except Exception as e:
            errors.append('%s: %s' % (pair, e)); continue
        if args.now:
            h1 = [b for b in h1 if b[0] <= now]; m15 = [b for b in m15 if b[0] <= now]
        if not h1 or (now - h1[-1][0]) > dt.timedelta(hours=3):
            if h1 and waiting_for_week_open(now, h1[-1][0]):
                print('%s: menunggu bar pembukaan pekan (bar terakhir %s)' % (pair, h1[-1][0]))
            else:
                errors.append('%s: data %s tertinggal (bar terakhir %s)' % (pair, src, h1[-1][0] if h1 else '-'))
            continue
        for r in journal.active(rows, pair):
            ev = journal.update(r, h1, now)
            if ev:
                out.append(msg_event(r, ev, rows))
                if ev == 'closed':
                    journal.append_lesson(journal.lesson(rows, r)) if not args.dry_run else None
        decided = rt['decided'].get(pair) == today
        if (in_window or args.force) and not decided and not journal.active(rows, pair):
            p, why = strategy.propose(pair, h1, m15, data.resample(m15, 30), now, cfg)
            rt['decided'][pair] = today
            if p:
                journal.add(rows, p); out.append(msg_proposal(p, cfg, rows))
            print('%s: %s' % (pair, 'usulan %s %s' % (p['order_type'], journal.fmt_price(pair, p['price'])) if p else 'tidak ada usulan, ' + why))
    # Kabar sekali per jenis pemicu otomatis: jadwal GitHub sendiri, atau pemicu luar (cron-job.org, mode "cron").
    trig = os.environ.get('DDM_TRIGGER', '')
    src_name = {'schedule': 'jadwal otomatis GitHub', 'cron': 'pemicu otomatis cron-job.org'}.get(trig)
    if src_name and not rt['alerts'].get('first_' + trig):
        rt['alerts']['first_' + trig] = now.strftime(journal.T)
        out.insert(0, 'KABAR BOT: %s BERHASIL menjalankan bot sendiri (%s). Bot kini memantau pasar tiap 30 menit tanpa Mac Anda. '
                      'Uji mandiri dianggap lolos.' % (src_name, wib(now)))
    hc = journal.health(rows, cfg)
    if hc and hc[0] < cfg['health']['min_pf'] and rt['alerts'].get('health') != len(journal.closed(rows)):
        rt['alerts']['health'] = len(journal.closed(rows))
        out.append('ALARM METODE\n%d usulan terakhir: profit factor %.2f, win rate %.0f%%. Metode mungkin sudah tidak cocok dengan pasar. '
                   'Usulan tetap berjalan (rem otomatis terbukti merugikan di backtest). Tinjauan mingguan Claude akan membedahnya.' % (hc[2], hc[0], hc[1]))
    for key, text in journal.findings(rows, cfg):
        if rt['alerts'].get('finding_' + key) != text.split(':')[1][:20]:
            rt['alerts']['finding_' + key] = text.split(':')[1][:20]
            out.append('TEMUAN BARU (kandidat aturan, belum dipakai)\n%s\nPerlu diuji ulang sebelum dijadikan aturan.' % text)
    week = now.strftime('%G-W%V')
    if now.weekday() == 4 and now.hour >= 21 and rt['alerts'].get('weekly') != week:
        rt['alerts']['weekly'] = week
        c = [r for r in journal.closed(rows) if r['close_utc'][:10] >= (now - dt.timedelta(days=7)).strftime('%Y-%m-%d')]
        net = sum(int(r['result_pips']) for r in c)
        out.append('RINGKASAN MINGGUAN (PAPER)\nSelesai minggu ini: %d, menang %d, kalah %d, net %+d pip.\nTotal sejak awal: %d usulan.' % (
            len(c), sum(r['status'] == 'win' for r in c), sum(r['status'] == 'loss' for r in c), net, len(rows)))
    if errors:
        print('Masalah data:\n' + '\n'.join(errors))
        if len(errors) == len(cfg['pairs']) and rt['alerts'].get('data_error') != today:
            rt['alerts']['data_error'] = today
            out.append('MASALAH DATA\nSemua sumber data gagal hari ini:\n' + '\n'.join(errors))
    if args.demo:
        for m in out or ['(tidak ada usulan pada waktu simulasi ini)']:
            telegram.send('[UJI - BUKAN SINYAL NYATA, simulasi %s]\n\n%s' % (wib(now), m))
        print('Uji selesai: %d pesan dikirim, jurnal tidak diubah.' % len(out))
        return
    if args.dry_run:
        print('\n\n'.join(out) if out else '(tidak ada pesan)')
        return
    journal.save(rows); journal.save_runtime(rt); journal.report(rows, cfg, now)
    for m in out:
        telegram.send(m)
    print('Selesai: %d pesan.' % len(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--now')
    ap.add_argument('--force', action='store_true', help='abaikan jam pasar dan jendela keputusan (untuk uji)')
    ap.add_argument('--test-telegram', action='store_true')
    ap.add_argument('--demo', action='store_true', help='kirim hasil simulasi ke Telegram berlabel UJI, tanpa menyimpan jurnal')
    ap.add_argument('--notify', help='kirim teks bebas ke Telegram (dipakai tinjauan mingguan)')
    a = ap.parse_args()
    if a.notify:
        sys.exit(0 if telegram.send(a.notify.replace('\\n', '\n')) else 1)
    if a.test_telegram:
        ok = telegram.send('Tes koneksi bot diam-diam-merayap berhasil. Usulan sinyal (paper) akan masuk ke chat ini.')
        sys.exit(0 if ok else 1)
    run(a)


if __name__ == '__main__':
    main()
