#!/usr/bin/env python3
"""Tek seferlik keşif: EzanVakti ülke listesi ve ülke başına şehir/ilçe sayısı."""
import json
import sys
import time
import urllib.request

API = 'https://ezanvakti.emushaf.net'
UA = 'EzanSaati-ayna/1.0 (+https://github.com/mertbaskurt/ezansaati-icerik)'


def get(path):
    for attempt in range(3):
        try:
            req = urllib.request.Request(API + path, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode('utf-8'))
            time.sleep(0.25)
            return data
        except Exception as e:  # noqa: BLE001
            print(f'! {path}: {e}', file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    return []


ulkeler = get('/ulkeler')
print('ULKELER', json.dumps(ulkeler, ensure_ascii=False))
rows = []
for u in ulkeler:
    uid = u['UlkeID']
    if uid == '2':
        continue
    sehirler = get(f'/sehirler/{uid}')
    ilce = 0
    ornek = []
    for s in sehirler:
        il = get(f'/ilceler/{s["SehirID"]}')
        ilce += len(il)
        if len(ornek) < 3 and il:
            ornek.append(f'{s["SehirAdi"]}/{il[0]["IlceAdi"]}')
    row = {'id': uid, 'ad': u.get('UlkeAdi'), 'en': u.get('UlkeAdiEn'),
           'sehir': len(sehirler), 'ilce': ilce, 'ornek': ornek}
    rows.append(row)
    print('ULKE', json.dumps(row, ensure_ascii=False), flush=True)
rows.sort(key=lambda r: -r['ilce'])
with open('/tmp/kesif.md', 'w', encoding='utf-8') as f:
    f.write('| id | ülke | en | şehir | ilçe |\n|---|---|---|---|---|\n')
    for r in rows:
        f.write(f"| {r['id']} | {r['ad']} | {r['en']} | {r['sehir']} | {r['ilce']} |\n")
    f.write(f"\nToplam ilçe (TR hariç): {sum(r['ilce'] for r in rows)}\n")
