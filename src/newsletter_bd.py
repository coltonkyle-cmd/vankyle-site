#!/usr/bin/env python3
"""Buttondown bridge for LIHTC Explained. The API key lives only in the BUTTONDOWN_API_KEY repo secret.
ACTION=schedule creates a scheduled email (needs SUBJECT, PUBLISH_DATE, BODY_B64; optional PREVIEW, SLUG).
Every run then writes data/newsletter-status.json: all emails with status; sent ones include the body
so the web version can be built from what actually went out."""
import base64, json, os, sys, urllib.request
API = "https://api.buttondown.com/v1"
KEY = os.environ["BUTTONDOWN_API_KEY"]
def call(method, path, data=None):
    req = urllib.request.Request(API + path, method=method, headers={"Authorization": f"Token {KEY}", "Content-Type": "application/json"},
                                 data=json.dumps(data).encode() if data is not None else None)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")
if os.environ.get("ACTION") == "schedule":
    subj, when, b64 = os.environ.get("SUBJECT"), os.environ.get("PUBLISH_DATE"), os.environ.get("BODY_B64")
    if not (subj and when and b64):
        sys.exit("schedule needs SUBJECT, PUBLISH_DATE and BODY_B64")
    existing = call("GET", "/emails?status=scheduled").get("results", [])
    if any(e["subject"] == subj for e in existing):
        print("Already scheduled; skipping:", subj)
    else:
        payload = {"subject": subj, "body": base64.b64decode(b64).decode("utf-8"), "status": "scheduled", "publish_date": when}
        if os.environ.get("PREVIEW"): payload["description"] = os.environ["PREVIEW"]
        if os.environ.get("SLUG"): payload["slug"] = os.environ["SLUG"]
        e = call("POST", "/emails", payload)
        print("Scheduled", e.get("id"), e.get("status"), e.get("publish_date"))
emails, url = [], "/emails"
while url:
    page = call("GET", url)
    emails += page.get("results", [])
    nxt = page.get("next")
    url = nxt.replace(API, "") if nxt else None
out = []
for e in sorted(emails, key=lambda e: e.get("publish_date") or e.get("creation_date") or ""):
    row = {k: e.get(k) for k in ("id", "subject", "description", "slug", "status", "publish_date", "absolute_url")}
    if e.get("status") == "sent":
        row["body"] = e.get("body", "")
    out.append(row)
os.makedirs("data", exist_ok=True)
new = json.dumps({"emails": out}, indent=1, ensure_ascii=False) + "\n"
path = "data/newsletter-status.json"
old = open(path).read() if os.path.exists(path) else ""
if new != old:
    open(path, "w").write(new)
print(json.dumps([{k: r[k] for k in ("subject", "status", "publish_date")} for r in out], indent=1))
