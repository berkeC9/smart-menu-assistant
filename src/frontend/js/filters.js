// filters.js - handles search, category, allergen and dietary filters

import { getMenu } from "./api.js";
import { renderMenu } from "./menu.js";

// current active filter state
const activeFilters = {
  search: "",
  category: "all",
  excludeAllergens: [],
  excludeTraces: true,
  diets: [],
  maxCalories: 1200,
  maxSpiceLevel: "all",
  sort: "default"
};

const menuGrid = document.getElementById("menu-grid");
let searchDebounceTimer = null;

// fetch dishes from api and update grid
export async function applyFilters() {
  if (menuGrid) {
    menuGrid.innerHTML = `
      <div class="col-12 text-center py-5">
        <div class="spinner-border text-primary" role="status">
          <span class="visually-hidden">Loading...</span>
        </div>
        <p class="text-muted mt-2 small">Loading menu items, please wait...</p>
      </div>
    `;
  }

  try {
    const apiParams = {
      search: activeFilters.search || undefined,
      category: activeFilters.category === "all" ? undefined : activeFilters.category,
      excludeAllergens: activeFilters.excludeAllergens.length > 0 ? activeFilters.excludeAllergens : undefined,
      excludeTraces: activeFilters.excludeTraces,
      diets: activeFilters.diets.length > 0 ? activeFilters.diets : undefined,
      maxCalories: activeFilters.maxCalories < 1200 ? activeFilters.maxCalories : undefined,
      maxSpiceLevel: activeFilters.maxSpiceLevel !== "all" ? Number(activeFilters.maxSpiceLevel) : undefined,
      sort: activeFilters.sort !== "default" ? activeFilters.sort : undefined
    };

    const dishes = await getMenu(apiParams);
    renderMenu(Array.isArray(dishes) ? dishes : []);
  } catch (error) {
    console.error("Failed to load menu:", error);
    if (menuGrid) {
      menuGrid.innerHTML = `
        <div class="col-12 text-center py-5">
          <i class="bi bi-exclamation-triangle text-danger fs-1"></i>
          <p class="text-danger mt-2">Could not load menu items. Please check if backend is running.</p>
        </div>
      `;
    }
  }
}

// category filter buttons
const categoryBtns = document.querySelectorAll(".category-btn");
categoryBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    categoryBtns.forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    activeFilters.category = btn.dataset.category || "all";
    applyFilters();
  });
});

// search input with 300ms debounce
const searchInput = document.getElementById("search-input");
if (searchInput) {
  searchInput.addEventListener("input", (e) => {
    clearTimeout(searchDebounceTimer);
    searchDebounceTimer = setTimeout(() => {
      activeFilters.search = e.target.value.trim();
      applyFilters();
    }, 300);
  });
}
