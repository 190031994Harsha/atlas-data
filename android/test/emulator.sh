#!/usr/bin/env bash
# A phone inside a GitHub machine: emulator.sh API. Drawn by the processor, no sound card, no snapshot.
set -euo pipefail
api="$1"; bin="$ANDROID_HOME/cmdline-tools/latest/bin"
echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666", OPTIONS+="static_node=kvm"' | sudo tee /etc/udev/rules.d/99-kvm4all.rules >/dev/null
sudo udevadm control --reload-rules && sudo udevadm trigger --name-match=kvm; sleep 1; ls -l /dev/kvm
image="system-images;android-$api;google_apis;x86_64"
for i in 1 2 3; do (set +o pipefail; yes 2>/dev/null | timeout 280 "$bin/sdkmanager" --install platform-tools emulator "$image" >/tmp/sdk.log 2>&1) && [ -d "$ANDROID_HOME/system-images/android-$api" ] && break; tail -3 /tmp/sdk.log; sleep 5; done
export ANDROID_AVD_HOME="$HOME/avd"; mkdir -p "$ANDROID_AVD_HOME"
echo no | "$bin/avdmanager" create avd -f -n trial -k "$image" -d pixel_6 >/dev/null
cat >> "$ANDROID_AVD_HOME/trial.avd/config.ini" <<'INI'
hw.ramSize=4096
hw.keyboard=yes
hw.gps=yes
disk.dataPartition.size=6G
INI
nohup "$ANDROID_HOME/emulator/emulator" -avd trial -no-window -no-audio -no-boot-anim -no-snapshot -no-metrics -gpu swiftshader_indirect -cores 4 -memory 4096 -accel on -grpc 8554 > /tmp/emulator.log 2>&1 &
adb="$ANDROID_HOME/platform-tools/adb"; begin=$SECONDS
timeout 120 "$adb" wait-for-device
until [ "$(timeout 10 "$adb" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ]; do ((SECONDS - begin < 300)) || { tail -20 /tmp/emulator.log; exit 1; }; sleep 3; done
# Android 13 with less than half the points to draw: shows whether late positions ("No signal") come only from drawing by the processor. Nothing else differs.
if [ "$api" = 33 ]; then "$adb" shell wm size 720x1600; "$adb" shell wm density 280; echo "RESULT API 33 with a screen of 720 x 1600"; fi
sleep 20 # the first minute of a new phone is busy with itself
# Two runs on Android 13 had no net from the first minute, and every test was red for it. The phone itself says when it has reached the internet.
net() { timeout 15 "$adb" shell dumpsys connectivity 2>/dev/null | grep NetworkAgentInfo | grep -q '&VALIDATED'; }
for i in $(seq 1 50); do
  if net; then echo "RESULT API $api has the internet (look $i)"; break; fi
  case $i in 10|30) "$adb" shell 'svc wifi disable; svc data disable; sleep 3; svc wifi enable; svc data enable';; 20) "$adb" shell 'settings put global private_dns_mode off';; 50) echo "RESULT API $api never reached the internet: nothing can be tried"; "$adb" shell dumpsys connectivity | grep NetworkAgentInfo | cut -c1-400; exit 1;; esac
  sleep 3
done
echo "RESULT API $api started after $((SECONDS - begin)) s"
