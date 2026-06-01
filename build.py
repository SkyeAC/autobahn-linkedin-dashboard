#!/usr/bin/env python3
"""
Autobahn Consultants LinkedIn Dashboard — Build Script
Usage: python3 build.py
Output: data.js  (loaded by index.html)

Drop LinkedIn .xls exports into /data/ as:
  data/followers.xls  — "New followers" + demographics sheets
  data/visitors.xls   — "Visitor metrics" + demographics sheets
  data/content.xls    — "Metrics" (daily) + "All posts" sheets

The script also accepts the original LinkedIn filenames — it auto-detects
by sheet names, so any filename works.

Friday workflow: drop new exports → rename to followers/visitors/content.xls
→ python3 build.py → ./deploy.sh
"""

import json
import os
import sys
import glob
from datetime import datetime, timedelta
from collections import defaultdict

try:
    import xlrd
except ImportError:
    print("[build] ERROR: xlrd is required.  Run: pip3 install xlrd", file=sys.stderr)
    sys.exit(1)

BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
DATA_DIR  = os.path.join(BASE_DIR, "data")
OUTPUT_JS = os.path.join(BASE_DIR, "data.js")

# ── Set to the Monday of the week the Follow Us campaign launched ─────────────
# Format: YYYY-MM-DD  e.g. "2026-04-13"
# Leave blank ("") to suppress the annotation on the growth chart.
CAMPAIGN_LAUNCH_DATE = ""
# ─────────────────────────────────────────────────────────────────────────────


def log(msg):  print(f"[build] {msg}")
def warn(msg): print(f"[build] WARNING: {msg}", file=sys.stderr)


# ── Date helpers ──────────────────────────────────────────────────────────────

DATE_FMTS = ["%m/%d/%Y", "%Y-%m-%d", "%d/%m/%Y", "%B %d, %Y", "%b %d, %Y"]

def parse_date(v):
    if not v:
        return None
    v = str(v).strip()
    for fmt in DATE_FMTS:
        try:
            return datetime.strptime(v, fmt)
        except ValueError:
            continue
    return None

def week_monday(dt):
    return (dt - timedelta(days=dt.weekday())).strftime("%Y-%m-%d")


# ── XLS sheet reader ──────────────────────────────────────────────────────────

def sheet_rows(sheet, header_row=0):
    """Return (header_list, list_of_dicts) for a sheet."""
    headers = [str(sheet.cell_value(header_row, c)).strip() for c in range(sheet.ncols)]
    rows = []
    for r in range(header_row + 1, sheet.nrows):
        row = {headers[c]: sheet.cell_value(r, c) for c in range(sheet.ncols)}
        rows.append(row)
    return headers, rows


def open_xls(path):
    try:
        return xlrd.open_workbook(path)
    except Exception as e:
        warn(f"Could not open {os.path.basename(path)}: {e}")
        return None


# ── File type detection ───────────────────────────────────────────────────────

SHEET_SIGNATURES = {
    # Use only unique anchor sheets — Location/Seniority appear in BOTH exports
    "followers": {"New followers"},
    "visitors":  {"Visitor metrics"},
    "content":   {"All posts"},
}

def detect_xls_type(wb):
    sheets = {s.name for s in wb.sheets()}
    for ftype, sigs in SHEET_SIGNATURES.items():
        if sigs & sheets:
            return ftype
    return "unknown"


# ── Parsers ───────────────────────────────────────────────────────────────────

def parse_followers(wb):
    """Returns (daily_rows, demographics_dict)."""
    daily = []
    demographics = {}

    # ── Daily new followers ───────────────────────────────────────────────────
    try:
        sh = wb.sheet_by_name("New followers")
        headers, rows = sheet_rows(sh, header_row=0)
        log(f"  New followers columns: {headers}")

        date_col  = next((h for h in headers if "date"  in h.lower()), None)
        total_col = next((h for h in headers if "total" in h.lower()), None)
        org_col   = next((h for h in headers if "organic" in h.lower()), None)

        use_col = total_col or org_col
        if not date_col or not use_col:
            warn("  Could not find Date or Total columns in 'New followers'")
        else:
            for r in rows:
                dt = parse_date(r.get(date_col, ""))
                if not dt:
                    continue
                daily.append({
                    "date":          dt.strftime("%Y-%m-%d"),
                    "new_followers": int(r.get(use_col, 0) or 0),
                })
            log(f"  Loaded {len(daily)} daily follower rows")
    except Exception as e:
        warn(f"  Error reading 'New followers': {e}")

    # ── Demographics sheets ───────────────────────────────────────────────────
    demo_sheets = ["Seniority", "Industry", "Job function", "Company size", "Location"]
    for sname in demo_sheets:
        try:
            sh = wb.sheet_by_name(sname)
            _, rows = sheet_rows(sh, header_row=0)
            key   = rows[0] if rows else {}
            label_col = list(key.keys())[0] if key else None
            value_col = list(key.keys())[1] if len(key) > 1 else None
            if label_col and value_col:
                items = [
                    {"label": str(r[label_col]), "value": int(r[value_col] or 0)}
                    for r in rows if r.get(value_col)
                ]
                items.sort(key=lambda x: x["value"], reverse=True)
                demographics[sname] = items[:10]
        except Exception as e:
            warn(f"  Error reading demographics sheet '{sname}': {e}")

    return daily, demographics


def parse_visitors(wb):
    """Returns list of {date, page_views, unique_visitors}."""
    try:
        sh = wb.sheet_by_name("Visitor metrics")
        headers, rows = sheet_rows(sh, header_row=0)
        log(f"  Visitor columns ({len(headers)} total): {headers[:6]}…")

        date_col   = next((h for h in headers if h.lower() == "date"), None)
        # Prefer "Total page views (total)" over sub-splits by device
        views_col  = next((h for h in headers if "total page views (total)" in h.lower()), None)
        if not views_col:
            views_col = next((h for h in headers if "total page view" in h.lower()), None)
        unique_col = next((h for h in headers if "total unique visitors (total)" in h.lower()), None)
        if not unique_col:
            unique_col = next((h for h in headers if "unique visitor" in h.lower()), None)

        if not date_col:
            warn("  No Date column in 'Visitor metrics'")
            return []

        out = []
        for r in rows:
            dt = parse_date(r.get(date_col, ""))
            if not dt:
                continue
            out.append({
                "date":            dt.strftime("%Y-%m-%d"),
                "page_views":      int(r.get(views_col, 0) or 0)  if views_col  else 0,
                "unique_visitors": int(r.get(unique_col, 0) or 0) if unique_col else 0,
            })
        log(f"  Loaded {len(out)} visitor rows")
        return sorted(out, key=lambda r: r["date"])

    except Exception as e:
        warn(f"  Error reading 'Visitor metrics': {e}")
        return []


def parse_content(wb):
    """Returns list of individual post dicts."""
    try:
        sh = wb.sheet_by_name("All posts")
        # Row 0 = title row, Row 1 = actual headers
        headers, rows = sheet_rows(sh, header_row=1)
        log(f"  All posts columns: {headers[:8]}")

        title_col   = next((h for h in headers if "post title"  in h.lower() or h.lower() == "title"), None)
        link_col    = next((h for h in headers if "post link"   in h.lower() or "url"   in h.lower() or "permalink" in h.lower()), None)
        date_col    = next((h for h in headers if "created date" in h.lower() or h.lower() == "date"), None)
        imp_col     = next((h for h in headers if "impressions" in h.lower() and "unique" not in h.lower() and "organic" not in h.lower() and "sponsored" not in h.lower()), None)
        if not imp_col:
            imp_col = next((h for h in headers if "impressions" in h.lower()), None)
        click_col   = next((h for h in headers if h.lower() == "clicks"), None)
        like_col    = next((h for h in headers if "like" in h.lower()), None)
        comment_col = next((h for h in headers if "comment" in h.lower()), None)
        repost_col  = next((h for h in headers if "repost" in h.lower()), None)
        author_col  = next((h for h in headers if "posted by" in h.lower() or "author" in h.lower()), None)

        out = []
        for r in rows:
            imps = int(r.get(imp_col, 0) or 0) if imp_col else 0
            if imps == 0:
                continue
            dt = parse_date(r.get(date_col, "") if date_col else "")
            raw = str(r.get(title_col, "") or "").strip() if title_col else ""
            # Truncate and clean up whitespace
            title = " ".join(raw.split())[:160]
            out.append({
                "date":        dt.strftime("%Y-%m-%d") if dt else "",
                "title":       title,
                "url":         str(r.get(link_col, "") or "") if link_col else "",
                "author":      str(r.get(author_col, "") or "") if author_col else "",
                "impressions": imps,
                "clicks":      int(r.get(click_col, 0) or 0)   if click_col   else 0,
                "reactions":   int(r.get(like_col, 0) or 0)    if like_col    else 0,
                "comments":    int(r.get(comment_col, 0) or 0) if comment_col else 0,
                "reposts":     int(r.get(repost_col, 0) or 0)  if repost_col  else 0,
            })

        out.sort(key=lambda p: p["date"], reverse=True)
        log(f"  Loaded {len(out)} posts")
        return out

    except Exception as e:
        warn(f"  Error reading 'All posts': {e}")
        return []


# ── Weekly aggregation ────────────────────────────────────────────────────────

def to_weekly(daily, fields):
    buckets = defaultdict(lambda: defaultdict(int))
    for r in daily:
        dt = parse_date(r["date"])
        if not dt:
            continue
        wk = week_monday(dt)
        for f in fields:
            buckets[wk][f] += int(r.get(f, 0) or 0)
    return [{"week": wk, **dict(vals)} for wk, vals in sorted(buckets.items())]


def add_cumulative(weekly):
    """Add total_followers (cumulative sum) to weekly follower rows."""
    cumsum = 0
    for w in weekly:
        cumsum += w.get("new_followers", 0)
        w["total_followers"] = cumsum


# ── Competitor image ──────────────────────────────────────────────────────────

def latest_competitor():
    comp = os.path.join(DATA_DIR, "competitors")
    if not os.path.isdir(comp):
        return None
    imgs = sorted(
        glob.glob(os.path.join(comp, "*.png")) +
        glob.glob(os.path.join(comp, "*.jpg")) +
        glob.glob(os.path.join(comp, "*.jpeg"))
    )
    return os.path.relpath(imgs[-1], BASE_DIR).replace("\\", "/") if imgs else None


# ── Main ──────────────────────────────────────────────────────────────────────

def build():
    log("Starting build...")

    xls_files = (
        glob.glob(os.path.join(DATA_DIR, "*.xls")) +
        glob.glob(os.path.join(DATA_DIR, "*.xlsx"))
    )

    if not xls_files:
        warn(f"No .xls files found in {DATA_DIR}/")
        log("Writing empty data.js for placeholder UI.")

    follower_daily = []
    demographics   = {}
    visitor_daily  = []
    posts          = []

    for path in xls_files:
        fname = os.path.basename(path)
        log(f"Reading {fname}...")
        wb = open_xls(path)
        if not wb:
            continue

        ftype = detect_xls_type(wb)
        log(f"  Detected type: {ftype}")

        if ftype == "followers":
            follower_daily, demographics = parse_followers(wb)
        elif ftype == "visitors":
            visitor_daily = parse_visitors(wb)
        elif ftype == "content":
            posts = parse_content(wb)
        else:
            warn(f"  Unknown file type — sheet names: {[s.name for s in wb.sheets()]}")

    # Weekly follower rollup
    weekly_followers = to_weekly(follower_daily, ["new_followers"])
    add_cumulative(weekly_followers)

    # Weekly visitor rollup
    weekly_visitors = to_weekly(visitor_daily, ["page_views", "unique_visitors"])

    # Latest date and "this week" window
    latest_date = (
        follower_daily[-1]["date"] if follower_daily else
        datetime.today().strftime("%Y-%m-%d")
    )
    latest_dt = parse_date(latest_date) or datetime.today()
    two_weeks_ago = (latest_dt - timedelta(days=14)).strftime("%Y-%m-%d")

    # Top posts: most recent 14 days by impressions; fall back to all-time top 3
    recent_posts = sorted(
        [p for p in posts if p["date"] >= two_weeks_ago],
        key=lambda p: p["impressions"], reverse=True
    )[:3]
    top_posts = recent_posts if recent_posts else sorted(posts, key=lambda p: p["impressions"], reverse=True)[:3]

    # Summary stats
    total     = weekly_followers[-1]["total_followers"] if weekly_followers else 0
    this_new  = weekly_followers[-1]["new_followers"]   if weekly_followers else 0
    last_new  = weekly_followers[-2]["new_followers"]   if len(weekly_followers) >= 2 else 0

    # Date range label
    if weekly_followers:
        wk_start = parse_date(weekly_followers[-1]["week"])
        wk_end   = wk_start + timedelta(days=6) if wk_start else None
        date_range = (
            f"{wk_start.strftime('%b %d')}–{wk_end.strftime('%b %d, %Y')}"
            if wk_start and wk_end else latest_date
        )
    else:
        date_range = datetime.today().strftime("%b %d, %Y")

    # Tracking period
    tracking_start = follower_daily[0]["date"] if follower_daily else ""

    # Next Friday
    today = datetime.today()
    gap   = (4 - today.weekday()) % 7 or 7
    next_friday = (today + timedelta(days=gap)).strftime("%b %d, %Y")

    payload = {
        "generated_at":        today.strftime("%B %d, %Y at %I:%M %p"),
        "date_range":           date_range,
        "next_refresh":         next_friday,
        "campaign_launch_date": CAMPAIGN_LAUNCH_DATE,
        "latest_date":          latest_date,
        "tracking_start":       tracking_start,
        "summary": {
            "total_followers":    total,
            "this_week_new":      this_new,
            "last_week_new":      last_new,
            "delta_vs_last_week": this_new - last_new,
        },
        "weekly_followers":  weekly_followers,
        "weekly_visitors":   weekly_visitors,
        "top_posts":         top_posts,
        "demographics":      demographics,
        "competitor_image":  latest_competitor(),
    }

    with open(OUTPUT_JS, "w", encoding="utf-8") as f:
        f.write("// Auto-generated by build.py — do not edit manually\n")
        f.write("window.DASHBOARD_DATA = ")
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write(";\n")

    log(f"Written → {OUTPUT_JS}")
    log(f"  Tracking since  : {tracking_start}")
    log(f"  Total gained    : {total:,}")
    log(f"  New this week   : {this_new}")
    log(f"  Weeks of data   : {len(weekly_followers)}")
    log(f"  Posts loaded    : {len(posts)}")
    log(f"  Demo categories : {list(demographics.keys())}")
    log(f"  Competitor img  : {latest_competitor() or 'none'}")
    log("Build complete.")


if __name__ == "__main__":
    build()
