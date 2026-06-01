# Autobahn Consultants — LinkedIn Dashboard

Single-page dashboard tracking LinkedIn follower growth, content performance,
and visitor activity. Refreshed every Friday.

---

## Friday workflow

```bash
# 1. Drop new LinkedIn CSV exports into /data/
#    (follower export, visitor export, content export)

# 2. Optionally drop a competitor screenshot into /data/competitors/YYYY-MM-DD.png

# 3. Run one command:
./deploy.sh
```

That's it. The live URL updates in ~30 seconds.

---

## First-time setup

### 1. Clone / init the repo

```bash
cd autobahn-linkedin-dashboard
git init
git remote add origin git@github.com:YOUR-ORG/autobahn-linkedin-dashboard.git
```

### 2. Add the logo

Save the color horizontal logo as:
```
data/assets/logo.png
```

### 3. Set the campaign launch date (optional)

Open `build.py` and set the `CAMPAIGN_LAUNCH_DATE` variable to the Monday
of the week the Follow Us campaign launched:

```python
CAMPAIGN_LAUNCH_DATE = "2026-05-12"  # YYYY-MM-DD
```

### 4. Enable GitHub Pages

In your GitHub repo: **Settings → Pages → Source: Deploy from branch → main → / (root)**

The live URL will be: `https://YOUR-ORG.github.io/autobahn-linkedin-dashboard`

### 5. Make it executable and run the first build

```bash
chmod +x deploy.sh
./deploy.sh
```

---

## CSV exports from LinkedIn

Go to: **LinkedIn Page Admin → Analytics → Export** and download:

| File             | LinkedIn export name        |
|------------------|-----------------------------|
| Follower export  | Followers                   |
| Visitor export   | Visitors                    |
| Content export   | Updates / Content           |

Drop all three into `/data/` before running `./deploy.sh`.
LinkedIn includes ~365 days of history by default, so your first export
will seed the full growth chart immediately.

**Note:** LinkedIn occasionally renames CSV columns. `build.py` detects
column names flexibly and prints warnings if anything can't be mapped —
check the terminal output if a section looks empty.

---

## Local preview (no server required)

Because `index.html` loads `data.js` (not a fetch call), you can open the
dashboard directly in a browser:

```bash
python3 build.py          # generates data.js
open index.html           # macOS
```

---

## Updating brand colors

All colors are CSS custom properties at the top of `index.html`:

```css
:root {
  --deep-green:   #0E715C;
  --bright-green: #149338;
  --ink:          #0B0B0B;
  --yellow:       #F5E400;
  …
}
```

---

## Project layout

```
autobahn-linkedin-dashboard/
├── build.py              # Reads /data CSVs → writes data.js
├── deploy.sh             # One-command Friday workflow
├── index.html            # The dashboard (loads data.js)
├── data.js               # Auto-generated — do not edit
├── data/
│   ├── assets/
│   │   └── logo.png      # Color horizontal logo
│   ├── competitors/
│   │   └── YYYY-MM-DD.png  # Weekly competitor screenshots
│   ├── followers.csv     # Drop LinkedIn exports here
│   ├── visitors.csv
│   └── content.csv
└── README.md
```
