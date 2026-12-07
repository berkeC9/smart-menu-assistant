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
  sort: "default"
};

const menuGrid = document.getElementById("menu-grid");
const activeFiltersBadge = document.getElementById("active-filters-badge");
let searchDebounceTimer = null;

// count non-default filters and update sidebar badge
function updateActiveFilterBadge() {
  if (!activeFiltersBadge) return;
  let count = 0;
  if (activeFilters.search) count += 1;
  if (activeFilters.category !== "all") count += 1;
  count += activeFilters.excludeAllergens.length;
  count += activeFilters.diets.length;
  if (activeFilters.maxCalories < 1200) count += 1;

  activeFiltersBadge.textContent = String(count);
  activeFiltersBadge.classList.toggle("d-none", count === 0);
}

// fetch dishes from api and update grid
export async function applyFilters() {
  updateActiveFilterBadge();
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
    const clientSortFields = {
      protein: "protein_g",
      carbs: "carbs_g",
      fat: "fat_g"
    };
    const spiceRank = { none: 0, mild: 1, medium: 2, hot: 3 };
    const [sortField, sortDir] = activeFilters.sort.split("-");
    const clientSortKey = clientSortFields[sortField];
    const isSpiceSort = sortField === "spice";

    const apiParams = {
      search: activeFilters.search || undefined,
      category: activeFilters.category === "all" ? undefined : activeFilters.category,
      excludeAllergens: activeFilters.excludeAllergens.length > 0 ? activeFilters.excludeAllergens : undefined,
      excludeTraces: activeFilters.excludeTraces,
      diets: activeFilters.diets.length > 0 ? activeFilters.diets : undefined,
      maxCalories: activeFilters.maxCalories < 1200 ? activeFilters.maxCalories : undefined,
      sort: activeFilters.sort !== "default" && !clientSortKey && !isSpiceSort ? activeFilters.sort : undefined
    };

    const dishes = await getMenu(apiParams);
    const list = Array.isArray(dishes) ? [...dishes] : [];

    // client-side sort for nutrition macros and spice level
    if (clientSortKey) {
      list.sort((a, b) => {
        const valA = a.nutrition_facts?.[clientSortKey] ?? 0;
        const valB = b.nutrition_facts?.[clientSortKey] ?? 0;
        return sortDir === "desc" ? valB - valA : valA - valB;
      });
    } else if (isSpiceSort) {
      list.sort((a, b) => {
        const valA = spiceRank[String(a.spice_level || "none").toLowerCase()] ?? 0;
        const valB = spiceRank[String(b.spice_level || "none").toLowerCase()] ?? 0;
        return sortDir === "desc" ? valB - valA : valA - valB;
      });
    }

    renderMenu(list);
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

// compact sort select + direction toggle button
const sortFieldSelect = document.getElementById("sort-field-select");
const sortDirBtn = document.getElementById("sort-dir-btn");
const sortDirIcon = document.getElementById("sort-dir-icon");
let currentSortDir = "asc";

function updateSortDirUI() {
  const field = sortFieldSelect ? sortFieldSelect.value : "default";
  if (!sortDirBtn || !sortDirIcon) return;

  if (field === "default") {
    sortDirBtn.disabled = true;
    sortDirIcon.className = "bi bi-arrow-down-up";
    sortDirBtn.title = "Select a sort option first";
  } else {
    sortDirBtn.disabled = false;
    sortDirIcon.className = currentSortDir === "asc" ? "bi bi-arrow-up" : "bi bi-arrow-down";
    sortDirBtn.title = currentSortDir === "asc" ? "Ascending (click to reverse)" : "Descending (click to reverse)";
  }
}

if (sortFieldSelect) {
  sortFieldSelect.addEventListener("change", () => {
    const field = sortFieldSelect.value;
    // default to high-to-low for protein and spice, low-to-high for others
    currentSortDir = field === "protein" || field === "spice" ? "desc" : "asc";
    activeFilters.sort = field === "default" ? "default" : `${field}-${currentSortDir}`;
    updateSortDirUI();
    applyFilters();
  });
}

if (sortDirBtn) {
  sortDirBtn.addEventListener("click", () => {
    const field = sortFieldSelect ? sortFieldSelect.value : "default";
    if (field === "default") return;
    currentSortDir = currentSortDir === "asc" ? "desc" : "asc";
    activeFilters.sort = `${field}-${currentSortDir}`;
    updateSortDirUI();
    applyFilters();
  });
}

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

    // reset sort
    if (sortFieldSelect) sortFieldSelect.value = "default";
    currentSortDir = "asc";
    activeFilters.sort = "default";
    updateSortDirUI();

    const filtersContainer = document.getElementById("filters-container");
    if (filtersContainer) {
      filtersContainer.dispatchEvent(new Event("change"));
    }

    applyFilters();
  });
}

// initial load when page finishes loading
document.addEventListener("DOMContentLoaded", () => {
  applyFilters();
});
