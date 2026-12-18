#!/bin/bash
# Kılavuz adresini kısaltır: http://10.42.0.1:5000 yerine http://ktane.local
#  - uygulama 80 portundan yayın yapar (adreste ":5000" gerekmez)
#  - KTANE ağında "ktane.local" adı Pi'ye çıkar (mDNS'i desteklemeyen eski telefonlar dahil)
# İnternet gerekmez. Hotspot açıkken çalıştırılır; sondaki ağ yenilemede SSH bir an kopabilir.
set -e
U=/etc/systemd/system/ktane.service
echo "== 1/3 Uygulama 80 portuna alınıyor"
sudo sed -i -E 's#(app\.py --port [^ ]+)( --web [0-9]+)?$#\1 --web 80#' "$U"
grep -q '^AmbientCapabilities=' "$U" || sudo sed -i 's#^\[Service\]#[Service]\nAmbientCapabilities=CAP_NET_BIND_SERVICE#' "$U"
sudo systemctl daemon-reload
sudo systemctl restart ktane
echo "== 2/3 Ağ adı tanımlanıyor (ktane.local, ktane.lan)"
sudo mkdir -p /etc/NetworkManager/dnsmasq-shared.d
printf 'address=/ktane.local/10.42.0.1\naddress=/ktane.lan/10.42.0.1\n' | sudo tee /etc/NetworkManager/dnsmasq-shared.d/ktane.conf >/dev/null
sleep 3
systemctl is-active --quiet ktane && echo "Servis: ÇALIŞIYOR (port 80)" || sudo journalctl -u ktane -n 8 --no-pager
echo "== 3/3 KTANE ağı yenileniyor (bağlantın birkaç saniye kopabilir, Wi-Fi kendiliğinden geri bağlanır)"
echo "Kılavuz: http://ktane.local   (yedek: http://10.42.0.1)"
sudo nmcli connection up KTANE >/dev/null 2>&1 || true
