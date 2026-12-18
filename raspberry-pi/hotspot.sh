#!/bin/bash
# Pi'nin kendi Wi-Fi ağını açar (teslimde ev ağı gerekmez). DİKKAT: Wi-Fi ile bağlıysan SSH bağlantın kopar (beklenen).
# Sonra: telefon/bilgisayar "KTANE" ağına bağlanır (şifre: senin verdiğin), sayfa http://ktane.local (yedek http://10.42.0.1), SSH: ssh ktane@10.42.0.1
# Ev ağına geri dönmek: sudo nmcli connection modify KTANE connection.autoconnect no && sudo nmcli connection down KTANE
# Kullanım: bash hotspot.sh "<en az 8 karakterlik Wi-Fi şifresi>"
set -e
SIFRE="${1:-}"
if [ "${#SIFRE}" -lt 8 ]; then echo 'Kullanım: bash hotspot.sh "<en az 8 karakterlik Wi-Fi şifresi>"'; exit 1; fi
sudo nmcli connection delete KTANE >/dev/null 2>&1 || true
# Önce ayarlar kalıcı olarak kaydedilir (otomatik başlat dahil); SSH kopsa bile Pi her açılışta bu ağı yayınlar.
sudo nmcli connection add type wifi ifname wlan0 con-name KTANE ssid KTANE \
  802-11-wireless.mode ap 802-11-wireless.band bg ipv4.method shared \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$SIFRE" \
  connection.autoconnect yes connection.autoconnect-priority 100
echo "Ayar kaydedildi. Ağ açılıyor; Wi-Fi ile bağlıysan SSH şimdi kopacak."
sleep 1
sudo nmcli connection up KTANE
echo "KTANE ağı açıldı: http://ktane.local (yedek http://10.42.0.1)"
