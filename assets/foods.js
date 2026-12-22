/* NutriLabelOrbit — built-in sample ingredient database.
   Reference values per 100 g of edible portion, compiled from USDA FoodData
   Central (public domain) typical entries, rounded for use as starting points.
   Replace with your supplier's spec sheet or lab analysis for a final label. */
(function (root) {
  "use strict";

  root.NutriAllergens = [
    { key: "milk", label: "Milk" },
    { key: "eggs", label: "Eggs" },
    { key: "fish", label: "Fish" },
    { key: "shellfish", label: "Crustacean shellfish" },
    { key: "treenuts", label: "Tree nuts" },
    { key: "peanuts", label: "Peanuts" },
    { key: "wheat", label: "Wheat" },
    { key: "soy", label: "Soybeans" },
    { key: "sesame", label: "Sesame" }
  ];

  root.NutriFoods = [
    /* ---- Grains & baking ---- */
    { id: "all-purpose-flour", name: "All-purpose flour, enriched", cat: "Grains & baking", kcal: 364, fat: 0.98, sat: 0.155, trans: 0, chol: 0, sodium: 2, carb: 76.31, fiber: 2.7, sugars: 0.27, added: 0, protein: 10.42, vitd: 0, calcium: 15, iron: 4.64, potassium: 107, allergens: ["wheat"] },
    { id: "whole-wheat-flour", name: "Whole wheat flour", cat: "Grains & baking", kcal: 340, fat: 2.5, sat: 0.43, trans: 0, chol: 0, sodium: 2, carb: 71.97, fiber: 10.7, sugars: 0.41, added: 0, protein: 13.21, vitd: 0, calcium: 34, iron: 3.6, potassium: 405, allergens: ["wheat"] },
    { id: "rolled-oats", name: "Rolled oats, old-fashioned", cat: "Grains & baking", kcal: 379, fat: 6.52, sat: 1.217, trans: 0, chol: 0, sodium: 6, carb: 67.7, fiber: 10.1, sugars: 0.99, added: 0, protein: 13.15, vitd: 0, calcium: 52, iron: 4.25, potassium: 362, allergens: [] },
    { id: "white-rice", name: "White rice, long-grain, raw", cat: "Grains & baking", kcal: 365, fat: 0.66, sat: 0.18, trans: 0, chol: 0, sodium: 5, carb: 80.13, fiber: 1.3, sugars: 0.12, added: 0, protein: 7.13, vitd: 0, calcium: 28, iron: 4.31, potassium: 115, allergens: [] },
    { id: "pasta-dry", name: "Pasta, dry, enriched", cat: "Grains & baking", kcal: 371, fat: 1.51, sat: 0.277, trans: 0, chol: 0, sodium: 6, carb: 74.67, fiber: 3.2, sugars: 2.67, added: 0, protein: 13.04, vitd: 0, calcium: 21, iron: 3.62, potassium: 223, allergens: ["wheat"] },
    { id: "cornstarch", name: "Cornstarch", cat: "Grains & baking", kcal: 381, fat: 0.05, sat: 0.009, trans: 0, chol: 0, sodium: 9, carb: 91.27, fiber: 0.9, sugars: 0, added: 0, protein: 0.26, vitd: 0, calcium: 2, iron: 0.47, potassium: 3, allergens: [] },
    { id: "white-bread", name: "White bread", cat: "Grains & baking", kcal: 266, fat: 3.3, sat: 0.71, trans: 0, chol: 0, sodium: 490, carb: 49.4, fiber: 2.7, sugars: 5.7, added: 4, protein: 8.85, vitd: 0, calcium: 120, iron: 3.61, potassium: 115, allergens: ["wheat"] },
    { id: "baking-soda", name: "Baking soda", cat: "Grains & baking", kcal: 0, fat: 0, sat: 0, trans: 0, chol: 0, sodium: 27360, carb: 0, fiber: 0, sugars: 0, added: 0, protein: 0, vitd: 0, calcium: 0, iron: 0, potassium: 0, allergens: [] },
    { id: "salt", name: "Salt, table", cat: "Grains & baking", kcal: 0, fat: 0, sat: 0, trans: 0, chol: 0, sodium: 38758, carb: 0, fiber: 0, sugars: 0, added: 0, protein: 0, vitd: 0, calcium: 0, iron: 0, potassium: 0, allergens: [] },
    { id: "vanilla-extract", name: "Vanilla extract", cat: "Grains & baking", kcal: 288, fat: 0.06, sat: 0.01, trans: 0, chol: 0, sodium: 9, carb: 12.65, fiber: 0, sugars: 12.65, added: 12.65, protein: 0.06, vitd: 0, calcium: 11, iron: 0.12, potassium: 148, allergens: [] },
    { id: "cocoa-powder", name: "Cocoa powder, unsweetened", cat: "Grains & baking", kcal: 228, fat: 13.7, sat: 8.07, trans: 0, chol: 0, sodium: 21, carb: 57.9, fiber: 37, sugars: 1.75, added: 0, protein: 19.6, vitd: 0, calcium: 128, iron: 13.86, potassium: 1524, allergens: [] },
    { id: "chocolate-chips", name: "Semi-sweet chocolate chips", cat: "Grains & baking", kcal: 480, fat: 28, sat: 17, trans: 0, chol: 0, sodium: 15, carb: 63, fiber: 5.9, sugars: 52, added: 45, protein: 5.2, vitd: 0, calcium: 66, iron: 4, potassium: 500, allergens: ["soy"] },

    /* ---- Dairy & eggs ---- */
    { id: "butter-salted", name: "Butter, salted", cat: "Dairy & eggs", kcal: 717, fat: 81.11, sat: 50.49, trans: 3.3, chol: 215, sodium: 643, carb: 0.06, fiber: 0, sugars: 0.06, added: 0, protein: 0.85, vitd: 1.5, calcium: 24, iron: 0.02, potassium: 24, allergens: ["milk"] },
    { id: "butter-unsalted", name: "Butter, unsalted", cat: "Dairy & eggs", kcal: 717, fat: 81.11, sat: 50.49, trans: 3.3, chol: 215, sodium: 11, carb: 0.06, fiber: 0, sugars: 0.06, added: 0, protein: 0.85, vitd: 1.5, calcium: 24, iron: 0.02, potassium: 24, allergens: ["milk"] },
    { id: "heavy-cream", name: "Heavy whipping cream", cat: "Dairy & eggs", kcal: 340, fat: 36.08, sat: 22.36, trans: 1.45, chol: 113, sodium: 38, carb: 2.79, fiber: 0, sugars: 2.79, added: 0, protein: 2.84, vitd: 0.5, calcium: 66, iron: 0.03, potassium: 104, allergens: ["milk"] },
    { id: "whole-milk", name: "Milk, whole", cat: "Dairy & eggs", kcal: 61, fat: 3.25, sat: 1.865, trans: 0.105, chol: 10, sodium: 43, carb: 4.8, fiber: 0, sugars: 5.05, added: 0, protein: 3.15, vitd: 1.2, calcium: 113, iron: 0.03, potassium: 132, allergens: ["milk"] },
    { id: "greek-yogurt", name: "Greek yogurt, plain, nonfat", cat: "Dairy & eggs", kcal: 59, fat: 0.39, sat: 0.117, trans: 0.01, chol: 5, sodium: 36, carb: 3.6, fiber: 0, sugars: 3.24, added: 0, protein: 10.19, vitd: 0, calcium: 110, iron: 0.07, potassium: 141, allergens: ["milk"] },
    { id: "cheddar", name: "Cheddar cheese", cat: "Dairy & eggs", kcal: 403, fat: 33.14, sat: 18.87, trans: 0.9, chol: 99, sodium: 621, carb: 3.09, fiber: 0, sugars: 0.48, added: 0, protein: 24.9, vitd: 0.6, calcium: 721, iron: 0.68, potassium: 98, allergens: ["milk"] },
    { id: "mozzarella", name: "Mozzarella, part-skim", cat: "Dairy & eggs", kcal: 254, fat: 15.92, sat: 10, trans: 0.5, chol: 49, sodium: 619, carb: 2.77, fiber: 0, sugars: 1.13, added: 0, protein: 24.26, vitd: 0.4, calcium: 782, iron: 0.44, potassium: 95, allergens: ["milk"] },
    { id: "egg-whole", name: "Egg, whole, raw", cat: "Dairy & eggs", kcal: 143, fat: 9.51, sat: 3.126, trans: 0.038, chol: 372, sodium: 142, carb: 0.72, fiber: 0, sugars: 0.37, added: 0, protein: 12.56, vitd: 2, calcium: 56, iron: 1.75, potassium: 138, allergens: ["eggs"] },
    { id: "egg-white", name: "Egg white, raw", cat: "Dairy & eggs", kcal: 52, fat: 0.17, sat: 0, trans: 0, chol: 0, sodium: 166, carb: 0.73, fiber: 0, sugars: 0.71, added: 0, protein: 10.9, vitd: 0, calcium: 7, iron: 0.08, potassium: 163, allergens: ["eggs"] },
    { id: "cottage-cheese", name: "Cottage cheese, 1% milkfat", cat: "Dairy & eggs", kcal: 72, fat: 1.02, sat: 0.65, trans: 0.02, chol: 4, sodium: 321, carb: 2.72, fiber: 0, sugars: 2.72, added: 0, protein: 12.39, vitd: 0, calcium: 86, iron: 0.07, potassium: 137, allergens: ["milk"] },

    /* ---- Fats & oils ---- */
    { id: "olive-oil", name: "Olive oil, extra virgin", cat: "Fats & oils", kcal: 884, fat: 100, sat: 13.81, trans: 0, chol: 0, sodium: 2, carb: 0, fiber: 0, sugars: 0, added: 0, protein: 0, vitd: 0, calcium: 1, iron: 0.56, potassium: 1, allergens: [] },
    { id: "canola-oil", name: "Canola oil", cat: "Fats & oils", kcal: 884, fat: 100, sat: 7.37, trans: 0.4, chol: 0, sodium: 0, carb: 0, fiber: 0, sugars: 0, added: 0, protein: 0, vitd: 0, calcium: 0, iron: 0, potassium: 0, allergens: [] },
    { id: "coconut-oil", name: "Coconut oil", cat: "Fats & oils", kcal: 892, fat: 99.06, sat: 82.48, trans: 0.03, chol: 0, sodium: 0, carb: 0, fiber: 0, sugars: 0, added: 0, protein: 0, vitd: 0, calcium: 1, iron: 0.05, potassium: 1, allergens: [] },

    /* ---- Sweeteners ---- */
    { id: "sugar-granulated", name: "Sugar, granulated", cat: "Sweeteners", kcal: 387, fat: 0, sat: 0, trans: 0, chol: 0, sodium: 1, carb: 100, fiber: 0, sugars: 100, added: 100, protein: 0, vitd: 0, calcium: 1, iron: 0.05, potassium: 2, allergens: [] },
    { id: "brown-sugar", name: "Brown sugar, packed", cat: "Sweeteners", kcal: 380, fat: 0, sat: 0, trans: 0, chol: 0, sodium: 28, carb: 98.09, fiber: 0, sugars: 97.02, added: 97.02, protein: 0.12, vitd: 0, calcium: 83, iron: 0.71, potassium: 133, allergens: [] },
    { id: "honey", name: "Honey", cat: "Sweeteners", kcal: 304, fat: 0, sat: 0, trans: 0, chol: 0, sodium: 4, carb: 82.4, fiber: 0.2, sugars: 82.12, added: 82.12, protein: 0.3, vitd: 0, calcium: 6, iron: 0.42, potassium: 52, allergens: [] },
    { id: "maple-syrup", name: "Maple syrup", cat: "Sweeteners", kcal: 260, fat: 0.06, sat: 0.01, trans: 0, chol: 0, sodium: 12, carb: 67.04, fiber: 0, sugars: 60.36, added: 60.36, protein: 0.04, vitd: 0, calcium: 102, iron: 0.11, potassium: 212, allergens: [] },

    /* ---- Nuts & seeds ---- */
    { id: "almonds", name: "Almonds", cat: "Nuts & seeds", kcal: 579, fat: 49.93, sat: 3.8, trans: 0.02, chol: 0, sodium: 1, carb: 21.55, fiber: 12.5, sugars: 4.35, added: 0, protein: 21.15, vitd: 0, calcium: 269, iron: 3.71, potassium: 733, allergens: ["treenuts"] },
    { id: "walnuts", name: "Walnuts", cat: "Nuts & seeds", kcal: 654, fat: 65.21, sat: 6.13, trans: 0.02, chol: 0, sodium: 2, carb: 13.71, fiber: 6.7, sugars: 2.61, added: 0, protein: 15.23, vitd: 0, calcium: 98, iron: 2.91, potassium: 441, allergens: ["treenuts"] },
    { id: "peanuts", name: "Peanuts, dry roasted, unsalted", cat: "Nuts & seeds", kcal: 587, fat: 49.66, sat: 6.89, trans: 0, chol: 0, sodium: 3, carb: 21.26, fiber: 8.4, sugars: 4.9, added: 0, protein: 24.35, vitd: 0, calcium: 58, iron: 2.58, potassium: 634, allergens: ["peanuts"] },
    { id: "peanut-butter", name: "Peanut butter, creamy", cat: "Nuts & seeds", kcal: 588, fat: 50, sat: 10.3, trans: 0, chol: 0, sodium: 429, carb: 20, fiber: 6, sugars: 9, added: 3, protein: 25, vitd: 0, calcium: 43, iron: 1.9, potassium: 649, allergens: ["peanuts"] },
    { id: "sesame-seeds", name: "Sesame seeds", cat: "Nuts & seeds", kcal: 573, fat: 50, sat: 7, trans: 0.14, chol: 0, sodium: 11, carb: 23.45, fiber: 11.8, sugars: 0.3, added: 0, protein: 17.73, vitd: 0, calcium: 975, iron: 14.55, potassium: 468, allergens: ["sesame"] },
    { id: "chia-seeds", name: "Chia seeds", cat: "Nuts & seeds", kcal: 486, fat: 30.74, sat: 3.33, trans: 0.1, chol: 0, sodium: 16, carb: 42.12, fiber: 34.4, sugars: 0, added: 0, protein: 16.54, vitd: 0, calcium: 631, iron: 7.72, potassium: 407, allergens: [] },

    /* ---- Fruits & vegetables ---- */
    { id: "banana", name: "Banana, raw", cat: "Fruits & vegetables", kcal: 89, fat: 0.33, sat: 0.112, trans: 0.005, chol: 0, sodium: 1, carb: 22.84, fiber: 2.6, sugars: 12.23, added: 0, protein: 1.09, vitd: 0, calcium: 5, iron: 0.26, potassium: 358, allergens: [] },
    { id: "apple", name: "Apple, raw", cat: "Fruits & vegetables", kcal: 52, fat: 0.17, sat: 0.028, trans: 0, chol: 0, sodium: 1, carb: 13.81, fiber: 2.4, sugars: 10.39, added: 0, protein: 0.26, vitd: 0, calcium: 6, iron: 0.12, potassium: 107, allergens: [] },
    { id: "strawberries", name: "Strawberries, raw", cat: "Fruits & vegetables", kcal: 32, fat: 0.3, sat: 0.015, trans: 0, chol: 0, sodium: 1, carb: 7.68, fiber: 2, sugars: 4.89, added: 0, protein: 0.67, vitd: 0, calcium: 16, iron: 0.41, potassium: 153, allergens: [] },
    { id: "blueberries", name: "Blueberries, raw", cat: "Fruits & vegetables", kcal: 57, fat: 0.33, sat: 0.028, trans: 0, chol: 0, sodium: 1, carb: 14.49, fiber: 2.4, sugars: 9.96, added: 0, protein: 0.74, vitd: 0, calcium: 6, iron: 0.28, potassium: 77, allergens: [] },
    { id: "carrot", name: "Carrot, raw", cat: "Fruits & vegetables", kcal: 41, fat: 0.24, sat: 0.037, trans: 0, chol: 0, sodium: 69, carb: 9.58, fiber: 2.8, sugars: 4.74, added: 0, protein: 0.93, vitd: 0, calcium: 33, iron: 0.3, potassium: 320, allergens: [] },
    { id: "potato", name: "Potato, raw, flesh", cat: "Fruits & vegetables", kcal: 77, fat: 0.09, sat: 0.028, trans: 0, chol: 0, sodium: 6, carb: 17.49, fiber: 2.2, sugars: 0.82, added: 0, protein: 2.05, vitd: 0, calcium: 12, iron: 0.81, potassium: 425, allergens: [] },
    { id: "onion", name: "Onion, raw", cat: "Fruits & vegetables", kcal: 40, fat: 0.1, sat: 0.042, trans: 0, chol: 0, sodium: 4, carb: 9.34, fiber: 1.7, sugars: 4.24, added: 0, protein: 1.1, vitd: 0, calcium: 23, iron: 0.21, potassium: 146, allergens: [] },
    { id: "tomato", name: "Tomato, raw", cat: "Fruits & vegetables", kcal: 18, fat: 0.2, sat: 0.028, trans: 0, chol: 0, sodium: 5, carb: 3.89, fiber: 1.2, sugars: 2.63, added: 0, protein: 0.88, vitd: 0, calcium: 10, iron: 0.27, potassium: 237, allergens: [] },
    { id: "garlic", name: "Garlic, raw", cat: "Fruits & vegetables", kcal: 149, fat: 0.5, sat: 0.089, trans: 0, chol: 0, sodium: 17, carb: 33.06, fiber: 2.1, sugars: 1, added: 0, protein: 6.36, vitd: 0, calcium: 181, iron: 1.7, potassium: 401, allergens: [] },

    /* ---- Meat, fish & beans ---- */
    { id: "chicken-breast", name: "Chicken breast, raw, skinless", cat: "Meat, fish & beans", kcal: 120, fat: 2.62, sat: 0.563, trans: 0.015, chol: 73, sodium: 45, carb: 0, fiber: 0, sugars: 0, added: 0, protein: 22.5, vitd: 0.1, calcium: 5, iron: 0.37, potassium: 334, allergens: [] },
    { id: "ground-beef", name: "Ground beef, 80% lean, raw", cat: "Meat, fish & beans", kcal: 254, fat: 20, sat: 7.67, trans: 1.1, chol: 71, sodium: 66, carb: 0, fiber: 0, sugars: 0, added: 0, protein: 17.17, vitd: 0.1, calcium: 14, iron: 1.94, potassium: 290, allergens: [] },
    { id: "salmon", name: "Salmon, Atlantic, raw", cat: "Meat, fish & beans", kcal: 208, fat: 13.42, sat: 3.05, trans: 0.6, chol: 55, sodium: 59, carb: 0, fiber: 0, sugars: 0, added: 0, protein: 20.42, vitd: 11, calcium: 9, iron: 0.34, potassium: 363, allergens: ["fish"] },
    { id: "shrimp", name: "Shrimp, raw", cat: "Meat, fish & beans", kcal: 85, fat: 0.51, sat: 0.1, trans: 0.02, chol: 161, sodium: 119, carb: 0, fiber: 0, sugars: 0, added: 0, protein: 20.1, vitd: 0.1, calcium: 64, iron: 0.52, potassium: 264, allergens: ["shellfish"] },
    { id: "tofu-firm", name: "Tofu, firm", cat: "Meat, fish & beans", kcal: 144, fat: 8.72, sat: 1.26, trans: 0, chol: 0, sodium: 14, carb: 2.78, fiber: 2.3, sugars: 0.62, added: 0, protein: 17.19, vitd: 0, calcium: 683, iron: 2.66, potassium: 237, allergens: ["soy"] },
    { id: "black-beans", name: "Black beans, cooked", cat: "Meat, fish & beans", kcal: 132, fat: 0.54, sat: 0.139, trans: 0, chol: 0, sodium: 1, carb: 23.71, fiber: 8.7, sugars: 0.32, added: 0, protein: 8.86, vitd: 0, calcium: 27, iron: 2.1, potassium: 355, allergens: [] },

    /* ---- Condiments & extras ---- */
    { id: "soy-sauce", name: "Soy sauce", cat: "Condiments & extras", kcal: 53, fat: 0.57, sat: 0.073, trans: 0, chol: 0, sodium: 5493, carb: 4.93, fiber: 0.8, sugars: 0.4, added: 0, protein: 8.14, vitd: 0, calcium: 33, iron: 1.45, potassium: 435, allergens: ["soy", "wheat"] },
    { id: "lemon-juice", name: "Lemon juice", cat: "Condiments & extras", kcal: 22, fat: 0.24, sat: 0.032, trans: 0, chol: 0, sodium: 1, carb: 6.9, fiber: 0.3, sugars: 2.52, added: 0, protein: 0.35, vitd: 0, calcium: 6, iron: 0.08, potassium: 103, allergens: [] }
  ];
})(typeof window !== "undefined" ? window : this);
