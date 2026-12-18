#!/bin/bash
# Rehber sayfasındaki "Pi'yi kapat" düğmesine izin verir (bir kez çalıştırılır). İnternet gerekmez.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
echo "$USER ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff" | sudo tee /etc/sudoers.d/ktane-kapat >/dev/null
sudo chmod 440 /etc/sudoers.d/ktane-kapat
sudo visudo -cf /etc/sudoers.d/ktane-kapat >/dev/null || { sudo rm -f /etc/sudoers.d/ktane-kapat; echo "HATA: izin dosyası geçersiz, silindi"; exit 1; }
sudo systemctl restart ktane
sleep 3
systemctl is-active --quiet ktane && echo "Tamam: 'Pi'yi kapat' düğmesi hazır (http://ktane.local)" || sudo journalctl -u ktane -n 8 --no-pager
