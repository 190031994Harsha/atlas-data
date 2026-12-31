#!/usr/bin/env bash
# On a GitHub machine: two packages of the same source. out/probe.apk (for the tests, debuggable) and out/bharat-atlas-trial.apk (what people get).
set -euo pipefail
cd "$(dirname "$0")/.."
root="$(cd .. && pwd)"; out="$root/out"; mkdir -p "$out" "$RUNNER_TEMP/gradle"
export JAVA_HOME="${JAVA_HOME_17_X64:-$JAVA_HOME}" PATH="${JAVA_HOME_17_X64:-$JAVA_HOME}/bin:$PATH"
curl -sSfL --retry 3 -m 180 -o "$RUNNER_TEMP/gradle.zip" "https://services.gradle.org/distributions/gradle-$GRADLE-bin.zip"
echo "$GRADLE_SHA256  $RUNNER_TEMP/gradle.zip" | sha256sum -c -
unzip -q "$RUNNER_TEMP/gradle.zip" -d "$RUNNER_TEMP/gradle"
g="$RUNNER_TEMP/gradle/gradle-$GRADLE/bin/gradle"
echo "sdk.dir=$ANDROID_HOME" > local.properties
timeout 480 "$g" --no-daemon --console=plain --warning-mode=summary "-PrepoId=$GITHUB_REPOSITORY_ID" assembleDebug assembleRelease
cp "$(find app/build/outputs/apk/debug -name '*.apk' | head -1)" "$out/probe.apk"
raw="$(find app/build/outputs/apk/release -name '*.apk' | head -1)"
# A key for this one package, thrown away with the machine. A later trial has another key: the old app must be removed first.
tools="$(ls -d "$ANDROID_HOME"/build-tools/*/ | grep -vE 'rc|alpha' | sort -V | tail -1)"
pass="$(openssl rand -hex 24)"; key="$(mktemp -d)/trial.p12"
keytool -genkeypair -keystore "$key" -storetype PKCS12 -storepass "$pass" -alias trial -keyalg RSA -keysize 3072 -validity 1000 -dname "CN=Bharat Atlas trial" 2>/dev/null
"$tools/zipalign" -f -p 4 "$raw" "$RUNNER_TEMP/aligned.apk"
PASS="$pass" "$tools/apksigner" sign --v4-signing-enabled false --ks "$key" --ks-pass env:PASS --ks-key-alias trial --out "$out/bharat-atlas-trial.apk" "$RUNNER_TEMP/aligned.apk"
shred -u "$key"
"$tools/apksigner" verify --min-sdk-version 26 --print-certs "$out/bharat-atlas-trial.apk" | head -3
(cd "$out" && sha256sum bharat-atlas-trial.apk > bharat-atlas-trial.apk.sha256 && cat bharat-atlas-trial.apk.sha256)
for a in probe bharat-atlas-trial; do "$tools/aapt2" dump badging "$out/$a.apk" > "$out/$a.badging.txt"; "$tools/aapt2" dump xmltree --file AndroidManifest.xml "$out/$a.apk" > "$out/$a.manifest.txt"; done
