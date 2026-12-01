#!/usr/bin/env python3
"""Tek seferlik ölçüm verisi: resmî kurumların yıllık vakit tabloları.

- Malezya: JAKIM e-Solat (www.e-solat.gov.my), bölge kodu başına yıl.
- Endonezya: Kemenag Bimas Islam verisi, api.myquran.com v3 üzerinden.

Ham yanıtlar /tmp/olcum altına yazılır; uygulamadaki hesabın bu tablolara
karşı ölçülmesi için (K-28'deki Diyanet ölçümünün benzeri).
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

UA = 'EzanSaati-olcum/1.0 (+https://github.com/mertbaskurt/ezansaati-icerik)'
OUT = '/tmp/olcum'
YEAR = 2026


def get(url, delay=0.6):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=40) as r:
                body = r.read().decode('utf-8', 'replace')
            time.sleep(delay)
            return body
        except Exception as e:  # noqa: BLE001
            print(f'! {url}: {e}', file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    return None


def save(name, body):
    path = os.path.join(OUT, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(body or '')


def jakim():
    zones = ['WLY01', 'SGR01', 'JHR02', 'PNG01', 'KDH01', 'KTN01', 'TRG01', 'PHG02',
             'PRK02', 'MLK01', 'NGS01', 'SBH07', 'SWK08', 'PLS01', 'WLY02']
    for z in zones:
        url = ('https://www.e-solat.gov.my/index.php?r=esolatApi/takwimsolat'
               f'&period=year&zone={z}')
        body = get(url)
        save(f'jakim/{z}.json', body)
        print('JAKIM', z, (body or '')[:200].replace('\n', ' '))
    # Bölge sınırları ve adları (topluluk verisi; JAKIM kodlarıyla).
    for path in ('malaysia.district.geojson', 'README.md'):
        body = get(f'https://raw.githubusercontent.com/mptwaktusolat/malaysia.geojson/main/{path}')
        save(f'jakim/{path}', body)
        print('GEOJSON', path, len(body or ''))


def kemenag():
    base = 'https://api.myquran.com/v3'
    cities = ['kota jakarta', 'kota surabaya', 'kota bandung', 'kota medan',
              'kota makassar', 'kota semarang', 'kota palembang', 'kota banda aceh',
              'kota denpasar', 'kota jayapura', 'kota pontianak', 'kota balikpapan',
              'kota yogyakarta', 'kota manado', 'kota kupang', 'kota ambon']
    body = get(f'{base}/sholat/kabkota/semua')
    save('kemenag/kabkota.json', body)
    print('KABKOTA', (body or '')[:300])
    for c in cities:
        q = urllib.parse.quote(c)
        found = get(f'{base}/sholat/kabkota/cari/{q}')
        save(f'kemenag/cari-{c.replace(" ", "_")}.json', found)
        print('CARI', c, (found or '')[:300])
        try:
            data = json.loads(found)['data']
            loc_id = data[0]['id']
        except Exception as e:  # noqa: BLE001
            print('  ! kimlik yok', e)
            continue
        for m in range(1, 13):
            body = get(f'{base}/sholat/jadwal/{loc_id}/{YEAR}-{m:02d}')
            save(f'kemenag/{c.replace(" ", "_")}/{YEAR}-{m:02d}.json', body)
            if m == 1:
                print('JADWAL', c, (body or '')[:400])


if __name__ == '__main__':
    jakim()
    kemenag()
