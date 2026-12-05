# Nordic Size Finder

A cross-country ski size calculator and size-chart site, built from manufacturers' published weight charts.

## How the site is put together

- `data/skis.csv` holds every size row. It's an export of the **Sizing data** tab of the sizing Sheet.
- `data/links.json` holds affiliate links per model (empty until programs are approved).
- `static/` holds the stylesheet, the calculator script and the icon.
- `build.py` turns the data into the finished site in `site/`. It needs only Python 3, with nothing to install.
- `site/` is the finished site that Cloudflare Pages publishes. It's committed, so Pages doesn't need to run a build.

Rows marked **Sources conflict** in the Status column stay in the data but are left off the site until the chart is confirmed.

## Updating sizes

1. Edit the Sheet.
2. Download the **Sizing data** tab as CSV and save it over `data/skis.csv`. Extra columns are fine; the build reads columns by name.
3. Run `python3 build.py` and commit `data/` and `site/`.

Once the domain is set, build with `SITE_URL=https://yourdomain.com python3 build.py` to add canonical links and `sitemap.xml`.

## Cloudflare Pages settings

- Framework preset: None
- Build command: *(leave empty)*
- Build output directory: `site`
