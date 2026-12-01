# ezansaati-icerik

Ezan Saati: Namaz & Kıble uygulamasının herkese açık içerik deposu. GitHub Pages ile yayınlanır:
`https://mertbaskurt.github.io/ezansaati-icerik/`

| Yol | İçerik |
|---|---|
| `site/v1/vakitler/{ilceId}/{yyyy-mm}.json` | Diyanet vakitleri (EzanVakti API aynası, haftalık) |
| `site/v1/konumlar/{ulkeId}.json` | Şehir ve ilçe listesi |
| `site/v1/durum.json` | Son ayna çalışmasının özeti |
| `site/v1/yillik/{ilceId}/{yyyy}.json` | Diyanet yıllık vakit tablosu, ilçe başına yılda bir dosya (namazvakitleri.diyanet.gov.tr) |
| `site/v1/yillik/durum.json` | Yıllık aynanın özeti (EzanVakti ile karşılaştırma dahil) |

- Yıllık ayna: `tool/yillik.py`, iş akışı `.github/workflows/yillik.yml` (her ayın 1'i; tam dosyalar yeniden indirilmez, yıl değişince yeni yıl okunur).
- Ayna: `tool/ayna.py`, iş akışı `.github/workflows/ayna.yml` (her pazartesi; elle de çalıştırılabilir).
- Vakit verisinin kaynağı Diyanet İşleri Başkanlığı'dır; [EzanVakti API](https://ezanvakti.emushaf.net) üzerinden alınır.
