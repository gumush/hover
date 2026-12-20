"""Run from fork root on macOS with Safari and AX access. No images."""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

mode = sys.argv[1]
if mode not in ("d1", "omni", "hybrid", "gemini"):
    raise ValueError("Unexpected mode")
search = "https://www.sahibinden.com/arama?query_text=mac+studio+128+gb"
clock = time.perf_counter


def safari(cmd, *args):
    code = 'on run argv\ntell application "Safari"\n' + cmd + "\nend tell\nend run"
    return subprocess.check_output(["osascript", "-e", code, *args], text=True).strip()


def page(url, number=None):
    if number:
        safari(
            'set w to window id (item 1 of argv as integer)\nif (index of current tab of w) is not (item 3 of argv as integer) then error "Changed tab"\nif URL of current tab of w does not start with "https://www.sahibinden.com/" then error "Changed page"\nset URL of current tab of w to item 2 of argv',
            wid,
            url,
            idx,
        )
    for _ in range(17):
        time.sleep(0.55)
        raw = subprocess.check_output(["evidence/ax"], text=True)
        if not raw.startswith(url):
            continue
        if not number:
            hits = re.findall(
                r"^AXLink (.+?) #(\d+) (https://www\.sahibinden\.com/ilan/[a-zA-Z0-9-]+/detay)\s*$",
                raw,
                re.M,
            )
            if hits:
                return {n: (t, u) for t, n, u in hits if u.endswith("-" + n + "/detay")}
        else:
            v = [
                s[13:].strip()
                for s in raw.splitlines()
                if s.startswith("AXStaticText ")
            ]
            if "Durumu" not in v or number not in v:
                continue
            i = v.index("İlan No")
            if v[i + 1] != number:
                continue
            fields = [
                "İlan Tarihi",
                "Marka",
                "Model",
                "RAM Bellek",
                "İşlemci",
                "SSD Kapasitesi",
                "Durumu",
            ]
            d = {k: v[v.index(k) + 1] for k in fields if k in v}
            d["city"] = " ".join(v[i - 5 : i])
            d["price"] = int(
                next(s for s in v if re.fullmatch(r"[0-9.]+ TL", s))
                .split()[0]
                .replace(".", "")
            )
            return d
    raise RuntimeError("Safari could not verify " + url)


env = {"HOVER_DECISION_MODE": mode, "HOME": os.environ["HOME"]}
if mode not in ("d1", "omni"):
    env["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]
start = clock()
wid, idx = safari(
    'tell front window\nset current tab to (make new tab with properties {URL:item 1 of argv})\nreturn (id as text) & "," & (index of current tab as text)\nend tell',
    search,
).split(",")
hits = page(search)
if not 0 < len(hits) <= 20:
    raise ValueError("Unexpected result count")
rows = []
with subprocess.Popen(
    ["src-rust/target/debug/listing_decision"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    text=True,
    env=env,
) as proc:
    for n, (title, url) in hits.items():
        print(json.dumps(title), file=proc.stdin, flush=True)
        result = json.loads(proc.stdout.readline())
        rows.append(dict(id=n, title=title, url=url, **result))
    proc.stdin.close()
for r in rows:
    if r["answer"]["choice"] == "no":
        continue
    d = page(r["url"], r["id"])
    r["detail"] = d
    r["include"] = (
        d.get("Marka") == "Apple"
        and d.get("Model") == "Mac Studio"
        and d.get("RAM Bellek") == "128 GB"
        and bool(re.search(r"^M[1-9]", d.get("İşlemci", "")))
        and "mac studio" in r["title"].lower()
    )
report = dict(mode=mode, seconds=clock() - start, rows=rows)
Path("evidence/" + mode + ".json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2)
)
print(mode, len(rows), report["seconds"], sum(r.get("include", False) for r in rows))
