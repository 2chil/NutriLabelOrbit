#!/usr/bin/env python3
"""NutriLabelOrbit local end-to-end test (static server + headless Chromium + PyMuPDF).

Covers the brief:
  * static files, canonical/OG/Twitter, JSON-LD (WebSite + WebApplication + FAQPage), sitemap, robots, licenses
  * required disclaimer sentence on every page and in every generated PDF page
  * FDA rounding rules & %DV accuracy (unit checks against window.FdaRules + UI basis table edge cases)
  * layout switching Vertical / Tabular / Linear (preview SVG)
  * PDF download + text re-parse for all three layouts; SVG and high-res PNG; print click
  * recipe calculator: sample recipe batch math (725 g raw, 8% loss, 667 g final, 36 g serving -> 18.53),
    ingredient statement sorted by weight descending, Big-9 allergen statement, add/pick/remove ingredient,
    "Use for label" fills label fields, per-serving declared values
  * JSON save -> change -> restore, invalid JSON error toast, localStorage autosave restore, Clear
  * mobile 390x844: no horizontal overflow in all three tabs, PDF download works
  * network audit: GET only, 127.0.0.1 only, no request bodies, no cookies, zero console/page errors

Run from anywhere:
    FONTCONFIG_FILE=/workspace/work/ocr-tool/tests_dev/fonts.conf \
    LD_LIBRARY_PATH=/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu \
    python3 tests/e2e.py
"""
import asyncio
import functools
import http.server
import json
import pathlib
import re
import sys
import threading
import urllib.request
import warnings
import xml.etree.ElementTree as ET

warnings.filterwarnings("ignore")
import fitz  # PyMuPDF
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent          # site/
SITE = ROOT
SHOTS = ROOT.parent / "screenshots"
OUT = ROOT.parent / "test-output"
SHOTS.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

CANONICAL = "https://nutrilabelorbit.runlocaltools.com/"
GA_ID = "G-BL2QETL5KJ"
GA_HOSTS = {"www.googletagmanager.com", "www.google-analytics.com", "region1.google-analytics.com", "analytics.google.com"}
DISCLAIMER = ("Not regulatory/FDA compliance certification or laboratory analysis. Rounded values follow "
              "reference 21 CFR 101.9 rules as a helper only—verify final labels with a qualified food "
              "regulatory professional or lab.")

results = []


def check(name, cond, extra=""):
    ok = bool(cond)
    results.append((name, ok, extra))
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(extra)) if (extra and not ok) else ""))
    return ok


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def squash(s):
    return re.sub(r"\s+", "", s or "")


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_server():
    handler = functools.partial(QuietHandler, directory=str(SITE))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


def http_get(url):
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            return r.status, r.read()
    except Exception:
        return 0, b""


def png_size(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    w = int.from_bytes(data[16:20], "big")
    h = int.from_bytes(data[20:24], "big")
    return w, h


PAGES = ["index.html", "about.html", "faq.html", "privacy.html", "404.html",
         "fda-nutrition-facts-label-generator.html", "recipe-nutrition-calculator.html",
         "free-nutrition-label-maker.html", "tabular-linear-nutrition-label.html", "recipal-alternative.html"]
PSEO = ["fda-nutrition-facts-label-generator.html", "recipe-nutrition-calculator.html",
        "free-nutrition-label-maker.html", "tabular-linear-nutrition-label.html", "recipal-alternative.html"]
ASSETS = ["assets/style.css", "assets/app.js", "assets/fda.js", "assets/foods.js",
          "assets/vendor/pdf-lib.min.js", "assets/og-image.png", "assets/favicon.svg",
          "assets/consent.js", "assets/pro.js"]


async def stub_ga(context, ga_reqs=None):
    """Serve the GA tag and collect endpoints locally so the audit is deterministic and offline."""
    async def handler(route):
        if ga_reqs is not None:
            ga_reqs.append(route.request.url)
        if "googletagmanager.com" in route.request.url:
            await route.fulfill(status=200, content_type="application/javascript", body="/* GA stub for offline tests: dataLayer is inspected directly */")
        else:
            await route.fulfill(status=204, content_type="text/plain", body="")
    await context.route("https://www.googletagmanager.com/**", handler)
    await context.route("https://*.google-analytics.com/**", handler)
    await context.route("https://*.analytics.google.com/**", handler)


async def choose_consent(page, value):
    await page.wait_for_selector("#cookie-banner.is-open", timeout=8000)
    await page.click(f'#cookie-banner [data-consent-choice="{value}"]')
    await page.wait_for_timeout(300)


def static_checks(base):
    for path in PAGES + ASSETS + ["robots.txt", "sitemap.xml", "THIRD_PARTY_LICENSES.md", "README.md", ".nojekyll"]:
        st, body = http_get(base + "/" + path)
        check("static 200: " + path, st == 200 and (len(body) > 0 or path == ".nojekyll"), st)

    htmls = {}
    for p in PAGES:
        st, body = http_get(base + "/" + p)
        htmls[p] = body.decode("utf-8", "ignore")

    idx = htmls["index.html"]
    check("index canonical", ('<link rel="canonical" href="' + CANONICAL + '"') in idx)
    check("index og:url", ('<meta property="og:url" content="' + CANONICAL + '"') in idx)
    check("index og:image", (CANONICAL + "assets/og-image.png") in idx)
    check("index twitter summary_large_image", 'name="twitter:card" content="summary_large_image"' in idx)
    for p in ["about.html", "faq.html", "privacy.html"]:
        check("canonical " + p, ('<link rel="canonical" href="' + CANONICAL + p + '"') in htmls[p])

    st, og = http_get(base + "/assets/og-image.png")
    check("og-image 1200x630", png_size(og) == (1200, 630), png_size(og))

    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', idx, re.S)
    check("index JSON-LD present", len(blocks) == 1, len(blocks))
    try:
        ld = json.loads(blocks[0])
        graph = ld.get("@graph", [])
        types = [g.get("@type") for g in graph]
        check("JSON-LD WebSite+WebApplication+FAQPage", "WebSite" in types and "WebApplication" in types and "FAQPage" in types, types)
        faq = [g for g in graph if g.get("@type") == "FAQPage"][0]
        check("index FAQPage questions >= 8", len(faq["mainEntity"]) >= 8, len(faq["mainEntity"]))
        app = [g for g in graph if g.get("@type") == "WebApplication"][0]
        check("WebApplication offers price 0", app["offers"][0]["price"] == "0")
    except Exception as e:
        check("JSON-LD parse", False, str(e))

    fb = re.findall(r'<script type="application/ld\+json">(.*?)</script>', htmls["faq.html"], re.S)
    try:
        fld = json.loads(fb[0])
        check("faq.html FAQPage questions >= 15", fld.get("@type") == "FAQPage" and len(fld["mainEntity"]) >= 15, len(fld.get("mainEntity", [])))
    except Exception as e:
        check("faq JSON-LD parse", False, str(e))

    st, smb = http_get(base + "/sitemap.xml")
    root = ET.fromstring(smb)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [e.text for e in root.findall(".//s:loc", ns)]
    expected_locs = [CANONICAL, CANONICAL + "fda-nutrition-facts-label-generator.html", CANONICAL + "recipe-nutrition-calculator.html",
                     CANONICAL + "free-nutrition-label-maker.html", CANONICAL + "tabular-linear-nutrition-label.html",
                     CANONICAL + "recipal-alternative.html",
                     CANONICAL + "faq.html", CANONICAL + "about.html", CANONICAL + "privacy.html"]
    check("sitemap 9 URLs", locs == expected_locs, locs)
    st, rb = http_get(base + "/robots.txt")
    check("robots sitemap line", ("Sitemap: " + CANONICAL + "sitemap.xml").encode() in rb)

    for p in PAGES:
        check("disclaimer on " + p, DISCLAIMER in norm(htmls[p]))

    sisters = ["https://snipbg.runlocaltools.com/", "https://textorbit.runlocaltools.com/", "https://signlane.runlocaltools.com/",
               "https://saveimageas.runlocaltools.com/", "https://gridtosheet.runlocaltools.com/", "https://waveorbit.runlocaltools.com/",
               "https://upscalenest.runlocaltools.com/", "https://invoorbit.runlocaltools.com/"]
    for p in PAGES:
        ok = all(s in htmls[p] for s in sisters) and "https://runlocaltools.com/" in htmls[p]
        check("footer hub + 8 sister links on " + p, ok)

    for p in ["index.html", "about.html", "faq.html", "privacy.html"]:
        t = re.search(r"<title>(.*?)</title>", htmls[p], re.S).group(1)
        d = re.search(r'<meta name="description" content="(.*?)"', htmls[p], re.S).group(1)
        check("title <= 75 chars: " + p, len(t) <= 75, len(t))
        check("description <= 165 chars: " + p, len(d) <= 165, len(d))

    srcs = re.findall(r'<(?:script|link|img)[^>]+(?:src|href)="([^"]+)"', idx)
    ext = [s for s in srcs if s.startswith("http") and "nutrilabelorbit.runlocaltools.com/" not in s]
    check("only external script on index is the GA4 tag", ext == ["https://www.googletagmanager.com/gtag/js?id=" + GA_ID], ext)

    check("index: Pro live (Gumroad $19 + license modal)",
          "https://2chil.gumroad.com/l/nutrilabelorbit-pro" in idx and "$19" in idx and 'id="proModal"' in idx
          and 'id="proActivateBtn"' in idx and "Already bought? Activate license" in idx and "Planned — not on sale yet" not in idx)
    for i in ["lib-name", "lib-save", "lib-zip", "lib-list", "lib-count", "pro-bilingual", "brand-footer",
              "brand-logo", "brand-logo-clear", "brand-logo-preview", "proModal", "proBuyBtn", "proActivateBtn",
              "proState", "proStateText", "licenseKeyInput", "btnActivate", "btnDeactivate", "proModalBuy", "btnProClose"]:
        check("index has #" + i, ('id="' + i + '"') in idx)

    # --- GA4 + Consent Mode v2 + consent banner on every HTML page ---
    for p in PAGES:
        h = htmls[p]
        ok = (GA_ID in h and "gtag('consent', 'default'" in h and "analytics_storage: 'denied'" in h
              and "nutrilabelorbit_consent" in h and ('src="https://www.googletagmanager.com/gtag/js?id=' + GA_ID + '"') in h
              and 'src="assets/consent.js"' in h and 'href="https://runlocaltools.com/"' in h)
        check(p + ": GA4 + Consent Mode v2 denied default + consent.js", ok)
    priv = htmls["privacy.html"]
    check("privacy #cookies explains GA4 + Consent Mode v2 + consent storage",
          'id="cookies"' in priv and "Consent Mode v2" in priv and GA_ID in priv and "nutrilabelorbit_consent" in priv)
    consent_js = http_get(base + "/assets/consent.js")[1].decode("utf-8", "ignore")
    check("consent.js: nutrilabelorbit_consent, data-consent-choice, Cookie settings, data-cookie-settings",
          all(k in consent_js for k in ["nutrilabelorbit_consent", "data-consent-choice", "Cookie settings", "data-cookie-settings"]))

    # --- pSEO long-tail pages ---
    for p in PSEO:
        h = htmls[p]
        check("pSEO canonical " + p, ('<link rel="canonical" href="' + CANONICAL + p + '"') in h)
        check("pSEO og:url " + p, ('<meta property="og:url" content="' + CANONICAL + p + '"') in h)
        check("pSEO twitter card " + p, 'name="twitter:card" content="summary_large_image"' in h)
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)
        try:
            ld = json.loads(blocks[0])
            graph = ld.get("@graph", [])
            by_type = {g.get("@type"): g for g in graph}
            ok = "WebPage" in by_type and "BreadcrumbList" in by_type and "FAQPage" in by_type and "SoftwareApplication" in by_type
            ok = ok and len(by_type["FAQPage"]["mainEntity"]) >= 5
            ok = ok and by_type["BreadcrumbList"]["itemListElement"][-1]["item"] == CANONICAL + p
            check("pSEO JSON-LD FAQPage+BreadcrumbList+WebPage+SoftwareApplication " + p, ok, list(by_type.keys()))
        except Exception as e:
            check("pSEO JSON-LD parse " + p, False, str(e))
        check("pSEO main tool CTA " + p, 'href="/#tool"' in h)
        t = re.search(r"<title>(.*?)</title>", h, re.S).group(1)
        d = re.search(r'<meta name="description" content="(.*?)"', h, re.S).group(1)
        check("pSEO title <= 75: " + p, len(t) <= 75, len(t))
        check("pSEO description <= 165: " + p, len(d) <= 165, len(d))
    check("hero disclaimer exact", DISCLAIMER in norm(idx))
    for i in ["label-preview", "basis-body", "ing-rows", "recipe-summary-body", "ingredient-text", "contains-text",
              "dl-pdf", "dl-svg", "dl-png", "print-label", "save-json", "json-file", "autosave"]:
        check("index has #" + i, ('id="' + i + '"') in idx)
    check("three layout radios", all(('id="layout-' + x + '"') in idx for x in ["vertical", "tabular", "linear"]))
    check("nine allergen checkboxes", all(('id="all-' + x + '"') in idx for x in
          ["milk", "eggs", "fish", "shellfish", "treenuts", "peanuts", "wheat", "soy", "sesame"]))


async def dl(page, selector, timeout=60000):
    async with page.expect_download(timeout=timeout) as info:
        await page.click(selector)
    return await info.value


def pdf_pages(path):
    doc = fitz.open(str(path))
    return doc, [p.get_text() for p in doc]


FDA_JS = r"""
() => {
  const F = window.FdaRules; const out = [];
  const eq = (n, g, w) => out.push([n, JSON.stringify(g) === JSON.stringify(w), g, w]);
  // calories: <5 -> 0; <=50 -> 5; >50 -> 10
  eq('cal 4', F.round.calories(4.9), 0); eq('cal 5', F.round.calories(5), 5);
  eq('cal 48', F.round.calories(48), 50); eq('cal 50', F.round.calories(50), 50);
  eq('cal 51', F.round.calories(51), 50); eq('cal 55', F.round.calories(55), 60);
  eq('cal 144', F.round.calories(144), 140); eq('cal 145', F.round.calories(145), 150);
  // fat: <0.5 -> 0; <5 -> 0.5; >5 -> 1
  eq('fat 0.49', F.round.fat(0.49), 0); eq('fat 0.5', F.round.fat(0.5), 0.5);
  eq('fat 0.74', F.round.fat(0.74), 0.5); eq('fat 0.75', F.round.fat(0.75), 1);
  eq('fat 4.6', F.round.fat(4.6), 4.5); eq('fat 4.75', F.round.fat(4.75), 5);
  eq('fat 5.4', F.round.fat(5.4), 5); eq('fat 5.6', F.round.fat(5.6), 6);
  eq('fat 7.2', F.round.fat(7.2), 7);
  // cholesterol: nearest 5 mg; <2 -> 0
  eq('chol 1.9', F.round.chol(1.9), 0); eq('chol 2.6', F.round.chol(2.6), 5);
  eq('chol 7', F.round.chol(7), 5); eq('chol 8', F.round.chol(8), 10);
  eq('chol 18', F.round.chol(18), 20);
  // sodium: <5 -> 0; 5..140 -> 5; >140 -> 10
  eq('sodium 4.9', F.round.sodium(4.9), 0); eq('sodium 5', F.round.sodium(5), 5);
  eq('sodium 102', F.round.sodium(102), 100); eq('sodium 103', F.round.sodium(103), 105);
  eq('sodium 140', F.round.sodium(140), 140); eq('sodium 141', F.round.sodium(141), 140);
  eq('sodium 145', F.round.sodium(145), 150); eq('sodium 160', F.round.sodium(160), 160);
  // grams: <0.5 -> 0; nearest 1
  eq('grams 0.49', F.round.grams(0.49), 0); eq('grams 0.5', F.round.grams(0.5), 1);
  eq('grams 1.4', F.round.grams(1.4), 1); eq('grams 1.5', F.round.grams(1.5), 2);
  eq('grams 18.6', F.round.grams(18.6), 19);
  // vitamins
  eq('vitd 0.4', F.round.vitd(0.4), 0); eq('vitd 1.5', F.round.vitd(1.5), 2);
  eq('calcium 15', F.round.calcium(15), 20); eq('calcium 4', F.round.calcium(4), 0);
  eq('iron 0.8', F.round.iron(0.8), 0.8); eq('iron 0.97', F.round.iron(0.97), 1);
  eq('potassium 235', F.round.potassium(235), 235);
  // %DV
  eq('pct fat 7.2', F.pct.macro(7.2/78*100), 9); eq('pct sodium 105', F.pct.macro(105/2300*100), 5);
  eq('pct sat 3.4', F.pct.macro(3.4/20*100), 17); eq('pct carb 18.6', F.pct.macro(18.6/275*100), 7);
  eq('pct vit <2', F.pct.vitamin(1.28), 0); eq('pct vit 4.44', F.pct.vitamin(4.44), 4);
  eq('pct vit 5', F.pct.vitamin(5), 6); eq('pct vit 10', F.pct.vitamin(10), 10);
  eq('pct vit 13', F.pct.vitamin(13), 15); eq('pct vit 23', F.pct.vitamin(23), 25);
  eq('pct vit 52', F.pct.vitamin(52), 50); eq('pct vit 56', F.pct.vitamin(56), 60);
  // compute sample label
  const c = F.compute({ kcal:145, fat:7.2, sat:3.4, trans:0.2, chol:18, sodium:105, carb:18.6, fiber:1.2,
    sugars:10.4, added:8.5, protein:1.9, vitd:0.2, calcium:15, iron:0.8, potassium:60 });
  eq('row fat', c.nutrients.fat.rowText, 'Total Fat 7g');
  eq('row sat', c.nutrients.sat.rowText, 'Saturated Fat 3.5g');
  eq('row trans', c.nutrients.trans.rowText, 'Trans Fat 0g');
  eq('row added', c.nutrients.added.rowText, 'Includes 9g Added Sugars');
  eq('row vitd', c.nutrients.vitd.rowText, 'Vitamin D 0mcg');
  eq('dv kcal 150', c.nutrients.kcal.rounded, 150);
  eq('dv fat', c.nutrients.fat.pct, 9); eq('dv sat', c.nutrients.sat.pct, 17);
  eq('dv chol', c.nutrients.chol.pct, 6); eq('dv sodium', c.nutrients.sodium.pct, 5);
  eq('dv carb', c.nutrients.carb.pct, 7); eq('dv fiber', c.nutrients.fiber.pct, 4);
  eq('dv added', c.nutrients.added.pct, 17); eq('dv iron', c.nutrients.iron.pct, 4);
  eq('dv vitd 0', c.nutrients.vitd.pct, 0); eq('dv calcium 0', c.nutrients.calcium.pct, 0);
  eq('dv potassium 0', c.nutrients.potassium.pct, 0);
  eq('protein pct optional', c.nutrients.protein.pct, 4);
  eq('protein showPct false', c.nutrients.protein.showPct, false);
  eq('trans no dv', c.nutrients.trans.pct, null);
  eq('sugars no dv', c.nutrients.sugars.pct, null);
  eq('DV fat 78', F.DV.fat, 78); eq('DV added 50', F.DV.added, 50);
  eq('DV potassium 4700', F.DV.potassium, 4700); eq('DV vitd 20', F.DV.vitd, 20);
  return out;
}
"""


async def setn(page, sel, v):
    await page.fill(sel, str(v))


async def main():
    httpd, port = start_server()
    base = f"http://127.0.0.1:{port}"
    static_checks(base)

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--disable-dev-shm-usage"])
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
        page = await ctx.new_page()
        errs = []
        reqs = []

        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(str(e)))

        async def on_route(route):
            req = route.request
            reqs.append({"url": req.url, "method": req.method, "post": req.post_data})
            await route.continue_()

        await ctx.route("**/*", on_route)
        ga_reqs = []
        await stub_ga(ctx, ga_reqs)
        await page.goto(base + "/index.html", wait_until="networkidle")

        # ---------- GA4 + Consent Mode v2 + banner ----------
        dl0 = await page.evaluate("window.dataLayer.map(a => [a[0], a[1], a[2] || {}])")
        check("dataLayer[0] is consent default", bool(dl0) and dl0[0][0] == "consent" and dl0[0][1] == "default", str(dl0[:1])[:120])
        check("consent default denies ad + analytics signals (Consent Mode v2)",
              dl0 and all(dl0[0][2].get(k) == "denied" for k in ("ad_storage", "ad_user_data", "ad_personalization", "analytics_storage")),
              str(dl0[0][2]) if dl0 else "")
        check("gtag config uses " + GA_ID, any(r[0] == "config" and r[1] == GA_ID for r in dl0), str([r for r in dl0 if r[0] == "config"])[:120])
        check("cookie consent banner shown on first visit", await page.is_visible("#cookie-banner") is True)
        await page.screenshot(path=str(SHOTS / "e2e-consent-banner.png"))
        await choose_consent(page, "denied")
        check("cookie banner Decline stores nutrilabelorbit_consent=denied", await page.evaluate("localStorage.getItem('nutrilabelorbit_consent')") == "denied")
        check("cookie banner hidden after Decline", await page.evaluate("document.getElementById('cookie-banner').hidden") is True)
        check("footer Cookie settings button injected", await page.evaluate("!!document.querySelector('.site-footer [data-cookie-settings]')") is True)

        # ---------- initial state ----------
        check("no console/page errors on load", len(errs) == 0, errs[:3])
        pv0 = norm(await page.inner_text("#label-preview"))
        check("initial preview has Nutrition Facts", "Nutrition Facts" in pv0)
        check("initial preview has serving line", "Serving size" in pv0 and "1 serving per container" in pv0)
        check("disclaimer in preview artwork", squash(DISCLAIMER) in squash(pv0))
        dims0 = await page.inner_text("#label-dims")
        check("label dims text", "Label 240 ×" in dims0 and "no watermark" in dims0, dims0)

        # ---------- FDA rules unit checks (window.FdaRules) ----------
        res = await page.evaluate(FDA_JS)
        fails = [r for r in res if not r[1]]
        check(f"FdaRules unit checks {len(res) - len(fails)}/{len(res)}", len(fails) == 0, fails[:4])

        # ---------- sample label ----------
        await page.click("#btn-sample-label")
        await page.wait_for_timeout(250)
        pv = norm(await page.inner_text("#label-preview"))
        for frag in ["Nutrition Facts", "12 servings per container", "Serving size 1 cookie (30g)", "Amount per serving",
                     "Calories", "150", "Total Fat 7g", "9%", "Saturated Fat 3.5g", "17%", "Trans Fat 0g",
                     "Cholesterol 20mg", "6%", "Sodium 105mg", "5%", "Total Carbohydrate 19g", "7%",
                     "Dietary Fiber 1g", "4%", "Total Sugars 10g", "Includes 9g Added Sugars", "17%",
                     "Protein 2g", "Vitamin D 0mcg 0%", "Calcium 20mg 0%", "Iron 0.8mg 4%", "Potassium 60mg 0%",
                     "The % Daily Value tells you how much a nutrient in a serving of food contributes to a daily diet. 2,000 calories a day is used for general nutrition advice.",
                     "Calories per gram: Fat 9 • Carbohydrate 4 • Protein 4"]:
            check("vertical preview: " + frag, frag in pv)
        check("vertical preview: protein has no %DV", "Protein 2g 4%" not in pv)
        basis = norm(await page.inner_text("#basis-body"))
        nrows = await page.eval_on_selector("#basis-body", "el => el.querySelectorAll('tr').length")
        check("basis table 15 rows", nrows == 15, nrows)
        for frag in ["145 kcal", "150 kcal", "21 CFR 101.9(c)(1)", "7.2 g", "21 CFR 101.9(c)(2)", "17%",
                     "21 CFR 101.9(c)(4)", "5-140 mg", "21 CFR 101.9(c)(8)(iii)", "optional"]:
            check("basis table: " + frag, frag in basis)
        await page.screenshot(path=str(SHOTS / "e2e-label-desktop.png"), full_page=False)

        # ---------- rounding edge cases through the UI ----------
        await setn(page, "#n-sodium", "145")
        await page.wait_for_timeout(120)
        basis = norm(await page.inner_text("#basis-body"))
        check("UI sodium 145 -> declared 150 mg", "150 mg" in basis)
        await setn(page, "#n-sodium", "141")
        await page.wait_for_timeout(120)
        basis = norm(await page.inner_text("#basis-body"))
        check("UI sodium 141 -> declared 140 mg", "140 mg" in basis)
        await setn(page, "#n-sodium", "4.9")
        await page.wait_for_timeout(120)
        basis = norm(await page.inner_text("#basis-body"))
        check("UI sodium 4.9 -> declared 0 mg", "0 mg" in basis)
        await setn(page, "#n-fat", "4.75")
        await page.wait_for_timeout(120)
        pv = norm(await page.inner_text("#label-preview"))
        check("UI fat 4.75 -> Total Fat 5g", "Total Fat 5g" in pv, pv[:200])
        await setn(page, "#n-fat", "5.6")
        await page.wait_for_timeout(120)
        pv = norm(await page.inner_text("#label-preview"))
        check("UI fat 5.6 -> Total Fat 6g", "Total Fat 6g" in pv)
        await setn(page, "#n-kcal", "48")
        await page.wait_for_timeout(120)
        pv = norm(await page.inner_text("#label-preview"))
        check("UI calories 48 -> 50", "Calories 50 " in pv or "Calories 50" in pv)
        await setn(page, "#n-kcal", "55")
        await page.wait_for_timeout(120)
        pv = norm(await page.inner_text("#label-preview"))
        check("UI calories 55 -> 60", "Calories 60" in pv)
        await setn(page, "#n-kcal", "4")
        await page.wait_for_timeout(120)
        pv = norm(await page.inner_text("#label-preview"))
        check("UI calories 4 -> 0", "Calories 0" in pv)
        await setn(page, "#n-vitd", "1")
        await page.wait_for_timeout(120)
        pv = norm(await page.inner_text("#label-preview"))
        check("UI vitamin D 1 mcg -> 1mcg 6%", "Vitamin D 1mcg 6%" in pv, pv[-200:])
        await setn(page, "#n-calcium", "1300")
        await setn(page, "#n-iron", "18")
        await setn(page, "#n-potassium", "4700")
        await page.wait_for_timeout(150)
        pv = norm(await page.inner_text("#label-preview"))
        check("UI calcium 1300 -> 100%", "Calcium 1300mg 100%" in pv)
        check("UI iron 18 -> 18mg 100%", "Iron 18mg 100%" in pv)
        check("UI potassium 4700 -> 4700mg 100%", "Potassium 4700mg 100%" in pv)
        # restore sample
        await page.click("#btn-sample-label")
        await page.wait_for_timeout(200)

        # ---------- layout switching ----------
        await page.click("label[for='layout-tabular']")
        await page.wait_for_timeout(200)
        pv = norm(await page.inner_text("#label-preview"))
        check("tabular preview: header", "% Daily Value*" in pv and "Amount per serving" in pv)
        check("tabular preview: rows", "Calories 150" in pv and "Total Fat 7g" in pv and "Includes 9g Added Sugars" in pv)
        vb = await page.eval_on_selector("#label-preview svg", "el => el.getAttribute('viewBox')")
        check("tabular viewBox width 460", vb.startswith("0 0 460 "), vb)
        await page.screenshot(path=str(SHOTS / "e2e-label-tabular.png"), full_page=False)

        await page.click("label[for='layout-linear']")
        await page.wait_for_timeout(200)
        pv = norm(await page.inner_text("#label-preview"))
        check("linear preview: serving + calories", "Serving size 1 cookie (30g)" in pv and "Servings per container 12" in pv and "Calories 150" in pv)
        check("linear preview: %DV in parentheses", "Total Fat 7g (9% DV)" in pv and "Sodium 105mg (5% DV)" in pv)
        check("linear preview: no optional protein %DV", "optional" not in pv)
        vb = await page.eval_on_selector("#label-preview svg", "el => el.getAttribute('viewBox')")
        check("linear viewBox width 440", vb.startswith("0 0 440 "), vb)
        await page.screenshot(path=str(SHOTS / "e2e-label-linear.png"), full_page=False)

        await page.click("label[for='layout-vertical']")
        await page.wait_for_timeout(200)

        # ---------- PDF (vertical) ----------
        d = await dl(page, "#dl-pdf")
        pvpdf = OUT / "local-label-vertical.pdf"
        await d.save_as(str(pvpdf))
        doc, texts = pdf_pages(pvpdf)
        t0 = norm(texts[0])
        check("vertical PDF: 1 page", doc.page_count == 1, doc.page_count)
        check("vertical PDF: Letter 612x792", abs(doc[0].rect.width - 612) < 1 and abs(doc[0].rect.height - 792) < 1, doc[0].rect)
        check("vertical PDF: no raster images", len(doc[0].get_images()) == 0, len(doc[0].get_images()))
        for frag in ["Nutrition Facts", "12 servings per container", "Serving size 1 cookie (30g)", "Amount per serving",
                     "Calories", "150", "Total Fat 7g", "9%", "Saturated Fat 3.5g", "17%", "Trans Fat 0g",
                     "Cholesterol 20mg", "Sodium 105mg", "Total Carbohydrate 19g", "Dietary Fiber 1g", "Total Sugars 10g",
                     "Includes 9g Added Sugars", "Protein 2g", "Vitamin D 0mcg 0%", "Calcium 20mg 0%", "Iron 0.8mg 4%",
                     "Potassium 60mg 0%", "Page 1 of 1", "NutriLabelOrbit"]:
            check("vertical PDF text: " + frag, frag in t0)
        check("vertical PDF: disclaimer (squashed)", squash(DISCLAIMER) in squash(t0))
        ev1 = await page.evaluate("window.dataLayer.filter(a => a[0] === 'event').map(a => ({name: a[1], params: a[2] || {}}))")
        check("GA4 pdf_export event fired on download", any(e["name"] == "pdf_export" for e in ev1), str(ev1)[:200])
        doc.close()

        # ---------- PDF (tabular) ----------
        await page.click("label[for='layout-tabular']")
        await page.wait_for_timeout(150)
        d = await dl(page, "#dl-pdf")
        tpdf = OUT / "local-label-tabular.pdf"
        await d.save_as(str(tpdf))
        doc, texts = pdf_pages(tpdf)
        tt = norm(texts[0])
        check("tabular PDF: 1 page", doc.page_count == 1)
        check("tabular PDF: header + rows", "% Daily Value*" in tt and "Calories 150" in tt and "Total Fat 7g" in tt)
        check("tabular PDF: disclaimer", squash(DISCLAIMER) in squash(tt))
        check("tabular PDF: no images", len(doc[0].get_images()) == 0)
        doc.close()

        # ---------- PDF (linear) ----------
        await page.click("label[for='layout-linear']")
        await page.wait_for_timeout(150)
        d = await dl(page, "#dl-pdf")
        lpdf = OUT / "local-label-linear.pdf"
        await d.save_as(str(lpdf))
        doc, texts = pdf_pages(lpdf)
        tl = norm(texts[0])
        check("linear PDF: 1 page", doc.page_count == 1)
        check("linear PDF: body string", "Serving size 1 cookie (30g)" in tl and "Total Fat 7g (9% DV)" in tl and "Calories 150" in tl)
        check("linear PDF: disclaimer", squash(DISCLAIMER) in squash(tl))
        doc.close()

        # ---------- SVG / PNG / print ----------
        await page.click("label[for='layout-vertical']")
        await page.wait_for_timeout(150)
        d = await dl(page, "#dl-svg")
        svgp = OUT / "local-label.svg"
        await d.save_as(str(svgp))
        svg = svgp.read_text(encoding="utf-8")
        check("SVG: starts with svg root", svg.startswith("<svg xmlns=\"http://www.w3.org/2000/svg\""))
        check("SVG: viewBox 240", 'viewBox="0 0 240 ' in svg)
        check("SVG: nutrition facts text", ">Nutrition Facts</text>" in svg and ">Total Fat 7g</text>" in svg)
        check("SVG: no raster image elements", "<image" not in svg)
        check("SVG: disclaimer inside artwork", "Not regulatory/FDA compliance certification" in svg.replace("&amp;", "&"))
        check("SVG: no watermark text", "watermark" not in svg.lower())

        d = await dl(page, "#dl-png")
        pngp = OUT / "local-label.png"
        await d.save_as(str(pngp))
        pdata = pngp.read_bytes()
        sz = png_size(pdata)
        check("PNG: valid signature", sz is not None, pdata[:8])
        check("PNG: hi-res width >= 1200", sz is not None and sz[0] >= 1200 and sz[1] >= 1200, sz)

        await page.click("#print-label")
        await page.wait_for_timeout(400)
        check("print click causes no errors", len(errs) == 0, errs[:3])

        # ---------- recipe calculator ----------
        await page.click('.tab[data-tab="recipe"]')
        await page.wait_for_timeout(200)
        check("recipe tab visible", await page.is_visible("#panel-recipe"))
        await page.click("#btn-sample-recipe")
        await page.wait_for_timeout(300)
        rows = await page.eval_on_selector("#ing-rows", "el => el.querySelectorAll('.ing-row').length")
        check("sample recipe 10 ingredient rows", rows == 10, rows)
        check("stat raw weight 725 g", norm(await page.inner_text("#stat-raw-weight")) == "725 g", await page.inner_text("#stat-raw-weight"))
        check("stat loss 8 %", norm(await page.inner_text("#stat-loss")) == "8 %")
        check("stat final weight 667 g", norm(await page.inner_text("#stat-final-weight")) == "667 g", await page.inner_text("#stat-final-weight"))
        check("stat servings per batch 18.53", norm(await page.inner_text("#stat-servings-batch")) == "18.53", await page.inner_text("#stat-servings-batch"))
        check("stat per serving 36 g", norm(await page.inner_text("#stat-per-serving-weight")) == "36 g")

        ing_txt = norm(await page.inner_text("#ingredient-text"))
        check("ingredient statement prefix", ing_txt.startswith("Ingredients: All-purpose flour, enriched, Brown sugar, packed, Butter, unsalted,"), ing_txt[:120])
        order = ["All-purpose flour, enriched", "Brown sugar, packed", "Butter, unsalted", "Semi-sweet chocolate chips",
                 "Rolled oats, old-fashioned", "Sugar, granulated", "Egg, whole, raw", "Vanilla extract", "Baking soda", "Salt, table"]
        pos = [ing_txt.find(x) for x in order]
        check("ingredient statement descending order", all(x >= 0 for x in pos) and pos == sorted(pos), pos)
        cont = norm(await page.inner_text("#contains-text"))
        check("Contains: Milk, Eggs, Wheat, Soybeans", cont == "Contains: Milk, Eggs, Wheat, Soybeans", cont)
        for cb_id, want in [("all-milk", True), ("all-eggs", True), ("all-wheat", True), ("all-soy", True),
                             ("all-fish", False), ("all-peanuts", False), ("all-sesame", False), ("all-shellfish", False), ("all-treenuts", False)]:
            got = await page.is_checked("#" + cb_id)
            check("allergen checkbox " + cb_id + " = " + str(want), got == want, got)

        rs = norm(await page.inner_text("#recipe-summary-body"))
        for frag in ["170 kcal", "Total Fat", "7 g", "21%", "Cholesterol", "25 mg", "8%", "Sodium", "95 mg", "4%",
                     "Total Carbohydrate", "24 g", "9%", "Dietary Fiber", "4%", "Added Sugars", "12 g", "24%",
                     "Protein", "5%", "Vitamin D", "Calcium", "20 mg", "Iron", "1 mg", "6%", "Potassium", "69 mg"]:
            check("recipe summary: " + frag, frag in rs)
        await page.screenshot(path=str(SHOTS / "e2e-recipe-desktop.png"), full_page=False)

        # --- edit: moisture loss 20%, add ingredient from DB, pick, remove ---
        await setn(page, "#recipe-loss", "20")
        await page.wait_for_timeout(150)
        check("loss 20% -> final 580 g", norm(await page.inner_text("#stat-final-weight")) == "580 g", await page.inner_text("#stat-final-weight"))
        check("loss 20% -> servings 16.11", norm(await page.inner_text("#stat-servings-batch")) == "16.11", await page.inner_text("#stat-servings-batch"))
        await setn(page, "#recipe-loss", "8")
        await page.wait_for_timeout(150)

        await page.click("#btn-add-ingredient")
        await page.wait_for_timeout(200)
        rows = await page.eval_on_selector("#ing-rows", "el => el.querySelectorAll('.ing-row').length")
        check("add ingredient -> 11 rows", rows == 11, rows)
        await page.select_option('select[data-idx="10"][data-action="pick-db"]', "honey")
        await page.wait_for_timeout(200)
        name10 = await page.input_value('input[data-idx="10"][data-field="name"]')
        k10 = await page.input_value('input[data-idx="10"][data-pk="kcal"]')
        check("pick DB honey fills name + kcal 304", name10 == "Honey" and k10 == "304", (name10, k10))
        await setn(page, 'input[data-idx="10"][data-field="grams"]', "50")
        await page.wait_for_timeout(200)
        check("raw weight 775 g after adding honey 50 g", norm(await page.inner_text("#stat-raw-weight")) == "775 g", await page.inner_text("#stat-raw-weight"))
        ing_txt2 = norm(await page.inner_text("#ingredient-text"))
        check("honey enters ingredient statement sorted by weight", "Honey" in ing_txt2 and ing_txt2.find("Egg, whole, raw") < ing_txt2.find("Honey") < ing_txt2.find("Vanilla extract"), ing_txt2[:160])
        # allergen manual toggle
        await page.check("#all-sesame")
        await page.wait_for_timeout(150)
        cont2 = norm(await page.inner_text("#contains-text"))
        check("checking sesame adds Sesame to Contains", cont2.endswith("Sesame") and "Sesame" in cont2, cont2)
        await page.uncheck("#all-sesame")
        await page.wait_for_timeout(100)
        # remove row
        await page.click('button[data-idx="10"][data-action="remove-row"]')
        await page.wait_for_timeout(200)
        rows = await page.eval_on_selector("#ing-rows", "el => el.querySelectorAll('.ing-row').length")
        check("remove ingredient -> 10 rows", rows == 10, rows)
        check("raw weight back to 725 g", norm(await page.inner_text("#stat-raw-weight")) == "725 g")

        # --- Use for label ---
        await page.click("#btn-use-for-label")
        await page.wait_for_timeout(300)
        check("Use for label switches to label tab", await page.is_visible("#panel-label"))
        kcal_val = float(await page.input_value("#n-kcal"))
        check("label kcal filled ~165.96", abs(kcal_val - 165.96) < 0.1, kcal_val)
        fat_val = float(await page.input_value("#n-fat"))
        check("label fat filled ~7.21", abs(fat_val - 7.21) < 0.05, fat_val)
        check("label servings per container 18.5", (await page.input_value("#lbl-servings")) == "18.5", await page.input_value("#lbl-servings"))
        check("label serving size 36 g", (await page.input_value("#lbl-serving-size")) == "36" and (await page.input_value("#lbl-serving-unit")) == "g")
        check("label household measure 1 cookie", (await page.input_value("#lbl-serving-household")) == "1 cookie")
        pv = norm(await page.inner_text("#label-preview"))
        check("label preview after use: 18.5 servings / serving size 36g", "18.5 servings per container" in pv and "Serving size 1 cookie (36g)" in pv, pv[:200])
        for frag in ["Calories", "170", "Total Fat 7g", "9%", "Saturated Fat 4g", "21%", "Cholesterol 25mg", "8%",
                     "Sodium 95mg", "4%", "Total Carbohydrate 24g", "9%", "Dietary Fiber 1g", "4%",
                     "Total Sugars 12g", "Includes 12g Added Sugars", "24%", "Protein 2g",
                     "Vitamin D 0mcg 0%", "Calcium 20mg 0%", "Iron 1mg 6%", "Potassium 69mg 0%"]:
            check("label after recipe: " + frag, frag in pv)

        # ---------- JSON save / restore ----------
        await page.click("#btn-sample-label")
        await page.wait_for_timeout(200)
        await setn(page, "#label-product", "Backup Test Cookie")
        await page.wait_for_timeout(150)
        d = await dl(page, "#save-json")
        jp = OUT / "local-backup.json"
        await d.save_as(str(jp))
        jdata = json.loads(jp.read_text(encoding="utf-8"))
        check("JSON backup app/version/disclaimer",
              jdata.get("app") == "NutriLabelOrbit" and jdata.get("version") == 1 and DISCLAIMER in jdata.get("disclaimer", ""))
        check("JSON backup label product", jdata["state"]["label"]["product"] == "Backup Test Cookie", jdata["state"]["label"]["product"])
        check("JSON backup label nutrients", str(jdata["state"]["label"]["nutrients"]["fat"]) == "7.2")
        check("JSON backup recipe ingredients 10", len(jdata["state"]["recipe"]["ingredients"]) == 10, len(jdata["state"]["recipe"]["ingredients"]))
        check("JSON backup recipe allergens", jdata["state"]["recipe"]["allergens"].get("wheat") is True and jdata["state"]["recipe"]["allergens"].get("sesame") is False)

        await setn(page, "#label-product", "CHANGED")
        await setn(page, "#n-fat", "99")
        await page.wait_for_timeout(150)
        await page.set_input_files("#json-file", str(jp))
        await page.wait_for_timeout(400)
        check("JSON restore product", (await page.input_value("#label-product")) == "Backup Test Cookie")
        check("JSON restore fat", (await page.input_value("#n-fat")) == "7.2", await page.input_value("#n-fat"))
        check("JSON restore preview", "Total Fat 7g" in norm(await page.inner_text("#label-preview")))
        await page.click('.tab[data-tab="recipe"]')
        await page.wait_for_timeout(200)
        rows = await page.eval_on_selector("#ing-rows", "el => el.querySelectorAll('.ing-row').length")
        check("JSON restore recipe rows 10", rows == 10, rows)
        check("JSON restore contains", "Milk" in (await page.inner_text("#contains-text")))
        await page.click('.tab[data-tab="label"]')
        await page.wait_for_timeout(150)

        bad = OUT / "local-bad.json"
        bad.write_text("{not valid json", encoding="utf-8")
        await page.set_input_files("#json-file", str(bad))
        await page.wait_for_timeout(300)
        check("invalid JSON error toast", "Could not load" in (await page.inner_text("#toast")), await page.inner_text("#toast"))

        # ---------- autosave + clear ----------
        await setn(page, "#label-product", "Autosave Cookie")
        await page.wait_for_timeout(450)
        await page.reload(wait_until="networkidle")
        check("autosave restores product after reload", (await page.input_value("#label-product")) == "Autosave Cookie", await page.input_value("#label-product"))
        ls = await page.evaluate("() => localStorage.getItem('nutrilabelorbit_draft_v1')")
        check("localStorage key exists with state", ls and "Autosave Cookie" in ls)
        await page.click('.tab[data-tab="recipe"]')
        await page.wait_for_timeout(150)
        check("autosave restores recipe rows after reload", await page.eval_on_selector("#ing-rows", "el => el.querySelectorAll('.ing-row').length") == 10)
        await page.click('.tab[data-tab="label"]')
        await page.wait_for_timeout(150)
        await page.click("#btn-clear-label")
        await page.wait_for_timeout(300)
        check("Clear empties label nutrient", (await page.input_value("#n-kcal")) == "")
        check("Clear empties product", (await page.input_value("#label-product")) == "")

        # ---------- rules tab ----------
        await page.click('.tab[data-tab="rules"]')
        await page.wait_for_timeout(150)
        rt = norm(await page.inner_text("#panel-rules"))
        for frag in ["21 CFR 101.9(c)(1)", "21 CFR 101.9(c)(2)(ii)", "21 CFR 101.9(c)(4)", "21 CFR 101.9(c)(8)(iii)",
                     "21 CFR 101.9(c)(9)", "2,300 mg", "4,700 mg", "101.9(d)(7)(ii)", "101.9(d)(9)"]:
            check("rules tab: " + frag, frag in rt)
        await page.screenshot(path=str(SHOTS / "e2e-rules.png"), full_page=False)
        await page.click('.tab[data-tab="label"]')
        await page.wait_for_timeout(150)

        # ---------- network audit ----------
        bad_reqs = []
        for r in reqs:
            u = r["url"]
            if not (u.startswith("http://127.0.0.1:") or u.startswith("data:") or u.startswith("blob:")):
                bad_reqs.append(u)
            if r["method"] not in ("GET", "POST"):
                bad_reqs.append(r["method"] + " " + u)
            if r["method"] == "POST":
                bad_reqs.append("post " + u)
            if r["post"]:
                bad_reqs.append("body " + u)
        check("network: only 127.0.0.1 GET, no bodies", len(bad_reqs) == 0, bad_reqs[:5])
        check("GA4 tag requested from googletagmanager (stubbed)",
              any(u == ("https://www.googletagmanager.com/gtag/js?id=" + GA_ID) for u in ga_reqs), str(sorted(set(ga_reqs))[:4]))
        check("no ad hosts requested", not any(("doubleclick" in u or "googleads" in u) for u in ga_reqs), str(ga_reqs[:4]))
        cookies = await ctx.cookies()
        check("no cookies set", len(cookies) == 0, cookies)
        dl_after = await page.evaluate("window.dataLayer.map(a => [a[0], a[1]])")
        check("GA4 dataLayer re-initialized after reload with consent default",
              bool(dl_after) and dl_after[0][0] == "consent" and dl_after[0][1] == "default", str(dl_after[:2]))
        check("zero console/page errors across flow", len(errs) == 0, errs[:5])
        await ctx.close()

        # ---------- mobile 390x844 ----------
        mctx = await browser.new_context(viewport={"width": 390, "height": 844}, accept_downloads=True)
        await stub_ga(mctx)
        mp = await mctx.new_page()
        merrs = []
        mp.on("console", lambda m: merrs.append(m.text) if m.type == "error" else None)
        mp.on("pageerror", lambda e: merrs.append(str(e)))
        await mp.goto(base + "/index.html", wait_until="networkidle")
        check("mobile: cookie banner visible on first visit", await mp.is_visible("#cookie-banner") is True)
        await choose_consent(mp, "denied")
        await mp.click("#btn-sample-label")
        await mp.wait_for_timeout(300)
        over1 = await mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check("mobile label: no horizontal overflow", over1 <= 1, over1)
        await mp.screenshot(path=str(SHOTS / "e2e-mobile-label.png"), full_page=False)
        d = await dl(mp, "#dl-pdf")
        mn = OUT / "local-mobile-label.pdf"
        await d.save_as(str(mn))
        mdoc, mtexts = pdf_pages(mn)
        check("mobile: label PDF valid", mdoc.page_count == 1 and "Nutrition Facts" in mtexts[0])
        mdoc.close()

        await mp.click('.tab[data-tab="recipe"]')
        await mp.wait_for_timeout(250)
        over2 = await mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check("mobile recipe: no horizontal overflow", over2 <= 1, over2)
        await mp.click("#btn-sample-recipe")
        await mp.wait_for_timeout(300)
        over2b = await mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check("mobile recipe after sample: no horizontal overflow", over2b <= 1, over2b)
        await mp.screenshot(path=str(SHOTS / "e2e-mobile-recipe.png"), full_page=False)

        await mp.click('.tab[data-tab="rules"]')
        await mp.wait_for_timeout(200)
        over3 = await mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check("mobile rules: no horizontal overflow", over3 <= 1, over3)
        await mp.screenshot(path=str(SHOTS / "e2e-mobile-rules.png"), full_page=False)
        check("mobile: zero errors", len(merrs) == 0, merrs[:3])
        await mctx.close()
        await browser.close()

    httpd.shutdown()

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n===== LOCAL E2E: {passed}/{total} passed =====")
    for n, ok, e in results:
        if not ok:
            print("FAILED:", n, "::", e)
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    asyncio.run(main())
