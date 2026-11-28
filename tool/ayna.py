#!/usr/bin/env python3
"""EzanVakti (Diyanet verisi) aynası — K-12.

`ezansaati-icerik` reposunda GitHub Actions ile haftada bir çalışır.
Seçilen ülkelerin bütün ilçeleri için vakitleri çeker ve aylık dosyalara
böler:

  site/v1/vakitler/{ilceId}/{yyyy-mm}.json   EzanVakti biçiminde gün dizisi
  site/v1/konumlar/{ulkeId}.json             şehir ve ilçe listesi
  site/v1/durum.json                         son çalışma özeti

Uygulama önce bu dosyaları, bulamazsa EzanVakti API'sini dener.
Yalnızca Python standart kütüphanesi kullanılır.
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = 'https://ezanvakti.emushaf.net'
USER_AGENT = 'EzanSaati-ayna/1.0 (+https://github.com/mertbaskurt/ezansaati-icerik)'

# Varsayılan: Türkiye ve Türk diasporasının yoğun olduğu ülkeler.
DEFAULT_COUNTRIES = ['2', '13', '4', '11', '21', '35']


def get_json(path, delay, retries=3):
    url = f'{API}{path}'
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as res:
                data = json.loads(res.read().decode('utf-8'))
            time.sleep(delay)
            return data
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            wait = delay * (attempt + 2) * 5
            print(f'  ! {url}: {e} — {wait:.0f} sn sonra yeniden', file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f'alınamadı: {url}')


def month_key(day):
    d, m, y = day['MiladiTarihKisa'].split('.')
    return f'{int(y):04d}-{int(m):02d}', f'{int(y):04d}-{int(m):02d}-{int(d):02d}'


def merge_month(path, new_days):
    """Var olan aylık dosyayla birleştirir; aynı gün yenisiyle değişir."""
    days = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            for day in json.load(f):
                days[month_key(day)[1]] = day
    for day in new_days:
        days[month_key(day)[1]] = day
    ordered = [days[k] for k in sorted(days)]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(ordered, f, ensure_ascii=False, separators=(',', ':'))


def prune(root, keep_months):
    """Eski ayları siler (bugünden geriye `keep_months` ay kalır)."""
    today = dt.date.today()
    y, m = today.year, today.month - keep_months
    while m <= 0:
        y, m = y - 1, m + 12
    oldest = f'{y:04d}-{m:02d}'
    removed = 0
    for ilce in os.listdir(root):
        folder = os.path.join(root, ilce)
        for name in os.listdir(folder):
            if name[:7] < oldest:
                os.remove(os.path.join(folder, name))
                removed += 1
    return removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='site/v1')
    ap.add_argument('--ulke', action='append', help='EzanVakti ülke kimliği (tekrar edilebilir)')
    ap.add_argument('--gecikme', type=float, default=0.4, help='istekler arası saniye')
    ap.add_argument('--sinir', type=int, default=0, help='deneme için en çok ilçe sayısı')
    ap.add_argument('--tut', type=int, default=2, help='geriye doğru tutulacak ay sayısı')
    args = ap.parse_args()

    countries = args.ulke or DEFAULT_COUNTRIES
    vakit_root = os.path.join(args.out, 'vakitler')
    os.makedirs(vakit_root, exist_ok=True)
    started = dt.datetime.now(dt.timezone.utc)
    done, failed = 0, []

    for ulke in countries:
        cities = get_json(f'/sehirler/{ulke}', args.gecikme)
        places = []
        for city in cities:
            ilceler = get_json(f'/ilceler/{city["SehirID"]}', args.gecikme)
            places.append({'sehir': city, 'ilceler': ilceler})
            for ilce in ilceler:
                if args.sinir and done >= args.sinir:
                    break
                ilce_id = ilce['IlceID']
                try:
                    days = get_json(f'/vakitler/{ilce_id}', args.gecikme)
                except RuntimeError as e:
                    failed.append(ilce_id)
                    print(f'  ! {e}', file=sys.stderr)
                    continue
                by_month = {}
                for day in days:
                    by_month.setdefault(month_key(day)[0], []).append(day)
                for month, month_days in by_month.items():
                    merge_month(os.path.join(vakit_root, ilce_id, f'{month}.json'), month_days)
                done += 1
                if done % 50 == 0:
                    print(f'{done} ilçe tamam')
        os.makedirs(os.path.join(args.out, 'konumlar'), exist_ok=True)
        with open(os.path.join(args.out, 'konumlar', f'{ulke}.json'), 'w', encoding='utf-8') as f:
            json.dump(places, f, ensure_ascii=False, separators=(',', ':'))

    removed = prune(vakit_root, args.tut)
    summary = {
        'calisma': started.isoformat(timespec='seconds'),
        'sure_sn': round((dt.datetime.now(dt.timezone.utc) - started).total_seconds()),
        'ulkeler': countries,
        'ilce': done,
        'hata': failed,
        'silinen_dosya': removed,
        'kaynak': API,
    }
    with open(os.path.join(args.out, 'durum.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))
    # İlçelerin onda birinden fazlası alınamadıysa iş başarısız sayılır.
    if failed and len(failed) > max(10, done // 10):
        sys.exit(1)


if __name__ == '__main__':
    main()
