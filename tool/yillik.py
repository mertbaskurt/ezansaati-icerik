#!/usr/bin/env python3
"""Diyanet yıllık vakit aynası (K-28).

Diyanet'in namazvakitleri.diyanet.gov.tr sayfasında her ilçe için o takvim
yılının bütün vakitleri yayımlanır. Bu araç her ilçe için yılda bir kez
o tabloyu okur ve küçük bir dosyaya yazar:

  site/v1/yillik/{ilceId}/{yyyy}.json
  {"v":1,"ilce":"9541","yil":2026,"kaynak":"...","utc_kurali":[...],
   "gunler":[["2026-01-01",180,"12.7.1447","06:33","08:03","12:57",
              "15:20","17:41","19:05"], ...]}

Satır: tarih, o günün UTC farkı (dakika, öğlen), Hicri kısa tarih, imsak,
güneş, öğle, ikindi, akşam, yatsı (yerel saat). Uygulama bu dosyayı bir
kez indirince ilçenin bütün yılı cihazda olur.

Dosyası tam olan ilçe yeniden indirilmez; yıl değişince yeni yıl okunur.
EzanVakti aynasıyla (site/v1/vakitler) çakışan günler karşılaştırılır.

UTC farkı veriden çıkarılır, ülke tablosu tutulmaz: tablodaki öğle
saatinin yaz saati geçişlerinde yaptığı sıçramalar ve EzanVakti'nin o
ilçe için verdiği UTC farkları, IANA saat dilimlerinin o yılki fark
dizileriyle karşılaştırılır. Yalnızca bir dizi tutarsa dosya yazılır;
tutmazsa ilçe atlanır ve uygulama aylık aynaya düşer (yanlış saat
yazmaktansa yazmamak).
Yalnızca Python standart kütüphanesi.
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo, available_timezones

SITE = 'https://namazvakitleri.diyanet.gov.tr'
USER_AGENT = 'EzanSaati-ayna/1.0 (+https://github.com/mertbaskurt/ezansaati-icerik)'

# Öğle saatinde bundan büyük günlük sıçrama yaz saati geçişidir (güneşin
# kendi kayması günde en çok ~0,5 dk).
JUMP_MIN = 15
AYLAR = {'ocak': 1, 'şubat': 2, 'mart': 3, 'nisan': 4, 'mayıs': 5, 'haziran': 6,
         'temmuz': 7, 'ağustos': 8, 'eylül': 9, 'ekim': 10, 'kasım': 11, 'aralık': 12}
HICRI = {'muharrem': 1, 'safer': 2, 'rebiulevvel': 3, 'rebiülevvel': 3,
         'rebiulahir': 4, 'rebiülahir': 4, 'cemaziyelevvel': 5,
         'cemaziyelahir': 6, 'recep': 7, 'receb': 7, 'şaban': 8, 'ramazan': 9,
         'şevval': 10, 'zilkade': 11, 'zilkâde': 11, 'zilhicce': 12}
HM = re.compile(r'^\d{2}:\d{2}$')


def tr_lower(s):
    return s.replace('I', 'ı').replace('İ', 'i').lower()


def fetch(url, delay, retries=3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req, timeout=40) as res:
                body = res.read().decode('utf-8', 'replace')
            time.sleep(delay)
            return body
        except (urllib.error.URLError, TimeoutError) as e:
            wait = delay * (attempt + 2) * 5
            print(f'  ! {url}: {e} — {wait:.0f} sn sonra yeniden', file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f'alınamadı: {url}')


def cell_text(c):
    return html.unescape(re.sub(r'<[^>]+>', '', c)).strip()


def parse_yearly(page):
    """Sayfadaki yıllık tablo → [(tarih, hicri kısa, [6 saat])]."""
    i = page.find('table-caption-yearly')
    if i < 0:
        raise ValueError('yıllık tablo yok')
    rows = []
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>', page[i:], flags=re.S):
        cells = [cell_text(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', r, flags=re.S)]
        if len(cells) != 8:
            continue
        d = cells[0].split()
        h = cells[1].split()
        if len(d) < 3 or len(h) != 3:
            raise ValueError(f'satır çözülemedi: {cells[:2]}')
        date = dt.date(int(d[2]), AYLAR[tr_lower(d[1])], int(d[0]))
        hm = HICRI.get(tr_lower(h[1]))
        if hm is None:
            raise ValueError(f'Hicri ay bilinmiyor: {h[1]}')
        times = cells[2:8]
        if not all(HM.match(t) for t in times):
            raise ValueError(f'saat biçimi: {times}')
        rows.append((date, f'{int(h[0])}.{hm}.{int(h[2])}', times))
    return rows


def validate(rows):
    if not rows:
        raise ValueError('boş tablo')
    year = rows[0][0].year
    days = 366 if (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)) else 365
    if len(rows) != days:
        raise ValueError(f'{len(rows)} gün (beklenen {days})')
    for a, b in zip(rows, rows[1:]):
        if (b[0] - a[0]).days != 1:
            raise ValueError(f'gün atlandı: {a[0]} → {b[0]}')
    return year


def noon_offset(tz, date):
    noon = dt.datetime(date.year, date.month, date.day, 12, tzinfo=ZoneInfo(tz))
    return int(noon.utcoffset().total_seconds() // 60)


_SERIES = {}


def offset_series(year):
    """Yılın her günü için öğlen UTC farkı dizisi → o diziyi izleyen saat
    dilimleri. Aynı kuralları izleyen bölgeler tek dizide birleşir."""
    if year not in _SERIES:
        start = dt.date(year, 1, 1)
        days = (dt.date(year + 1, 1, 1) - start).days
        dates = [start + dt.timedelta(days=i) for i in range(days)]
        series = {}
        for tz in sorted(available_timezones()):
            if tz.startswith(('posix/', 'right/')) or tz in ('Factory', 'localtime'):
                continue
            try:
                key = tuple(noon_offset(tz, d) for d in dates)
            except (ValueError, OSError):
                continue
            series.setdefault(key, []).append(tz)
        _SERIES[year] = series
    return _SERIES[year]


def mirror_offsets(root, ilce):
    """EzanVakti aynasındaki günlerin UTC farkı (dakika), ISO tarihten."""
    folder = os.path.join(root, 'vakitler', ilce)
    out = {}
    if not os.path.isdir(folder):
        return out
    for name in os.listdir(folder):
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            for day in json.load(f):
                m = re.search(r'([+-])(\d{2}):(\d{2})$', day.get('MiladiTarihUzunIso8601') or '')
                if not m:
                    continue
                d, mo, y = day['MiladiTarihKisa'].split('.')
                minutes = int(m.group(2)) * 60 + int(m.group(3))
                out[dt.date(int(y), int(mo), int(d))] = -minutes if m.group(1) == '-' else minutes
    return out


def infer_offsets(rows, anchors):
    """Tablodaki öğle sıçramalarına ve aynadaki farklara uyan tek fark
    dizisi ve onu izleyen örnek saat dilimleri; bulunamazsa (None, sebep)."""
    year = rows[0][0].year
    noon = [int(t[2][:2]) * 60 + int(t[2][3:]) for _, _, t in rows]
    deltas = [0] + [b - a for a, b in zip(noon, noon[1:])]
    index = {d: i for i, (d, _, _) in enumerate(rows)}
    usable = {index[d]: off for d, off in anchors.items() if d in index}
    if not usable:
        return None, 'aynada bu yıldan gün yok'
    fits = []
    for key, zones in offset_series(year).items():
        if len(key) != len(rows):
            continue
        ok = True
        for i in range(1, len(key)):
            step = key[i] - key[i - 1]
            if abs(deltas[i] - step) > 3 or (step == 0 and abs(deltas[i]) >= JUMP_MIN):
                ok = False
                break
        if not ok:
            continue
        # Geçiş gününün gece yarısı farkı öğlenkinden ayrı olabilir.
        if all(key[i] == off for i, off in usable.items()
               if i == 0 or key[i] == key[i - 1]):
            fits.append((key, zones))
    if len(fits) == 1:
        return list(fits[0][0]), fits[0][1][:3]
    if not fits:
        return None, 'uyan saat dilimi yok'
    return None, f'{len(fits)} dizi uyuyor: ' + ', '.join(z[0] for _, z in fits[:4])


def compare_with_mirror(root, ilce, rows):
    """EzanVakti aynasıyla çakışan günlerde fark sayısı."""
    folder = os.path.join(root, 'vakitler', ilce)
    if not os.path.isdir(folder):
        return 0, 0
    mirror = {}
    for name in os.listdir(folder):
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            for day in json.load(f):
                d, m, y = day['MiladiTarihKisa'].split('.')
                mirror[dt.date(int(y), int(m), int(d))] = [
                    day[k] for k in ('Imsak', 'Gunes', 'Ogle', 'Ikindi', 'Aksam', 'Yatsi')]
    same = diff = 0
    for date, _, times in rows:
        if date in mirror:
            if mirror[date] == times:
                same += 1
            else:
                diff += 1
    return same, diff


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='site/v1')
    ap.add_argument('--gecikme', type=float, default=0.5, help='istekler arası saniye')
    ap.add_argument('--sinir', type=int, default=0, help='deneme için en çok ilçe')
    ap.add_argument('--sure-dk', type=float, default=0,
                    help='bu kadar dakika sonra yeni istek yapmadan bitir (0 = sınırsız)')
    ap.add_argument('--zorla', action='store_true', help='tam dosyaları da yenile')
    args = ap.parse_args()

    root = args.out
    out_root = os.path.join(root, 'yillik')
    os.makedirs(out_root, exist_ok=True)
    this_year = dt.date.today().year
    started = dt.datetime.now(dt.timezone.utc)
    out_of_time = False
    fetched = skipped = 0
    failed, mismatched = [], []
    compared = differing = 0

    listed = os.path.join(root, 'konumlar', 'ulkeler.json')
    if os.path.exists(listed):
        with open(listed, encoding='utf-8') as f:
            countries = [u['id'] for u in json.load(f)]
    else:
        countries = [n[:-5] for n in os.listdir(os.path.join(root, 'konumlar'))
                     if n.endswith('.json') and n[:-5].isdigit()]
    countries.sort(key=lambda i: (i != '2', int(i)))
    no_offset = []
    seen = set()
    for ulke in countries:
        path = os.path.join(root, 'konumlar', f'{ulke}.json')
        if not os.path.exists(path):
            print(f'  ! {path} yok, ülke atlandı', file=sys.stderr)
            continue
        with open(path, encoding='utf-8') as f:
            places = json.load(f)
        for place in places:
            for ilce in place['ilceler']:
                if args.sinir and fetched >= args.sinir:
                    break
                ilce_id = ilce['IlceID']
                if ilce_id in seen:
                    continue
                seen.add(ilce_id)
                if args.sure_dk and (dt.datetime.now(dt.timezone.utc) - started).total_seconds() > args.sure_dk * 60:
                    out_of_time = True
                    break
                target = os.path.join(out_root, ilce_id, f'{this_year}.json')
                if os.path.exists(target) and not args.zorla:
                    skipped += 1
                    continue
                try:
                    rows = parse_yearly(fetch(f'{SITE}/tr-TR/{ilce_id}', args.gecikme))
                    year = validate(rows)
                except (RuntimeError, ValueError, KeyError) as e:
                    failed.append(ilce_id)
                    print(f'  ! {ilce_id}: {e}', file=sys.stderr)
                    continue
                offsets, zone = infer_offsets(rows, mirror_offsets(root, ilce_id))
                if offsets is None:
                    no_offset.append(f'{ilce_id}: {zone}')
                    print(f'  ! {ilce_id}: UTC farkı çıkarılamadı ({zone})', file=sys.stderr)
                    continue
                same, diff = compare_with_mirror(root, ilce_id, rows)
                compared += same + diff
                differing += diff
                if diff:
                    mismatched.append(ilce_id)
                data = {
                    'v': 1,
                    'ilce': ilce_id,
                    'yil': year,
                    'kaynak': f'{SITE}/tr-TR/{ilce_id}',
                    'utc_kurali': zone,
                    'gunler': [
                        [d.isoformat(), o, h, *t] for (d, h, t), o in zip(rows, offsets)
                    ],
                }
                os.makedirs(os.path.dirname(os.path.join(out_root, ilce_id, f'{year}.json')), exist_ok=True)
                with open(os.path.join(out_root, ilce_id, f'{year}.json'), 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
                fetched += 1
                if fetched % 500 == 0:
                    print(f'{fetched} ilçe tamam')

    # Geçmiş yıllar silinir.
    removed = 0
    for ilce in os.listdir(out_root):
        folder = os.path.join(out_root, ilce)
        if not os.path.isdir(folder):
            continue
        for name in os.listdir(folder):
            if name.endswith('.json') and int(name[:4]) < this_year:
                os.remove(os.path.join(folder, name))
                removed += 1

    summary = {
        'calisma': started.isoformat(timespec='seconds'),
        'sure_sn': round((dt.datetime.now(dt.timezone.utc) - started).total_seconds()),
        'sure_doldu': out_of_time,
        'indirilen': fetched,
        'atlanan_tam': skipped,
        'hata': failed,
        'utc_farki_yok': no_offset[:100],
        'utc_farki_yok_sayi': len(no_offset),
        'karsilastirilan_gun': compared,
        'farkli_gun': differing,
        'farkli_ilce': mismatched[:50],
        'silinen_dosya': removed,
        'kaynak': SITE,
    }
    with open(os.path.join(out_root, 'durum.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))
    # Diyanet'te sayfası hep bozuk olan birkaç ilçe var (HTTP 500, tablosuz
    # sayfa, "1.00:" saatleri; Aralık 2026'da 14). Onlar işi düşürmez,
    # durum.json'da listelenir. Pay, bu çalışmada açılan bütün sayfalara
    # oranlanır: site kesilirse hepsi düşer ve iş yine kırmızı olur.
    tried = fetched + len(failed) + len(no_offset)
    if len(failed) > max(25, tried // 10):
        print(f'HATA: {tried} sayfanın {len(failed)} tanesi okunamadı', file=sys.stderr)
        sys.exit(1)
    # Diyanet sayfası ile EzanVakti aynası %1'den fazla ayrışıyorsa dur.
    if compared and differing / compared > 0.01:
        sys.exit(2)


if __name__ == '__main__':
    main()
