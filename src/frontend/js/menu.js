// menu.js - renders dish cards and handles menu grid display

import { getMenu, getDishById } from "./api.js";

const menuGrid = document.getElementById("menu-grid");
const menuCounter = document.getElementById("menu-counter");
const dishModalEl = document.getElementById("dishDetailModal");
let dishModalInstance = null;

// cached dishes so we can quickly open modals
let currentDishes = [];

// helper to create allergen badge html
function createAllergenBadge(allergenCode, isTrace = false) {
  const formattedName = allergenCode.replace(/_/g, " ");
  if (isTrace) {
    return `<span class="badge badge-allergen badge-allergen-traces" title="May contain traces">Trace: ${formattedName}</span>`;
  }
  return `<span class="badge badge-allergen badge-allergen-${allergenCode}">${formattedName}</span>`;
}

// build dietary badges (vegan, vegetarian, gluten-free)
function createDietaryBadges(dish) {
  const badges = [];
  if (dish.is_vegan) {
    badges.push('<span class="badge badge-diet badge-diet-vegan">Vegan</span>');
  } else if (dish.is_vegetarian) {
    badges.push('<span class="badge badge-diet badge-diet-vegetarian">Vegetarian</span>');
  }
  if (dish.is_gluten_free) {
    badges.push('<span class="badge badge-diet badge-diet-gluten_free">Gluten-Free</span>');
  }
  return badges.join(" ");
}

// generate html card for a single dish
export function createDishCard(dish) {
  const calories = dish.nutrition_facts?.calories ?? dish.calories ?? "N/A";
  const price = typeof dish.price === "number" ? `$${dish.price.toFixed(2)}` : "$0.00";
  const category = dish.category ? dish.category.toUpperCase() : "MENU";

  // direct and trace allergens
  const directAllergens = (dish.allergens || []).map((a) => createAllergenBadge(a, false));
  const traceAllergens = (dish.may_contain_traces || []).map((a) => createAllergenBadge(a, true));
  const allAllergens = [...directAllergens, ...traceAllergens].join(" ");

  const dietBadges = createDietaryBadges(dish);

  // plain spice badge for spicy dishes
  const spiceVal = dish.spice_level ? String(dish.spice_level).toLowerCase() : "none";
  const spiceBadge = spiceVal !== "none"
    ? `<span class="badge bg-danger-subtle text-danger border border-danger-subtle rounded-pill">${spiceVal.charAt(0).toUpperCase() + spiceVal.slice(1)}</span>`
    : "";

  const nutrition = dish.nutrition_facts || {};
  const macroStrip = nutrition.protein_g != null
    ? `<div class="dish-macro-strip">
         <span>Protein ${nutrition.protein_g}g</span>
         <span class="dish-macro-dot">&middot;</span>
         <span>Carbs ${nutrition.carbs_g ?? 0}g</span>
         <span class="dish-macro-dot">&middot;</span>
         <span>Fat ${nutrition.fat_g ?? 0}g</span>
       </div>`
    : "";

  const imageHtml = dish.image_url
    ? `<img src="${dish.image_url}" class="dish-card-image" alt="${dish.name}" loading="lazy">`
    : `<div class="text-center p-4 text-muted"><i class="bi bi-egg-fried fs-1 opacity-50"></i></div>`;

  return `
    <div class="col">
      <div class="card dish-card h-100" data-dish-id="${dish.id}">
        <div class="dish-card-image-wrapper">
          <span class="dish-card-category-badge">${category}</span>
          ${imageHtml}
          <span class="dish-card-calories-badge">${calories} kcal</span>
        </div>
        <div class="dish-card-body">
          <div class="d-flex justify-content-between align-items-start gap-2 mb-1">
            <h5 class="dish-card-title mb-0">${dish.name}</h5>
            <span class="dish-price-tag">${price}</span>
          </div>
          <p class="dish-card-description">${dish.description || ""}</p>
          
          <div class="mt-auto">
            ${macroStrip}
            ${dietBadges ? `<div class="d-flex flex-wrap gap-1 mb-2">${dietBadges}</div>` : ""}
            ${allAllergens ? `<div class="d-flex flex-wrap gap-1 mb-3">${allAllergens}</div>` : ""}
            
            <div class="dish-card-footer d-flex justify-content-between align-items-center">
              <div class="d-flex align-items-center gap-2">
                <small class="text-muted">${dish.serving_size ? dish.serving_size : ""}</small>
                ${spiceBadge}
              </div>
              <button class="btn btn-sm rounded-pill view-dish-btn" data-dish-id="${dish.id}">
                View Details
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;
}

// populate and display dish detail modal
export function openDishModal(dish) {
  if (!dish || !dishModalEl) return;

  // initialize bootstrap modal instance if needed
  if (!dishModalInstance && window.bootstrap?.Modal) {
    dishModalInstance = new window.bootstrap.Modal(dishModalEl);
  }

  // fill header details
  const titleEl = document.getElementById("dishDetailModalLabel");
  const catEl = document.getElementById("modal-dish-category");
  const priceEl = document.getElementById("modal-dish-price");
  if (titleEl) titleEl.textContent = dish.name;
  if (catEl) catEl.textContent = dish.category || "Menu";
  if (priceEl) priceEl.textContent = typeof dish.price === "number" ? `$${dish.price.toFixed(2)}` : "$0.00";

  // image handling
  const imgEl = document.getElementById("modal-dish-image");
  const placeholderEl = document.getElementById("modal-dish-image-placeholder");
  if (imgEl && placeholderEl) {
    if (dish.image_url) {
      imgEl.src = dish.image_url;
      imgEl.classList.remove("d-none");
      placeholderEl.classList.add("d-none");
    } else {
      imgEl.classList.add("d-none");
      placeholderEl.classList.remove("d-none");
    }
  }

  // badges & spice
  const dietContainer = document.getElementById("modal-dish-diet-badges");
  if (dietContainer) dietContainer.innerHTML = createDietaryBadges(dish);

  const spiceEl = document.getElementById("modal-dish-spice");
  if (spiceEl) {
    const spice = dish.spice_level ? dish.spice_level.toString() : "none";
    spiceEl.innerHTML = `<span class="spice-indicator"><i class="bi bi-fire"></i> Spice level: ${spice}</span>`;
  }

  // description & nutrition
  const descEl = document.getElementById("modal-dish-description");
  if (descEl) descEl.textContent = dish.description || "";

  const nutrition = dish.nutrition_facts || {};
  const calEl = document.getElementById("modal-dish-calories");
  const proEl = document.getElementById("modal-dish-protein");
  const carbEl = document.getElementById("modal-dish-carbs");
  const fatEl = document.getElementById("modal-dish-fat");

  if (calEl) calEl.textContent = nutrition.calories ?? dish.calories ?? "-";
  if (proEl) proEl.textContent = nutrition.protein_g != null ? `${nutrition.protein_g}g` : "-";
  if (carbEl) carbEl.textContent = nutrition.carbs_g != null ? `${nutrition.carbs_g}g` : "-";
  if (fatEl) fatEl.textContent = nutrition.fat_g != null ? `${nutrition.fat_g}g` : "-";

  // ingredients
  const ingEl = document.getElementById("modal-dish-ingredients");
  if (ingEl) {
    ingEl.textContent = Array.isArray(dish.ingredients) && dish.ingredients.length > 0
      ? dish.ingredients.join(", ")
      : "No ingredients listed.";
  }

  // allergens list
  const allEl = document.getElementById("modal-dish-allergens");
  if (allEl) {
    if (Array.isArray(dish.allergens) && dish.allergens.length > 0) {
      allEl.innerHTML = dish.allergens.map((a) => createAllergenBadge(a, false)).join(" ");
    } else {
      allEl.innerHTML = '<span class="text-success small"><i class="bi bi-check-circle me-1"></i>No common allergens reported</span>';
    }
  }

  // cross contamination alert
  const tracesAlert = document.getElementById("modal-dish-traces-container");
  const tracesText = document.getElementById("modal-dish-traces");
  if (tracesAlert && tracesText) {
    if (Array.isArray(dish.may_contain_traces) && dish.may_contain_traces.length > 0) {
      tracesText.textContent = dish.may_contain_traces.map((t) => t.replace(/_/g, " ")).join(", ");
      tracesAlert.classList.remove("d-none");
    } else {
      tracesAlert.classList.add("d-none");
    }
  }

  if (dishModalInstance) {
    dishModalInstance.show();
  }
}

// render dishes into #menu-grid
export function renderMenu(dishes = []) {
  if (!menuGrid) return;
  currentDishes = dishes;

  if (menuCounter) {
    menuCounter.textContent = `${dishes.length} dish${dishes.length === 1 ? "" : "es"} found`;
  }

  if (dishes.length === 0) {
    menuGrid.innerHTML = `
      <div class="col-12 menu-empty-state">
        <i class="bi bi-search"></i>
        <h4 class="mt-3 text-secondary">No dishes match your filters</h4>
        <p class="text-muted small">Try adjusting your allergen or dietary preferences.</p>
      </div>
    `;
    return;
  }

  menuGrid.innerHTML = dishes.map((dish) => createDishCard(dish)).join("");
}

// event delegation for clicking on cards or View Details buttons
if (menuGrid) {
  menuGrid.addEventListener("click", (e) => {
    const card = e.target.closest(".dish-card");
    if (!card) return;

    const dishId = parseInt(card.dataset.dishId, 10);
    const dish = currentDishes.find((d) => d.id === dishId);
    if (dish) {
      openDishModal(dish);
    }
  });
}

// listen for dish selection events from chat recommendation cards
document.addEventListener("sma:show-dish", async (e) => {
  const { dish, dishId } = e.detail || {};

  if (dish) {
    openDishModal(dish);
    return;
  }

  if (dishId != null) {
    const cachedDish = currentDishes.find((d) => d.id === Number(dishId));
    if (cachedDish) {
      openDishModal(cachedDish);
      return;
    }

    try {
      const fetchedDish = await getDishById(dishId);
      if (fetchedDish) {
        openDishModal(fetchedDish);
      }
    } catch (error) {
      console.error("Failed to fetch dish details:", error);
    }
  }
});
