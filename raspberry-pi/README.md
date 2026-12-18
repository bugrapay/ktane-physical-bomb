# KTANE Rehber Ekranı

> Komutlar bu klasörün adının `ktane_rehber` olduğunu varsayar; Pi'ye kopyalamadan önce `raspberry-pi` klasörünü `ktane_rehber` olarak kopyala.

Pi tarafının web sürümü: seri porttan PIC'i dinler, bomba üretir ve Rehber'e
tarayıcıdan açılan bir sayfa sunar (kılavuz, canlı süre/hata, pot onayı).

```
ktane_rehber/
├── app.py              Flask sunucusu + seri port
├── ktane_pi.py         kurallar ve bomba üretimi (konsol sürümü olarak da çalışır)
└── templates/
    └── index.html      Rehber sayfası (internetsiz çalışır, dış dosya yok)
```

## 1. Bilgisayarda (Proteus ile) test

```
py -m pip install flask pyserial
py app.py --port COM6 --cevap
```

Tarayıcıda `http://localhost:5000` aç. Aynı Wi-Fi'daki telefondan da
`http://<bilgisayarın IP'si>:5000` ile açılır (Windows güvenlik duvarı izin isterse ver).
`--cevap` doğru cevapları yalnızca bu konsola yazar; sayfada görünmez.

## 2. Raspberry Pi'ye kurulum (iki komut)

Bilgisayarda, bu klasörün bulunduğu yerde PowerShell aç (Pi ev ağındayken):

```
scp -r ktane_rehber ktane@ktane.local:~/
ssh -t ktane@ktane.local "bash ~/ktane_rehber/kurulum.sh"
```

`kurulum.sh` paketleri kurar, seri port iznini verir ve uygulamayı açılışta kendiliğinden
başlayan bir servis yapar (PL2303 sonradan takılsa da 3 saniyede bir dener, bağlanır).
Bitince: `http://ktane.local`. Günlük: `journalctl -u ktane -f`.

PL2303 kablosu (5 V TTL) Pi'nin bir USB portuna takılır, `/dev/ttyUSB0` olarak görünür.
Bu kabloda renkler satıcının yazdığının tersi: beyaz = GX12 pin 1 (PIC TX), yeşil = pin 2 (PIC RX),
siyah = pin 3 (GND), kırmızı boşta.
PIC'e program yüklerken GX12 fişini çıkar: PL2303'ün hattı PIC'i besler ve programlayıcı
"Can't drop PIC power supply voltage" hatası verir.

## 3. Pi'nin kendi Wi-Fi ağı (hotspot)

Her şey çalıştıktan sonra, en son:

```
scp ktane_rehber\hotspot.sh ktane@ktane.local:~/ktane_rehber/
ssh -t ktane@ktane.local "bash ~/ktane_rehber/hotspot.sh '<wifi-sifresi>'"
```

Wi-Fi ile bağlıysan SSH kopar (beklenen). Bundan sonra Pi açılınca `KTANE` ağını yayınlar
(şifre, komutta verdiğin şifre; en az 8 karakter); sayfa `http://ktane.local` (yedek `http://10.42.0.1`), SSH `ssh ktane@10.42.0.1`.
Eski kurulumda adres hâlâ `:5000` ise bir kez: `ssh -t ktane@10.42.0.1 "bash ~/ktane_rehber/adres.sh"`.
Ev ağına geri dönmek: `sudo nmcli connection modify KTANE connection.autoconnect no && sudo nmcli connection down KTANE`.

## 4. Pi'yi kapatmak

Oyun bitince rehber sayfasının altındaki **Pi'yi kapat** düğmesine bas, onayla. Pi'deki yeşil ışık tamamen sönünce (~20 sn) gücü kes.
Gücü doğrudan kesmek SD kartı bozabilir.
Eski kurulumda düğme "izin yok" derse bir kez: `ssh -t ktane@10.42.0.1 "bash ~/ktane_rehber/kapat_kur.sh"`.
