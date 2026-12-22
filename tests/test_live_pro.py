#!/usr/bin/env python3
"""NutriLabelOrbit Pro + GA4 live E2E (https://nutrilabelorbit.runlocaltools.com/ + Gumroad)."""
import asyncio
import json
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request
import warnings
import zipfile
from urllib.parse import parse_qs

warnings.filterwarnings("ignore")
import fitz
from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

BASE = "https://nutrilabelorbit.runlocaltools.com/"
GA_ID = "G-BL2QETL5KJ"
GUMROAD_URL = "https://2chil.gumroad.com/l/nutrilabelorbit-pro"
PRODUCT_ID = "P6gJPkgGKE1CnJOEIBuxQA=="
VERIFY_URL = "https://api.gumroad.com/v2/licenses/verify"
SITE = pathlib.Path(__file__).resolve().parent.parent
SHOTS = SITE.parent / "screenshots"
OUT = SITE.parent / "test-output"
SHOTS.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

results = []
BUCKET = {"page_errors": [], "console_errors": []}


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""), flush=True)


def norm(s):
    return " ".join((s or "").split())


def http_get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 NutriLabelOrbit-live-pro-test"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", errors="ignore")
    except Exception as e:  # noqa
        return 0, str(e)


def verify_dummy_key(product_id):
    data = urllib.parse.urlencode({"product_id": product_id, "license_key": "DUMMY-KEY-0000-0000", "increment_uses_count": "false"}).encode()
    req = urllib.request.Request(VERIFY_URL, data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def attach(page):
    def on_console(m):
        if m.type != "error":
            return
        loc = ""
        try:
            loc = (m.location or {}).get("url", "") or ""
        except Exception:
            loc = ""
        if "api.gumroad.com" in loc:
            return
        BUCKET["console_errors"].append(m.text)
    page.on("pageerror", lambda e: BUCKET["page_errors"].append(str(e)))
    page.on("console", on_console)


def make_logo(path):
    img = Image.new("RGBA", (260, 90), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((4, 4, 255, 85), outline=(26, 58, 44, 255), width=5)
    d.rectangle((20, 26, 70, 64), fill=(34, 197, 94, 255))
    d.text((84, 34), "MAPLE RIDGE", fill=(20, 50, 36, 255))
    img.save(path)
    return path


async def stub_ga(context):
    async def handler(route):
        if "googletagmanager.com" in route.request.url:
            await route.fulfill(status=200, content_type="application/javascript", body="/* GA stub live */")
        else:
            await route.fulfill(status=204, content_type="text/plain", body="")
    await context.route("https://www.googletagmanager.com/**", handler)
    await context.route("https://*.google-analytics.com/**", handler)
    await context.route("https://*.analytics.google.com/**", handler)


async def choose_consent(page, value):
    await page.wait_for_selector("#cookie-banner.is-open", timeout=10000)
    await page.click(f'#cookie-banner [data-consent-choice="{value}"]')
    await page.wait_for_timeout(300)


async def download_via(page, selector, dest_name):
    async with page.expect_download(timeout=90000) as dl:
        await page.click(selector)
    d = await dl.value
    path = OUT / dest_name
    await d.save_as(str(path))
    return d.suggested_filename, path


async def main():
    code, idx = http_get(BASE)
    check("live: index 200", code == 200, str(code))
    c2, projs = http_get(BASE + "assets/pro.js")
    check("live: pro.js 200", c2 == 200, str(c2))
    check("live: pro.js PRODUCT_ID == Gumroad product ID", ("'" + PRODUCT_ID + "'") in projs)
    check("live: pro.js PRODUCT_URL", GUMROAD_URL in projs)
    check("live: index Buy + modal", "Buy NutriLabelOrbit Pro — $19" in idx and 'id="proModal"' in idx and "Already bought? Activate license" in idx)
    check("live: index GA4 + consent denied default", GA_ID in idx and "analytics_storage: 'denied'" in idx and 'src="assets/consent.js"' in idx)
    check("live: index JSON-LD paid offer", '"price": "19"' in idx and GUMROAD_URL in idx)
    c3, ghtml = http_get(GUMROAD_URL)
    check("gumroad: product page 200", c3 == 200, str(c3))
    check("gumroad: $19 + title", "$19" in ghtml and "NutriLabelOrbit Pro — Lifetime License" in ghtml)
    check("gumroad: description points to live subdomain + Activate license",
          "nutrilabelorbit.runlocaltools.com" in ghtml and "Already bought? Activate license" in ghtml)
    st, body = verify_dummy_key(PRODUCT_ID)
    check("gumroad: license API accepts product_id (dummy key 404)",
          st == 404 and body.get("success") is False and "license does not exist" in body.get("message", ""), str(body))

    valid_key = "VALID-KEY-1234-ABCD"
    logo_path = make_logo(OUT / "live-pro-logo.png")

    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
        await stub_ga(ctx)
        page = await ctx.new_page()
        attach(page)
        await page.goto(BASE, wait_until="load")
        await choose_consent(page, "denied")
        check("live: pro inactive initially", await page.evaluate("window.NutriLabelPro.isActive()") is False)
        check("live: Buy link href", await page.get_attribute("#proBuyBtn", "href") == GUMROAD_URL)

        await page.click("#btn-sample-label")
        await page.wait_for_timeout(250)
        await page.click('.tab[data-tab="recipe"]')
        await page.wait_for_timeout(200)
        await page.click("#btn-sample-recipe")
        await page.wait_for_timeout(300)
        await page.fill("#lib-name", "Live cookie")
        await page.click("#lib-save")
        await page.wait_for_timeout(250)
        check("live free: first recipe saved", await page.locator("#lib-list .lib-row").count() == 1)
        await page.fill("#lib-name", "Live cookie 2")
        await page.click("#lib-save")
        await page.wait_for_timeout(300)
        check("live free: second save opens Pro modal", await page.is_visible("#proModal"))

        # real Gumroad verify with a dummy key (no stub yet)
        await page.fill("#licenseKeyInput", "DUMMY-KEY-0000-0000")
        await page.click("#btnActivate")
        await page.wait_for_timeout(1800)
        status = await page.inner_text("#licenseStatus")
        check("live: real dummy key rejected by Gumroad", "recognized" in status or "Couldn" in status, status)
        check("live: still inactive after dummy key", await page.evaluate("window.NutriLabelPro.isActive()") is False)

        async def handle(route, request):
            q = parse_qs(request.post_data or "")
            key = (q.get("license_key") or [""])[0]
            pid = (q.get("product_id") or [""])[0]
            if key == valid_key and pid == PRODUCT_ID:
                await route.fulfill(status=200, content_type="application/json", body=json.dumps({
                    "success": True, "purchase": {"email": "buyer@example.com", "product_id": PRODUCT_ID, "refunded": False, "chargebacked": False, "disputed": False}}))
            else:
                await route.fulfill(status=404, content_type="application/json", body=json.dumps({"success": False, "message": "That license does not exist for the provided product."}))

        await ctx.route(VERIFY_URL, handle)
        await page.fill("#licenseKeyInput", valid_key)
        await page.click("#btnActivate")
        await page.wait_for_timeout(600)
        check("live: valid (stubbed) key activates Pro", await page.evaluate("window.NutriLabelPro.isActive()") is True)
        check("live: localStorage license saved", await page.evaluate("JSON.parse(localStorage.getItem('nutrilabelorbit_pro_license')||'null')?.productId") == PRODUCT_ID)
        await page.screenshot(path=str(SHOTS / "live-pro-active.png"))
        await page.click("#btnProClose")
        await page.wait_for_timeout(200)

        await page.fill("#lib-name", "Live cookie 2")
        await page.click("#lib-save")
        await page.wait_for_timeout(250)
        check("live pro: second recipe saved", await page.locator("#lib-list .lib-row").count() == 2)

        fnz, zpath = await download_via(page, "#lib-zip", "live-pro-labels.zip")
        zf = zipfile.ZipFile(zpath)
        names = zf.namelist()
        zf.close()
        pdfs = [n for n in names if n.endswith(".pdf")]
        check("live pro: batch ZIP 2 recipes -> 2 PDF + 2 SVG + 2 JSON + manifest",
              fnz == "nutrilabelorbit-labels.zip" and len(pdfs) == 2 and len([n for n in names if n.endswith(".svg")]) == 2
              and len([n for n in names if n.endswith(".json")]) == 2 and "manifest.txt" in names, names)

        await page.click('.tab[data-tab="label"]')
        await page.wait_for_timeout(200)
        await page.fill("#brand-footer", "© Maple Ridge Bakery · Austin, TX")
        await page.check("#pro-bilingual")
        await page.wait_for_timeout(300)
        pv = norm(await page.inner_text("#label-preview"))
        check("live pro: bilingual preview", "Datos de Nutrición" in pv and "Grasa total 7g" in pv and "Nutrition Facts" in pv)
        await page.set_input_files("#brand-logo", str(logo_path))
        await page.wait_for_timeout(700)
        check("live pro: logo preview shown", await page.eval_on_selector("#brand-logo-preview", "el => !!el.querySelector('img')") is True)

        fnp, lpdf = await download_via(page, "#dl-pdf", "live-pro-bilingual-logo.pdf")
        doc = fitz.open(str(lpdf))
        p1 = norm(doc[0].get_text())
        p2 = norm(doc[1].get_text())
        check("live pro: PDF 2 pages (EN + ES) with logo + footer",
              doc.page_count == 2 and len(doc[0].get_images()) >= 1 and "Page 1 of 2" in p1 and "Datos de Nutrición" in p2
              and "Maple Ridge Bakery" in p1 and "Grasa total 7g" in p2, (doc.page_count, len(doc[0].get_images())))
        doc.close()
        await page.screenshot(path=str(SHOTS / "live-pro-bilingual.png"))

        await page.click("#proActivateBtn")
        await page.wait_for_timeout(250)
        await page.click("#btnDeactivate")
        await page.wait_for_timeout(300)
        check("live: deactivate clears Pro", await page.evaluate("window.NutriLabelPro.isActive()") is False and await page.evaluate("localStorage.getItem('nutrilabelorbit_pro_license')") is None)

        errs = [m for m in BUCKET["console_errors"] if "404" not in m and "Failed to load resource" not in m]
        check("live: zero page errors", not BUCKET["page_errors"], str(BUCKET["page_errors"][:3]))
        check("live: zero console errors (expected Gumroad 404 excluded)", not errs, str(errs[:3]))
        await ctx.close()
        await browser.close()

    passed = sum(1 for r in results if r[1])
    print(f"\nLIVE PRO SUMMARY: {passed}/{len(results)} checks passed")
    fails = [r for r in results if not r[1]]
    for name, _, detail in fails:
        print("FAILED:", name, "—", detail)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
