#!/bin/bash
# KTANE rehber ekranı: Pi kurulumu (bir kez çalıştırılır). Kullanım: bash ~/ktane_rehber/kurulum.sh
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
echo "== 1/4 Paketler (Flask, pyserial)"
sudo apt-get update -qq
sudo apt-get install -y python3-flask python3-serial
echo "== 2/4 Seri port izni ($USER -> dialout)"
sudo usermod -aG dialout "$USER"
echo "$USER ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff" | sudo tee /etc/sudoers.d/ktane-kapat >/dev/null   # sayfadaki "Pi'yi kapat" düğmesi
sudo chmod 440 /etc/sudoers.d/ktane-kapat
echo "== 3/4 Açılışta kendiliğinden başlayan servis"
sudo tee /etc/systemd/system/ktane.service >/dev/null <<UNIT
[Unit]
Description=KTANE Rehber ekrani
After=network-online.target
StartLimitIntervalSec=0

[Service]
User=$USER
AmbientCapabilities=CAP_NET_BIND_SERVICE
WorkingDirectory=$DIR
ExecStart=/usr/bin/python3 $DIR/app.py --port /dev/ttyUSB0 --web 80
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable ktane >/dev/null 2>&1
sudo systemctl restart ktane
echo "== 4/4 Kontrol"
sleep 4
if ls /dev/ttyUSB* >/dev/null 2>&1; then echo "PL2303: $(ls /dev/ttyUSB*)"; else echo "UYARI: PL2303 görünmüyor (USB ucunu Pi'ye tak; servis kendiliğinden bağlanır)"; fi
if systemctl is-active --quiet ktane; then echo "Servis: ÇALIŞIYOR"; else echo "Servis: henüz çalışmıyor, son günlük:"; sudo journalctl -u ktane -n 8 --no-pager; fi
IP=$(hostname -I | awk '{print $1}')
echo
echo "Rehber sayfası:  http://ktane.local   (ya da http://$IP)"
echo "Günlük izlemek:  journalctl -u ktane -f"
