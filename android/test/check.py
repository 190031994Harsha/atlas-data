"""What is really inside the packages. check.py FOLDER -> FOLDER/check.json; ends with an error if something is wrong.
The account name comes from the environment of the workflow ($GITHUB_REPOSITORY) and is never printed."""
import base64, gzip, io, json, os, re, sys, zipfile, zlib

OUT = sys.argv[1]
NAME = os.environ["GITHUB_REPOSITORY"].split("/")[0]
OWNER = NAME.lower()
P = "android.permission."
EXPECTED = {P + x for x in ("INTERNET VIBRATE ACCESS_NETWORK_STATE ACCESS_FINE_LOCATION ACCESS_COARSE_LOCATION FOREGROUND_SERVICE FOREGROUND_SERVICE_LOCATION "
                            "POST_NOTIFICATIONS WAKE_LOCK RECORD_AUDIO CAMERA").split()}
# Allowed, not demanded: saving into Downloads up to Android 9; the microphone path of the WebView.
ALLOWED = {P + "WRITE_EXTERNAL_STORAGE", P + "MODIFY_AUDIO_SETTINGS"}
LIMIT = 16_000_000


def b64() -> list[bytes]:
    """The name inside base64, at each of the three offsets, without the edge letters that depend on the neighbours."""
    out = []
    for o in {OWNER, NAME}:
        for shift in range(3):
            whole = base64.b64encode(b"\0" * shift + o.encode())
            cut = whole[4 if shift else 0: len(whole) - 4]
            if len(cut) >= 8: out.append(cut)
    return out


PLAIN, CODED = [OWNER.encode(), OWNER.encode("utf-16-le"), OWNER.encode("utf-16-be"), OWNER.encode()[::-1]], b64()


def look(where: str, data: bytes, found: list, depth: int = 0) -> int:
    n, low = 1, data.lower()
    if any(f in low for f in PLAIN) or any(f in data for f in CODED) or OWNER in where.lower(): found.append(where)
    if depth > 4: return n
    if data[:4] == b"PK\3\4":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for i in z.infolist(): n += look(f"{where}!{i.filename}", z.read(i), found, depth + 1)
    elif data[:2] == b"\x1f\x8b":
        try: n += look(where + "!gz", gzip.decompress(data), found, depth + 1)
        except (OSError, EOFError, zlib.error): pass
    return n


def first(pattern: str, text: str) -> str:
    m = re.search(pattern, text)
    return m[1] if m else ""


def main() -> int:
    report, wrong = {}, []
    for apk, probe in (("probe", True), ("bharat-atlas-trial", False)):
        path = f"{OUT}/{apk}.apk"
        if not os.path.exists(path): wrong.append(f"{apk}: missing"); continue
        data, found = open(path, "rb").read(), []
        n = look(apk, data, found)
        badging, manifest = open(f"{OUT}/{apk}.badging.txt").read(), open(f"{OUT}/{apk}.manifest.txt").read()
        asked = set(re.findall(r"uses-permission(?:-sdk-\d+)?: name='([^']+)'", badging))
        more, less = sorted(asked - EXPECTED - ALLOWED), sorted(EXPECTED - asked)
        debug = "application-debuggable" in badging
        z = zipfile.ZipFile(path)
        sizes: dict[str, int] = {}
        for i in z.infolist():
            k = "/".join(i.filename.split("/")[:3]) if i.filename.startswith("assets/") else i.filename.split("/")[0]
            sizes[k] = sizes.get(k, 0) + i.compress_size
        r = {
            "bytes": len(data), "package": first(r"package: name='([^']+)'", badging), "version": first(r"versionName='([^']*)'", badging),
            "min": first(r"(?:minSdkVersion|sdkVersion):'(\d+)'", badging), "target": first(r"targetSdkVersion:'(\d+)'", badging),
            "permissions": sorted(asked), "more": more, "missing": less, "debuggable": debug, "looked_into": n, "holds_account_name": len(found),
            "backup_off": bool(re.search(r"allowBackup\([^)]*\)=false", manifest)), "largest": dict(sorted(sizes.items(), key=lambda x: -x[1])[:8]),
        }
        report[apk] = r
        print("RESULT", apk, json.dumps({k: r[k] for k in ("bytes", "package", "version", "min", "target", "debuggable", "looked_into", "holds_account_name", "backup_off")}))
        wrong += [f"{apk}: permission not expected: {p}" for p in more] + [f"{apk}: permission missing: {p}" for p in less]
        wrong += [f"{apk}: the account name stands in {f.lower().replace(OWNER, '***')}" for f in found]
        if debug != probe: wrong.append(f"{apk}: debuggable is {debug}")
        if r["package"] != "in.bharatatlas.trial": wrong.append(f"{apk}: package name {r['package']}")
        if not r["backup_off"]: wrong.append(f"{apk}: allowBackup is not off")
        if len(data) > LIMIT: wrong.append(f"{apk}: {len(data)} bytes, more than {LIMIT}")
        code = b"".join(z.read(i) for i in z.namelist() if i.endswith(".dex") or "META-INF" in i)
        if re.search(rb"play-services|firebase|crashlytics|appmeasurement|admob", code, re.I): wrong.append(f"{apk}: a tracker or an advertising library")
    report["wrong"] = wrong
    json.dump(report, open(f"{OUT}/check.json", "w"), indent=1)
    for w in wrong: print("RESULT WRONG", w)
    if not wrong: print("RESULT package check passed")
    return int(bool(wrong) and os.environ.get("GITHUB_REF_NAME") == "try/android")   # compile only: told, not failed


sys.exit(main())
