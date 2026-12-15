#!/usr/bin/env python3
"""Adds ParentSquare posts read from the notification emails to posts_feed.json.

ParentSquare blocks automated sign-ins from cloud servers, so posts now come
from the emails ParentSquare already sends (daily digests and single posts).
A daily scheduled task reads those emails and writes a small input file:

    [{"post_id": "99671652",
      "school": "Jack Jackter Intermediate School",
      "title": "Pajama Day Tomorrow- 12/11",
      "posted": "2026-12-10T12:34",
      "lines": ["Friday, December 11th is a Day 5. We have full band rehearsal!"]}]

Usage: python email_posts.py INPUT.json

Only post titles, plain links (never the personal sign-in token from the
email links) and the dated events are kept in posts_feed.json, which is public.
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import ps_posts

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "config.json").read_text())
TZ = ZoneInfo(CONFIG["timezone"])
FEED = ROOT / "posts_feed.json"
KEEP_DAYS = 45
SCHOOLS = {
    "jack jackter": "jjis",
    "jjis": "jjis",
    "william j. johnston": "wjjms",
    "william j johnston": "wjjms",
    "wjjms": "wjjms",
    "colchester public schools": "district",
}
URL = re.compile(r"https?://\S+|\S*eyJ[A-Za-z0-9_\-.]{20,}\S*")


def group_for(school):
    low = school.lower()
    for key, group in SCHOOLS.items():
        if key in low:
            return group
    raise ValueError(f"Unknown school: {school!r}")


def clean(text):
    text = URL.sub("", str(text or ""))  # never keep links or sign-in tokens
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)|\*\*|&nbsp;", " ", text)
    return " ".join(text.split())


def parse_posted(value):
    t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    return t.replace(tzinfo=TZ) if t.tzinfo is None else t.astimezone(TZ)


def main(path):
    raw = json.loads(Path(path).read_text())
    feed = json.loads(FEED.read_text()) if FEED.exists() else {"posts": [], "events": []}
    posts = {p["id"]: p for p in feed["posts"]}
    events = feed["events"]
    today = dt.datetime.now(TZ).date()

    new = {}
    for item in raw:
        pid = str(item["post_id"]).strip()
        if not pid.isdigit():
            raise ValueError(f"Bad post id: {pid!r}")
        group = group_for(item["school"])
        if pid in new:
            if group not in new[pid]["groups"]:
                new[pid]["groups"].append(group)
            continue
        new[pid] = {
            "id": pid,
            "title": clean(item["title"]),
            "posted": parse_posted(item["posted"]),
            "lines": [c for c in (clean(x) for x in item.get("lines", [])) if c],
            "groups": [group],
            "link": f"https://www.parentsquare.com/feeds/{pid}",
        }
    for pid, p in new.items():
        if pid in posts:  # seen before (e.g. in another school's digest)
            for g in posts[pid]["groups"]:
                if g not in p["groups"]:
                    p["groups"].append(g)
    new_events = ps_posts.build_events(new.values(), TZ)

    ids = {f"https://www.parentsquare.com/feeds/{pid}" for pid in new}
    events = [e for e in events if e["link"] not in ids] + new_events
    for pid, p in new.items():
        posts[pid] = {"id": pid, "title": p["title"], "link": p["link"],
                      "groups": ["district"] if len(p["groups"]) > 1 else p["groups"],
                      "posted": p["posted"].isoformat(timespec="minutes")}

    cutoff = today - dt.timedelta(days=KEEP_DAYS)
    kept = {pid: p for pid, p in posts.items() if dt.date.fromisoformat(p["posted"][:10]) >= cutoff}
    links = {p["link"] for p in kept.values()}
    events = [e for e in events if e["link"] in links or e["start"][:10] >= today.isoformat()]

    out = {
        "updated": dt.datetime.now(TZ).isoformat(timespec="minutes"),
        "posts": sorted(kept.values(), key=lambda p: p["posted"], reverse=True),
        "events": sorted(events, key=lambda e: (e["start"], e["title"])),
    }
    text = json.dumps(out, indent=1, ensure_ascii=False)
    if "eyJ" in text or "?s=" in text:
        raise SystemExit("Refusing to write: a sign-in token slipped into the output.")
    FEED.write_text(text + "\n")
    print(f"{len(new)} posts read, {len(new_events)} events found; feed now has "
          f"{len(out['posts'])} posts and {len(out['events'])} events")


if __name__ == "__main__":
    main(sys.argv[1])
