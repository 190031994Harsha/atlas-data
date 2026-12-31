#!/usr/bin/env bash
# Puts the package and its checksum into the release `android` (made if missing, always a pre-release). Runs only in the workflow, started by the lead.
set -euo pipefail
cd "$1"; sha256sum -c bharat-atlas-trial.apk.sha256
python3 - <<'PY'
import json
c = json.load(open("check.json"))
assert not c["wrong"] and not c["bharat-atlas-trial"]["debuggable"] and not c["bharat-atlas-trial"]["holds_account_name"], c["wrong"]
PY
cat > words.txt <<'TXT'
**Trial, not for announcement.** The map as an app for Android phones (Android 8 or later): the drive goes on with the screen off, regions can be kept for use without a net.

- Signed with a throw-away key: before a newer trial is installed, this one must be removed; kept regions go with it.
- No account, no advertising, no trackers. The position stays on the phone.
- The outline of India is that of the Survey of India and is for non-commercial use only.
- Positions, signs and times can be wrong. The road and its signs come first.

**ప్రయోగాత్మక కూర్పు, ప్రచారం కోసం కాదు.** ఆండ్రాయిడ్ ఫోన్ల కోసం (ఆండ్రాయిడ్ 8 లేదా తర్వాతిది) ఈ పటం యాప్‌గా: తెర ఆపినా దారి చూపడం కొనసాగుతుంది, ప్రాంతాలను ఫోన్‌లో భద్రపరచుకోవచ్చు.

- తాత్కాలిక సంతకంతో తయారైంది: కొత్త కూర్పు పెట్టే ముందు దీన్ని తీసివేయాలి; భద్రపరచిన ప్రాంతాలు కూడా పోతాయి.
- ఖాతా అవసరం లేదు, ప్రకటనలు లేవు, మిమ్మల్ని గమనించే సాధనాలు లేవు. మీ స్థానం ఫోన్‌లోనే ఉంటుంది.
- భారతదేశ సరిహద్దు రేఖ సర్వే ఆఫ్ ఇండియాది; వాణిజ్యేతర ఉపయోగానికి మాత్రమే.
- స్థానం, సూచనలు, సమయాలు తప్పు కావచ్చు. రోడ్డు, రోడ్డు మీది గుర్తులే ముఖ్యం.
TXT
size="$(stat -c %s bharat-atlas-trial.apk)"; printf '\n%s bytes, SHA-256 `%s`\n' "$size" "$(cut -d' ' -f1 bharat-atlas-trial.apk.sha256)" >> words.txt
if timeout 60 gh release view android --repo "$GITHUB_REPOSITORY" >/dev/null 2>&1; then timeout 60 gh release edit android --repo "$GITHUB_REPOSITORY" --prerelease --latest=false --title "Android trial" --notes-file words.txt
else timeout 60 gh release create android --repo "$GITHUB_REPOSITORY" --target main --prerelease --latest=false --title "Android trial" --notes-file words.txt; fi
timeout 200 gh release upload android bharat-atlas-trial.apk bharat-atlas-trial.apk.sha256 --clobber --repo "$GITHUB_REPOSITORY"
echo "RESULT released $size bytes"
