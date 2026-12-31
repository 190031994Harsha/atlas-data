import re, sys, time, urllib.request, urllib.error, html
U="https://upload.wikimedia.org/wikipedia/commons/"
def go(u):
    t=time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"bharat-atlas-reader/0.2"}),timeout=40) as r: b=r.read(); print(r.status,len(b),round(time.time()-t,1),dict(r.headers).get("x-cache"),u[-60:],flush=True); return b
    except urllib.error.HTTPError as e: print(e.code,e.headers.get("Retry-After"),e.read()[:300],u[-60:],flush=True)
for f,p in (("Main_gopuram_at_nagalapuram7.JPG",None),("Kondavid6.jpg",None),("Nuzvid_Fort_Gate.jpg",None),("Nuzvid_kings.png",None)):
    b=(go("https://commons.wikimedia.org/wiki/File:"+f) or b"").decode("utf-8","replace"); s=sorted(set(re.findall(r'(?:https?:)?//[^"\s,<>]*/commons/[^"\s,<>]+',b))); print(s[:8]); time.sleep(1)
    for x in s[:7]: go(('https:' if x[0]=='/' else '')+html.unescape(x)); time.sleep(1)
