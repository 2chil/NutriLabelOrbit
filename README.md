# NutriLabelOrbit

**FDA Nutrition Facts label generator & recipe nutrition calculator — 100% in your browser.**

Live: https://nutrilabelorbit.runlocaltools.com/

NutriLabelOrbit is a free, static web tool for small food businesses, cottage bakeries and recipe developers. It turns a recipe (ingredient weights + nutrient values per 100 g) into a 2020-style Nutrition Facts panel in Vertical, Tabular or Linear layout, applies reference 21 CFR 101.9 rounding and % Daily Values with the basis shown for every nutrient, builds an ingredient statement in descending weight order and a Big-9 allergen statement, and exports vector PDF, SVG and high-resolution PNG. Every byte of recipe data stays in the browser tab: no upload, no account. Google Analytics 4 runs only after the visitor accepts cookies (Consent Mode v2, analytics_storage denied by default); a Pro license key is checked with Gumroad's license API only when activated.

> **Not regulatory/FDA compliance certification or laboratory analysis.** Rounded values follow reference 21 CFR 101.9 rules as a helper only—verify final labels with a qualified food regulatory professional or lab.

## What it does

- **Label generator**: servings per container, serving size (household + g/mL), calories, total / saturated / trans fat, cholesterol, sodium, total carbohydrate, dietary fiber, total and added sugars, protein, vitamin D, calcium, iron, potassium.
- **Three layouts**: Vertical (2020-style 101.9(d) panel), Tabular (small-package display, 101.9(d)(11)(iii) / (j)(13)(ii)(A)(1)), Linear (string display, 101.9(j)(13)(ii)(A)(2)).
- **Rounding + %DV with the basis shown**: calories (5 / 10 kcal), fat (0.5 / 1 g), cholesterol (5 mg), sodium (5 / 10 mg), carbohydrate / fiber / sugars / protein (1 g), vitamin D / calcium / iron / potassium helper levels, and %DV against the Daily Values for adults on a 2,000 kcal diet (101.9(c)(9), (c)(8)(iv)) using the unrounded amount (101.9(d)(7)(ii)).
- **Recipe nutrition calculator**: multiple ingredients (grams + per-100 g values), built-in sample ingredient database (50 common foods, USDA FoodData Central reference values), moisture-loss %, serving size, batch totals, per-serving values, one-click "Use for label".
- **Ingredient statement & allergens**: ingredients sorted by weight descending (21 CFR 101.4) and the 9 major allergens (milk, eggs, fish, crustacean shellfish, tree nuts, peanuts, wheat, soybeans, sesame) as a "Contains" statement.
- **Exports**: Letter-size vector PDF built locally with pdf-lib (no watermark; disclaimer in the artwork and footer), SVG, high-resolution PNG (1200 px wide or more), print; JSON backup / restore and optional localStorage autosave.
- **Pro ($19 one-time, live)**: https://2chil.gumroad.com/l/nutrilabelorbit-pro · License API product ID `P6gJPkgGKE1CnJOEIBuxQA==` · `assets/pro.js` (`window.NutriLabelPro`). Unlimited saved recipes in a local library (free: 1 saved recipe), batch label ZIP (`nutrilabelorbit-labels.zip`: PDF + SVG + JSON per recipe), bilingual EN/ES label panels (Datos de Nutrición), brand logo + custom footer. Storage keys: `nutrilabelorbit_pro_license`, `nutrilabelorbit_recipes_v1`, `nutrilabelorbit_brand_v1`.

## Privacy

The page loads only its own static files (`index.html`, `assets/style.css`, `assets/app.js`, `assets/pro.js`, `assets/consent.js`, `assets/fda.js`, `assets/foods.js`, `assets/vendor/pdf-lib.min.js`). There is no upload endpoint and no third-party font. Google Analytics 4 (measurement ID `G-BL2QETL5KJ`) is loaded with Google Consent Mode v2: `analytics_storage` starts `denied` on every page and is granted only when the visitor presses Accept in the cookie banner (`nutrilabelorbit_consent`). Pro license activation (and a 7-day re-check) posts the license key and product ID to `https://api.gumroad.com/v2/licenses/verify`; nothing about recipes or nutrient values is sent. JSON backups, autosave (`nutrilabelorbit_draft_v1`), saved recipes (`nutrilabelorbit_recipes_v1`), brand settings (`nutrilabelorbit_brand_v1`) and the activated license (`nutrilabelorbit_pro_license`) stay on the device. See `privacy.html#cookies`.

## Files

```
index.html                 landing + tool (3 tabs: Label generator / Recipe calculator / Rounding rules)
about.html, faq.html, privacy.html, 404.html
fda-nutrition-facts-label-generator.html, recipe-nutrition-calculator.html,
free-nutrition-label-maker.html, tabular-linear-nutrition-label.html,
recipal-alternative.html   long-tail pSEO guide pages
assets/app.js              UI, label layouts (SVG + pdf-lib drawing), recipe calculator, saved library, batch ZIP, brand/bilingual, JSON, autosave, GA4 events
assets/pro.js              Gumroad Pro license activation (window.NutriLabelPro; product ID P6gJPkgGKE1CnJOEIBuxQA==)
assets/consent.js          cookie consent banner (Consent Mode v2, key nutrilabelorbit_consent)
assets/fda.js              pure 21 CFR 101.9 rounding and %DV functions (window.FdaRules)
assets/foods.js            built-in sample ingredient database (50 foods, per 100 g) + Big-9 allergen list
assets/style.css
assets/vendor/pdf-lib.min.js   pdf-lib 1.17.1 (MIT)
assets/og-image.png       1200x630 social card
robots.txt, sitemap.xml, .nojekyll
tests/e2e.py               local end-to-end test (headless Chromium + PyMuPDF)
tests/e2e_pro.py           local Pro + GA4 E2E (stubbed Gumroad verify)
tests/test_live.py         live end-to-end test against the deployed URL
tests/test_live_pro.py     live Pro + GA4 E2E (real dummy key 404 + stubbed valid key)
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
