/* NutriLabelOrbit — FDA 21 CFR 101.9 reference rounding and % Daily Value rules.
   Pure functions, no DOM. Loaded in the browser as window.FdaRules and in Node
   tests via require(). Rules are a helper only — see the disclaimer. */
(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.FdaRules = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  /* Daily Reference Values (DRV) / Reference Daily Intakes (RDI) for adults and
     children 4+ years, based on a 2,000 calorie diet — 21 CFR 101.9(c)(9) and
     (c)(8)(iv). */
  var DV = {
    fat: 78,
    sat: 20,
    chol: 300,
    sodium: 2300,
    carb: 275,
    fiber: 28,
    added: 50,
    protein: 50,
    vitd: 20,
    calcium: 1300,
    iron: 18,
    potassium: 4700
  };

  function num(v) {
    var n = Number(v);
    return isFinite(n) && n > 0 ? n : 0;
  }

  /* Round to the nearest increment, half up, with a small float tolerance. */
  function roundInc(x, inc) {
    var v = Math.round(x * 1e6) / 1e6;
    var k = Math.floor(v / inc + 0.5000001);
    return Math.round(k * inc * 1e6) / 1e6;
  }

  /* 21 CFR 101.9(c)(1): nearest 5 kcal up to and including 50 kcal, nearest
     10 kcal above 50 kcal; less than 5 kcal may be expressed as zero. */
  function roundCalories(v) {
    if (!(v > 0) || v < 5) return 0;
    if (v <= 50) return roundInc(v, 5);
    return roundInc(v, 10);
  }

  /* 21 CFR 101.9(c)(2): less than 0.5 g -> 0; below 5 g -> nearest 0.5 g;
     above 5 g -> nearest 1 g. Same increments for saturated fat (c)(2)(i) and
     trans fat (c)(2)(ii). */
  function roundFat(v) {
    if (!(v > 0) || v < 0.5) return 0;
    if (v < 5) return roundInc(v, 0.5);
    return roundInc(v, 1);
  }

  /* 21 CFR 101.9(c)(3): nearest 5 mg; less than 2 mg may be expressed as zero
     (2 to 5 mg may be stated as "less than 5 mg"). */
  function roundCholesterol(v) {
    if (!(v > 0) || v < 2) return 0;
    return roundInc(v, 5);
  }

  /* 21 CFR 101.9(c)(4): zero below 5 mg; nearest 5 mg for 5-140 mg; nearest
     10 mg above 140 mg. */
  function roundSodium(v) {
    if (!(v > 0) || v < 5) return 0;
    if (v <= 140) return roundInc(v, 5);
    return roundInc(v, 10);
  }

  /* 21 CFR 101.9(c)(6), (c)(6)(i)-(iii), (c)(7): nearest gram; less than 0.5 g
     may be expressed as zero (less than 1 g may be stated as "less than 1 g"). */
  function roundGrams(v) {
    if (!(v > 0) || v < 0.5) return 0;
    return roundInc(v, 1);
  }

  /* Vitamins and minerals — helper levels: vitamin D nearest 1 mcg, calcium
     nearest 10 mg, iron nearest 0.1 mg, potassium nearest 1 mg. */
  function roundVitD(v) {
    if (!(v > 0) || v < 0.5) return 0;
    return roundInc(v, 1);
  }
  function roundCalcium(v) {
    if (!(v > 0) || v < 5) return 0;
    return roundInc(v, 10);
  }
  function roundIron(v) {
    if (!(v > 0) || v < 0.05) return 0;
    return roundInc(v, 0.1);
  }
  function roundPotassium(v) {
    if (!(v > 0) || v < 0.5) return 0;
    return roundInc(v, 1);
  }

  /* 21 CFR 101.9(c)(8)(iii): nearest 2-percent increment up to and including
     10%; nearest 5-percent increment above 10% up to 50%; nearest 10-percent
     increment above 50%. Amounts below 2% DV need not be declared. */
  function pctVitamin(p) {
    /* Below 2% of the RDI the amount/percent need not be declared and may be
       stated as zero, so values under 2% are displayed as 0%. */
    if (!(p > 0) || p < 2) return 0;
    if (p <= 10) return roundInc(p, 2);
    if (p <= 50) return roundInc(p, 5);
    return roundInc(p, 10);
  }

  /* Macronutrient %DV — 21 CFR 101.9(d)(7)(ii): nearest whole percent. */
  function pctMacro(p) {
    if (!(p > 0)) return 0;
    return Math.round(p);
  }

  var DEFS = [
    {
      key: "kcal", label: "Calories", unit: "kcal", dv: null, showPct: false,
      round: roundCalories, ref: "21 CFR 101.9(c)(1)",
      basis: "<5 kcal to 0; 50 kcal or less to the nearest 5 kcal; above 50 kcal to the nearest 10 kcal"
    },
    {
      key: "fat", label: "Total Fat", unit: "g", dv: 78, showPct: true,
      round: roundFat, ref: "21 CFR 101.9(c)(2)",
      basis: "<0.5 g to 0; below 5 g to the nearest 0.5 g; above 5 g to the nearest 1 g"
    },
    {
      key: "sat", label: "Saturated Fat", unit: "g", dv: 20, showPct: true,
      round: roundFat, ref: "21 CFR 101.9(c)(2)(i)",
      basis: "<0.5 g to 0; below 5 g to the nearest 0.5 g; above 5 g to the nearest 1 g"
    },
    {
      key: "trans", label: "Trans Fat", unit: "g", dv: null, showPct: false,
      round: roundFat, ref: "21 CFR 101.9(c)(2)(ii)",
      basis: "<0.5 g to 0; below 5 g to the nearest 0.5 g; above 5 g to the nearest 1 g (no %DV)"
    },
    {
      key: "chol", label: "Cholesterol", unit: "mg", dv: 300, showPct: true,
      round: roundCholesterol, ref: "21 CFR 101.9(c)(3)",
      basis: "nearest 5 mg; <2 mg to 0 (2-5 mg may state \"less than 5 mg\")"
    },
    {
      key: "sodium", label: "Sodium", unit: "mg", dv: 2300, showPct: true,
      round: roundSodium, ref: "21 CFR 101.9(c)(4)",
      basis: "<5 mg to 0; 5-140 mg to the nearest 5 mg; above 140 mg to the nearest 10 mg"
    },
    {
      key: "carb", label: "Total Carbohydrate", unit: "g", dv: 275, showPct: true,
      round: roundGrams, ref: "21 CFR 101.9(c)(6)",
      basis: "nearest 1 g; <0.5 g to 0 (<1 g may state \"less than 1 g\")"
    },
    {
      key: "fiber", label: "Dietary Fiber", unit: "g", dv: 28, showPct: true,
      round: roundGrams, ref: "21 CFR 101.9(c)(6)(i)",
      basis: "nearest 1 g; <0.5 g to 0 (<1 g may state \"less than 1 g\")"
    },
    {
      key: "sugars", label: "Total Sugars", unit: "g", dv: null, showPct: false,
      round: roundGrams, ref: "21 CFR 101.9(c)(6)(ii)",
      basis: "nearest 1 g; <0.5 g to 0 (no %DV)"
    },
    {
      key: "added", label: "Added Sugars", unit: "g", dv: 50, showPct: true,
      round: roundGrams, ref: "21 CFR 101.9(c)(6)(iii)",
      basis: "nearest 1 g; <0.5 g to 0"
    },
    {
      key: "protein", label: "Protein", unit: "g", dv: 50, showPct: false, optionalPct: true,
      round: roundGrams, ref: "21 CFR 101.9(c)(7)",
      basis: "nearest 1 g; <0.5 g to 0. %DV is optional — declare only with a protein claim"
    },
    {
      key: "vitd", label: "Vitamin D", unit: "mcg", dv: 20, showPct: true, pctKind: "vitamin",
      round: roundVitD, ref: "21 CFR 101.9(c)(8)(iii)-(iv)",
      basis: "nearest 1 mcg; %DV to nearest 2% up to 10%, nearest 5% to 50%, nearest 10% above 50%; below 2% DV may be shown as 0%"
    },
    {
      key: "calcium", label: "Calcium", unit: "mg", dv: 1300, showPct: true, pctKind: "vitamin",
      round: roundCalcium, ref: "21 CFR 101.9(c)(8)(iii)-(iv)",
      basis: "nearest 10 mg; %DV to nearest 2% up to 10%, nearest 5% to 50%, nearest 10% above 50%; below 2% DV may be shown as 0%"
    },
    {
      key: "iron", label: "Iron", unit: "mg", dv: 18, showPct: true, pctKind: "vitamin",
      round: roundIron, ref: "21 CFR 101.9(c)(8)(iii)-(iv)",
      basis: "nearest 0.1 mg; %DV to nearest 2% up to 10%, nearest 5% to 50%, nearest 10% above 50%; below 2% DV may be shown as 0%"
    },
    {
      key: "potassium", label: "Potassium", unit: "mg", dv: 4700, showPct: true, pctKind: "vitamin",
      round: roundPotassium, ref: "21 CFR 101.9(c)(8)(iii)-(iv)",
      basis: "nearest 1 mg; %DV to nearest 2% up to 10%, nearest 5% to 50%, nearest 10% above 50%; below 2% DV may be shown as 0%"
    }
  ];

  var BY_KEY = {};
  DEFS.forEach(function (d) { BY_KEY[d.key] = d; });

  /* Trim trailing zeros: 8 -> "8", 0.5 -> "0.5", 1.25 -> "1.25". */
  function fmt(v) {
    if (!isFinite(v) || v === 0) return "0";
    var r = Math.round(v * 100) / 100;
    if (Math.abs(r - Math.round(r)) < 1e-9) return String(Math.round(r));
    return String(r).replace(/0+$/, "").replace(/\.$/, "");
  }

  /* The nutrient line as it is written on a Vertical label. */
  function rowText(key, value) {
    var v = fmt(value);
    switch (key) {
      case "kcal": return "Calories";
      case "fat": return "Total Fat " + v + "g";
      case "sat": return "Saturated Fat " + v + "g";
      case "trans": return "Trans Fat " + v + "g";
      case "chol": return "Cholesterol " + v + "mg";
      case "sodium": return "Sodium " + v + "mg";
      case "carb": return "Total Carbohydrate " + v + "g";
      case "fiber": return "Dietary Fiber " + v + "g";
      case "sugars": return "Total Sugars " + v + "g";
      case "added": return "Includes " + v + "g Added Sugars";
      case "protein": return "Protein " + v + "g";
      case "vitd": return "Vitamin D " + v + "mcg";
      case "calcium": return "Calcium " + v + "mg";
      case "iron": return "Iron " + v + "mg";
      case "potassium": return "Potassium " + v + "mg";
    }
    return BY_KEY[key].label + " " + v + BY_KEY[key].unit;
  }

  function pctText(pct) {
    if (pct === null || pct === undefined) return "";
    return fmt(pct) + "%";
  }

  /* Compute declared amounts, %DV and the basis for every nutrient. */
  function compute(raw) {
    raw = raw || {};
    var nutrients = {};
    DEFS.forEach(function (d) {
      var r = num(raw[d.key]);
      var rounded = d.round(r);
      var pct = null;
      var pctRaw = null;
      if (d.dv) {
        pctRaw = (r / d.dv) * 100;
        pct = d.pctKind === "vitamin" ? pctVitamin(pctRaw) : pctMacro(pctRaw);
      }
      nutrients[d.key] = {
        key: d.key,
        label: d.label,
        unit: d.unit,
        raw: r,
        rounded: rounded,
        pct: pct,
        pctRaw: pctRaw,
        dv: d.dv,
        showPct: d.showPct,
        optionalPct: !!d.optionalPct,
        ref: d.ref,
        basis: d.basis,
        rowText: rowText(d.key, rounded)
      };
    });
    return { nutrients: nutrients, order: DEFS.map(function (d) { return d.key; }) };
  }

  /* Daily Values table for the rules panel. */
  var DV_TABLE = [
    { label: "Total Fat", value: "78 g", ref: "101.9(c)(9)" },
    { label: "Saturated Fat", value: "20 g", ref: "101.9(c)(9)" },
    { label: "Cholesterol", value: "300 mg", ref: "101.9(c)(9)" },
    { label: "Sodium", value: "2,300 mg", ref: "101.9(c)(9)" },
    { label: "Total Carbohydrate", value: "275 g", ref: "101.9(c)(9)" },
    { label: "Dietary Fiber", value: "28 g", ref: "101.9(c)(9)" },
    { label: "Added Sugars", value: "50 g", ref: "101.9(c)(9)" },
    { label: "Protein", value: "50 g", ref: "101.9(c)(7)(iii)" },
    { label: "Vitamin D", value: "20 mcg", ref: "101.9(c)(8)(iv)" },
    { label: "Calcium", value: "1,300 mg", ref: "101.9(c)(8)(iv)" },
    { label: "Iron", value: "18 mg", ref: "101.9(c)(8)(iv)" },
    { label: "Potassium", value: "4,700 mg", ref: "101.9(c)(8)(iv)" }
  ];

  return {
    DV: DV,
    DEFS: DEFS,
    DV_TABLE: DV_TABLE,
    round: {
      calories: roundCalories, fat: roundFat, chol: roundCholesterol, sodium: roundSodium,
      grams: roundGrams, vitd: roundVitD, calcium: roundCalcium, iron: roundIron, potassium: roundPotassium
    },
    pct: { macro: pctMacro, vitamin: pctVitamin },
    fmt: fmt,
    rowText: rowText,
    pctText: pctText,
    compute: compute
  };
});
