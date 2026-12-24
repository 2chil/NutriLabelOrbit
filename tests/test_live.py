#!/usr/bin/env python3
"""NutriLabelOrbit live end-to-end test against https://nutrilabelorbit.runlocaltools.com/ .

Verifies the deployed GitHub Pages site:
  * 2chil.github.io/NutriLabelOrbit/ -> 301 -> https://nutrilabelorbit.runlocaltools.com/
  * all static pages/assets 200, canonical + JSON-LD + sitemap + robots live
  * sample label rounding & %DV in the preview (150 kcal, Total Fat 7g 9%, Includes 9g Added Sugars 17% ...)
  * vertical / tabular / linear switching
  * download the vertical PDF and re-parse its text (disclaimer included); SVG + PNG
  * recipe sample -> 725 g raw, 8% loss, 667 g final, 36 g serving -> 18.53 -> Use for label
  * JSON backup / restore round trip
  * mobile 390x844 no overflow + label PDF download
  * network audit: only runlocaltools.com GETs, zero console/page errors, no cookies

Run:
    FONTCONFIG_FILE=/workspace/work/ocr-tool/tests_dev/fonts.conf \
    LD_LIBRARY_PATH=/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu \
    python3 tests/test_live.py
"""
import asyncio
import json
import pathlib
import re
import sys
import urllib.request
import warnings
import xml.etree.ElementTree as ET

warnings.filterwarnings("ignore")
import fitz  # PyMuPDF
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT.parent / "screenshots"
OUT = ROOT.parent / "test-output"
SHOTS.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

BASE = "https://nutrilabelorbit.runlocaltools.com/"
GA_ID = "G-BL2QETL5KJ"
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


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url, follow=True):
    if follow:
        try:
            with urllib.request.urlopen(url, timeout=25) as r:
                return r.status, r.read(), r.geturl()
        except Exception as e:
            return 0, b"", str(e)
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(url, timeout=25) as r:
            return r.status, r.read(), r.headers.get("Location", "")
    except urllib.error.HTTPError as e:
        return e.code, b"", e.headers.get("Location", "")
    except Exception as e:
        return 0, b"", str(e)


async def dl(page, selector, timeout=60000):
    async with page.expect_download(timeout=timeout) as info:
        await page.click(selector)
    return await info.value


async def stub_ga(context, ga_reqs=None):
    async def handler(route):
        if ga_reqs is not None:
            ga_reqs.append(route.request.url)
        if "googletagmanager.com" in route.request.url:
            await route.fulfill(status=200, content_type="application/javascript", body="/* GA stub for live tests */")
        else:
            await route.fulfill(status=204, content_type="text/plain", body="")
    await context.route("https://www.googletagmanager.com/**", handler)
    await context.route("https://*.google-analytics.com/**", handler)
    await context.route("https://*.analytics.google.com/**", handler)


async def choose_consent(page, value):
    await page.wait_for_selector("#cookie-banner.is-open", timeout=10000)
    await page.click(f'#cookie-banner [data-consent-choice="{value}"]')
    await page.wait_for_timeout(300)


async def main():
    st, _, loc = fetch("https://2chil.github.io/NutriLabelOrbit/", follow=False)
    check("2chil.github.io/NutriLabelOrbit/ -> 301", st == 301, st)
    hops = 1 if (st == 301 and loc) else 0
    while st == 301 and loc and loc.rstrip("/") != BASE.rstrip("/") and hops < 4:
        st, _, loc = fetch(loc, follow=False)
        hops += 1
        print("info: redirect hop", hops, st, loc)
    check("legacy URL chain ends at https subdomain", hops >= 1 and loc.rstrip("/") == BASE.rstrip("/"), (hops, st, loc))
    check("redirect target is https://nutrilabelorbit.runlocaltools.com/", loc.rstrip("/") == BASE.rstrip("/"), loc)

    for path in ["", "about.html", "faq.html", "privacy.html", "robots.txt", "sitemap.xml",
                 "assets/style.css", "assets/app.js", "assets/fda.js", "assets/foods.js",
                 "assets/vendor/pdf-lib.min.js", "assets/og-image.png", "assets/favicon.svg", "404.html",
                 "assets/consent.js", "assets/pro.js",
                 "fda-nutrition-facts-label-generator.html", "recipe-nutrition-calculator.html",
                 "free-nutrition-label-maker.html", "tabular-linear-nutrition-label.html", "recipal-alternative.html"]:
        st, body, _ = fetch(BASE + path)
        check("live 200: /" + path, st == 200 and len(body) > 0, st)

    st, idx, _ = fetch(BASE)
    idx = idx.decode("utf-8", "ignore")
    check("live canonical", '<link rel="canonical" href="https://nutrilabelorbit.runlocaltools.com/"' in idx)
    check("live og:image", "https://nutrilabelorbit.runlocaltools.com/assets/og-image.png" in idx)
    check("live disclaimer in html", DISCLAIMER in norm(idx))
    check("live JSON-LD WebApplication", '"@type": "WebApplication"' in idx and '"@type": "FAQPage"' in idx)
    check("live: GA4 + Consent Mode v2 denied default + consent.js",
          GA_ID in idx and "gtag('consent', 'default'" in idx and "analytics_storage: 'denied'" in idx
          and ('src="https://www.googletagmanager.com/gtag/js?id=' + GA_ID + '"') in idx and 'src="assets/consent.js"' in idx)
    check("live: Pro live on Gumroad $19", "https://2chil.gumroad.com/l/nutrilabelorbit-pro" in idx and "$19" in idx
          and 'id="proModal"' in idx and "Already bought? Activate license" in idx)
    for pth in ["fda-nutrition-facts-label-generator.html", "recipe-nutrition-calculator.html",
                "free-nutrition-label-maker.html", "tabular-linear-nutrition-label.html", "recipal-alternative.html"]:
        st2, body2, _ = fetch(BASE + pth)
        h2 = body2.decode("utf-8", "ignore")
        ok = (st2 == 200 and ('<link rel="canonical" href="' + BASE + pth + '"') in h2 and "FAQPage" in h2
              and "BreadcrumbList" in h2 and 'href="/#tool"' in h2 and GA_ID in h2 and DISCLAIMER in norm(h2))
        check("live pSEO page: " + pth, ok, st2)
    st, sm, _ = fetch(BASE + "sitemap.xml")
    root = ET.fromstring(sm)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [e.text for e in root.findall(".//s:loc", ns)]
    check("live sitemap 9 URLs", len(locs) == 9 and locs[0] == BASE and (BASE + "fda-nutrition-facts-label-generator.html") in locs
          and (BASE + "recipe-nutrition-calculator.html") in locs and (BASE + "free-nutrition-label-maker.html") in locs
          and (BASE + "tabular-linear-nutrition-label.html") in locs and (BASE + "recipal-alternative.html") in locs, locs)
    st, rb, _ = fetch(BASE + "robots.txt")
    check("live robots sitemap", b"Sitemap: https://nutrilabelorbit.runlocaltools.com/sitemap.xml" in rb)
    st, og, _ = fetch(BASE + "assets/og-image.png")
    check("live og-image 1200x630 PNG", og[:8] == b"\x89PNG\r\n\x1a\n" and int.from_bytes(og[16:20], "big") == 1200 and int.from_bytes(og[20:24], "big") == 630)

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--disable-dev-shm-usage"])
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
        page = await ctx.new_page()
        errs, reqs, hosts = [], [], set()
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(str(e)))

        async def on_route(route):
            req = route.request
            reqs.append({"url": req.url, "method": req.method, "post": req.post_data})
            hosts.add(req.url.split("/")[2] if "://" in req.url else req.url)
            await route.continue_()

        await ctx.route("**/*", on_route)
        ga_reqs = []
        await stub_ga(ctx, ga_reqs)
        await page.goto(BASE, wait_until="networkidle")
        dl0 = await page.evaluate("window.dataLayer.map(a => [a[0], a[1], a[2] || {}])")
        check("live: consent default denies analytics (Consent Mode v2)",
              bool(dl0) and dl0[0][0] == "consent" and dl0[0][1] == "default" and dl0[0][2].get("analytics_storage") == "denied",
              str(dl0[:1])[:120])
        check("live: gtag config uses " + GA_ID, any(r[0] == "config" and r[1] == GA_ID for r in dl0))
        check("live: cookie banner shown on first visit", await page.is_visible("#cookie-banner") is True)
        await choose_consent(page, "denied")
        check("live: Decline stores nutrilabelorbit_consent=denied", await page.evaluate("localStorage.getItem('nutrilabelorbit_consent')") == "denied")
        check("live: footer Cookie settings injected", await page.evaluate("!!document.querySelector('.site-footer [data-cookie-settings]')") is True)
        check("live: zero errors on load", len(errs) == 0, errs[:3])

        await page.click("#btn-sample-label")
        await page.wait_for_timeout(300)
        pv = norm(await page.inner_text("#label-preview"))
        for frag in ["Nutrition Facts", "12 servings per container", "Serving size 1 cookie (30g)", "Calories", "150",
                     "Total Fat 7g", "9%", "Saturated Fat 3.5g", "17%", "Trans Fat 0g", "Cholesterol 20mg", "6%",
                     "Sodium 105mg", "5%", "Total Carbohydrate 19g", "7%", "Dietary Fiber 1g", "4%", "Total Sugars 10g",
                     "Includes 9g Added Sugars", "17%", "Protein 2g", "Vitamin D 0mcg 0%", "Calcium 20mg 0%",
                     "Iron 0.8mg 4%", "Potassium 60mg 0%"]:
            check("live preview: " + frag, frag in pv)
        basis = norm(await page.inner_text("#basis-body"))
        check("live basis: 145 -> 150 kcal + 101.9(c)(1)", "145 kcal" in basis and "150 kcal" in basis and "21 CFR 101.9(c)(1)" in basis)
        check("live basis: sodium rule", "21 CFR 101.9(c)(4)" in basis and "5-140 mg" in basis)
        await page.screenshot(path=str(SHOTS / "live-label-desktop.png"), full_page=False)

        # PDF (vertical)
        d = await dl(page, "#dl-pdf")
        vpdf = OUT / "live-label-vertical.pdf"
        await d.save_as(str(vpdf))
        doc = fitz.open(str(vpdf))
        t0 = norm(doc[0].get_text())
        check("live vertical PDF: 1 page Letter", doc.page_count == 1 and abs(doc[0].rect.width - 612) < 1 and abs(doc[0].rect.height - 792) < 1)
        check("live vertical PDF: no raster images", len(doc[0].get_images()) == 0)
        for frag in ["Nutrition Facts", "12 servings per container", "Serving size 1 cookie (30g)", "Calories", "150",
                     "Total Fat 7g", "9%", "Includes 9g Added Sugars", "Protein 2g", "Iron 0.8mg 4%",
                     "Potassium 60mg 0%", "Page 1 of 1"]:
            check("live vertical PDF text: " + frag, frag in t0)
        check("live vertical PDF: disclaimer", squash(DISCLAIMER) in squash(t0))
        doc.close()

        # tabular + linear previews and one PDF each
        await page.click("label[for='layout-tabular']")
        await page.wait_for_timeout(200)
        pv = norm(await page.inner_text("#label-preview"))
        check("live tabular preview", "% Daily Value*" in pv and "Calories 150" in pv and "Total Fat 7g" in pv)
        d = await dl(page, "#dl-pdf")
        tpdf = OUT / "live-label-tabular.pdf"
        await d.save_as(str(tpdf))
        doc = fitz.open(str(tpdf))
        tt = norm(doc[0].get_text())
        check("live tabular PDF header", "% Daily Value*" in tt and "Total Fat 7g" in tt)
        doc.close()

        await page.click("label[for='layout-linear']")
        await page.wait_for_timeout(200)
        pv = norm(await page.inner_text("#label-preview"))
        check("live linear preview", "Serving size 1 cookie (30g)" in pv and "Total Fat 7g (9% DV)" in pv)
        await page.click("label[for='layout-vertical']")
        await page.wait_for_timeout(200)

        # SVG / PNG
        d = await dl(page, "#dl-svg")
        svgp = OUT / "live-label.svg"
        await d.save_as(str(svgp))
        svg = svgp.read_text(encoding="utf-8")
        check("live SVG: vector root + no image element", svg.startswith("<svg xmlns=") and "<image" not in svg and ">Total Fat 7g</text>" in svg)
        d = await dl(page, "#dl-png")
        pngp = OUT / "live-label.png"
        await d.save_as(str(pngp))
        pd = pngp.read_bytes()
        w = int.from_bytes(pd[16:20], "big") if pd[:8] == b"\x89PNG\r\n\x1a\n" else 0
        check("live PNG: valid, width >= 1200", pd[:8] == b"\x89PNG\r\n\x1a\n" and w >= 1200, w)

        # recipe
        await page.click('.tab[data-tab="recipe"]')
        await page.wait_for_timeout(200)
        await page.click("#btn-sample-recipe")
        await page.wait_for_timeout(300)
        check("live recipe: raw 725 g", norm(await page.inner_text("#stat-raw-weight")) == "725 g")
        check("live recipe: final 667 g", norm(await page.inner_text("#stat-final-weight")) == "667 g")
        check("live recipe: servings 18.53", norm(await page.inner_text("#stat-servings-batch")) == "18.53")
        ing = norm(await page.inner_text("#ingredient-text"))
        check("live recipe: ingredient statement order", ing.startswith("Ingredients: All-purpose flour, enriched, Brown sugar, packed, Butter, unsalted,"), ing[:100])
        check("live recipe: contains", norm(await page.inner_text("#contains-text")) == "Contains: Milk, Eggs, Wheat, Soybeans")
        await page.click("#btn-use-for-label")
        await page.wait_for_timeout(300)
        check("live: use for label fills label", await page.is_visible("#panel-label") and (await page.input_value("#lbl-servings")) == "18.5")
        pv = norm(await page.inner_text("#label-preview"))
        check("live: label after use (170 kcal, 18.5 servings)", "170" in pv and "18.5 servings per container" in pv and "Iron 1mg 6%" in pv)
        await page.screenshot(path=str(SHOTS / "live-label-from-recipe.png"), full_page=False)

        # JSON round trip
        await page.click("#btn-sample-label")
        await page.wait_for_timeout(200)
        await page.fill("#label-product", "Live Backup Cookie")
        await page.wait_for_timeout(200)
        d = await dl(page, "#save-json")
        jp = OUT / "live-backup.json"
        await d.save_as(str(jp))
        jd = json.loads(jp.read_text(encoding="utf-8"))
        check("live JSON backup app + product", jd.get("app") == "NutriLabelOrbit" and jd["state"]["label"]["product"] == "Live Backup Cookie")
        await page.fill("#label-product", "CHANGED")
        await page.set_input_files("#json-file", str(jp))
        await page.wait_for_timeout(400)
        check("live JSON restore", (await page.input_value("#label-product")) == "Live Backup Cookie" and "Total Fat 7g" in norm(await page.inner_text("#label-preview")))

        # network audit
        bad = [r for r in reqs if r["method"] != "GET" or r["post"] or not r["url"].startswith("https://nutrilabelorbit.runlocaltools.com/")]
        check("live: all requests GET to nutrilabelorbit.runlocaltools.com/", len(bad) == 0, bad[:4])
        check("live: GA4 tag requested from googletagmanager (stubbed)",
              any(u == ("https://www.googletagmanager.com/gtag/js?id=" + GA_ID) for u in ga_reqs), str(sorted(set(ga_reqs))[:4]))
        check("live: no ad hosts requested", not any(("doubleclick" in u or "googleads" in u) for u in ga_reqs), str(ga_reqs[:4]))
        check("live: no cookies", len(await ctx.cookies()) == 0)
        check("live: zero console/page errors", len(errs) == 0, errs[:4])
        await ctx.close()

        # mobile
        mctx = await browser.new_context(viewport={"width": 390, "height": 844}, accept_downloads=True)
        await stub_ga(mctx)
        mp = await mctx.new_page()
        merrs = []
        mp.on("console", lambda m: merrs.append(m.text) if m.type == "error" else None)
        mp.on("pageerror", lambda e: merrs.append(str(e)))
        await mp.goto(BASE, wait_until="networkidle")
        check("live mobile: cookie banner visible on first visit", await mp.is_visible("#cookie-banner") is True)
        await choose_consent(mp, "denied")
        await mp.click("#btn-sample-label")
        await mp.wait_for_timeout(300)
        over = await mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check("live mobile label: no horizontal overflow", over <= 1, over)
        await mp.screenshot(path=str(SHOTS / "live-mobile-label.png"), full_page=False)
        d = await dl(mp, "#dl-pdf")
        mn = OUT / "live-mobile-label.pdf"
        await d.save_as(str(mn))
        mdoc = fitz.open(str(mn))
        check("live mobile: label PDF valid", mdoc.page_count == 1 and "Nutrition Facts" in mdoc[0].get_text())
        mdoc.close()
        await mp.click('.tab[data-tab="recipe"]')
        await mp.wait_for_timeout(200)
        await mp.click("#btn-sample-recipe")
        await mp.wait_for_timeout(300)
        over2 = await mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check("live mobile recipe: no horizontal overflow", over2 <= 1, over2)
        await mp.screenshot(path=str(SHOTS / "live-mobile-recipe.png"), full_page=False)
        await mp.click('.tab[data-tab="rules"]')
        await mp.wait_for_timeout(200)
        over3 = await mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check("live mobile rules: no horizontal overflow", over3 <= 1, over3)
        check("live mobile: zero errors", len(merrs) == 0, merrs[:3])
        await mctx.close()
        await browser.close()

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n===== LIVE E2E: {passed}/{total} passed =====")
    for n, ok, e in results:
        if not ok:
            print("FAILED:", n, "::", e)
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    asyncio.run(main())
