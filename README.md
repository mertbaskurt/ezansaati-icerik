# ezansaati-icerik

Ezan Saati: Namaz & Kıble uygulamasının herkese açık içerik deposu. GitHub Pages ile yayınlanır:
`https://mertbaskurt.github.io/ezansaati-icerik/`

| Yol | İçerik |
|---|---|
| `site/v1/vakitler/{ilceId}/{yyyy-mm}.json` | Diyanet vakitleri, Diyanet'in yayımladığı bütün ülkeler (EzanVakti API aynası, haftalık; her ilçe iki haftada bir yenilenir) |
| `site/v1/konumlar/{ulkeId}.json` | Şehir ve ilçe listesi |
| `site/v1/konumlar/ulkeler.json` | Ülke kimliği, adı ve ISO 3166 kodu |
| `site/v1/durum.json` | Son ayna çalışmasının özeti |
| `site/gizlilik/`, `site/sartlar/` | Gizlilik Politikası ve Kullanım Şartları (TR); İngilizcesi `site/en/privacy/`, `site/en/terms/` |
| `site/v1/yillik/{ilceId}/{yyyy}.json` | Diyanet yıllık vakit tablosu, ilçe başına yılda bir dosya (namazvakitleri.diyanet.gov.tr) |
| `site/v1/camiler/{y}_{x}.json` | Türkiye'deki camiler, 0,25°'lik kareler (© OpenStreetMap katkıcıları, [ODbL](https://opendatacommons.org/licenses/odbl/1-0/); biçim ve kaynak: `site/v1/camiler/KAYNAK.txt`) |
| `site/v1/yillik/durum.json` | Yıllık aynanın özeti (EzanVakti ile karşılaştırma dahil) |

- Yıllık ayna: `tool/yillik.py`; her hafta vakit aynasının ikinci işi olarak, ayrıca 2 Ocak'ta `.github/workflows/yillik.yml` ile çalışır. Tam dosyalar yeniden indirilmez. UTC farkı ülke tablosundan değil veriden çıkarılır (öğle saatinin yaz saati sıçramaları + EzanVakti'nin verdiği fark, IANA dizileriyle eşleştirilir); tek bir dizi tutmazsa ilçe atlanır.
- Ayna: `tool/ayna.py`, iş akışı `.github/workflows/ayna.yml` (her pazartesi; elle de çalıştırılabilir).
- Vakit verisinin kaynağı Diyanet İşleri Başkanlığı'dır; [EzanVakti API](https://ezanvakti.emushaf.net) üzerinden alınır.
- Elle eklenen veriler (camiler) `main`'e gönderilince `.github/workflows/yayin.yml` siteyi yayımlar; vakitler yeniden çekilmez.
