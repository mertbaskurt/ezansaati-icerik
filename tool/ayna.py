#!/usr/bin/env python3
"""EzanVakti (Diyanet verisi) aynası — K-12.

`ezansaati-icerik` reposunda GitHub Actions ile haftada bir çalışır.
Diyanet'in yayımladığı bütün ülkelerin (yaklaşık 200 ülke, 8.500 ilçe)
vakitlerini çeker ve aylık dosyalara böler:

  site/v1/vakitler/{ilceId}/{yyyy-mm}.json   EzanVakti biçiminde gün dizisi
  site/v1/konumlar/{ulkeId}.json             şehir ve ilçe listesi
  site/v1/konumlar/ulkeler.json              ülke kimliği, adı ve ISO kodu
  site/v1/durum.json                         son çalışma özeti

EzanVakti bir ilçe için yaklaşık 30 gün verir. Aynada önünde en az
`--taze` gün bulunan ilçe o hafta yeniden istenmez; böylece her ilçe iki
haftada bir yenilenir ve servis yorulmaz.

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

# EzanVakti ülke kimliği → ISO 3166 kodu (GeoNames ile aynı: Kosova XK;
# KKTC CY, Kırım UA, Çeçenya RU altında). Listede olmayan yeni bir ülke
# yine aynalanır, ISO kodu boş yazılır ve uyarı verilir.
ULKE_ISO = {
    '1': 'CY', '2': 'TR', '3': 'MC', '4': 'NL', '5': 'AZ', '6': 'EE', '7': 'HU',
    '8': 'IT', '9': 'BA', '10': 'VA', '11': 'BE', '12': 'SE', '13': 'DE', '14': 'SK',
    '15': 'GB', '16': 'CZ', '17': 'AD', '18': 'XK', '19': 'SI', '20': 'LV', '21': 'FR',
    '22': 'GR', '23': 'ES', '24': 'MT', '25': 'AL', '26': 'DK', '27': 'RS', '28': 'MK',
    '29': 'UA', '30': 'HR', '31': 'LU', '32': 'IE', '33': 'US', '34': 'ME', '35': 'AT',
    '36': 'NO', '37': 'RO', '38': 'LI', '39': 'PL', '40': 'UA', '41': 'FI', '42': 'LB',
    '43': 'RU', '44': 'BG', '45': 'PT', '46': 'MD', '47': 'LT', '48': 'GL', '49': 'CH',
    '51': 'BM', '52': 'CA', '53': 'MX', '54': 'BS', '55': 'MW', '56': 'VU', '57': 'CO',
    '58': 'GD', '59': 'AU', '60': 'MN', '61': 'CN', '62': 'GE', '63': 'GQ', '64': 'SA',
    '65': 'BI', '66': 'CW', '67': 'ZA', '68': 'PR', '69': 'PE', '70': 'HT', '71': 'TG',
    '72': 'DO', '73': 'LR', '74': 'LK', '75': 'UG', '76': 'NP', '77': 'PK', '79': 'GA',
    '80': 'CF', '81': 'RW', '82': 'GY', '83': 'BO', '84': 'NE', '85': 'FM', '86': 'DZ',
    '87': 'MQ', '88': 'KM', '89': 'PA', '90': 'AG', '91': 'BF', '92': 'KZ', '93': 'AE',
    '94': 'QA', '95': 'ET', '96': 'TT', '97': 'BN', '98': 'MG', '99': 'GT',
    '100': 'MO', '101': 'TJ', '102': 'SN', '103': 'MV', '104': 'AM', '105': 'HN',
    '106': 'MR', '107': 'MY', '108': 'TW', '109': 'GM', '110': 'TZ', '111': 'GN',
    '112': 'RE', '113': 'HK', '114': 'KE', '115': 'NC', '116': 'JP', '117': 'ID',
    '118': 'TN', '119': 'JM', '120': 'CI', '122': 'IS', '123': 'DM', '124': 'IQ',
    '125': 'AI', '126': 'PH', '127': 'NG', '128': 'KR', '129': 'SD', '130': 'TO',
    '131': 'UZ', '132': 'BH', '133': 'KW', '134': 'LA', '135': 'VN', '136': 'LC',
    '137': 'TH', '138': 'SC', '139': 'EC', '140': 'AO', '141': 'NI', '142': 'KP',
    '143': 'GH', '144': 'CV', '145': 'MA', '146': 'BR', '147': 'MS', '148': 'YE',
    '149': 'PW', '150': 'SO', '151': 'MZ', '152': 'ML', '153': 'AW', '154': 'MM',
    '155': 'BT', '156': 'TD', '157': 'YT', '158': 'ZM', '159': 'TM', '160': 'DJ',
    '161': 'KH', '162': 'CR', '163': 'SJ', '164': 'MU', '165': 'SV', '166': 'AF',
    '167': 'BW', '168': 'KG', '169': 'GU', '170': 'SZ', '171': 'GP', '172': 'SR',
    '173': 'OM', '174': 'LS', '175': 'ER', '176': 'TL', '177': 'BD', '178': 'NU',
    '179': 'SG', '180': 'CD', '181': 'BJ', '182': 'BZ', '183': 'PN', '184': 'CM',
    '185': 'PG', '186': 'VE', '187': 'IN', '188': 'BB', '189': 'EG', '191': 'SY',
    '192': 'JO', '193': 'NZ', '194': 'PY', '196': 'NA', '197': 'FJ', '198': 'WS',
    '199': 'AR', '200': 'CL', '201': 'UY', '202': 'IR', '203': 'LY', '204': 'PS',
    '207': 'RU', '208': 'BY', '209': 'CU',
}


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


def last_day(folder):
    """Aynadaki en son gün (yoksa None)."""
    if not os.path.isdir(folder):
        return None
    names = sorted(n for n in os.listdir(folder) if n.endswith('.json'))
    if not names:
        return None
    with open(os.path.join(folder, names[-1]), encoding='utf-8') as f:
        days = json.load(f)
    if not days:
        return None
    return dt.date.fromisoformat(month_key(days[-1])[1])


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
    ap.add_argument('--sure-dk', type=float, default=0,
                    help='bu kadar dakika sonra yeni istek yapmadan bitir (0 = sınırsız)')
    ap.add_argument('--taze', type=int, default=21,
                    help='aynada bugünden bu kadar gün ilerisi varsa ilçe atlanır (0 = hepsi)')
    args = ap.parse_args()

    vakit_root = os.path.join(args.out, 'vakitler')
    os.makedirs(vakit_root, exist_ok=True)
    os.makedirs(os.path.join(args.out, 'konumlar'), exist_ok=True)
    started = dt.datetime.now(dt.timezone.utc)
    done, fresh, failed = 0, 0, []
    out_of_time = False
    fresh_until = dt.date.today() + dt.timedelta(days=args.taze)

    ulkeler = get_json('/ulkeler', args.gecikme)
    listed = []
    for u in ulkeler:
        iso = ULKE_ISO.get(u['UlkeID'])
        if iso is None:
            print(f"  ! ISO kodu yok: {u['UlkeID']} {u.get('UlkeAdiEn')}", file=sys.stderr)
        listed.append({'id': u['UlkeID'], 'ad': u.get('UlkeAdi'),
                       'en': u.get('UlkeAdiEn'), 'iso': iso})
    if args.ulke:
        countries = args.ulke
    else:
        # Türkiye önce: iş yarıda kesilirse en çok kullanılan veri tazedir.
        countries = sorted((u['id'] for u in listed), key=lambda i: (i != '2', int(i)))
    if len(listed) < 150 and not args.ulke:
        raise SystemExit(f'ülke listesi beklenenden kısa: {len(listed)}')
    with open(os.path.join(args.out, 'konumlar', 'ulkeler.json'), 'w', encoding='utf-8') as f:
        json.dump(listed, f, ensure_ascii=False, separators=(',', ':'))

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
                if args.sure_dk and (dt.datetime.now(dt.timezone.utc) - started).total_seconds() > args.sure_dk * 60:
                    out_of_time = True
                    break
                last = last_day(os.path.join(vakit_root, ilce_id)) if args.taze else None
                if last is not None and last >= fresh_until:
                    fresh += 1
                    continue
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
                if done % 200 == 0:
                    print(f'{done} ilçe tamam')
        with open(os.path.join(args.out, 'konumlar', f'{ulke}.json'), 'w', encoding='utf-8') as f:
            json.dump(places, f, ensure_ascii=False, separators=(',', ':'))

    removed = prune(vakit_root, args.tut)
    summary = {
        'calisma': started.isoformat(timespec='seconds'),
        'sure_sn': round((dt.datetime.now(dt.timezone.utc) - started).total_seconds()),
        'sure_doldu': out_of_time,
        'ulkeler': countries,
        'ilce': done,
        'taze_atlanan': fresh,
        'hata': failed,
        'silinen_dosya': removed,
        'kaynak': API,
    }
    with open(os.path.join(args.out, 'durum.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))
    # İlçelerin onda birinden fazlası alınamadıysa iş başarısız sayılır.
    if failed and len(failed) > max(10, (done + len(failed)) // 10):
        sys.exit(1)


if __name__ == '__main__':
    main()
