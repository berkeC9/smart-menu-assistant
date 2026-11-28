// menu.js - renders dish cards and handles menu grid display

import { getMenu } from "./api.js";

const menuGrid = document.getElementById("menu-grid");
const menuCounter = document.getElementById("menu-counter");

// helper to create allergen badge html
function createAllergenBadge(allergenCode, isTrace = false) {
  const formattedName = allergenCode.replace("_", " ");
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

  const imageHtml = dish.image_url
    ? `<img src="${dish.image_url}" class="dish-card-image" alt="${dish.name}" loading="lazy">`
    : `<div class="text-center p-4 text-muted"><i class="bi bi-egg-fried fs-1 opacity-50"></i></div>`;

  return `
    <div class="col">
      <div class="card dish-card h-100 shadow-sm" data-dish-id="${dish.id}">
        <div class="dish-card-image-wrapper">
          <span class="badge bg-dark dish-card-category-badge">${category}</span>
          ${imageHtml}
          <span class="dish-card-calories-badge">${calories} kcal</span>
        </div>
        <div class="dish-card-body">
          <div class="d-flex justify-content-between align-items-start mb-1">
            <h5 class="dish-card-title mb-0">${dish.name}</h5>
            <span class="badge bg-success-subtle text-success fw-bold ms-2">${price}</span>
          </div>
          <p class="dish-card-description">${dish.description || ""}</p>
          
          <div class="mt-auto">
            ${dietBadges ? `<div class="d-flex flex-wrap gap-1 mb-2">${dietBadges}</div>` : ""}
            ${allAllergens ? `<div class="d-flex flex-wrap gap-1 mb-3">${allAllergens}</div>` : ""}
            
            <div class="dish-card-footer d-flex justify-content-between align-items-center">
              <small class="text-muted">${dish.serving_size ? dish.serving_size : ""}</small>
              <button class="btn btn-outline-primary btn-sm rounded-pill view-dish-btn" data-dish-id="${dish.id}">
                View Details
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;
}

// render dishes into #menu-grid
export function renderMenu(dishes = []) {
  if (!menuGrid) return;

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
