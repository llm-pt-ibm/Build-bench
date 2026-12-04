"""Cases drawn at random from dataset/candidates.json: the candidates of a
project without multibuild flavors or sources over 500 MiB, in the order of a
seeded shuffle, less those with a build over --max-minutes on either
architecture (the working build or the failing one: a long build, or a test
that hangs until OBS stops it). The first --count of the order are the sample;
the next ones replace the cases that do not reproduce.

Usage: python dataset/sample_cases.py <direction> [--seed 20261109] [--count 20]
       [--max-minutes 20] [--project openSUSE:Factory]"""
import argparse
import concurrent.futures as cf
import json
import os
import random
import re
from xml.etree import ElementTree as ET

import requests

API = "https://api.opensuse.org/public"
HERE = os.path.dirname(os.path.abspath(__file__))
MAX_BYTES = 500 * 2**20


def source_bytes(project: str, pkg: str):
    r = requests.get(f"{API}/source/{project}/{pkg}", params={"expand": 1}, timeout=120)
    return sum(int(e.get("size") or 0) for e in ET.fromstring(r.text).iter("entry")) if r.ok else None


def build_minutes(project: str, repo: str, arch: str, pkg: str):
    """Length of the package's last build, from the timestamps of its log."""
    url = f"{API}/build/{project}/{repo}/{arch}/{pkg}/_log"
    try:
        entry = requests.get(url, params={"view": "entry"}, timeout=60).text
        size = int(re.search(r'size="(\d+)"', entry).group(1))
        tail = requests.get(url, params={"nostream": 1, "start": max(0, size - 4000)}, timeout=60).text
    except (requests.RequestException, AttributeError):
        return None
    secs = re.findall(r"^\[\s*(\d+)s\]", tail, re.M)
    return round(int(secs[-1]) / 60, 1) if secs else None


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("direction")
    p.add_argument("--seed", type=int, default=20261109)
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--max-minutes", type=float, default=20)
    p.add_argument("--project", default="openSUSE:Factory")
    a = p.parse_args()
    src, tgt = a.direction.split("_to_")
    cases = json.load(open(os.path.join(HERE, "candidates.json")))[a.direction]["cases"]
    names = sorted(n for n, e in cases.items() if e["project"] == a.project)
    with cf.ThreadPoolExecutor(6) as pool:
        sizes = dict(zip(names, pool.map(lambda n: source_bytes(a.project, n.split(":")[0]), names)))
    eligible = [n for n in names if ":" not in n and sizes[n] is not None and sizes[n] <= MAX_BYTES]
    order = random.Random(a.seed).sample(eligible, len(eligible))

    from fetch_package import origin
    def minutes(n):
        projects = {src: cases[n]["project"], tgt: origin(n, a.direction)[1]}
        return {x: build_minutes(projects[x], cases[n]["repository"][x], x, n) for x in (src, tgt)}
    with cf.ThreadPoolExecutor(6) as pool:
        mins = dict(zip(order, pool.map(minutes, order)))
    kept = []
    for n in order:
        m = mins[n]
        long = [x for x in (src, tgt) if m[x] is None or m[x] > a.max_minutes]
        mark = f"over {a.max_minutes:g} min on {', '.join(long)}" if long else ""
        if not long:
            kept.append(n)
        print(f"{n:34} {src} {m[src]} min, {tgt} {m[tgt]} min  {mark or ('sample' if len(kept) <= a.count else 'spare')}")
    print(f"{len(names)} candidates of {a.project}, {len(eligible)} eligible, {len(kept)} within {a.max_minutes:g} min")


if __name__ == "__main__":
    main()
