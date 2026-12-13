/**
 * FoodShield AI — Client-side Recipe Mode Database & Intent Fallback
 * Ensures recipe requests always return structured step-by-step recipes
 * even if an older backend process is still running.
 */
const AlexvaRecipes = (() => {
  const RECIPES = [
    {
      name: "Classic Orange Juice",
      type: "juice",
      servings: "2 glasses",
      prepTime: "5 min",
      ingredients: [
        "5 ripe oranges",
        "4 ice cubes (optional)",
        "Pinch of black salt (optional)"
      ],
      steps: [
        "Wash and peel the oranges, remove seeds.",
        "Blend or squeeze to extract juice.",
        "Strain only if you want it pulp-free (keep pulp for fibre).",
        "Add ice and black salt, stir, serve fresh."
      ],
      benefit: "Rich in vitamin C.",
      tip: "No added sugar needed."
    },
    {
      name: "Watermelon Mint Cooler",
      type: "juice",
      servings: "2 glasses",
      prepTime: "5 min",
      ingredients: [
        "3 cups watermelon cubes (seedless)",
        "8-10 mint leaves",
        "Juice of half a lemon",
        "Ice cubes"
      ],
      steps: [
        "Add watermelon and mint to a blender.",
        "Blend for 30 seconds.",
        "Add lemon juice, pulse once.",
        "Pour over ice and serve."
      ],
      benefit: "Hydrating, light on calories.",
      tip: "Drink within 20 minutes for best taste."
    },
    {
      name: "Carrot Ginger Glow Juice",
      type: "juice",
      servings: "2 glasses",
      prepTime: "7 min",
      ingredients: [
        "4 medium carrots",
        "1 small apple",
        "1 inch fresh ginger",
        "Half a lemon",
        "1/2 cup water"
      ],
      steps: [
        "Wash and chop carrots, apple and ginger.",
        "Blend with water until smooth.",
        "Strain through a sieve.",
        "Add lemon juice, stir and serve."
      ],
      benefit: "Beta-carotene for skin and eyes.",
      tip: "Add a few drops of olive oil to help absorb carotene."
    },
    {
      name: "ABC Juice (Apple, Beetroot, Carrot)",
      type: "juice",
      servings: "2 glasses",
      prepTime: "8 min",
      ingredients: [
        "1 apple",
        "1 small beetroot",
        "2 carrots",
        "1/2 inch ginger",
        "Juice of half a lemon"
      ],
      steps: [
        "Peel the beetroot and carrots, chop everything into small pieces.",
        "Blend with 1/2 cup water.",
        "Strain.",
        "Add lemon juice and serve chilled."
      ],
      benefit: "Supports energy and iron intake.",
      tip: "Start with less beetroot if you are new to it."
    },
    {
      name: "Green Detox Juice",
      type: "juice",
      servings: "2 glasses",
      prepTime: "7 min",
      ingredients: [
        "1 cup spinach",
        "1 cucumber",
        "1 green apple",
        "1 inch ginger",
        "Juice of 1 lemon",
        "1/2 cup water"
      ],
      steps: [
        "Wash spinach thoroughly.",
        "Chop cucumber, apple and ginger.",
        "Blend everything with water for 1 minute.",
        "Strain, add lemon, drink immediately."
      ],
      benefit: "Fibre, vitamins and hydration.",
      tip: "Use a fresh bunch, not wilted leaves."
    },
    {
      name: "Pineapple Mint Refresher",
      type: "juice",
      servings: "2 glasses",
      prepTime: "5 min",
      ingredients: [
        "2 cups pineapple chunks",
        "8 mint leaves",
        "1/2 cup cold water",
        "Pinch of black salt",
        "Ice"
      ],
      steps: [
        "Blend pineapple, mint and water.",
        "Strain lightly.",
        "Add black salt and ice.",
        "Serve cold."
      ],
      benefit: "Vitamin C and digestive enzymes.",
      tip: "Use fully ripe pineapple to skip sugar."
    },
    {
      name: "Fresh Pomegranate Juice",
      type: "juice",
      servings: "2 glasses",
      prepTime: "10 min",
      ingredients: [
        "2 large pomegranates",
        "Pinch of cumin powder (optional)",
        "Few ice cubes"
      ],
      steps: [
        "Deseed the pomegranates.",
        "Blend seeds for 10-15 seconds (do not over-blend, it turns bitter).",
        "Strain through a sieve.",
        "Add cumin, pour over ice."
      ],
      benefit: "Antioxidants for heart health.",
      tip: "Pulse, do not grind."
    },
    {
      name: "Banana Oats Smoothie",
      type: "juice",
      servings: "1 large glass",
      prepTime: "5 min",
      ingredients: [
        "1 ripe banana",
        "3 tbsp rolled oats",
        "1 cup milk (or plant milk)",
        "1 tsp honey (optional)",
        "Pinch of cinnamon"
      ],
      steps: [
        "Soak oats in the milk for 10 minutes if you want it extra smooth.",
        "Add banana and oats-milk to a blender.",
        "Blend 1 minute.",
        "Add cinnamon, serve."
      ],
      benefit: "Slow-release energy, great breakfast.",
      tip: "Add a few almonds for protein."
    },
    {
      name: "Greek Salad",
      type: "salad",
      servings: "2 servings",
      prepTime: "10 min",
      ingredients: [
        "1 cucumber",
        "2 tomatoes",
        "1 small onion",
        "1/2 cup olives",
        "100 g feta or paneer cubes",
        "1 tbsp olive oil",
        "1 tsp lemon juice",
        "Oregano",
        "Pinch of salt"
      ],
      steps: [
        "Chop cucumber, tomatoes and onion into chunks.",
        "Add olives and feta/paneer.",
        "Whisk oil, lemon, oregano and salt.",
        "Toss gently and serve."
      ],
      benefit: "Heart-friendly fats.",
      tip: "Go easy on salt, feta is already salty."
    },
    {
      name: "Chickpea Cucumber Salad",
      type: "salad",
      servings: "2 servings",
      prepTime: "10 min",
      ingredients: [
        "1 cup boiled chickpeas",
        "1 cucumber",
        "1 tomato",
        "1/4 cup red onion",
        "2 tbsp coriander",
        "Juice of 1 lemon",
        "1/2 tsp chaat masala",
        "Salt"
      ],
      steps: [
        "Drain chickpeas well.",
        "Dice the vegetables.",
        "Mix everything in a bowl.",
        "Add lemon, chaat masala and salt, toss and serve."
      ],
      benefit: "Protein and fibre, keeps you full.",
      tip: "Add roasted cumin for extra flavour."
    },
    {
      name: "Sprouts Moong Salad",
      type: "salad",
      servings: "2 servings",
      prepTime: "10 min",
      ingredients: [
        "1.5 cups steamed moong sprouts",
        "1 tomato",
        "1 small onion",
        "1 green chilli (optional)",
        "1 carrot grated",
        "Lemon juice",
        "Black pepper",
        "Salt",
        "Coriander"
      ],
      steps: [
        "Steam sprouts for 5 minutes and let cool.",
        "Chop tomato, onion and chilli.",
        "Combine all in a bowl.",
        "Add lemon, pepper, salt and coriander, mix."
      ],
      benefit: "High protein, low calorie.",
      tip: "Never eat raw sprouts if you have a sensitive stomach, steam them."
    },
    {
      name: "Kachumber Salad",
      type: "salad",
      servings: "2 servings",
      prepTime: "5 min",
      ingredients: [
        "1 cucumber",
        "2 tomatoes",
        "1 onion",
        "1 green chilli",
        "Coriander",
        "1 tbsp lemon juice",
        "1/2 tsp roasted cumin powder",
        "Salt"
      ],
      steps: [
        "Finely dice cucumber, tomatoes and onion.",
        "Mix with chopped chilli and coriander.",
        "Add lemon, cumin and salt.",
        "Toss and serve immediately."
      ],
      benefit: "Hydrating and very low calorie.",
      tip: "Add salt just before serving so it stays crisp."
    },
    {
      name: "Quinoa Veggie Bowl",
      type: "salad",
      servings: "2 servings",
      prepTime: "20 min",
      ingredients: [
        "1 cup cooked quinoa",
        "1/2 cup sweetcorn",
        "1/2 cup diced bell peppers",
        "1/2 cup cherry tomatoes",
        "Handful spinach",
        "1 tbsp olive oil",
        "1 tbsp lemon juice",
        "Salt",
        "Pepper"
      ],
      steps: [
        "Rinse and cook quinoa (1 cup quinoa to 2 cups water, 15 minutes), then cool.",
        "Chop the vegetables.",
        "Mix quinoa, vegetables and spinach.",
        "Dress with oil, lemon, salt and pepper."
      ],
      benefit: "Complete plant protein.",
      tip: "Cook extra quinoa for tomorrow."
    },
    {
      name: "Fruit Chaat Salad",
      type: "salad",
      servings: "2 servings",
      prepTime: "10 min",
      ingredients: [
        "1 apple",
        "1 banana",
        "1 cup papaya or melon cubes",
        "1/2 cup pomegranate seeds",
        "Juice of half a lemon",
        "Pinch of chaat masala",
        "Mint leaves"
      ],
      steps: [
        "Wash and cut all fruits into bite-size pieces.",
        "Add pomegranate seeds.",
        "Sprinkle lemon juice (stops browning) and chaat masala.",
        "Top with mint and serve."
      ],
      benefit: "Vitamins and natural sweetness.",
      tip: "Skip sugar, fruits are sweet enough."
    },
    {
      name: "Paneer Tikka Salad",
      type: "salad",
      servings: "2 servings",
      prepTime: "15 min",
      ingredients: [
        "150 g paneer cubes",
        "1 tbsp thick curd",
        "1/2 tsp tikka masala",
        "1/2 tsp ginger-garlic paste",
        "1 capsicum",
        "1 onion",
        "Cucumber slices",
        "Lettuce",
        "Lemon"
      ],
      steps: [
        "Marinate paneer in curd, tikka masala and ginger-garlic paste for 10 minutes.",
        "Pan-grill paneer with little oil for 4-5 minutes until golden.",
        "Arrange lettuce, cucumber, capsicum and onion in a bowl.",
        "Top with paneer and squeeze lemon."
      ],
      benefit: "High protein, great dinner option.",
      tip: "Use a non-stick pan to use less oil."
    },
    {
      name: "Avocado Tomato Salad",
      type: "salad",
      servings: "2 servings",
      prepTime: "8 min",
      ingredients: [
        "1 ripe avocado",
        "2 tomatoes",
        "1/4 cup red onion",
        "1 tbsp lemon juice",
        "1 tsp olive oil",
        "Black pepper",
        "Salt",
        "Basil or coriander"
      ],
      steps: [
        "Cube the avocado and tomatoes.",
        "Slice the onion thinly.",
        "Gently mix with lemon, oil, pepper and salt.",
        "Garnish with herbs and eat soon."
      ],
      benefit: "Healthy fats and potassium.",
      tip: "Lemon juice keeps avocado green."
    }
  ];

  const MOTIVATION = [
    "Fresh food, fresh mood. You've got this!",
    "Every healthy meal is a win!",
    "Proud of you for choosing better today!",
    "Small healthy steps every day make a big change!",
    "You're stronger than your cravings!",
    "Keep sipping water — your body loves it!"
  ];

  const STOP = new Set([
    "i","me","my","have","got","with","some","and","or","a","an","the",
    "what","can","make","prepare","cook","recipe","recipes","how","to",
    "in","on","at","from","using","use","for","of","fresh","only","is",
    "are","please","give","suggest","show","idea","ideas","healthy","want"
  ]);

  function norm(s) {
    return String(s || "").toLowerCase().replace(/[^a-z0-9\s]/g, " ").replace(/\s+/g, " ").trim();
  }

  function findRecipe(q) {
    const clean = norm(q);
    if (!clean || /\b(another|different|other|next|random)\b/.test(clean)) return null;
    for (const r of RECIPES) {
      if (clean.includes(norm(r.name))) return r;
    }
    const aliases = {
      "abc juice": "ABC Juice (Apple, Beetroot, Carrot)",
      "orange juice": "Classic Orange Juice",
      "watermelon": "Watermelon Mint Cooler",
      "carrot ginger": "Carrot Ginger Glow Juice",
      "green detox": "Green Detox Juice",
      "pineapple": "Pineapple Mint Refresher",
      "pomegranate": "Fresh Pomegranate Juice",
      "banana oats": "Banana Oats Smoothie",
      "oats smoothie": "Banana Oats Smoothie",
      "chickpea": "Chickpea Cucumber Salad",
      "sprouts": "Sprouts Moong Salad",
      "kachumber": "Kachumber Salad",
      "quinoa": "Quinoa Veggie Bowl",
      "fruit chaat": "Fruit Chaat Salad",
      "paneer": "Paneer Tikka Salad",
      "avocado": "Avocado Tomato Salad",
      "greek": "Greek Salad"
    };
    for (const [key, targetName] of Object.entries(aliases)) {
      if (clean.includes(key)) {
        return RECIPES.find((r) => r.name === targetName) || null;
      }
    }
    return null;
  }

  function matchByIngredients(q) {
    const clean = norm(q);
    const tokens = clean
      .split(" ")
      .filter((t) => t.length >= 3 && !STOP.has(t) && !["juice", "salad", "smoothie"].includes(t));
    if (!tokens.length) return null;

    let best = null;
    let bestHits = 0;
    let bestHave = [];
    for (const r of RECIPES) {
      const ingNorms = r.ingredients.map(norm);
      const have = tokens.filter((t) => ingNorms.some((ing) => ing.includes(t)));
      if (have.length > bestHits) {
        bestHits = have.length;
        best = r;
        bestHave = have;
      }
    }
    if (!best) return null;
    const missing = best.ingredients.filter(
      (raw) => !bestHave.some((t) => norm(raw).includes(t))
    );
    return { recipe: best, have: bestHave, missing };
  }

  function formatRecipe(r, pantry) {
    const icon = r.type === "juice" ? "🥤" : "🥗";
    const lines = [`**${r.name}** ${icon}\n*${r.servings} • ${r.prepTime}*`];
    if (pantry) {
      const missTxt = pantry.missing.length ? pantry.missing.join(", ") : "Nothing else needed!";
      lines.push(`🧺 **Great match for your ingredients (${pantry.have.join(", ")})!**\n**Still needed:** ${missTxt}`);
    }
    lines.push(`**Ingredients:**\n${r.ingredients.map((i) => `• ${i}`).join("\n")}`);
    lines.push(`**Steps:**\n${r.steps.map((s, idx) => `${idx + 1}. ${s}`).join("\n")}`);
    lines.push(`✨ **Health benefit:** ${r.benefit}\n💡 **Pro tip:** ${r.tip}`);
    lines.push(`💚 ${MOTIVATION[Math.floor(Math.random() * MOTIVATION.length)]}`);
    return lines.join("\n\n");
  }

  function isRecipeIntent(q) {
    const clean = norm(q);
    if (/\b(last scan|this product|my scan|scanned product|foodshield|ingredient insights|health risks|compare|barcode|scanner|dashboard|star rating|login|signup|project)\b/.test(clean) && !/\brecipe\b/.test(clean)) {
      return false;
    }
    if (/\b(diet|weight|immunity|skin|glow|hair|energy|digestion|detox|heart|which juice|suggest juice|which salad|suggest salad)\b/.test(clean) && !/\b(recipe|how to make)\b/.test(clean)) {
      return false;
    }
    if (findRecipe(clean)) return true;
    if (/\b(recipe|recipes|reciep|smoothie|cooler|refresher|how to make|dinner idea|chaat)\b/.test(clean)) {
      return true;
    }
    if (/\b(juice|juices|jucie|salad|salads)\b/.test(clean) && /\b(fresh juice recipes|healthy salad ideas|another juice|another salad|give me a|make|prepare)\b/.test(clean)) {
      return true;
    }
    const ing = matchByIngredients(clean);
    return Boolean(ing && (ing.have.length >= 2 || /\bi have\b/.test(clean)));
  }

  function resolve(query, history = []) {
    if (!isRecipeIntent(query)) return null;
    const q = norm(query);
    const juices = RECIPES.filter((r) => r.type === "juice");
    const salads = RECIPES.filter((r) => r.type === "salad");

    if (/\b(fresh juice recipes|juice recipes|juice ideas|healthy salad ideas|salad ideas|salad recipes)\b/.test(q)) {
      const isJuice = q.includes("juice");
      const list = (isJuice ? juices : salads).slice(0, 5);
      const bullets = list.map((r) => `• **${r.name}** (${r.servings}, ${r.prepTime}) — ${r.benefit}`).join("\n");
      const mot = MOTIVATION[history.length % MOTIVATION.length];
      return {
        reply: `Here are 5 tasty **${isJuice ? "fresh juices & smoothies" : "healthy salads"}**! ${isJuice ? "🥤" : "🥗"}\n\n${bullets}\n\nTap any recipe button below to see the complete ingredients & step-by-step instructions!\n\n💚 ${mot}`,
        chips: list.map((r) => r.name),
      };
    }

    const exact = findRecipe(query);
    if (exact) {
      return { reply: formatRecipe(exact, null), chips: ["Another juice", "Another salad", "Motivate me"] };
    }

    if (!/\b(another juice|another salad|low calorie dinner)\b/.test(q)) {
      const pantry = matchByIngredients(query);
      if (pantry) {
        return { reply: formatRecipe(pantry.recipe, pantry), chips: ["Another juice", "Another salad", "Motivate me"] };
      }
    }

    const pool = q.includes("juice") || q.includes("jucie") || q.includes("smoothie")
      ? juices
      : q.includes("salad") || q.includes("dinner")
      ? salads
      : RECIPES;

    const lastText = [...history].reverse().find((m) => m.role === "assistant")?.text || "";
    const lastIdx = pool.findIndex((r) => lastText.split("\n")[0].toLowerCase().includes(r.name.toLowerCase()));
    const picked = pool[(lastIdx >= 0 ? lastIdx + 1 : history.length) % pool.length];
    return { reply: formatRecipe(picked, null), chips: ["Another juice", "Another salad", "Motivate me"] };
  }

  return { RECIPES, isRecipeIntent, resolve };
})();
