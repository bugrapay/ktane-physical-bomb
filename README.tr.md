# Keep Talking and Nobody Explodes: fiziksel sürüm

*[English](README.md)*

*Keep Talking and Nobody Explodes* oyununun elle tutulan, gerçek bir sürümü. **PIC16F887** (EasyPIC 5 kartı) ve **Raspberry Pi 4** ile yapıldı.

Oyunculardan biri (**Çözücü**) kutuyu görür. Diğeri (**Uzman**) telefonda veya tablette yalnızca kılavuzu görür. Süre bitmeden dört modülü konuşarak çözmeleri gerekir.

Yıldız Teknik Üniversitesi Kontrol ve Otomasyon Mühendisliği, KOM4670 Mikrodenetleyiciler ve Endüstriyel Uygulamaları 2 dersi dönem projesi.

![Oyun kutusu](docs/images/box.jpg)

> Cihaz bir oyun malzemesidir, içinde tehlikeli hiçbir şey yoktur.

## Nasıl çalışıyor

- **PIC16F887 (8 MHz)** oyunu gerçek zamanlı yürütür: sayaç, butonlar, ışıklar, ses ve LCD.
- **Raspberry Pi 4** her oyun için rastgele bir bomba üretir ve kılavuzu kendi Wi-Fi ağı üzerinden web sayfası olarak sunar (Flask).
- İkisi **UART** (9600 baud) üzerinden kısa metin satırlarıyla haberleşir. Ayrıntılar: [docs/PROTOCOL.md](docs/PROTOCOL.md).

Pin haritası: [docs/HARDWARE.md](docs/HARDWARE.md).

## Modüller

| Modül | Çözücünün yaptığı |
|---|---|
| Kablolar | Altı kablodan doğru olanı çeker |
| Buton | Basıp bırakır veya basılı tutup doğru anda bırakır |
| Simon Says | Işık dizisini, kılavuzun çevirdiği renklerle tekrarlar |
| Üçlü Potansiyometre | Üç düğmeyi bir koda ayarlar, Uzman onaylar veya reddeder |

Her hata sayacı %25 daha hızlandırır. LCD metinleri Türkçe, web kılavuzu Türkçe ve İngilizcedir.

## Başlarken

**PIC:** MPLAB X'te PIC16F887 için bir proje aç, `firmware/ktane_oyun.c` dosyasını ekle ve XC8 ile `-O2` düzeyinde derle. Derlemeden kullanmak için `firmware/ktane_oyun.hex` dosyasını yükle.

**Raspberry Pi** veya deneme için bilgisayar:

```
pip install flask pyserial
python app.py --port COM6
```

Sonra `http://localhost:5000` adresini aç. Raspberry Pi kurulumu [raspberry-pi/README.md](raspberry-pi/README.md) dosyasında.

**Kutu:** 4 mm MDF ve PLA baskı parçaları. `enclosure/assembly-guide.html` etkileşimli bir 3B montaj ve kablolama rehberidir; indirip tarayıcıda aç.

## Lisans ve teşekkür

Yapan: Buğra Apay. Bu proje için hazırlanan kod, belge ve kutu dosyaları [MIT](LICENSE) lisanslıdır.

Steel Crate Games'in [Keep Talking and Nobody Explodes](https://keeptalkinggame.com/) oyunundan esinlenildi. Oyunun adı ve modül kuralları Steel Crate Games'e aittir, lisansın kapsamı dışındadır. Bu bir öğrenci projesidir; Steel Crate Games ile bağlantısı yoktur.
