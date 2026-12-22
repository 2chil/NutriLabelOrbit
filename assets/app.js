/* NutriLabelOrbit — FDA Nutrition Facts label generator + recipe nutrition calculator.
   100% browser-local: no network request, no analytics, no upload. */
(function () {
  "use strict";

  var F = window.FdaRules;
  var FOODS = window.NutriFoods || [];
  var ALLERGENS = window.NutriAllergens || [];

  var APP_NAME = "NutriLabelOrbit";
  var STORAGE_KEY = "nutrilabelorbit_draft_v1";
  var DISCLAIMER = "Not regulatory/FDA compliance certification or laboratory analysis. Rounded values follow reference 21 CFR 101.9 rules as a helper only—verify final labels with a qualified food regulatory professional or lab.";
  var FOOTNOTE = "*The % Daily Value tells you how much a nutrient in a serving of food contributes to a daily diet. 2,000 calories a day is used for general nutrition advice.";
  var CAL_PER_GRAM = "Calories per gram: Fat 9 • Carbohydrate 4 • Protein 4";

  var KEYS = ["kcal", "fat", "sat", "trans", "chol", "sodium", "carb", "fiber", "sugars", "added", "protein", "vitd", "calcium", "iron", "potassium"];
  var KEY_LABEL = {
    kcal: "Calories (kcal)", fat: "Total fat (g)", sat: "Saturated fat (g)", trans: "Trans fat (g)",
    chol: "Cholesterol (mg)", sodium: "Sodium (mg)", carb: "Total carb (g)", fiber: "Dietary fiber (g)",
    sugars: "Total sugars (g)", added: "Added sugars (g)", protein: "Protein (g)",
    vitd: "Vitamin D (mcg)", calcium: "Calcium (mg)", iron: "Iron (mg)", potassium: "Potassium (mg)"
  };

  // ---------- DOM helpers ----------
  function $(id) { return document.getElementById(id); }
  function val(id) { var el = $(id); return el ? String(el.value == null ? "" : el.value).trim() : ""; }
  function numVal(id) { var v = val(id); if (v === "") return null; var n = Number(v); return isFinite(n) ? n : null; }
  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function toast(msg) {
    var t = $("toast");
    if (!t) return;
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { t.hidden = true; }, 3400);
  }
  function slug(s) {
    var out = String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
    return out || "nutrition-label";
  }
  function saveBlob(blob, filename) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { document.body.removeChild(a); URL.revokeObjectURL(url); }, 600);
  }

  // ---------- Text measure / wrap (approximate for SVG, exact for pdf-lib) ----------
  function wrapApprox(text, size, maxWidth) {
    var maxChars = Math.max(8, Math.floor(maxWidth / (size * 0.52)));
    var words = String(text).split(/\s+/).filter(function (w) { return w.length; });
    var lines = [], line = "";
    for (var i = 0; i < words.length; i++) {
      var w = words[i];
      var test = line ? line + " " + w : w;
      if (test.length <= maxChars) { line = test; }
      else {
        if (line) lines.push(line);
        while (w.length > maxChars) { lines.push(w.slice(0, maxChars)); w = w.slice(maxChars); }
        line = w;
      }
    }
    if (line) lines.push(line);
    return lines;
  }

  // ---------- Label state ----------
  function currentLayout() {
    var el = document.querySelector('input[name="layout"]:checked');
    return el ? el.value : "vertical";
  }
  function setLayout(layout) {
    var el = document.querySelector('input[name="layout"][value="' + layout + '"]');
    if (el) el.checked = true;
  }
  function readLabelRaw() {
    var raw = {};
    KEYS.forEach(function (k) { raw[k] = nodeNum("n-" + k); });
    return raw;
  }
  function nodeNum(id) {
    var v = val(id);
    if (v === "") return 0;
    var n = Number(v);
    return isFinite(n) && n > 0 ? n : 0;
  }
  function servingText() {
    var household = val("lbl-serving-household");
    var metric = val("lbl-serving-size");
    var unit = val("lbl-serving-unit") || "g";
    var q = metric !== "" ? metric + unit : "";
    if (household && q) return household + " (" + q + ")";
    return household || q || "1 serving";
  }
  function servingsText() {
    var n = val("lbl-servings") || "1";
    return n + (String(n) === "1" ? " serving per container" : " servings per container");
  }
  function buildModel() {
    var raw = readLabelRaw();
    var comp = F.compute(raw);
    return {
      product: val("label-product") || "Nutrition Facts label",
      layout: currentLayout(),
      servings: servingsText(),
      serving: servingText(),
      servingsCount: val("lbl-servings") || "1",
      comp: comp,
      raw: raw
    };
  }

  // ---------- Label layout plans (SVG top-down coordinates, 1 unit = 1 pt) ----------
  function t(x, y, text, size, opts) {
    opts = opts || {};
    var o = { t: "text", x: x, y: y, text: text, size: size, bold: !!opts.bold };
    if (opts.anchor) o.anchor = opts.anchor;
    if (opts.color) o.color = opts.color;
    return o;
  }
  function tParts(x, y, parts, size, opts) {
    opts = opts || {};
    var o = { t: "text", x: x, y: y, parts: parts, size: size, bold: !!opts.bold };
    if (opts.anchor) o.anchor = opts.anchor;
    if (opts.color) o.color = opts.color;
    return o;
  }
  function rect(x, y, w, h) { return { t: "rect", x: x, y: y, w: w, h: h }; }
  function frame(w, h) { return { t: "frame", x: 0.5, y: 0.5, w: w - 1, h: h, strokeWidth: 1.4 }; }
  function line(x1, y1, x2, y2, width) { return { t: "line", x1: x1, y1: y1, x2: x2, y2: y2, width: width || 0.6 }; }

  function labelDisclaimerLines(width, size) {
    return wrapApprox(DISCLAIMER, size, width);
  }

  function planVertical(model) {
    var W = 240, L = 8, R = 232;
    var N = model.comp.nutrients;
    var prims = [];
    var y = 0;

    prims.push(t(L, 27, "Nutrition Facts", 25, { bold: true }));
    prims.push(line(0, 33, W, 33, 0.8));
    prims.push(t(L, 49, model.servings, 10.5, { bold: true }));

    // Serving size line — shrink the value if the household measure is long.
    var ss = "Serving size";
    var valueAvail = (R - 4) - (L + ss.length * 0.55 * 12.5);
    var vSize = Math.min(12.5, valueAvail / (Math.max(1, model.serving.length) * 0.5));
    if (vSize < 7) vSize = 7;
    prims.push(tParts(L, 67, [
      { text: ss, bold: true, size: 12.5 },
      { text: " " + model.serving, bold: false, size: vSize }
    ], 12.5));

    prims.push(rect(0, 74, W, 10));
    prims.push(t(L, 96, "Amount per serving", 9.5, { bold: true }));
    prims.push(t(L, 119, "Calories", 18, { bold: true }));
    prims.push(t(R, 120, F.fmt(N.kcal.rounded), 26, { bold: true, anchor: "end" }));

    y = 127;
    prims.push(rect(0, y, W, 5));
    y += 5;

    var order = ["fat", "sat", "trans", "chol", "sodium", "carb", "fiber", "sugars", "added", "protein"];
    var indent = { fat: 0, sat: 14, trans: 14, chol: 0, sodium: 0, carb: 0, fiber: 14, sugars: 14, added: 28, protein: 0 };
    for (var i = 0; i < order.length; i++) {
      var k = order[i], n = N[k], ind = indent[k];
      prims.push(t(L + ind, y + 14.2, n.rowText, ind === 0 ? 11 : 10, { bold: ind === 0 }));
      if (n.showPct && n.pct !== null) prims.push(t(R, y + 14.2, F.fmt(n.pct) + "%", 11, { bold: true, anchor: "end" }));
      y += 20;
      prims.push(line(0, y, W, y, 0.5));
    }

    prims.push(rect(0, y, W, 5));
    y += 5;

    function vtext(n) { return n.rowText + " " + F.fmt(n.pct) + "%"; }
    prims.push(t(L, y + 14, vtext(N.vitd), 8.6));
    prims.push(t(120, y + 14, vtext(N.calcium), 8.6));
    y += 19;
    prims.push(line(0, y, W, y, 0.5));
    prims.push(t(L, y + 14, vtext(N.iron), 8.6));
    prims.push(t(120, y + 14, vtext(N.potassium), 8.6));
    y += 19;
    prims.push(line(0, y, W, y, 1));

    // Footnote
    var fnLines = wrapApprox(FOOTNOTE, 7.8, W - L * 2);
    y += 2;
    for (var a = 0; a < fnLines.length; a++) { y += 9.2; prims.push(t(L, y, fnLines[a], 7.8)); }
    y += 2;
    prims.push(t(L, y + 6, CAL_PER_GRAM, 7.4));
    y += 10;
    var labelH = y;

    // Disclaimer below the label frame
    var dLines = labelDisclaimerLines(W - L * 2, 6.4);
    var dy = labelH + 12;
    for (var b = 0; b < dLines.length; b++) {
      prims.push(t(L, dy, dLines[b], 6.4, { color: "#555555" }));
      dy += 7.8;
    }
    var H = Math.ceil(dy + 2);

    prims.unshift(frame(W, labelH));
    return { w: W, h: H, prims: prims, labelH: labelH };
  }

  function planTabular(model) {
    var W = 460, L = 10, R = 450;
    var N = model.comp.nutrients;
    var prims = [];
    var y = 0;

    prims.push(t(L, 27, "Nutrition Facts", 23, { bold: true }));
    prims.push(line(0, 33, W, 33, 0.8));
    prims.push(t(L, 49, model.servings, 10.5, { bold: true }));
    prims.push(tParts(L, 66, [{ text: "Serving size", bold: true, size: 12 }, { text: " " + model.serving, bold: false, size: 12 }], 12));
    prims.push(rect(0, 73, W, 6));
    prims.push(t(L, 92, "Amount per serving", 9, { bold: true }));
    prims.push(t(R, 92, "% Daily Value*", 9, { bold: true, anchor: "end" }));
    prims.push(line(0, 97, W, 97, 0.6));
    y = 97;

    var order = ["kcal", "fat", "sat", "trans", "chol", "sodium", "carb", "fiber", "sugars", "added", "protein", "vitd", "calcium", "iron", "potassium"];
    var indent = { kcal: 0, fat: 0, sat: 14, trans: 14, chol: 0, sodium: 0, carb: 0, fiber: 14, sugars: 14, added: 28, protein: 0, vitd: 0, calcium: 0, iron: 0, potassium: 0 };
    for (var i = 0; i < order.length; i++) {
      var k = order[i], n = N[k], ind = indent[k];
      var bold = ind === 0 && k !== "kcal";
      var txt = k === "kcal" ? ("Calories " + F.fmt(n.rounded)) : n.rowText;
      prims.push(t(L + ind, y + 12.5, txt, ind === 0 ? 10.5 : 10, { bold: k === "kcal" ? true : bold }));
      if (n.showPct && n.pct !== null) prims.push(t(R, y + 12.5, F.fmt(n.pct) + "%", 10.5, { bold: true, anchor: "end" }));
      y += 17.5;
      prims.push(line(0, y, W, y, 0.45));
      if (k === "protein") { y += 2; prims.push(rect(0, y, W, 4)); y += 4; }
    }

    var fnLines = wrapApprox(FOOTNOTE + " " + CAL_PER_GRAM, 7.8, W - L * 2);
    y += 2;
    for (var a = 0; a < fnLines.length; a++) { y += 9.2; prims.push(t(L, y, fnLines[a], 7.8)); }
    y += 6;
    var labelH = y;

    var dLines = labelDisclaimerLines(W - L * 2, 6.6);
    var dy = labelH + 12;
    for (var b = 0; b < dLines.length; b++) {
      prims.push(t(L, dy, dLines[b], 6.6, { color: "#555555" }));
      dy += 8;
    }
    var H = Math.ceil(dy + 2);

    prims.unshift(frame(W, labelH));
    return { w: W, h: H, prims: prims, labelH: labelH };
  }

  function linearBodyText(model) {
    var N = model.comp.nutrients;
    var parts = [];
    parts.push("Serving size " + model.serving);
    parts.push("Servings per container " + model.servingsCount);
    parts.push("Amount per serving: Calories " + F.fmt(N.kcal.rounded));
    var order = ["fat", "sat", "trans", "chol", "sodium", "carb", "fiber", "sugars", "added", "protein", "vitd", "calcium", "iron", "potassium"];
    for (var i = 0; i < order.length; i++) {
      var n = N[order[i]];
      var s = n.rowText;
      if (n.showPct && n.pct !== null) s += " (" + F.fmt(n.pct) + "% DV)";
      parts.push(s);
    }
    return parts.join(" · ") + ".";
  }

  function planLinear(model) {
    var W = 440, L = 10, R = 430;
    var prims = [];
    var y = 0;

    prims.push(t(L, 24, "Nutrition Facts", 18, { bold: true }));
    prims.push(line(0, 30, W, 30, 0.8));
    y = 38;

    var body = linearBodyText(model);
    var lines = wrapApprox(body, 9.4, W - L * 2);
    for (var i = 0; i < lines.length; i++) { y += 13; prims.push(t(L, y, lines[i], 9.4)); }
    y += 4;
    prims.push(line(0, y, W, y, 0.5));
    y += 2;
    var fnLines = wrapApprox(FOOTNOTE + " " + CAL_PER_GRAM, 7.8, W - L * 2);
    for (var a = 0; a < fnLines.length; a++) { y += 9.4; prims.push(t(L, y, fnLines[a], 7.8)); }
    y += 6;
    var labelH = y;

    var dLines = labelDisclaimerLines(W - L * 2, 6.6);
    var dy = labelH + 12;
    for (var b = 0; b < dLines.length; b++) {
      prims.push(t(L, dy, dLines[b], 6.6, { color: "#555555" }));
      dy += 8;
    }
    var H = Math.ceil(dy + 2);

    prims.unshift(frame(W, labelH));
    return { w: W, h: H, prims: prims, labelH: labelH };
  }

  function planLabel(model) {
    if (model.layout === "tabular") return planTabular(model);
    if (model.layout === "linear") return planLinear(model);
    return planVertical(model);
  }

  function xmlEsc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function buildSvgString(plan) {
    var out = [];
    out.push('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + plan.w + ' ' + plan.h + '" width="' + plan.w + '" height="' + plan.h + '" role="img" aria-label="Nutrition Facts label preview" font-family="Helvetica, Arial, sans-serif">');
    out.push('<rect x="0" y="0" width="' + plan.w + '" height="' + plan.h + '" fill="#ffffff"/>');
    plan.prims.forEach(function (p) {
      if (p.t === "rect") {
        out.push('<rect x="' + p.x + '" y="' + p.y + '" width="' + p.w + '" height="' + p.h + '" fill="#000000"/>');
      } else if (p.t === "frame") {
        out.push('<rect x="' + p.x + '" y="' + p.y + '" width="' + p.w + '" height="' + p.h + '" fill="none" stroke="#000000" stroke-width="' + p.strokeWidth + '"/>');
      } else if (p.t === "line") {
        out.push('<line x1="' + p.x1 + '" y1="' + p.y1 + '" x2="' + p.x2 + '" y2="' + p.y2 + '" stroke="#000000" stroke-width="' + p.width + '"/>');
      } else if (p.t === "text") {
        var anchor = p.anchor === "end" ? ' text-anchor="end"' : "";
        var fill = p.color ? ' fill="' + p.color + '"' : ' fill="#000000"';
        if (p.parts) {
          var inner = p.parts.map(function (pt) {
            return '<tspan font-weight="' + (pt.bold ? "700" : "400") + '" font-size="' + (pt.size || p.size) + '">' + xmlEsc(pt.text) + "</tspan>";
          }).join("");
          out.push('<text x="' + p.x + '" y="' + p.y + '" font-size="' + p.size + '"' + fill + anchor + ">" + inner + "</text>");
        } else {
          out.push('<text x="' + p.x + '" y="' + p.y + '" font-size="' + p.size + '"' + (p.bold ? ' font-weight="700"' : ' font-weight="400"') + fill + anchor + ">" + xmlEsc(p.text) + "</text>");
        }
      }
    });
    out.push("</svg>");
    return out.join("");
  }

  // ---------- Preview + rounding basis ----------
  var lastPlan = null;
  function renderLabel() {
    var model = buildModel();
    var plan = planLabel(model);
    lastPlan = plan;
    var host = $("label-preview");
    host.className = "label-preview " + model.layout;
    host.innerHTML = buildSvgString(plan);
    var dim = $("label-dims");
    if (dim) dim.textContent = "Label " + plan.w + " × " + Math.round(plan.labelH) + " pt — no watermark · " + (model.layout === "vertical" ? "Vertical" : model.layout === "tabular" ? "Tabular" : "Linear") + " layout";
    renderBasis(model.comp);
  }

  function renderBasis(comp) {
    var tbody = $("basis-body");
    if (!tbody) return;
    var html = "";
    comp.order.forEach(function (k) {
      var n = comp.nutrients[k];
      var rawTxt = F.fmt(n.raw) + (n.unit === "kcal" ? " kcal" : " " + n.unit);
      var decTxt = k === "added" ? "Includes " + F.fmt(n.rounded) + " g" : F.fmt(n.rounded) + (n.unit === "kcal" ? " kcal" : " " + n.unit);
      var pctTxt = "—";
      if (n.pct !== null) pctTxt = F.fmt(n.pct) + "%" + (n.optionalPct ? " (optional)" : (n.showPct ? "" : " (not shown)"));
      html += "<tr><td>" + esc(n.label) + "</td><td class=\"num\">" + esc(rawTxt) + "</td><td class=\"num\"><strong>" + esc(decTxt) + "</strong></td><td class=\"num\">" + esc(pctTxt) + "</td><td class=\"cite\">" + esc(n.ref + " — " + n.basis) + "</td></tr>";
    });
    tbody.innerHTML = html;
  }

  // ---------- pdf-lib drawing ----------
  function winAnsi(s) {
    return String(s)
      .replace(/\u2018|\u2019/g, "'").replace(/\u201C|\u201D/g, '"')
      .replace(/\u2013/g, "-").replace(/\u2026/g, "...").replace(/\u00A0/g, " ");
  }
  function wrapWithFont(text, size, font, maxWidth) {
    var words = winAnsi(text).split(/\s+/).filter(function (w) { return w.length; });
    var lines = [], line = "";
    for (var i = 0; i < words.length; i++) {
      var test = line ? line + " " + words[i] : words[i];
      if (font.widthOfTextAtSize(test, size) <= maxWidth) line = test;
      else {
        if (line) lines.push(line);
        var w = words[i];
        while (font.widthOfTextAtSize(w, size) > maxWidth) {
          var cut = w.length;
          while (cut > 1 && font.widthOfTextAtSize(w.slice(0, cut), size) > maxWidth) cut--;
          lines.push(w.slice(0, cut));
          w = w.slice(cut);
        }
        line = w;
      }
    }
    if (line) lines.push(line);
    return lines;
  }

  function drawPlan(page, plan, originX, originTop, fonts, PDFLib) {
    var black = PDFLib.rgb(0, 0, 0);
    plan.prims.forEach(function (p) {
      if (p.t === "rect") {
        page.drawRectangle({ x: originX + p.x, y: originTop - p.y - p.h, width: p.w, height: p.h, color: black });
      } else if (p.t === "frame") {
        page.drawRectangle({ x: originX + p.x, y: originTop - p.y - p.h, width: p.w, height: p.h, borderColor: black, borderWidth: p.strokeWidth });
      } else if (p.t === "line") {
        page.drawLine({
          start: { x: originX + p.x1, y: originTop - p.y1 },
          end: { x: originX + p.x2, y: originTop - p.y2 },
          thickness: p.width, color: black
        });
      } else if (p.t === "text") {
        var col = p.color ? hexToRgb(p.color, PDFLib) : black;
        if (p.parts) {
          var totalW = 0;
          p.parts.forEach(function (pt) {
            var f = pt.bold ? fonts.bold : fonts.regular;
            totalW += f.widthOfTextAtSize(winAnsi(pt.text), pt.size || p.size);
          });
          var xx = p.anchor === "end" ? originX + p.x - totalW : originX + p.x;
          p.parts.forEach(function (pt) {
            var f2 = pt.bold ? fonts.bold : fonts.regular;
            page.drawText(winAnsi(pt.text), { x: xx, y: originTop - p.y, size: pt.size || p.size, font: f2, color: col });
            xx += f2.widthOfTextAtSize(winAnsi(pt.text), pt.size || p.size);
          });
        } else {
          var font = p.bold ? fonts.bold : fonts.regular;
          var tw = font.widthOfTextAtSize(winAnsi(p.text), p.size);
          var x = p.anchor === "end" ? originX + p.x - tw : originX + p.x;
          page.drawText(winAnsi(p.text), { x: x, y: originTop - p.y, size: p.size, font: font, color: col });
        }
      }
    });
  }
  function hexToRgb(hex, PDFLib) {
    var h = String(hex).replace("#", "");
    var r = parseInt(h.slice(0, 2), 16) / 255, g = parseInt(h.slice(2, 4), 16) / 255, b = parseInt(h.slice(4, 6), 16) / 255;
    return PDFLib.rgb(isFinite(r) ? r : 0, isFinite(g) ? g : 0, isFinite(b) ? b : 0);
  }

  async function buildPdfBytes() {
    var PDFLib = window.PDFLib;
    var model = buildModel();
    var plan = planLabel(model);
    var doc = await PDFLib.PDFDocument.create();
    doc.setTitle(model.product + " — Nutrition Facts label");
    doc.setAuthor("NutriLabelOrbit");
    doc.setSubject("Nutrition Facts label — reference 21 CFR 101.9 rounding helper (not regulatory/FDA compliance certification)");
    doc.setProducer("NutriLabelOrbit (pdf-lib)");
    doc.setCreator("NutriLabelOrbit");
    var regular = await doc.embedFont(PDFLib.StandardFonts.Helvetica);
    var bold = await doc.embedFont(PDFLib.StandardFonts.HelveticaBold);
    var fonts = { regular: regular, bold: bold };
    var page = doc.addPage([612, 792]);
    var originX = 54;
    var originTop = 792 - 54;
    drawPlan(page, plan, originX, originTop, fonts, PDFLib);

    // Footer: disclaimer on every page + page line
    var gray = PDFLib.rgb(0.42, 0.45, 0.5);
    var fy = 64;
    var discLines = wrapWithFont(DISCLAIMER, 7.4, regular, 504);
    for (var i = 0; i < discLines.length; i++) {
      page.drawText(discLines[i], { x: 54, y: fy + (discLines.length - 1 - i) * 9.2, size: 7.4, font: regular, color: gray });
    }
    page.drawText(winAnsi("NutriLabelOrbit · 21 CFR 101.9 reference rounding helper · 100% local · Page 1 of 1"), { x: 54, y: 28, size: 6.8, font: regular, color: gray });
    return await doc.save();
  }

  async function downloadPdf() {
    try {
      var bytes = await buildPdfBytes();
      var fn = slug(val("label-product")) + "-nutrition-label-" + currentLayout() + ".pdf";
      saveBlob(new Blob([bytes], { type: "application/pdf" }), fn);
      toast("PDF downloaded (" + fn + ")");
    } catch (e) {
      console.error(e);
      toast("Could not build the PDF: " + e.message);
    }
  }

  function downloadSvg() {
    var model = buildModel();
    var plan = planLabel(model);
    var svg = buildSvgString(plan);
    var fn = slug(val("label-product")) + "-nutrition-label-" + model.layout + ".svg";
    saveBlob(new Blob([svg], { type: "image/svg+xml" }), fn);
    toast("SVG downloaded (" + fn + ")");
  }

  function downloadPng() {
    var model = buildModel();
    var plan = planLabel(model);
    var svg = buildSvgString(plan);
    var img = new Image();
    var svgUrl = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
    img.onload = function () {
      var scale = Math.max(2, 1200 / plan.w);
      var canvas = document.createElement("canvas");
      canvas.width = Math.round(plan.w * scale);
      canvas.height = Math.round(plan.h * scale);
      var ctx = canvas.getContext("2d");
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      canvas.toBlob(function (blob) {
        if (!blob) { toast("Could not export PNG"); return; }
        var fn = slug(val("label-product")) + "-nutrition-label-" + model.layout + "-" + canvas.width + "px.png";
        saveBlob(blob, fn);
        toast("PNG downloaded (" + fn + ")");
      }, "image/png");
    };
    img.onerror = function () { toast("Could not render the PNG"); };
    img.src = svgUrl;
  }

  function printLabel() {
    var model = buildModel();
    var plan = planLabel(model);
    var svg = buildSvgString(plan);
    var frame = document.createElement("iframe");
    frame.style.position = "fixed";
    frame.style.right = "0"; frame.style.bottom = "0";
    frame.style.width = "0"; frame.style.height = "0"; frame.style.border = "0";
    document.body.appendChild(frame);
    var doc = frame.contentDocument || frame.contentWindow.document;
    doc.open();
    doc.write("<!doctype html><html><head><meta charset='utf-8'><title>" + esc(model.product + " — Nutrition Facts") + "</title><style>" +
      "body{margin:24px;background:#fff;font-family:Helvetica,Arial,sans-serif}" +
      "svg{width:" + plan.w + "pt;height:" + plan.h + "pt;display:block}" +
      "@page{margin:12mm}</style></head><body>" + svg + "</body></html>");
    doc.close();
    setTimeout(function () {
      try { frame.contentWindow.focus(); frame.contentWindow.print(); } catch (e) { console.error(e); }
      setTimeout(function () { if (frame.parentNode) frame.parentNode.removeChild(frame); }, 1500);
    }, 120);
  }

  // ---------- Recipe calculator ----------
  var recipe = { ingredients: [] };
  var uidSeq = 1;

  function blankPer100() {
    var o = {};
    KEYS.forEach(function (k) { o[k] = ""; });
    return o;
  }
  function newIngredient(preset) {
    var ing = { uid: uidSeq++, name: "", grams: "", dbId: "", per100: blankPer100() };
    if (preset) {
      ing.name = preset.name; ing.dbId = preset.id;
      KEYS.forEach(function (k) { ing.per100[k] = String(preset[k]); });
    }
    return ing;
  }
  function foodOptions(selectedId) {
    var cats = [];
    FOODS.forEach(function (f) { if (cats.indexOf(f.cat) < 0) cats.push(f.cat); });
    var html = '<option value="">— choose from sample database —</option>';
    cats.forEach(function (c) {
      html += '<optgroup label="' + esc(c) + '">';
      FOODS.forEach(function (f) {
        if (f.cat !== c) return;
        html += '<option value="' + esc(f.id) + '"' + (f.id === selectedId ? " selected" : "") + ">" + esc(f.name) + "</option>";
      });
      html += "</optgroup>";
    });
    return html;
  }
  function ingredientSummary(ing) {
    var g = Number(ing.grams) || 0;
    var kcal = g * (Number(ing.per100.kcal) || 0) / 100;
    var fat = g * (Number(ing.per100.fat) || 0) / 100;
    var carb = g * (Number(ing.per100.carb) || 0) / 100;
    var protein = g * (Number(ing.per100.protein) || 0) / 100;
    if (!(g > 0)) return "Enter grams";
    return F.fmt(Math.round(kcal * 10) / 10) + " kcal · " + F.fmt(Math.round(fat * 10) / 10) + " g fat · " + F.fmt(Math.round(carb * 10) / 10) + " g carb · " + F.fmt(Math.round(protein * 10) / 10) + " g protein";
  }

  function renderIngredientRows() {
    var host = $("ing-rows");
    if (!host) return;
    if (!recipe.ingredients.length) {
      host.innerHTML = '<p class="muted small">No ingredients yet. Add one below, or load the sample recipe.</p>';
      return;
    }
    var html = "";
    recipe.ingredients.forEach(function (ing, idx) {
      var fields = KEYS.map(function (k) {
        return '<label class="mini-field"><span>' + esc(KEY_LABEL[k]) + '</span>' +
          '<input type="number" min="0" step="any" inputmode="decimal" data-idx="' + idx + '" data-pk="' + k + '" value="' + esc(ing.per100[k]) + '" /></label>';
      }).join("");
      html += '<div class="ing-row" data-idx="' + idx + '">' +
        '<div class="ing-main">' +
          '<div class="field ing-name"><label>Ingredient name</label><input type="text" data-idx="' + idx + '" data-field="name" value="' + esc(ing.name) + '" placeholder="e.g. All-purpose flour" maxlength="80" /></div>' +
          '<div class="field ing-grams"><label>Weight (g)</label><input type="number" min="0" step="any" inputmode="decimal" data-idx="' + idx + '" data-field="grams" value="' + esc(ing.grams) + '" placeholder="250" /></div>' +
          '<div class="field ing-db"><label>Database</label><select data-idx="' + idx + '" data-action="pick-db" aria-label="Pick a sample ingredient">' + foodOptions(ing.dbId) + "</select></div>" +
          '<button type="button" class="btn-mini ing-remove" data-idx="' + idx + '" data-action="remove-row" aria-label="Remove ingredient">Remove</button>' +
        "</div>" +
        '<div class="ing-summary" data-idx="' + idx + '" data-role="summary">' + esc(ingredientSummary(ing)) + "</div>" +
        '<details class="ing-more"><summary>Nutrition per 100 g — edit or type from your spec sheet</summary><div class="mini-grid">' + fields + "</div></details>" +
      "</div>";
    });
    host.innerHTML = html;
    updateAllSummaries();
  }

  function updateAllSummaries() {
    recipe.ingredients.forEach(function (ing, idx) {
      var host = $("ing-rows");
      if (!host) return;
      var el = host.querySelector('[data-role="summary"][data-idx="' + idx + '"]');
      if (el) el.textContent = ingredientSummary(ing);
    });
  }

  function pickFoodIntoRow(idx, foodId) {
    var ing = recipe.ingredients[idx];
    if (!ing) return;
    var f = null;
    for (var i = 0; i < FOODS.length; i++) if (FOODS[i].id === foodId) { f = FOODS[i]; break; }
    ing.dbId = foodId;
    if (!f) return;
    if (!ing.name) ing.name = f.name;
    KEYS.forEach(function (k) { ing.per100[k] = String(f[k]); });
    // auto-check allergens suggested by the database
    (f.allergens || []).forEach(function (a) {
      var box = $("all-" + a);
      if (box) box.checked = true;
    });
    // update the row inputs in place
    var host = $("ing-rows");
    if (host) {
      var row = host.querySelector('.ing-row[data-idx="' + idx + '"]');
      if (row) {
        var nameInput = row.querySelector('[data-field="name"]');
        if (nameInput) nameInput.value = ing.name;
        KEYS.forEach(function (k) {
          var inp = row.querySelector('input[data-pk="' + k + '"]');
          if (inp) inp.value = ing.per100[k];
        });
      }
    }
    refreshRecipe();
  }

  function computeRecipe() {
    var rows = recipe.ingredients;
    var rawWeight = 0;
    var totals = {};
    KEYS.forEach(function (k) { totals[k] = 0; });
    rows.forEach(function (ing) {
      var g = Number(ing.grams) || 0;
      if (!(g > 0)) return;
      rawWeight += g;
      KEYS.forEach(function (k) { totals[k] += g * (Number(ing.per100[k]) || 0) / 100; });
    });
    var lossRaw = Number(val("recipe-loss"));
    var loss = isFinite(lossRaw) ? lossRaw : 0;
    if (loss < 0) loss = 0;
    if (loss > 95) loss = 95;
    var finalWeight = rawWeight * (1 - loss / 100);
    var servingG = Number(val("recipe-serving-g")) || 0;
    var servings = servingG > 0 && finalWeight > 0 ? finalWeight / servingG : 0;
    var perServing = {};
    KEYS.forEach(function (k) { perServing[k] = finalWeight > 0 ? totals[k] * servingG / finalWeight : 0; });
    return {
      rawWeight: rawWeight, loss: loss, finalWeight: finalWeight, servingG: servingG,
      servings: servings, totals: totals, perServing: perServing
    };
  }

  function ingredientStatement() {
    var rows = recipe.ingredients.filter(function (ing) { return (Number(ing.grams) || 0) > 0 && (ing.name || "").trim(); });
    rows.sort(function (a, b) { return (Number(b.grams) || 0) - (Number(a.grams) || 0); });
    if (!rows.length) return "Ingredients: —";
    return "Ingredients: " + rows.map(function (ing) { return ing.name.trim(); }).join(", ");
  }

  function containsStatement() {
    var list = [];
    ALLERGENS.forEach(function (a) {
      var box = $("all-" + a.key);
      if (box && box.checked) list.push(a.label);
    });
    if (!list.length) return "Contains: (no major allergens selected)";
    return "Contains: " + list.join(", ");
  }

  function renderRecipeSummary(r) {
    var comp = F.compute(r.perServing);
    var tbody = $("recipe-summary-body");
    if (!tbody) return;
    var html = "";
    comp.order.forEach(function (k) {
      var n = comp.nutrients[k];
      var totalTxt = F.fmt(Math.round(r.totals[k] * 100) / 100) + (n.unit === "kcal" ? " kcal" : " " + n.unit);
      var rawTxt = F.fmt(Math.round(r.perServing[k] * 100) / 100) + (n.unit === "kcal" ? " kcal" : " " + n.unit);
      var decTxt = F.fmt(n.rounded) + (n.unit === "kcal" ? " kcal" : " " + n.unit);
      var pct = n.pct === null ? "—" : F.fmt(n.pct) + "%";
      html += "<tr><td>" + esc(n.label) + '</td><td class="num">' + esc(totalTxt) + '</td><td class="num">' + esc(rawTxt) + '</td><td class="num"><strong>' + esc(decTxt) + "</strong></td><td class=\"num\">" + esc(pct) + "</td></tr>";
    });
    tbody.innerHTML = html;
  }

  function refreshRecipe() {
    var r = computeRecipe();
    var el;
    el = $("stat-raw-weight"); if (el) el.textContent = F.fmt(Math.round(r.rawWeight * 10) / 10) + " g";
    el = $("stat-loss"); if (el) el.textContent = F.fmt(r.loss) + " %";
    el = $("stat-final-weight"); if (el) el.textContent = F.fmt(Math.round(r.finalWeight * 10) / 10) + " g";
    el = $("stat-servings-batch"); if (el) el.textContent = r.servings > 0 ? String(Math.round(r.servings * 100) / 100) : "—";
    el = $("stat-per-serving-weight"); if (el) el.textContent = r.servingG > 0 ? F.fmt(r.servingG) + " g" : "—";

    el = $("ingredient-text"); if (el) el.textContent = ingredientStatement();
    el = $("contains-text"); if (el) el.textContent = containsStatement();
    renderRecipeSummary(r);
    return r;
  }

  function useRecipeForLabel() {
    var r = computeRecipe();
    if (!(r.rawWeight > 0) || !(r.servingG > 0)) {
      toast("Add at least one ingredient with grams and a serving size in grams first.");
      return;
    }
    var perServing = F.compute(r.perServing).nutrients;
    KEYS.forEach(function (k) {
      var inp = $("n-" + k);
      if (inp) inp.value = String(Math.round(r.perServing[k] * 1000) / 1000);
    });
    var servingsPerContainer = Math.round(r.servings * 10) / 10;
    $("lbl-servings").value = String(servingsPerContainer);
    $("lbl-serving-size").value = F.fmt(r.servingG);
    $("lbl-serving-unit").value = "g";
    var hh = val("recipe-household");
    if (hh) $("lbl-serving-household").value = hh;
    if (!$("label-product").value) $("label-product").value = val("recipe-name") || "Recipe";
    showTab("label");
    renderLabel();
    autosave();
    toast("Recipe nutrients loaded into the label — review serving size and servings per container.");
  }

  function addIngredient() {
    recipe.ingredients.push(newIngredient());
    renderIngredientRows();
    refreshRecipe();
    var host = $("ing-rows");
    var rows = host.querySelectorAll(".ing-row");
    if (rows.length) {
      var input = rows[rows.length - 1].querySelector('[data-field="name"]');
      if (input) input.focus();
    }
  }

  function loadSampleRecipe() {
    recipe.ingredients = [];
    uidSeq = 1;
    function add(id, grams) {
      var f = null;
      for (var i = 0; i < FOODS.length; i++) if (FOODS[i].id === id) f = FOODS[i];
      if (!f) return;
      var ing = newIngredient(f);
      ing.grams = String(grams);
      recipe.ingredients.push(ing);
    }
    add("all-purpose-flour", 180);
    add("butter-unsalted", 115);
    add("brown-sugar", 120);
    add("sugar-granulated", 60);
    add("egg-whole", 50);
    add("rolled-oats", 90);
    add("chocolate-chips", 100);
    add("vanilla-extract", 5);
    add("baking-soda", 3);
    add("salt", 2);
    $("recipe-name").value = "Oatmeal chocolate chip cookies";
    $("recipe-loss").value = "8";
    $("recipe-serving-g").value = "36";
    $("recipe-household").value = "1 cookie";
    // Set allergen checkboxes from the database picks
    ALLERGENS.forEach(function (a) { var b = $("all-" + a.key); if (b) b.checked = false; });
    recipe.ingredients.forEach(function (ing) {
      var f = null;
      for (var i = 0; i < FOODS.length; i++) if (FOODS[i].id === ing.dbId) f = FOODS[i];
      if (f) (f.allergens || []).forEach(function (a) { var b = $("all-" + a); if (b) b.checked = true; });
    });
    renderIngredientRows();
    refreshRecipe();
  }

  function loadSampleLabel() {
    $("label-product").value = "Oatmeal chocolate chip cookie";
    setLayout("vertical");
    $("lbl-servings").value = "12";
    $("lbl-serving-household").value = "1 cookie";
    $("lbl-serving-size").value = "30";
    $("lbl-serving-unit").value = "g";
    var sample = { kcal: 145, fat: 7.2, sat: 3.4, trans: 0.2, chol: 18, sodium: 105, carb: 18.6, fiber: 1.2, sugars: 10.4, added: 8.5, protein: 1.9, vitd: 0.2, calcium: 15, iron: 0.8, potassium: 60 };
    KEYS.forEach(function (k) { var el = $("n-" + k); if (el) el.value = sample[k]; });
    renderLabel();
    autosave();
    toast("Sample label loaded — edit any value");
  }

  // ---------- Tabs ----------
  function showTab(name) {
    var tabs = document.querySelectorAll(".tab[data-tab]");
    Array.prototype.forEach.call(tabs, function (b) {
      var on = b.getAttribute("data-tab") === name;
      b.classList.toggle("active", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
    ["label", "recipe", "rules"].forEach(function (n) {
      var p = $("panel-" + n);
      if (p) p.hidden = n !== name;
    });
  }

  // ---------- Capture / apply / JSON / autosave ----------
  function captureState() {
    var label = {
      product: val("label-product"),
      layout: currentLayout(),
      servings: val("lbl-servings"),
      household: val("lbl-serving-household"),
      metric: val("lbl-serving-size"),
      unit: val("lbl-serving-unit"),
      nutrients: {}
    };
    KEYS.forEach(function (k) { label.nutrients[k] = val("n-" + k); });
    var allergens = {};
    ALLERGENS.forEach(function (a) { var b = $("all-" + a.key); allergens[a.key] = !!(b && b.checked); });
    var ingredients = recipe.ingredients.map(function (ing) {
      var p = {};
      KEYS.forEach(function (k) { p[k] = ing.per100[k]; });
      return { name: ing.name, grams: ing.grams, dbId: ing.dbId, per100: p };
    });
    return {
      label: label,
      recipe: {
        name: val("recipe-name"),
        loss: val("recipe-loss"),
        servingG: val("recipe-serving-g"),
        household: val("recipe-household"),
        allergens: allergens,
        ingredients: ingredients
      }
    };
  }

  function applyState(state) {
    if (!state) return;
    var l = state.label || {};
    $("label-product").value = l.product || "";
    setLayout(l.layout || "vertical");
    $("lbl-servings").value = l.servings || "";
    $("lbl-serving-household").value = l.household || "";
    $("lbl-serving-size").value = l.metric || "";
    $("lbl-serving-unit").value = l.unit || "g";
    var ln = l.nutrients || {};
    KEYS.forEach(function (k) { var el = $("n-" + k); if (el) el.value = ln[k] == null ? "" : ln[k]; });

    var r = state.recipe || {};
    $("recipe-name").value = r.name || "";
    $("recipe-loss").value = r.loss == null ? "" : r.loss;
    $("recipe-serving-g").value = r.servingG || "";
    $("recipe-household").value = r.household || "";
    var al = r.allergens || {};
    ALLERGENS.forEach(function (a) { var b = $("all-" + a.key); if (b) b.checked = !!al[a.key]; });

    recipe.ingredients = [];
    uidSeq = 1;
    (r.ingredients || []).forEach(function (ing) {
      var it = newIngredient();
      it.name = ing.name || "";
      it.grams = ing.grams == null ? "" : String(ing.grams);
      it.dbId = ing.dbId || "";
      KEYS.forEach(function (k) { it.per100[k] = ing.per100 && ing.per100[k] != null ? String(ing.per100[k]) : ""; });
      recipe.ingredients.push(it);
    });
    renderIngredientRows();
    refreshRecipe();
    renderLabel();
  }

  var autosaveTimer = null;
  function autosave() {
    var box = $("autosave");
    if (!box || !box.checked) return;
    clearTimeout(autosaveTimer);
    autosaveTimer = setTimeout(function () {
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify({ app: APP_NAME, version: 1, savedAt: new Date().toISOString(), disclaimer: DISCLAIMER, state: captureState() }));
      } catch (e) { /* storage full or blocked */ }
    }, 150);
  }

  function saveJson() {
    var payload = {
      app: APP_NAME,
      version: 1,
      savedAt: new Date().toISOString(),
      disclaimer: DISCLAIMER,
      state: captureState()
    };
    var blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    saveBlob(blob, "nutrilabelorbit-backup.json");
    toast("JSON backup downloaded");
  }

  function loadJsonFile(file) {
    var reader = new FileReader();
    reader.onload = function () {
      try {
        var data = JSON.parse(String(reader.result));
        if (!data || data.app !== APP_NAME || !data.state) throw new Error("Not a NutriLabelOrbit backup");
        applyState(data.state);
        autosave();
        toast("Backup loaded");
      } catch (e) {
        toast("Could not load that JSON: " + e.message);
      }
    };
    reader.readAsText(file);
  }

  function clearLabel() {
    KEYS.forEach(function (k) { var el = $("n-" + k); if (el) el.value = ""; });
    $("lbl-servings").value = "1";
    $("lbl-serving-household").value = "";
    $("lbl-serving-size").value = "";
    $("label-product").value = "";
    setLayout("vertical");
    renderLabel();
    autosave();
    toast("Label fields cleared");
  }

  function clearRecipe() {
    recipe.ingredients = [];
    uidSeq = 1;
    ["recipe-name", "recipe-loss", "recipe-serving-g", "recipe-household"].forEach(function (id) { $(id).value = ""; });
    ALLERGENS.forEach(function (a) { var b = $("all-" + a.key); if (b) b.checked = false; });
    renderIngredientRows();
    refreshRecipe();
    autosave();
    toast("Recipe cleared");
  }

  // ---------- Event wiring ----------
  function bind() {
    document.querySelectorAll(".tab[data-tab]").forEach(function (b) {
      b.addEventListener("click", function () { showTab(b.getAttribute("data-tab")); });
    });

    // Label inputs
    var scope = document.querySelectorAll('#panel-label input[id], #panel-label select[id]');
    Array.prototype.forEach.call(scope, function (el) {
      if (el.type === "file") return;
      el.addEventListener("input", function () { renderLabel(); autosave(); });
      el.addEventListener("change", function () { renderLabel(); autosave(); });
    });

    $("dl-pdf").addEventListener("click", downloadPdf);
    $("dl-svg").addEventListener("click", downloadSvg);
    $("dl-png").addEventListener("click", downloadPng);
    $("print-label").addEventListener("click", printLabel);
    $("btn-sample-label").addEventListener("click", loadSampleLabel);
    $("btn-clear-label").addEventListener("click", clearLabel);

    // Recipe static fields
    ["recipe-name", "recipe-loss", "recipe-serving-g", "recipe-household"].forEach(function (id) {
      var el = $(id); if (!el) return;
      el.addEventListener("input", function () { refreshRecipe(); autosave(); });
    });
    ALLERGENS.forEach(function (a) {
      var b = $("all-" + a.key);
      if (b) b.addEventListener("change", function () { refreshRecipe(); autosave(); });
    });

    $("btn-add-ingredient").addEventListener("click", addIngredient);
    $("btn-sample-recipe").addEventListener("click", function () { loadSampleRecipe(); autosave(); toast("Sample recipe loaded"); });
    $("btn-clear-recipe").addEventListener("click", clearRecipe);
    $("btn-use-for-label").addEventListener("click", useRecipeForLabel);

    // Delegated events for dynamic ingredient rows
    var host = $("ing-rows");
    host.addEventListener("input", function (e) {
      var el = e.target;
      var idx = Number(el.getAttribute("data-idx"));
      var ing = recipe.ingredients[idx];
      if (!ing) return;
      if (el.hasAttribute("data-field")) {
        ing[el.getAttribute("data-field")] = el.value;
      } else if (el.hasAttribute("data-pk")) {
        ing.per100[el.getAttribute("data-pk")] = el.value;
      }
      updateAllSummaries();
      refreshRecipe();
      autosave();
    });
    host.addEventListener("change", function (e) {
      var el = e.target;
      if (el.getAttribute("data-action") === "pick-db") {
        var idx = Number(el.getAttribute("data-idx"));
        pickFoodIntoRow(idx, el.value);
        refreshRecipe();
        autosave();
      }
    });
    host.addEventListener("click", function (e) {
      var el = e.target;
      if (el.getAttribute("data-action") === "remove-row") {
        var idx = Number(el.getAttribute("data-idx"));
        recipe.ingredients.splice(idx, 1);
        renderIngredientRows();
        refreshRecipe();
        autosave();
      }
    });

    // JSON
    $("save-json").addEventListener("click", saveJson);
    $("load-json").addEventListener("click", function () { $("json-file").click(); });
    $("json-file").addEventListener("change", function () {
      if (this.files && this.files[0]) { loadJsonFile(this.files[0]); this.value = ""; }
    });
    $("autosave").addEventListener("change", function () { if (this.checked) autosave(); });
  }

  function init() {
    bind();
    renderIngredientRows();
    refreshRecipe();
    renderLabel();

    // restore autosave (if present)
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (raw && $("autosave").checked) {
        var data = JSON.parse(raw);
        if (data && data.app === APP_NAME && data.state) applyState(data.state);
      }
    } catch (e) { /* ignore */ }

    // deep link tabs
    var h = (location.hash || "").replace("#", "");
    if (h === "recipe" || h === "rules" || h === "tool") showTab(h === "tool" ? "label" : h);
  }

  // expose a small test surface
  window.NutriLabelOrbit = {
    buildModel: buildModel,
    planLabel: planLabel,
    buildSvgString: buildSvgString,
    computeRecipe: computeRecipe,
    ingredientStatement: ingredientStatement,
    containsStatement: containsStatement,
    DISCLAIMER: DISCLAIMER
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
