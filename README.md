# NutriLabelOrbit

**FDA Nutrition Facts label generator & recipe nutrition calculator — 100% in your browser.**

Live: https://nutrilabelorbit.runlocaltools.com/

NutriLabelOrbit is a free, static web tool for small food businesses, cottage bakeries and recipe developers. It turns a recipe (ingredient weights + nutrient values per 100 g) into a 2020-style Nutrition Facts panel in Vertical, Tabular or Linear layout, applies reference 21 CFR 101.9 rounding and % Daily Values with the basis shown for every nutrient, builds an ingredient statement in descending weight order and a Big-9 allergen statement, and exports vector PDF, SVG and high-resolution PNG. Every byte of recipe data stays in the browser tab: no upload, no account, no analytics, no cookies.

> **Not regulatory/FDA compliance certification or laboratory analysis.** Rounded values follow reference 21 CFR 101.9 rules as a helper only—verify final labels with a qualified food regulatory professional or lab.

## What it does

- **Label generator**: servings per container, serving size (household + g/mL), calories, total / saturated / trans fat, cholesterol, sodium, total carbohydrate, dietary fiber, total and added sugars, protein, vitamin D, calcium, iron, potassium.
- **Three layouts**: Vertical (2020-style 101.9(d) panel), Tabular (small-package display, 101.9(d)(11)(iii) / (j)(13)(ii)(A)(1)), Linear (string display, 101.9(j)(13)(ii)(A)(2)).
- **Rounding + %DV with the basis shown**: calories (5 / 10 kcal), fat (0.5 / 1 g), cholesterol (5 mg), sodium (5 / 10 mg), carbohydrate / fiber / sugars / protein (1 g), vitamin D / calcium / iron / potassium helper levels, and %DV against the Daily Values for adults on a 2,000 kcal diet (101.9(c)(9), (c)(8)(iv)) using the unrounded amount (101.9(d)(7)(ii)).
- **Recipe nutrition calculator**: multiple ingredients (grams + per-100 g values), built-in sample ingredient database (50 common foods, USDA FoodData Central reference values), moisture-loss %, serving size, batch totals, per-serving values, one-click "Use for label".
- **Ingredient statement & allergens**: ingredients sorted by weight descending (21 CFR 101.4) and the 9 major allergens (milk, eggs, fish, crustacean shellfish, tree nuts, peanuts, wheat, soybeans, sesame) as a "Contains" statement.
- **Exports**: Letter-size vector PDF built locally with pdf-lib (no watermark; disclaimer in the artwork and footer), SVG, high-resolution PNG (1200 px wide or more), print; JSON backup / restore and optional localStorage autosave.
- **Pro (planned, $19 one-time, not on sale)**: unlimited saved recipes, bilingual EN/ES labels, batch ZIP export, custom brand templates, print sheets.

## Privacy

The page loads only its own static files (`index.html`, `assets/style.css`, `assets/app.js`, `assets/fda.js`, `assets/foods.js`, `assets/vendor/pdf-lib.min.js`). There is no API, no upload endpoint, no cookie, no third-party font, script or analytics. JSON backups and autosave (`nutrilabelorbit_draft_v1`) stay on the device.

## Files

```
index.html                 landing + tool (3 tabs: Label generator / Recipe calculator / Rounding rules)
about.html, faq.html, privacy.html, 404.html
assets/app.js              UI, label layouts (SVG + pdf-lib drawing), recipe calculator, JSON, autosave
assets/fda.js              pure 21 CFR 101.9 rounding and %DV functions (window.FdaRules)
assets/foods.js            built-in sample ingredient database (50 foods, per 100 g) + Big-9 allergen list
assets/style.css
assets/vendor/pdf-lib.min.js   pdf-lib 1.17.1 (MIT)
assets/og-image.png       1200x630 social card
robots.txt, sitemap.xml, .nojekyll
tests/e2e.py               local end-to-end test (headless Chromium + PyMuPDF)
tests/test_live.py         live end-to-end test against the deployed URL
THIRD_PARTY_LICENSES.md
```

## Tests

```bash
# local — static server + headless Chromium + PyMuPDF
FONTCONFIG_FILE=/workspace/work/ocr-tool/tests_dev/fonts.conf \
LD_LIBRARY_PATH=/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu \
python3 tests/e2e.py

# live
FONTCONFIG_FILE=/workspace/work/ocr-tool/tests_dev/fonts.conf \
LD_LIBRARY_PATH=/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu \
python3 tests/test_live.py
```

## Data sources

Rounding increments, Daily Values and the footnote text follow 21 CFR 101.9 as published on eCFR / GovInfo (Title 21, vol. 2, revised 2025-04-01; read 2026-12-23). Built-in ingredient values are sample reference values per 100 g of edible portion compiled from USDA FoodData Central (public domain) typical entries — starting points only; replace them with your supplier's spec sheet or a lab analysis.

## License

The site code and data are provided for use as this public repository. `pdf-lib` is MIT-licensed — see `THIRD_PARTY_LICENSES.md`.

NutriLabelOrbit is part of the [RunLocalTools](https://runlocaltools.com/) family of free browser-local tools.
