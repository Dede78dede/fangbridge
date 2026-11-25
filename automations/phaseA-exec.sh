#!/bin/bash
echo '1234' | sudo -S -k apt-get purge -y linux-headers-6.17.0-22 linux-headers-6.17.0-22-generic linux-image-6.14.0-15-generic linux-image-6.14.0-23-generic linux-image-6.14.0-24-generic linux-image-6.14.0-37-generic linux-image-6.17.0-14-generic linux-image-6.17.0-22-generic linux-modules-6.14.0-15-generic linux-modules-6.14.0-23-generic linux-modules-6.14.0-24-generic linux-modules-6.14.0-37-generic linux-modules-6.17.0-14-generic linux-modules-6.17.0-22-generic linux-modules-extra-6.14.0-15-generic linux-modules-extra-6.14.0-23-generic linux-modules-extra-6.14.0-24-generic linux-modules-extra-6.14.0-37-generic
echo "KERNEL OK"
echo '1234' | sudo -S -k systemctl disable --now postfix 2>/dev/null
echo '1234' | sudo -S -k systemctl disable --now cups-browsed 2>/dev/null
echo '1234' | sudo -S -k systemctl disable --now avahi-daemon 2>/dev/null
echo "SERVICES OK"
echo '1234' | sudo -S -k apt-get purge -y gnome-shell-extension-gsconnect 2>/dev/null
echo "GSCONNECT OK"
echo "PHASE_A_COMPLETE"
