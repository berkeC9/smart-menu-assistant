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

// allergen exclusion checkboxes
const allergenCheckboxes = document.querySelectorAll("#allergen-filter-group input[type='checkbox']");
allergenCheckboxes.forEach((cb) => {
  cb.addEventListener("change", () => {
    const selected = [];
    allergenCheckboxes.forEach((box) => {
      if (box.checked) selected.push(box.value);
    });
    activeFilters.excludeAllergens = selected;
    applyFilters();
  });
});

// cross-contamination switch
const tracesToggle = document.getElementById("exclude-traces-toggle");
if (tracesToggle) {
  tracesToggle.addEventListener("change", (e) => {
    activeFilters.excludeTraces = e.target.checked;
    applyFilters();
  });
}

// dietary preference checkboxes (vegan, vegetarian, gluten-free)
const dietCheckboxes = document.querySelectorAll(".diet-pill");
dietCheckboxes.forEach((pill) => {
  const input = document.getElementById(pill.getAttribute("for"));
  if (input) {
    input.addEventListener("change", () => {
      const selectedDiets = [];
      document.querySelectorAll(".diet-pill").forEach((p) => {
        const inp = document.getElementById(p.getAttribute("for"));
        if (inp && inp.checked) selectedDiets.push(inp.value);
      });
      activeFilters.diets = selectedDiets;
      applyFilters();
    });
  }
});

// calorie range slider
const calorieRange = document.getElementById("calorie-range");
const calorieDisplay = document.getElementById("calorie-display");
if (calorieRange && calorieDisplay) {
  calorieRange.addEventListener("input", (e) => {
    const val = parseInt(e.target.value, 10);
    calorieDisplay.textContent = `${val} kcal`;
    activeFilters.maxCalories = val;
  });

  // fetch when user releases the slider
  calorieRange.addEventListener("change", () => {
    applyFilters();
  });
}

// spice level dropdown
const spiceSelect = document.getElementById("spice-select");
if (spiceSelect) {
  spiceSelect.addEventListener("change", (e) => {
    activeFilters.maxSpiceLevel = e.target.value;
    applyFilters();
  });
}

// sort dropdown
const sortOptions = document.querySelectorAll("[data-sort]");
sortOptions.forEach((option) => {
  option.addEventListener("click", (e) => {
    e.preventDefault();
    sortOptions.forEach((o) => o.classList.remove("active"));
    option.classList.add("active");
    activeFilters.sort = option.dataset.sort || "default";
    applyFilters();
  });
});

// reset filters button
const resetBtn = document.getElementById("reset-filters-btn");
if (resetBtn) {
  resetBtn.addEventListener("click", () => {
    // reset search
    if (searchInput) searchInput.value = "";
    activeFilters.search = "";

    // reset category to all
    categoryBtns.forEach((b) => b.classList.remove("active"));
    const allBtn = document.querySelector(".category-btn[data-category='all']");
    if (allBtn) allBtn.classList.add("active");
    activeFilters.category = "all";

    // uncheck allergens
    allergenCheckboxes.forEach((cb) => (cb.checked = false));
    activeFilters.excludeAllergens = [];

    // reset traces toggle to checked
    if (tracesToggle) tracesToggle.checked = true;
    activeFilters.excludeTraces = true;

    // uncheck diets
    document.querySelectorAll(".diet-pill").forEach((p) => {
      const inp = document.getElementById(p.getAttribute("for"));
      if (inp) inp.checked = false;
    });
    activeFilters.diets = [];

    // reset calorie slider to 1200
    if (calorieRange && calorieDisplay) {
      calorieRange.value = "1200";
      calorieDisplay.textContent = "1200 kcal";
      activeFilters.maxCalories = 1200;
    }

    // reset spice dropdown
    if (spiceSelect) spiceSelect.value = "all";
    activeFilters.maxSpiceLevel = "all";

    // reset sort
    sortOptions.forEach((o) => o.classList.remove("active"));
    const defSort = document.querySelector("[data-sort='default']");
    if (defSort) defSort.classList.add("active");
    activeFilters.sort = "default";

    applyFilters();
  });
}

// initial load when page finishes loading
document.addEventListener("DOMContentLoaded", () => {
  applyFilters();
});
