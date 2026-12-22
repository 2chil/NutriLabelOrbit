#!/usr/bin/env python3
"""NutriLabelOrbit Pro + GA4 local end-to-end test.

Covers:
  * Pro section live: Gumroad URL, license modal, product_id == pro.js constant
  * free plan: 1 saved recipe, second save opens Pro modal + pro_gate_click event
  * Gumroad /v2/licenses/verify stub: invalid key rejected, valid key activates Pro
  * Pro: unlimited saved recipe library, batch ZIP (nutrilabelorbit-labels.zip: PDF+SVG+JSON per recipe + manifest.txt)
  * Pro: bilingual EN/ES label panel (preview, SVG, PNG, PDF page 2 "Datos de Nutrición")
  * Pro: brand footer text + logo image on the PDF label sheet
  * deactivate returns to free gates; free PDF stays 1 page and image-free
  * GA4 events: pro_gate_click, pro_buy_click, pro_activate, pdf_export (no recipe data in params)
"""
import asyncio
import functools
import http.server
import json
import pathlib
import re
import sys
import threading
import urllib.parse
import warnings
import zipfile

warnings.filterwarnings("ignore")
import fitz
from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT
SHOTS = ROOT.parent / "screenshots"
OUT = ROOT.parent / "test-output"
SHOTS.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

GA_ID = "G-BL2QETL5KJ"
GUMROAD_URL = "https://2chil.gumroad.com/l/nutrilabelorbit-pro"
PRODUCT_ID = "P6gJPkgGKE1CnJOEIBuxQA=="
VERIFY_URL = "https://api.gumroad.com/v2/licenses/verify"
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


async def stub_ga(context):
    async def handler(route):
        if "googletagmanager.com" in route.request.url:
            await route.fulfill(status=200, content_type="application/javascript", body="/* GA stub */")
        else:
            await route.fulfill(status=204, content_type="text/plain", body="")
    await context.route("https://www.googletagmanager.com/**", handler)
    await context.route("https://*.google-analytics.com/**", handler)
    await context.route("https://*.analytics.google.com/**", handler)


async def choose_consent(page, value):
    await page.wait_for_selector("#cookie-banner.is-open", timeout=8000)
    await page.click(f'#cookie-banner [data-consent-choice="{value}"]')
    await page.wait_for_timeout(250)


async def dl(page, selector, timeout=60000):
    async with page.expect_download(timeout=timeout) as info:
        await page.click(selector)
    return await info.value


def make_logo(path):
    img = Image.new("RGBA", (260, 90), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((4, 4, 255, 85), outline=(26, 58, 44, 255), width=5)
    d.rectangle((20, 26, 70, 64), fill=(34, 197, 94, 255))
    d.text((84, 34), "MAPLE RIDGE", fill=(20, 50, 36, 255))
    img.save(path)
    return path


async def main():
    httpd, port = start_server()
    base = f"http://127.0.0.1:{port}"
    st, body = 0, b""

    pro_js = (SITE / "assets/pro.js").read_text(encoding="utf-8")
    check("pro.js: PRODUCT_ID constant", ("'" + PRODUCT_ID + "'") in pro_js, "product id")
    check("pro.js: PRODUCT_URL constant", GUMROAD_URL in pro_js)
    check("pro.js: verify endpoint + storage key",
          "https://api.gumroad.com/v2/licenses/verify" in pro_js and "nutrilabelorbit_pro_license" in pro_js)

    valid_key = "VALID-KEY-1234-ABCD"
    verify_calls = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--disable-dev-shm-usage"])
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
        await stub_ga(ctx)

        async def handle_verify(route):
            request = route.request
            verify_calls.append(request.post_data or "")
            q = urllib.parse.parse_qs(request.post_data or "")
            if (q.get("license_key") or [""])[0] == valid_key and (q.get("product_id") or [""])[0] == PRODUCT_ID:
                await route.fulfill(status=200, content_type="application/json", body=json.dumps({
                    "success": True,
                    "purchase": {"email": "buyer@example.com", "product_id": PRODUCT_ID,
                                 "refunded": False, "chargebacked": False, "disputed": False}}))
            else:
                await route.fulfill(status=404, content_type="application/json",
                                    body=json.dumps({"success": False, "message": "That license does not exist for the provided product."}))

        await ctx.route(VERIFY_URL, handle_verify)

        page = await ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append(m.text) if (m.type == "error" and "api.gumroad.com" not in (m.location or {}).get("url", "")) else None)
        page.on("pageerror", lambda e: errs.append(str(e)))

        await page.goto(base + "/index.html", wait_until="networkidle")
        await choose_consent(page, "denied")

        # ---------- Pro section live ----------
        check("Pro inactive on first visit", await page.evaluate("window.NutriLabelPro.isActive()") is False)
        check("proStateText says not active", "not active" in (await page.inner_text("#proStateText")))
        check("proBuyBtn href = Gumroad URL", await page.get_attribute("#proBuyBtn", "href") == GUMROAD_URL)
        check("proModalBuy href = Gumroad URL", await page.get_attribute("#proModalBuy", "href") == GUMROAD_URL)
        check("proActivateBtn label", (await page.inner_text("#proActivateBtn")).strip() == "Already bought? Activate license")
        check("license modal hidden initially", await page.evaluate("document.getElementById('proModal').hidden") is True)

        # pro_buy_click event (open in new tab prevented; we track click only)
        await page.click("#proBuyBtn")
        await page.wait_for_timeout(200)
        await page.click("#proActivateBtn")
        await page.wait_for_timeout(250)
        check("activate button opens license modal", await page.is_visible("#proModal"))
        await page.screenshot(path=str(SHOTS / "e2e-pro-modal.png"))

        # invalid key (stub 404)
        await page.fill("#licenseKeyInput", "DUMMY-KEY-0000-0000")
        await page.click("#btnActivate")
        await page.wait_for_timeout(400)
        check("invalid key shows error status", "recognized" in (await page.inner_text("#licenseStatus")) or "Couldn" in (await page.inner_text("#licenseStatus")))
        check("still inactive after invalid key", await page.evaluate("window.NutriLabelPro.isActive()") is False)
        await page.click("#btnProClose")
        await page.wait_for_timeout(200)

        # ---------- free plan: 1 saved recipe ----------
        await page.click("#btn-sample-label")
        await page.wait_for_timeout(200)
        await page.click('.tab[data-tab="recipe"]')
        await page.wait_for_timeout(200)
        await page.click("#btn-sample-recipe")
        await page.wait_for_timeout(250)
        await page.fill("#lib-name", "Free cookie")
        await page.click("#lib-save")
        await page.wait_for_timeout(250)
        check("free: 1 saved recipe row", await page.eval_on_selector("#lib-list", "el => el.querySelectorAll('.lib-row').length") == 1)
        check("free: count shows 1 of 1", "1 of 1 saved" in (await page.inner_text("#lib-count")), await page.inner_text("#lib-count"))

        await page.fill("#lib-name", "Second cookie")
        await page.click("#lib-save")
        await page.wait_for_timeout(300)
        check("free: second save opens Pro modal (gate)", await page.is_visible("#proModal"))
        check("free: still 1 saved recipe", await page.eval_on_selector("#lib-list", "el => el.querySelectorAll('.lib-row').length") == 1)
        await page.screenshot(path=str(SHOTS / "e2e-pro-gate.png"))
        await page.click("#btnProClose")
        await page.wait_for_timeout(200)

        # batch zip gate
        await page.click("#lib-zip")
        await page.wait_for_timeout(300)
        check("free: batch ZIP click opens Pro modal", await page.is_visible("#proModal"))
        await page.click("#btnProClose")
        await page.wait_for_timeout(150)

        # brand gate: bilingual checkbox
        await page.click('.tab[data-tab="label"]')
        await page.wait_for_timeout(200)
        await page.click("#pro-bilingual")
        await page.wait_for_timeout(250)
        check("free: bilingual checkbox stays unchecked", await page.is_checked("#pro-bilingual") is False)
        check("free: bilingual gate opens modal", await page.is_visible("#proModal"))
        await page.click("#btnProClose")
        await page.wait_for_timeout(150)
        check("free preview stays English only", "Datos de Nutrición" not in (await page.inner_text("#label-preview")))

        # ---------- activate valid key ----------
        await page.click("#proActivateBtn")
        await page.wait_for_timeout(250)
        await page.fill("#licenseKeyInput", valid_key)
        await page.click("#btnActivate")
        await page.wait_for_timeout(500)
        check("valid key activates Pro", await page.evaluate("window.NutriLabelPro.isActive()") is True)
        check("license stored with productId", await page.evaluate("JSON.parse(localStorage.getItem('nutrilabelorbit_pro_license')||'null')?.productId") == PRODUCT_ID)
        check("proStateText active", "Pro is active" in (await page.inner_text("#proStateText")))
        check("activate button becomes Manage license", (await page.inner_text("#proActivateBtn")).strip() == "Manage license")
        parsed_calls = [urllib.parse.parse_qs(c) for c in verify_calls]
        check("verify request carried product_id + key", any((c.get("product_id") or [""])[0] == PRODUCT_ID and (c.get("license_key") or [""])[0] == valid_key for c in parsed_calls), verify_calls[:2])
        await page.screenshot(path=str(SHOTS / "e2e-pro-active.png"))
        await page.click("#btnProClose")
        await page.wait_for_timeout(200)

        # ---------- Pro: unlimited library ----------
        await page.click('.tab[data-tab="recipe"]')
        await page.wait_for_timeout(200)
        await page.fill("#lib-name", "Second cookie")
        await page.click("#lib-save")
        await page.wait_for_timeout(250)
        check("pro: second recipe saved (2 rows)", await page.eval_on_selector("#lib-list", "el => el.querySelectorAll('.lib-row').length") == 2)
        await page.fill("#lib-name", "Third recipe")
        await page.click("#lib-save")
        await page.wait_for_timeout(250)
        check("pro: third recipe saved (3 rows)", await page.eval_on_selector("#lib-list", "el => el.querySelectorAll('.lib-row').length") == 3)
        check("pro: count shows unlimited", "unlimited (Pro)" in (await page.inner_text("#lib-count")))
        check("pro: localStorage library saved", await page.evaluate("JSON.parse(localStorage.getItem('nutrilabelorbit_recipes_v1')||'[]').length") == 3)

        # load saved recipe 1
        await page.click('#lib-list [data-lib-action="load"]')
        await page.wait_for_timeout(350)
        check("pro: load recipe fills label product", (await page.input_value("#label-product")) == "Oatmeal chocolate chip cookie", await page.input_value("#label-product"))
        check("pro: load recipe fills label preview", "12 servings per container" in norm(await page.inner_text("#label-preview")))

        # ---------- Pro: batch ZIP ----------
        d = await dl(page, "#lib-zip")
        zname = d.suggested_filename
        zpath = OUT / "local-pro-labels.zip"
        await d.save_as(str(zpath))
        check("pro: batch ZIP filename", zname == "nutrilabelorbit-labels.zip", zname)
        zf = zipfile.ZipFile(zpath)
        names = zf.namelist()
        zf.close()
        pdfs = [n for n in names if n.endswith(".pdf")]
        svgs = [n for n in names if n.endswith(".svg")]
        jsons = [n for n in names if n.endswith(".json")]
        check("pro: ZIP 3 recipes -> 3 PDF + 3 SVG + 3 JSON + manifest", len(pdfs) == 3 and len(svgs) == 3 and len(jsons) == 3 and "manifest.txt" in names, names)
        check("pro: ZIP names are slugged from the saved recipe name", "free-cookie-nutrition-label-vertical.pdf" in pdfs and "third-recipe-nutrition-label-vertical.pdf" in pdfs, pdfs)
        zf = zipfile.ZipFile(zpath)
        pdf_bytes = zf.read(pdfs[0])
        svg_txt = zf.read(svgs[0]).decode("utf-8")
        json_txt = json.loads(zf.read(jsons[0]).decode("utf-8"))
        manifest = zf.read("manifest.txt").decode("utf-8")
        zf.close()
        (OUT / "local-pro-batch-sample.pdf").write_bytes(pdf_bytes)
        doc = fitz.open(str(OUT / "local-pro-batch-sample.pdf"))
        t0 = norm(doc[0].get_text())
        check("pro: ZIP PDF valid 1-page + Nutrition Facts + disclaimer", doc.page_count == 1 and "Nutrition Facts" in t0 and squash(DISCLAIMER) in squash(t0))
        check("pro: ZIP PDF has no logo image when no logo set", len(doc[0].get_images()) == 0, len(doc[0].get_images()))
        doc.close()
        check("pro: ZIP SVG has label text", "<svg xmlns=" in svg_txt and ">Total Fat 7g</text>" in svg_txt)
        check("pro: ZIP JSON is a NutriLabelOrbit backup", json_txt.get("app") == "NutriLabelOrbit" and "state" in json_txt and "disclaimer" in json_txt)
        check("pro: manifest lists files", "nutrilabelorbit-labels.zip" not in manifest and "free-cookie" in manifest and "third-recipe" in manifest and "batch label export" in manifest, manifest[:200])

        # ---------- Pro: brand footer + bilingual ----------
        await page.click('.tab[data-tab="label"]')
        await page.wait_for_timeout(200)
        footer = "© Maple Ridge Bakery · Austin, TX"
        await page.fill("#brand-footer", footer)
        await page.wait_for_timeout(250)
        check("pro: footer text appears in preview", "Maple Ridge Bakery" in norm(await page.inner_text("#label-preview")))
        await page.check("#pro-bilingual")
        await page.wait_for_timeout(300)
        pv = norm(await page.inner_text("#label-preview"))
        check("pro: bilingual preview adds Datos de Nutrición", "Datos de Nutrición" in pv)
        check("pro: bilingual preview Spanish rows", "Grasa total 7g" in pv and "Calorías" in pv and "Proteína 2g" in pv, pv[:300])
        check("pro: bilingual preview keeps English panel", "Nutrition Facts" in pv and "Total Fat 7g" in pv)
        check("label dims says English + Español", "English + Español" in (await page.inner_text("#label-dims")))
        await page.screenshot(path=str(SHOTS / "e2e-pro-bilingual.png"))
        dims = await page.inner_text("#label-dims")

        # SVG download (bilingual)
        d = await dl(page, "#dl-svg")
        sp = OUT / "local-pro-bilingual.svg"
        await d.save_as(str(sp))
        svg = sp.read_text(encoding="utf-8")
        check("pro: bilingual SVG has both panels", ">Nutrition Facts</text>" in svg and ">Datos de Nutrición</text>" in svg and "<g transform=" in svg)
        check("pro: bilingual SVG carries brand footer", "Maple Ridge Bakery" in svg)

        # PNG (bilingual) - taller than wide single
        d = await dl(page, "#dl-png")
        pp = OUT / "local-pro-bilingual.png"
        await d.save_as(str(pp))
        pd = pp.read_bytes()
        check("pro: bilingual PNG valid", pd[:8] == b"\x89PNG\r\n\x1a\n" and int.from_bytes(pd[16:20], "big") >= 1200, int.from_bytes(pd[16:20], "big") if pd[:8] == b"\x89PNG\r\n\x1a\n" else 0)

        # PDF (bilingual, no logo yet)
        d = await dl(page, "#dl-pdf")
        bpdf = OUT / "local-pro-bilingual.pdf"
        await d.save_as(str(bpdf))
        doc = fitz.open(str(bpdf))
        p1 = norm(doc[0].get_text())
        p2 = norm(doc[1].get_text())
        check("pro: bilingual PDF 2 pages", doc.page_count == 2, doc.page_count)
        check("pro: PDF page 1 English + Page 1 of 2", "Nutrition Facts" in p1 and "Page 1 of 2" in p1 and "Datos de Nutrición" not in p1)
        check("pro: PDF page 2 Spanish + Page 2 of 2", "Datos de Nutrición" in p2 and "Grasa total 7g" in p2 and "Page 2 of 2" in p2)
        check("pro: PDF carries brand footer", "Maple Ridge Bakery" in p1 and "Maple Ridge Bakery" in p2)
        check("pro: PDF page 1 disclaimer kept", squash(DISCLAIMER) in squash(p1))
        doc.close()

        # logo upload
        logo = make_logo(OUT / "local-pro-logo.png")
        await page.set_input_files("#brand-logo", str(logo))
        await page.wait_for_timeout(700)
        check("pro: logo preview shown", await page.eval_on_selector("#brand-logo-preview", "el => !!el.querySelector('img')") is True)
        check("pro: brand settings stored", await page.evaluate("!!JSON.parse(localStorage.getItem('nutrilabelorbit_brand_v1')||'{}').logo"))
        d = await dl(page, "#dl-pdf")
        lpdf = OUT / "local-pro-logo.pdf"
        await d.save_as(str(lpdf))
        doc = fitz.open(str(lpdf))
        imgs = doc.get_page_images(0)
        t1 = norm(doc[0].get_text())
        check("pro: logo embedded on PDF page 1", len(imgs) >= 1, len(imgs))
        check("pro: logo PDF still 2 pages with footer", doc.page_count == 2 and "Maple Ridge Bakery" in t1 and "Datos de Nutrición" in norm(doc[1].get_text()))
        doc.close()
        await page.screenshot(path=str(SHOTS / "e2e-pro-logo.png"))

        # GA4 events
        evs = await page.evaluate("window.dataLayer.filter(a => a[0] === 'event').map(a => ({name: a[1], params: a[2] || {}}))")
        names = [e["name"] for e in evs]
        gate_feats = [e["params"].get("feature") for e in evs if e["name"] == "pro_gate_click"]
        check("GA4 pro_gate_click for library/batch_zip/bilingual", "library" in gate_feats and "batch_zip" in gate_feats and "bilingual" in gate_feats, gate_feats)
        check("GA4 pro_buy_click fired", any(e["name"] == "pro_buy_click" and e["params"].get("placement") == "section" for e in evs), [e for e in evs if e["name"] == "pro_buy_click"][:2])
        check("GA4 pro_activate success + invalid", any(e["name"] == "pro_activate" and e["params"].get("result") == "success" for e in evs) and any(e["name"] == "pro_activate" and e["params"].get("result") == "invalid" for e in evs), [e["params"] for e in evs if e["name"] == "pro_activate"])
        pdf_ev = [e for e in evs if e["name"] == "pdf_export"][-1]["params"]
        check("GA4 pdf_export with pro=true bilingual=true pages=2", pdf_ev.get("pro") is True and pdf_ev.get("bilingual") is True and pdf_ev.get("pages") == 2, pdf_ev)
        check("GA4 events carry no recipe/product data", all(not any(k in str(e["params"]).lower() for k in ("cookie", "flour", "maple", "oatmeal")) for e in evs), [e for e in evs if "maple" in str(e["params"]).lower()][:2])

        # ---------- deactivate -> back to free ----------
        await page.click("#proActivateBtn")
        await page.wait_for_timeout(250)
        check("manage license modal shows active panel", await page.is_visible("#modalActive"))
        await page.click("#btnDeactivate")
        await page.wait_for_timeout(300)
        check("deactivate clears Pro", await page.evaluate("window.NutriLabelPro.isActive()") is False and await page.evaluate("localStorage.getItem('nutrilabelorbit_pro_license')") is None)
        pv = norm(await page.inner_text("#label-preview"))
        check("deactivated: preview English only again", "Datos de Nutrición" not in pv and "Nutrition Facts" in pv)
        check("deactivated: bilingual checkbox unchecked", await page.is_checked("#pro-bilingual") is False)
        await page.click("#btnProClose")
        await page.wait_for_timeout(200)
        d = await dl(page, "#dl-pdf")
        fpdf = OUT / "local-pro-after-deactivate.pdf"
        await d.save_as(str(fpdf))
        doc = fitz.open(str(fpdf))
        ft = norm(doc[0].get_text())
        check("deactivated: PDF 1 page, no logo, no brand footer", doc.page_count == 1 and len(doc[0].get_images()) == 0 and "Maple Ridge Bakery" not in ft and "Page 1 of 1" in ft)
        doc.close()
        await page.click('.tab[data-tab="recipe"]')
        await page.wait_for_timeout(200)
        await page.fill("#lib-name", "Fourth recipe")
        await page.click("#lib-save")
        await page.wait_for_timeout(300)
        check("deactivated: free gate again on save", await page.is_visible("#proModal"))
        await page.click("#btnProClose")

        real_errs = [e for e in errs if "404" not in str(e) and "Failed to load resource" not in str(e)]
        check("zero console/page errors (expected Gumroad 404 excluded)", len(real_errs) == 0, real_errs[:4])
        await ctx.close()
        await browser.close()

    httpd.shutdown()
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n===== LOCAL PRO E2E: {passed}/{len(results)} passed =====")
    for n, ok, e in results:
        if not ok:
            print("FAILED:", n, "::", e)
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    asyncio.run(main())
