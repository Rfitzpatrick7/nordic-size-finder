#!/usr/bin/env python3
"""Build the CamberCheck static site (cambercheck.com).

Reads data/skis.csv (exported from the sizing Sheet) and data/links.json,
and writes a complete static site into site/ for Cloudflare Pages.

Usage:
    python3 build.py
    SITE_URL=https://example.com python3 build.py   # also writes sitemap.xml

Uses only the Python standard library.
"""

import csv
import html
import json
import os
import re
import shutil
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
STATIC = ROOT / "static"
OUT = ROOT / "site"

SITE_NAME = "CamberCheck"
SITE_URL = os.environ.get("SITE_URL", "https://cambercheck.com").rstrip("/")
CHARTS_CHECKED = "December 2026"
LB_PER_KG = 2.20462

# Rows with this status are kept in the data file but left off the site
# until the sources agree.
HIDDEN_STATUSES = {"Sources conflict"}

esc = html.escape


def slugify(text):
    text = text.lower().replace("&", " and ").replace("/", " ")
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def to_number(value):
    value = (value or "").strip()
    if value == "":
        return None
    number = float(value)
    return int(number) if number.is_integer() else number


def load_rows():
    rows = []
    with open(DATA / "skis.csv", newline="", encoding="utf-8") as f:
        for raw in csv.DictReader(f):
            if not (raw.get("Brand") or "").strip():
                continue
            status = (raw.get("Status") or "").strip()
            if status in HIDDEN_STATUSES:
                continue
            unit = (raw.get("Published unit") or "kg").strip().lower()
            pmin = to_number(raw.get("Published min"))
            pmax = to_number(raw.get("Published max"))
            if pmin is None:
                continue
            length = (raw.get("Length (cm) / size") or "").strip()
            length_num = to_number(length) if re.fullmatch(r"[0-9.]+", length) else None
            rows.append({
                "brand": raw["Brand"].strip(),
                "model": raw["Model"].strip(),
                "technique": raw["Technique"].strip(),
                "category": (raw.get("Category") or "").strip(),
                "length": str(length_num) if length_num is not None else length,
                "lengthNum": length_num,
                "flex": (raw.get("Flex") or "").strip(),
                "min": pmin,
                "max": pmax,
                "unit": unit,
                "season": (raw.get("Season") or "").strip(),
                "source": (raw.get("Source") or "").strip(),
                "status": status,
            })
    return rows


def group_models(rows):
    models = OrderedDict()
    for row in rows:
        key = (row["brand"], row["model"])
        if key not in models:
            models[key] = {
                "brand": row["brand"],
                "model": row["model"],
                "name": f'{row["brand"]} {row["model"]}',
                "slug": slugify(f'{row["brand"]} {row["model"]}'),
                "technique": row["technique"],
                "category": row["category"],
                "sources": [],
                "statuses": set(),
                "season": row["season"],
                "rows": [],
            }
        m = models[key]
        m["rows"].append(row)
        m["statuses"].add(row["status"])
        if row["source"] and row["source"] not in m["sources"]:
            m["sources"].append(row["source"])
    for m in models.values():
        m["rows"].sort(key=lambda r: (r["lengthNum"] is None, r["lengthNum"] or 0, r["min"]))
    return list(models.values())


def weight_text(row):
    """Return the published range in lb and kg, e.g. ('121-152 lb', '55-69 kg')."""
    def fmt(value):
        return str(int(round(value)))

    if row["unit"] == "lb":
        lb_min, lb_max = row["min"], row["max"]
        kg_min = row["min"] / LB_PER_KG
        kg_max = row["max"] / LB_PER_KG if row["max"] is not None else None
    else:
        kg_min, kg_max = row["min"], row["max"]
        lb_min = row["min"] * LB_PER_KG
        lb_max = row["max"] * LB_PER_KG if row["max"] is not None else None
    lb = f"{fmt(lb_min)}+ lb" if lb_max is None else f"{fmt(lb_min)}–{fmt(lb_max)} lb"
    kg = f"{fmt(kg_min)}+ kg" if kg_max is None else f"{fmt(kg_min)}–{fmt(kg_max)} kg"
    return lb, kg


def source_label(url):
    host = re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
    return host


def load_links():
    path = DATA / "links.json"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return {k: v for k, v in data.items() if not k.startswith("_")}


# ---------------------------------------------------------------- templates

def wax_class(category):
    """Kick-wax colour family for a ski category, used as the card's colour band."""
    c = category.lower()
    if "junior" in c:
        return "wax-yellow"
    if "race" in c:
        return "wax-red"
    if "backcountry" in c or "off-track" in c:
        return "wax-green"
    if "sport" in c:
        return "wax-violet"
    return "wax-blue"


LOGO_SVG = (
    '<svg class="logo-mark" viewBox="0 0 64 24" aria-hidden="true">'
    '<path d="M3 9 Q6 19 14 19 C26 19 24 11 32 11 C40 11 38 19 50 19 L61 18" '
    'fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'
    '</svg>'
)


def page(title, description, body, path, depth, active="", bare=False):
    # depth=None gives root-absolute links, for pages served at any path (404).
    prefix = "/" if depth is None else "../" * depth
    canonical = f'<link rel="canonical" href="{esc(SITE_URL + path)}">' if SITE_URL else ""

    def nav_link(href, label, key):
        current = ' aria-current="page"' if key == active else ""
        return f'<a href="{prefix}{href}"{current}>{label}</a>'

    nav = "".join([
        nav_link("index.html", "Ski size", "skis"),
        nav_link("poles/index.html", "Pole size", "poles"),
        nav_link("skis/index.html", "Size charts", "charts"),
        nav_link("guide/index.html", "Guide", "guide"),
    ])
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
{canonical}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..800&display=swap">
<link rel="stylesheet" href="{prefix}styles.css">
<link rel="icon" href="{prefix}favicon.svg" type="image/svg+xml">
<meta name="theme-color" content="#12302f">
</head>
<body>
<header class="site-header">
  <div class="wrap header-row">
    <a class="brand" href="{prefix}index.html">{LOGO_SVG}<span>CamberCheck</span></a>
    <nav aria-label="Main">{nav}</nav>
  </div>
</header>
<main>
{body if bare else f'<div class="wrap page">{body}</div>'}
</main>
<footer class="site-footer">
  <div class="wrap footer-row">
    <p>Sizes come from manufacturer weight charts as published by the brand or by retailers, last checked {CHARTS_CHECKED}. Treat them as a starting point and confirm with a ski shop before you buy, especially for race skis.</p>
    <p><a href="{prefix}about/index.html">About CamberCheck and affiliate disclosure</a></p>
  </div>
</footer>
</body>
</html>
"""

def camber_figure(caption):
    return f"""<figure class="camber" aria-hidden="true">
  <svg class="camber-svg" viewBox="0 0 1200 120" preserveAspectRatio="none">
    <path class="snow-line" d="M0 108 H1200" vector-effect="non-scaling-stroke"/>
    <path class="ski" id="ski-path" d="M24 64 Q44 102 124 102 C360 38 840 38 1076 102 Q1150 102 1178 96" vector-effect="non-scaling-stroke"/>
  </svg>
  <figcaption>{caption}</figcaption>
</figure>"""


HEIGHT_FIELD = """
    <div class="field">
      <span class="label" id="height-label">Your height</span>
      <div class="inline height-inputs" role="group" aria-labelledby="height-label">
        <span class="unit-box imperial"><input name="feet" type="number" inputmode="numeric" min="3" max="7" step="1" placeholder="5" aria-label="Feet"><span>ft</span></span>
        <span class="unit-box imperial"><input name="inches" type="number" inputmode="numeric" min="0" max="11" step="1" placeholder="10" aria-label="Inches"><span>in</span></span>
        <span class="unit-box metric" hidden><input name="cm" type="number" inputmode="numeric" min="90" max="220" step="1" placeholder="178" aria-label="Centimeters"><span>cm</span></span>
        <div class="toggle" role="radiogroup" aria-label="Height unit">
          <label><input type="radio" name="hunit" value="imperial" checked> ft/in</label>
          <label><input type="radio" name="hunit" value="metric"> cm</label>
        </div>
      </div>
      {hint}
    </div>"""


def shop_links(model, links):
    entries = links.get(model["slug"], [])
    if not entries:
        return ""
    items = "".join(
        f'<a class="button" href="{esc(e["url"])}" rel="sponsored nofollow noopener" target="_blank">{esc(e["label"])}</a>'
        for e in entries
    )
    return f'<section class="shop"><h2>Where to buy</h2><div class="shop-links">{items}</div><p class="small">We may earn a commission if you buy through these links, at no cost to you.</p></section>'


def build_index(models):
    publish = []
    for m in models:
        for r in m["rows"]:
            publish.append({
                "b": m["brand"], "m": m["model"], "s": m["slug"], "t": r["technique"],
                "c": m["category"], "w": wax_class(m["category"]), "l": r["length"],
                "n": r["lengthNum"], "f": r["flex"], "lo": r["min"], "hi": r["max"], "u": r["unit"],
            })
    data_json = json.dumps(publish, separators=(",", ":"))
    height = HEIGHT_FIELD.format(hint='<p class="hint">Optional. Adds your pole length to the results.</p>')
    body = f"""
<section class="hero">
  <div class="wrap hero-grid">
    <div class="hero-copy">
      <h1>Find your Nordic ski length by weight.</h1>
      <p class="lede">Cross-country skis are sized by how much you weigh, and every model is built a little differently. CamberCheck checks your weight against each brand's own chart.</p>
      <p class="count">{len(models)} ski models from {len(set(m["brand"] for m in models))} brands, classic and skate.</p>
      {camber_figure("The arch under the binding is the camber. The right length is the one your weight presses just flat when you kick.")}
    </div>
    <form id="calc" class="panel calc" novalidate>
      <div class="field">
        <label class="label" for="weight">Your weight</label>
        <div class="inline">
          <span class="unit-box wide"><input id="weight" name="weight" type="number" inputmode="decimal" min="20" max="400" step="1" placeholder="165" required></span>
          <div class="toggle" role="radiogroup" aria-label="Weight unit">
            <label><input type="radio" name="unit" value="lb" checked> lb</label>
            <label><input type="radio" name="unit" value="kg"> kg</label>
          </div>
        </div>
        <p class="hint">Skiing backcountry with a pack? Add its weight.</p>
      </div>
      <fieldset class="field">
        <legend class="label">Technique</legend>
        <div class="choices">
          <label><input type="radio" name="technique" value="Classic" checked> Classic</label>
          <label><input type="radio" name="technique" value="Skate"> Skate</label>
        </div>
      </fieldset>
      <fieldset class="field">
        <legend class="label">Your level</legend>
        <div class="choices">
          <label><input type="radio" name="level" value="beginner"> Beginner</label>
          <label><input type="radio" name="level" value="intermediate" checked> Intermediate</label>
          <label><input type="radio" name="level" value="advanced"> Advanced</label>
        </div>
        <p class="hint">When two lengths fit, beginners get the shorter ski and advanced skiers the longer one.</p>
      </fieldset>
      {height}
      <button type="submit" class="button primary">Find my ski size</button>
    </form>
  </div>
</section>

<section id="results" class="wrap results" aria-live="polite"></section>

<section class="wrap facts">
  <div class="fact">
    <h2>Why weight, not height</h2>
    <p>A Nordic ski's camber is built to flatten under a set weight range. Too light for the ski and you can't press the grip zone onto the snow; too heavy and it drags.</p>
  </div>
  <div class="fact">
    <h2>Why each brand differs</h2>
    <p>The same skier can fit a 187 cm ski from one maker and a 192 cm from another. That's why we keep a chart per model instead of one rule.</p>
  </div>
  <div class="fact">
    <h2>When two sizes fit</h2>
    <p>Shorter skis are easier to control. Longer skis glide further for stronger skiers. Your level decides which one we show first.</p>
  </div>
</section>
<section class="wrap more">
  <p><a href="skis/index.html">Browse all {len(models)} size charts</a> or read the <a href="guide/index.html">sizing guide</a>.</p>
</section>

<script id="ski-data" type="application/json">{data_json}</script>
<script src="app.js"></script>
"""
    return page(
        "Cross-Country Ski Size Calculator: Find Your Nordic Ski Length",
        "Find your cross-country ski length by weight. Checks classic and skate skis against each brand's own size chart, and gives your pole length too.",
        body, "/", 0, active="skis", bare=True,
    )


def build_poles():
    height = HEIGHT_FIELD.format(hint="")
    body = f"""
<section class="hero">
  <div class="wrap hero-grid">
    <div class="hero-copy">
      <h1>Cross-country pole length calculator.</h1>
      <p class="lede">Pole length comes from your height, and skate poles run longer than classic poles. Enter your height to get both.</p>
      <ul class="rules">
        <li>Classic poles reach about your armpit: height × 0.83.</li>
        <li>Skate poles reach about your nose: height × 0.89.</li>
      </ul>
    </div>
    <form id="poles" class="panel calc" novalidate>
      {height}
      <button type="submit" class="button primary">Find my pole size</button>
    </form>
  </div>
</section>
<section id="pole-results" class="wrap results" aria-live="polite"></section>
<section class="wrap facts">
  <div class="fact">
    <h2>Between two sizes?</h2>
    <p>Poles are usually sold in 5 cm steps, so we round to the nearest one and show the exact number beside it.</p>
  </div>
  <div class="fact">
    <h2>Sizing kids</h2>
    <p>The same formulas work for kids. Measure again each season, since a growing skier can need a new length every winter.</p>
  </div>
  <div class="fact">
    <h2>Now size your skis</h2>
    <p>Ski length depends on weight, not height. <a href="../index.html">Use the ski size calculator</a>.</p>
  </div>
</section>
<p class="wrap small">Pole formulas from <a href="https://www.salomon.com/en-gb/sg/a/what-size-cross-country-skis-do-i-need" rel="nofollow noopener" target="_blank">Salomon's cross-country sizing guide</a>.</p>
<script src="../app.js"></script>
"""
    return page(
        "Cross-Country Ski Pole Length Calculator: Classic and Skate",
        "Find your cross-country ski pole length for classic and skate skiing from your height, in feet and inches or centimeters.",
        body, "/poles/", 1, active="poles", bare=True,
    )


def build_model_page(model, models, links):
    lb_header = "Skier weight (lb)"
    has_flex = any(r["flex"] for r in model["rows"])
    head = "<tr><th>Length</th>" + ("<th>Flex</th>" if has_flex else "") + f"<th>{lb_header}</th><th>Skier weight (kg)</th></tr>"
    body_rows = []
    for r in model["rows"]:
        lb, kg = weight_text(r)
        length = f'{r["length"]} cm' if r["lengthNum"] is not None else esc(r["length"])
        flex = f"<td>{esc(r['flex'])}</td>" if has_flex else ""
        body_rows.append(f"<tr><td>{length}</td>{flex}<td>{lb}</td><td>{kg}</td></tr>")
    table = f'<div class="table-wrap"><table><thead>{head}</thead><tbody>{"".join(body_rows)}</tbody></table></div>'

    first, last = model["rows"][0], model["rows"][-1]
    lengths = [r for r in model["rows"] if r["lengthNum"] is not None]
    if lengths:
        span = f'{lengths[0]["lengthNum"]}–{lengths[-1]["lengthNum"]} cm'
    else:
        span = f'sizes {first["length"]}–{last["length"]}'
    lede = (f'The {esc(model["name"])} is a {esc(model["technique"].lower())} ski '
            f'({esc(model["category"].lower())}) that comes in {span}. '
            f'Find your weight in the chart below; if it falls in two rows, choose the shorter ski for control or the longer one for glide.')

    notes = []
    if "Partial chart" in model["statuses"]:
        notes.append("We haven't found every size for this model yet, so the chart below may be incomplete.")
    if model["season"]:
        notes.append(f'Chart published for the {esc(model["season"])} season.')
    if has_flex:
        notes.append("This model comes in more than one flex. Pick the flex whose weight range puts you nearest the middle.")
    notes_html = "".join(f'<p class="note">{n}</p>' for n in notes)

    sources = ", ".join(f'<a href="{esc(u)}" rel="nofollow noopener" target="_blank">{esc(source_label(u))}</a>' for u in model["sources"])

    related = [m for m in models if m["technique"] == model["technique"] and m["slug"] != model["slug"]][:6]
    related_html = "".join(f'<li><a href="../{m["slug"]}/index.html">{esc(m["name"])}</a></li>' for m in related)

    body = f"""
<nav class="crumbs"><a href="../../index.html">Calculator</a> / <a href="../index.html">Size charts</a> / {esc(model["name"])}</nav>
<article>
  <p class="tag {wax_class(model["category"])}">{esc(model["technique"])} ski, {esc(model["category"].lower())}</p>
  <h1>{esc(model["name"])} size chart</h1>
  <p class="lede">{lede}</p>
  {notes_html}
  {table}
  <p class="small">Source: {sources}. Checked {CHARTS_CHECKED}.</p>
  <p><a class="button primary" href="../../index.html">Check your size across every brand</a></p>
  {shop_links(model, links)}
  <section>
    <h2>Other {esc(model["technique"].lower())} skis</h2>
    <ul class="link-list">{related_html}</ul>
  </section>
</article>
"""
    title = f'{model["name"]} Size Chart: Ski Length by Weight'
    desc = f'{model["name"]} size chart: which length to choose for your weight, in lb and kg, from the brand\'s published chart.'
    return page(title, desc, body, f'/skis/{model["slug"]}/', 2, active="charts")


def build_models_index(models):
    by_tech = OrderedDict([("Classic", []), ("Skate", [])])
    for m in models:
        by_tech.setdefault(m["technique"], []).append(m)
    sections = []
    for tech, items in by_tech.items():
        if not items:
            continue
        lis = "".join(
            f'<li><a href="{m["slug"]}/index.html">{esc(m["name"])}</a> <span class="tag {wax_class(m["category"])}">{esc(m["category"])}</span></li>'
            for m in sorted(items, key=lambda m: m["name"])
        )
        sections.append(f"<section><h2>{esc(tech)} skis</h2><ul class=\"link-list\">{lis}</ul></section>")
    body = f"""
<nav class="crumbs"><a href="../index.html">Calculator</a> / Size charts</nav>
<h1>Cross-country ski size charts</h1>
<p class="lede">Weight-based size charts for {len(models)} Nordic ski models, in pounds and kilograms. More models are added as we check each brand's current chart.</p>
{"".join(sections)}
"""
    return page(
        "Cross-Country Ski Size Charts by Brand and Model",
        "Size charts for classic and skate cross-country skis from Fischer, Salomon, Rossignol and Atomic, by skier weight.",
        body, "/skis/", 1, active="charts",
    )


def build_guide():
    rules = [
        ("Size by weight first", "Weight, not height, is the main factor in Nordic ski length. Each model's camber is built for a weight range.",
         "https://www.salomon.com/en-us/sg/a/what-size-cross-country-skis-do-i-need"),
        ("If two lengths fit", "The shorter ski is easier to handle; the longer ski gives more glide and suits stronger, more experienced skiers.",
         "https://www.salomon.com/en-nl/nordic/nordic-advices/cross-country-skiing-how-choose-skate-skis"),
        ("Skate skis are shorter", "Skate skis typically run 10–15 cm shorter than the same skier's classic skis.",
         "https://www.salomon.com/en-nl/nordic/nordic-advices/cross-country-skiing-how-choose-skate-skis"),
        ("Rough classic length from height", "Height in inches × 2.6 + 15 gives an approximate classic touring length in cm. Use it only when a model has no weight chart.",
         "https://www.evo.com/pages/cross-country-ski-size-chart"),
        ("Rough skate length from height", "Height in inches × 2.6 + 5 gives an approximate skate length in cm.",
         "https://www.evo.com/pages/cross-country-ski-size-chart"),
        ("Kids", "Approximate classic length is the child's height in cm plus 10–20 cm; skate is height plus 5–15 cm.",
         "https://www.evo.com/pages/kids-cross-country-ski-size-chart"),
        ("Grip or glide", "For more grip, go down one size; for more glide, go up one size. Skiing with a pack? Add its weight to yours.",
         "https://www.lakeheadu.ca/sites/default/files/uploads/88/Depot/documents/ski_sizing.pdf"),
        ("Pole length", "Skate poles: about height × 0.89 (nose to ear height). Classic poles: about height × 0.83 (armpit height).",
         "https://www.salomon.com/en-gb/sg/a/what-size-cross-country-skis-do-i-need"),
    ]
    items = "".join(
        f'<section class="rule"><h2>{esc(t)}</h2><p>{esc(d)}</p><p class="small">Source: <a href="{esc(u)}" rel="nofollow noopener" target="_blank">{esc(source_label(u))}</a></p></section>'
        for t, d, u in rules
    )
    body = f"""
<nav class="crumbs"><a href="../index.html">Calculator</a> / Sizing guide</nav>
<h1>How to size cross-country skis</h1>
<p class="lede">The short version: find your weight on the chart for the exact ski you're buying. These rules cover the rest.</p>
{items}
<p><a class="button primary" href="../index.html">Find my ski size</a> <a class="button" href="../poles/index.html">Find my pole size</a></p>
"""
    return page(
        "How to Size Cross-Country Skis: Classic, Skate and Kids",
        "How to choose cross-country ski length by weight, when to size up or down, skate vs classic length, kids' sizing and pole length.",
        body, "/guide/", 1, active="guide",
    )


def build_about():
    body = f"""
<nav class="crumbs"><a href="../index.html">Calculator</a> / About</nav>
<h1>About {SITE_NAME}</h1>
<p class="lede">{SITE_NAME} turns each brand's cross-country ski size chart into one calculator, so you can compare models without opening a dozen tabs.</p>
<h2>Where the numbers come from</h2>
<p>Every size on this site comes from a manufacturer's published weight chart, taken from the brand's own site or a retailer's copy of it. Each chart page links to its source. When two sources disagree, we leave the model off until we can confirm the current chart.</p>
<p>Charts change between model years. Treat these numbers as a starting point and confirm with a ski shop, particularly for race skis, which are often fitted by flex testing.</p>
<h2>Affiliate disclosure</h2>
<p>Some links on this site may be affiliate links. If you buy through one, we may earn a commission at no extra cost to you. Commissions never change which size the calculator recommends.</p>
<h2>Corrections</h2>
<p>Found a size that doesn't match the brand's current chart? We'd like to fix it.</p>
"""
    return page(f"About {SITE_NAME}", f"How {SITE_NAME} works, where its sizing data comes from, and our affiliate disclosure.",
                body, "/about/", 1)


def build_404():
    body = """
<h1>Page not found</h1>
<p class="lede">That page doesn't exist. Try the <a href="/index.html">calculator</a> or the <a href="/skis/index.html">size charts</a>.</p>
"""
    return page(f"Page not found · {SITE_NAME}", "Page not found.", body, "/404", None)


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main():
    rows = load_rows()
    models = group_models(rows)
    links = load_links()

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for item in STATIC.iterdir():
        shutil.copy(item, OUT / item.name)

    write(OUT / "index.html", build_index(models))
    write(OUT / "skis" / "index.html", build_models_index(models))
    for m in models:
        write(OUT / "skis" / m["slug"] / "index.html", build_model_page(m, models, links))
    write(OUT / "poles" / "index.html", build_poles())
    write(OUT / "guide" / "index.html", build_guide())
    write(OUT / "about" / "index.html", build_about())
    write(OUT / "404.html", build_404())

    paths = ["/", "/poles/", "/skis/", "/guide/", "/about/"] + [f'/skis/{m["slug"]}/' for m in models]
    if SITE_URL:
        urls = "".join(f"<url><loc>{esc(SITE_URL + p)}</loc></url>" for p in paths)
        write(OUT / "sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>')
        write(OUT / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    else:
        write(OUT / "robots.txt", "User-agent: *\nAllow: /\n")

    print(f"Built {len(models)} model pages from {len(rows)} size rows into {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
