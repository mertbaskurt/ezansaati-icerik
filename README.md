# ezansaati-icerik

Ezan Saati: Namaz & Kıble uygulamasının herkese açık içerik deposu. GitHub Pages ile yayınlanır:
`https://mertbaskurt.github.io/ezansaati-icerik/`

| Yol | İçerik |
|---|---|
| `site/v1/vakitler/{ilceId}/{yyyy-mm}.json` | Diyanet vakitleri (EzanVakti API aynası, haftalık) |
| `site/v1/konumlar/{ulkeId}.json` | Şehir ve ilçe listesi |
| `site/v1/durum.json` | Son ayna çalışmasının özeti |

- Ayna: `tool/ayna.py`, iş akışı `.github/workflows/ayna.yml` (her pazartesi; elle de çalıştırılabilir).
- Vakit verisinin kaynağı Diyanet İşleri Başkanlığı'dır; [EzanVakti API](https://ezanvakti.emushaf.net) üzerinden alınır.
