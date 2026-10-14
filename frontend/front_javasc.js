/**
 * CrossPrice - Frontend Engine
 * Handles rendering, filtering, sorting, and API integration for scraped e-commerce data.
 * Schema: ["title", "price", "currency", "url", "source", "rating", "availability", "scraped_at", "image_url"]
 */

// Realistic sample products matching the schema and scrapers for out-of-the-box demonstration
const INITIAL_PRODUCTS = [
  {
    title: "Apple iPhone 15 Pro Max (256 GB) - Natural Titanium",
    price: 66999.00,
    currency: "EGP",
    url: "https://www.amazon.eg/dp/B0CHWV4JNT",
    source: "amazon",
    rating: "4.7 out of 5 stars",
    availability: "In Stock",
    scraped_at: "2026-10-13 02:45:18",
    image_url: "https://m.media-amazon.com/images/I/81+GIkwqLUL._AC_SL1500_.jpg"
  },
  {
    title: "Apple iPhone 15 Pro Max 256GB Natural Titanium 5G with FaceTime",
    price: 65499.00,
    currency: "EGP",
    url: "https://www.noon.com/egypt-en/iphone-15-pro-max-256gb-natural-titanium/N53432539A/p/",
    source: "noon",
    rating: "4.8",
    availability: "Only 3 units left",
    scraped_at: "2026-10-13 03:10:04",
    image_url: "https://f.nooncdn.com/p/pzsku/Z30EAAAE8606B8F7DCFBP/45/_/1694677943/7257ce3b-28f9-46be-be11-db5da38c4b9b.jpg"
  },
  {
    title: "Apple iPhone 15 (128 GB) - Blue",
    price: 43250.00,
    currency: "EGP",
    url: "https://www.amazon.eg/dp/B0CHX1W1XY",
    source: "amazon",
    rating: "4.6 out of 5 stars",
    availability: "In Stock",
    scraped_at: "2026-10-13 02:50:33",
    image_url: "https://m.media-amazon.com/images/I/71d7rfSl0wL._AC_SL1500_.jpg"
  },
  {
    title: "Apple iPhone 15 128GB Black 5G with FaceTime - Middle East Version",
    price: 42999.00,
    currency: "EGP",
    url: "https://www.noon.com/egypt-en/iphone-15-128gb-black-5g/N53432531A/p/",
    source: "noon",
    rating: "4.7",
    availability: "Available",
    scraped_at: "2026-10-13 03:12:15",
    image_url: "https://f.nooncdn.com/p/pzsku/Z8CB89B8640E6342E7FAP/45/_/1694678125/4b6d3b37-23e5-4a6c-9407-7429938bfe4e.jpg"
  },
  {
    title: "Apple iPhone 14 (128 GB) - Starlight",
    price: 36499.00,
    currency: "EGP",
    url: "https://www.amazon.eg/dp/B0BDK62WS4",
    source: "amazon",
    rating: "4.5 out of 5 stars",
    availability: "Only 2 left in stock",
    scraped_at: "2026-10-13 02:55:00",
    image_url: "https://m.media-amazon.com/images/I/61bK6PMOC3L._AC_SL1500_.jpg"
  },
  {
    title: "Apple iPhone 14 128GB Midnight 5G with FaceTime",
    price: 35900.00,
    currency: "EGP",
    url: "https://www.noon.com/egypt-en/iphone-14-128gb-midnight/N53346840A/p/",
    source: "noon",
    rating: "4.6",
    availability: "Available",
    scraped_at: "2026-10-13 03:15:22",
    image_url: "https://f.nooncdn.com/p/pzsku/Z4F0BAE9B44F6EC1F1D0P/45/_/1662624434/96055d04-1b12-4c07-b371-3cb5ba0fe58c.jpg"
  },
  {
    title: "Apple iPhone 13 (128 GB) - Midnight",
    price: 30999.00,
    currency: "EGP",
    url: "https://www.amazon.eg/dp/B09G96KG9N",
    source: "amazon",
    rating: "4.7 out of 5 stars",
    availability: "In Stock",
    scraped_at: "2026-10-13 02:58:45",
    image_url: "https://m.media-amazon.com/images/I/61l9ppRIiqL._AC_SL1500_.jpg"
  },
  {
    title: "Apple iPhone 13 128GB Pink 5G with FaceTime",
    price: 31200.00,
    currency: "EGP",
    url: "https://www.noon.com/egypt-en/iphone-13-128gb-pink/N50840185A/p/",
    source: "noon",
    rating: "4.5",
    availability: "Only 1 unit left",
    scraped_at: "2026-10-13 03:18:10",
    image_url: "https://f.nooncdn.com/p/pzsku/Z94F1AE41E80562D71BEP/45/_/1632292556/26602cf1-d419-4bce-9fa5-0b0b8c66e4fc.jpg"
  }
];

// Fallback image SVG for broken product URLs
const PLACEHOLDER_IMG = "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='240' height='240' viewBox='0 0 240 240' fill='%23f1f5f9'%3E%3Crect width='240' height='240' fill='%23f1f5f9'/%3E%3Cpath d='M80 150 L110 110 L140 140 L160 120 L190 160 Z' fill='%23cbd5e1'/%3E%3Ccircle cx='100' cy='85' r='12' fill='%2394a3b8'/%3E%3Ctext x='50%25' y='190' font-family='sans-serif' font-size='12' fill='%2364748b' text-anchor='middle'%3ENo Preview Available%3C/text%3E%3C/svg%3E";

// State Management
const state = {
  rawProducts: [...INITIAL_PRODUCTS],
  filteredProducts: [...INITIAL_PRODUCTS],
  activeSource: "all",
  activeAvailability: "all",
  searchTerm: "",
  sortOption: "price_asc",
  viewMode: "grid", // "grid" or "table"
  minPrice: null,
  maxPrice: null,
  dataSource: "demo" // "demo" or "api" or "file"
};

// DOM Elements
const elements = {
  productsGrid: document.getElementById("products-grid"),
  productsTable: document.getElementById("products-table"),
  tableContainer: document.getElementById("table-container"),
  emptyState: document.getElementById("empty-state"),
  searchInput: document.getElementById("search-input"),
  sortSelect: document.getElementById("sort-select"),
  sourceChips: document.querySelectorAll("[data-source-filter]"),
  availSelect: document.getElementById("avail-select"),
  viewGridBtn: document.getElementById("view-grid-btn"),
  viewTableBtn: document.getElementById("view-table-btn"),
  themeToggleBtn: document.getElementById("theme-toggle"),
  shownCount: document.getElementById("shown-count"),
  totalTracked: document.getElementById("total-tracked"),
  amazonCount: document.getElementById("amazon-count"),
  noonCount: document.getElementById("noon-count"),
  lowestPrice: document.getElementById("lowest-price"),
  apiStatusBadge: document.getElementById("api-status-badge"),
  apiStatusText: document.getElementById("api-status-text"),
  productModal: document.getElementById("product-modal"),
  modalDetails: document.getElementById("modal-details"),
  modalClose: document.getElementById("modal-close"),
  jsonFileInput: document.getElementById("json-file-input"),
  refreshBtn: document.getElementById("refresh-btn"),
  toastContainer: document.getElementById("toast-container")
};

// ----------------------------------------------------
// Utility Functions
// ----------------------------------------------------

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function parseNumber(val) {
  if (val === null || val === undefined) return null;
  if (typeof val === "number") return val;
  const cleaned = String(val).replace(/[^0-9.]/g, "");
  const num = parseFloat(cleaned);
  return isNaN(num) ? null : num;
}

function formatPrice(price, currency = "EGP") {
  const num = parseNumber(price);
  if (num === null) return "N/A";
  return `${num.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${currency || "EGP"}`;
}

function parseRatingValue(rating) {
  if (!rating) return 0;
  const match = String(rating).match(/([0-9]+(\.[0-9]+)?)/);
  return match ? parseFloat(match[1]) : 0;
}

function renderStars(ratingStr) {
  const rating = parseRatingValue(ratingStr);
  const fullStars = Math.floor(rating);
  const hasHalf = rating % 1 >= 0.4;
  let starsHtml = "";

  for (let i = 0; i < 5; i++) {
    if (i < fullStars) {
      starsHtml += "★";
    } else if (i === fullStars && hasHalf) {
      starsHtml += "★";
    } else {
      starsHtml += "☆";
    }
  }

  const label = rating > 0 ? rating.toFixed(1) : "No rating";
  return `
    <div class="product-rating" title="Rating: ${escapeHtml(ratingStr || 'Not rated')}">
      <span class="stars">${starsHtml}</span>
      <span class="rating-text">${label}</span>
    </div>
  `;
}

function getAvailabilityClass(avail) {
  if (!avail) return "available";
  const lower = String(avail).toLowerCase();
  if (lower.includes("out of stock") || lower.includes("unavailable")) return "unavailable";
  if (lower.includes("left") || lower.includes("only") || lower.includes("limited")) return "limited";
  return "available";
}

function formatDate(dateStr) {
  if (!dateStr) return "Unknown";
  try {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    return d.toLocaleString("en-GB", {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit"
    });
  } catch {
    return dateStr;
  }
}

function showToast(message, type = "info") {
  if (!elements.toastContainer) return;
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `<span>${escapeHtml(message)}</span>`;
  elements.toastContainer.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateY(10px)";
    setTimeout(() => toast.remove(), 300);
  }, 3200);
}

// ----------------------------------------------------
// UI Rendering
// ----------------------------------------------------

function updateStats() {
  const total = state.rawProducts.length;
  const amazonItems = state.rawProducts.filter(p => (p.source || "").toLowerCase() === "amazon");
  const noonItems = state.rawProducts.filter(p => (p.source || "").toLowerCase() === "noon");

  let min = null;
  state.rawProducts.forEach(p => {
    const pr = parseNumber(p.price);
    if (pr !== null && pr > 0) {
      if (min === null || pr < min) min = pr;
    }
  });

  if (elements.totalTracked) elements.totalTracked.textContent = total;
  if (elements.amazonCount) elements.amazonCount.textContent = amazonItems.length;
  if (elements.noonCount) elements.noonCount.textContent = noonItems.length;
  if (elements.lowestPrice) {
    elements.lowestPrice.textContent = min !== null ? `${min.toLocaleString("en-US")} EGP` : "--";
  }
}

function applyFiltersAndSort() {
  let list = [...state.rawProducts];

  // Search keyword (matches title or source)
  if (state.searchTerm) {
    const query = state.searchTerm.toLowerCase();
    list = list.filter(p =>
      (p.title && p.title.toLowerCase().includes(query)) ||
      (p.source && p.source.toLowerCase().includes(query)) ||
      (p.availability && p.availability.toLowerCase().includes(query))
    );
  }

  // Source platform filter
  if (state.activeSource !== "all") {
    list = list.filter(p => (p.source || "").toLowerCase() === state.activeSource.toLowerCase());
  }

  // Availability filter
  if (state.activeAvailability !== "all") {
    list = list.filter(p => {
      const cls = getAvailabilityClass(p.availability);
      return cls === state.activeAvailability;
    });
  }

  // Sorting
  list.sort((a, b) => {
    const priceA = parseNumber(a.price) ?? 0;
    const priceB = parseNumber(b.price) ?? 0;
    const rateA = parseRatingValue(a.rating);
    const rateB = parseRatingValue(b.rating);
    const dateA = new Date(a.scraped_at || 0).getTime();
    const dateB = new Date(b.scraped_at || 0).getTime();

    switch (state.sortOption) {
      case "price_asc":
        return priceA - priceB;
      case "price_desc":
        return priceB - priceA;
      case "rating_desc":
        return rateB - rateA;
      case "date_desc":
        return dateB - dateA;
      case "date_asc":
        return dateA - dateB;
      case "title_asc":
        return (a.title || "").localeCompare(b.title || "");
      default:
        return 0;
    }
  });

  state.filteredProducts = list;
  renderProducts();
}

function renderProducts() {
  const items = state.filteredProducts;

  if (elements.shownCount) {
    elements.shownCount.textContent = items.length;
  }

  if (items.length === 0) {
    if (elements.productsGrid) elements.productsGrid.style.display = "none";
    if (elements.tableContainer) elements.tableContainer.style.display = "none";
    if (elements.emptyState) elements.emptyState.style.display = "block";
    return;
  }

  if (elements.emptyState) elements.emptyState.style.display = "none";

  if (state.viewMode === "grid") {
    if (elements.productsGrid) elements.productsGrid.style.display = "grid";
    if (elements.tableContainer) elements.tableContainer.style.display = "none";
    renderGrid(items);
  } else {
    if (elements.productsGrid) elements.productsGrid.style.display = "none";
    if (elements.tableContainer) elements.tableContainer.style.display = "block";
    renderTable(items);
  }
}

function renderGrid(items) {
  if (!elements.productsGrid) return;
  elements.productsGrid.innerHTML = "";

  items.forEach((item, index) => {
    const sourceClass = (item.source || "web").toLowerCase();
    const availClass = getAvailabilityClass(item.availability);
    const safeTitle = escapeHtml(item.title || "Untitled Product");
    const safeUrl = item.url ? escapeHtml(item.url) : "#";
    const safeImg = item.image_url ? escapeHtml(item.image_url) : PLACEHOLDER_IMG;
    const formattedDate = formatDate(item.scraped_at);

    const card = document.createElement("article");
    card.className = "product-card";
    card.innerHTML = `
      <div class="card-media">
        <span class="badge-source ${sourceClass}">${escapeHtml(item.source || "Store")}</span>
        <span class="badge-availability ${availClass}">${escapeHtml(item.availability || "Available")}</span>
        <img 
          src="${safeImg}" 
          alt="${safeTitle}" 
          class="card-img" 
          loading="lazy"
          onerror="this.onerror=null; this.src='${PLACEHOLDER_IMG}';"
        />
      </div>

      <div class="card-body">
        <h3 class="product-title" title="${safeTitle}">${safeTitle}</h3>
        
        ${renderStars(item.rating)}

        <div class="price-box">
          <span class="price-main">${parseNumber(item.price)?.toLocaleString("en-US", { minimumFractionDigits: 2 }) || "N/A"}</span>
          <span class="currency-tag">${escapeHtml(item.currency || "EGP")}</span>
        </div>

        <div class="card-footer">
          <div class="scraped-date" title="Scraped At: ${escapeHtml(item.scraped_at || 'Unknown')}">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="12" cy="12" r="10"></circle>
              <polyline points="12 6 12 12 16 14"></polyline>
            </svg>
            <span>Scraped: ${formattedDate}</span>
          </div>

          <div class="card-actions">
            <a href="${safeUrl}" target="_blank" rel="noopener noreferrer" class="btn-visit">
              <span>Visit on ${escapeHtml(item.source || "Site")}</span>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path>
                <polyline points="15 3 21 3 21 9"></polyline>
                <line x1="10" y1="14" x2="21" y2="3"></line>
              </svg>
            </a>
            <button class="btn-detail" data-detail-index="${index}" title="View all scraped attributes">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="1"></circle>
                <circle cx="19" cy="12" r="1"></circle>
                <circle cx="5" cy="12" r="1"></circle>
              </svg>
            </button>
          </div>
        </div>
      </div>
    `;

    // Hook up details modal
    const detailBtn = card.querySelector("[data-detail-index]");
    if (detailBtn) {
      detailBtn.addEventListener("click", () => openProductModal(item));
    }

    elements.productsGrid.appendChild(card);
  });
}

function renderTable(items) {
  if (!elements.productsTable) return;
  const tbody = elements.productsTable.querySelector("tbody");
  if (!tbody) return;
  tbody.innerHTML = "";

  items.forEach((item, index) => {
    const sourceClass = (item.source || "web").toLowerCase();
    const availClass = getAvailabilityClass(item.availability);
    const safeTitle = escapeHtml(item.title || "Untitled Product");
    const safeUrl = item.url ? escapeHtml(item.url) : "#";
    const safeImg = item.image_url ? escapeHtml(item.image_url) : PLACEHOLDER_IMG;

    const row = document.createElement("tr");
    row.innerHTML = `
      <td>
        <img 
          src="${safeImg}" 
          alt="Thumbnail" 
          class="table-img" 
          onerror="this.onerror=null; this.src='${PLACEHOLDER_IMG}';"
        />
      </td>
      <td>
        <a href="${safeUrl}" target="_blank" rel="noopener noreferrer" class="table-title" title="${safeTitle}">
          ${safeTitle}
        </a>
      </td>
      <td>
        <span class="badge-source ${sourceClass}">${escapeHtml(item.source || "N/A")}</span>
      </td>
      <td>
        <strong style="color: var(--text-main); font-size: 0.95rem;">
          ${formatPrice(item.price, item.currency)}
        </strong>
      </td>
      <td>
        <span style="font-weight: 600; color: #f59e0b;">★ ${parseRatingValue(item.rating).toFixed(1)}</span>
      </td>
      <td>
        <span class="badge-availability ${availClass}">${escapeHtml(item.availability || "Available")}</span>
      </td>
      <td style="color: var(--text-muted); font-size: 0.8rem; white-space: nowrap;">
        ${formatDate(item.scraped_at)}
      </td>
      <td>
        <div style="display: flex; gap: 0.4rem;">
          <a href="${safeUrl}" target="_blank" rel="noopener noreferrer" class="btn btn-outline" style="padding: 0.35rem 0.65rem; font-size: 0.75rem;">
            Open ↗
          </a>
          <button class="btn btn-outline" style="padding: 0.35rem 0.65rem; font-size: 0.75rem;" data-row-detail="${index}">
            Details
          </button>
        </div>
      </td>
    `;

    const detailBtn = row.querySelector("[data-row-detail]");
    if (detailBtn) {
      detailBtn.addEventListener("click", () => openProductModal(item));
    }

    tbody.appendChild(row);
  });
}

// ----------------------------------------------------
// Details Modal
// ----------------------------------------------------

function openProductModal(product) {
  if (!elements.productModal || !elements.modalDetails) return;

  const safeTitle = escapeHtml(product.title || "Product Details");
  const safeImg = product.image_url ? escapeHtml(product.image_url) : PLACEHOLDER_IMG;
  const safeUrl = product.url ? escapeHtml(product.url) : "#";

  elements.modalDetails.innerHTML = `
    <div style="display: flex; gap: 1.5rem; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 1.25rem;">
      <img 
        src="${safeImg}" 
        alt="${safeTitle}" 
        style="width: 100px; height: 100px; object-fit: contain; background: #fff; border-radius: var(--radius-sm); border: 1px solid var(--border); padding: 6px;"
        onerror="this.onerror=null; this.src='${PLACEHOLDER_IMG}';"
      />
      <div>
        <h4 style="font-size: 1.05rem; font-weight: 700; margin-bottom: 0.5rem; line-height: 1.4;">${safeTitle}</h4>
        <div style="font-size: 1.25rem; font-weight: 800; color: var(--primary);">
          ${formatPrice(product.price, product.currency)}
        </div>
      </div>
    </div>

    <div class="modal-meta-grid">
      <div class="modal-meta-item">
        <div class="modal-meta-label">Source Platform</div>
        <div class="modal-meta-val"><span class="badge-source ${(product.source || '').toLowerCase()}">${escapeHtml(product.source || "N/A")}</span></div>
      </div>
      <div class="modal-meta-item">
        <div class="modal-meta-label">Availability</div>
        <div class="modal-meta-val"><span class="badge-availability ${getAvailabilityClass(product.availability)}">${escapeHtml(product.availability || "Unknown")}</span></div>
      </div>
      <div class="modal-meta-item">
        <div class="modal-meta-label">Rating</div>
        <div class="modal-meta-val">${escapeHtml(product.rating || "No ratings recorded")}</div>
      </div>
      <div class="modal-meta-item">
        <div class="modal-meta-label">Scraped At</div>
        <div class="modal-meta-val">${escapeHtml(product.scraped_at || "N/A")}</div>
      </div>
      <div class="modal-meta-item" style="grid-column: 1 / -1;">
        <div class="modal-meta-label">Product URL</div>
        <div class="modal-meta-val">
          <a href="${safeUrl}" target="_blank" rel="noopener noreferrer" style="color: var(--primary); text-decoration: underline;">
            ${safeUrl}
          </a>
        </div>
      </div>
      <div class="modal-meta-item" style="grid-column: 1 / -1;">
        <div class="modal-meta-label">Image URL</div>
        <div class="modal-meta-val" style="font-size: 0.8rem; font-family: monospace;">
          ${escapeHtml(product.image_url || "N/A")}
        </div>
      </div>
    </div>

    <div style="margin-top: 1.5rem; display: flex; justify-content: flex-end; gap: 0.75rem;">
      <a href="${safeUrl}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">
        Go to Platform ↗
      </a>
    </div>
  `;

  elements.productModal.classList.add("active");
}

function closeProductModal() {
  if (elements.productModal) {
    elements.productModal.classList.remove("active");
  }
}

// ----------------------------------------------------
// Data Fetching & API Support
// ----------------------------------------------------

async function fetchProductsFromAPI() {
  const endpoints = [
    "/api/products",
    "http://127.0.0.1:8000/products",
    "http://localhost:8000/products"
  ];

  setApiStatus("checking", "Connecting to API...");

  for (const endpoint of endpoints) {
    try {
      const response = await fetch(endpoint, {
        headers: { "Accept": "application/json" }
      });
      if (response.ok) {
        const data = await response.json();
        const items = Array.isArray(data) ? data : (data.products || data.items || []);
        if (items.length > 0) {
          state.rawProducts = items;
          state.dataSource = "api";
          setApiStatus("online", `API Live (${items.length} items)`);
          showToast(`Successfully loaded ${items.length} products from ${endpoint}`, "success");
          updateStats();
          applyFiltersAndSort();
          return true;
        }
      }
    } catch {
      // Continue to next endpoint check
    }
  }

  // If endpoints are unreachable, fall back to sample dataset gracefully
  setApiStatus("mock", "Demo Data (API Offline)");
  showToast("FastAPI backend not detected. Displaying demo scraper dataset.", "info");
  state.dataSource = "demo";
  updateStats();
  applyFiltersAndSort();
  return false;
}

function setApiStatus(status, text) {
  if (!elements.apiStatusBadge || !elements.apiStatusText) return;
  elements.apiStatusBadge.className = `api-badge ${status}`;
  elements.apiStatusText.textContent = text;
}

// ----------------------------------------------------
// Event Listeners & Initialization
// ----------------------------------------------------

function initEventListeners() {
  // Search
  if (elements.searchInput) {
    elements.searchInput.addEventListener("input", (e) => {
      state.searchTerm = e.target.value.trim();
      applyFiltersAndSort();
    });
  }

  // Sort
  if (elements.sortSelect) {
    elements.sortSelect.addEventListener("change", (e) => {
      state.sortOption = e.target.value;
      applyFiltersAndSort();
    });
  }

  // Source Chips (All, Amazon, Noon)
  elements.sourceChips.forEach(chip => {
    chip.addEventListener("click", () => {
      elements.sourceChips.forEach(c => c.classList.remove("active"));
      chip.classList.add("active");
      state.activeSource = chip.getAttribute("data-source-filter");
      applyFiltersAndSort();
    });
  });

  // Availability Select
  if (elements.availSelect) {
    elements.availSelect.addEventListener("change", (e) => {
      state.activeAvailability = e.target.value;
      applyFiltersAndSort();
    });
  }

  // View Mode Toggles (Grid vs Table)
  if (elements.viewGridBtn) {
    elements.viewGridBtn.addEventListener("click", () => {
      state.viewMode = "grid";
      elements.viewGridBtn.classList.add("active");
      elements.viewTableBtn?.classList.remove("active");
      renderProducts();
    });
  }

  if (elements.viewTableBtn) {
    elements.viewTableBtn.addEventListener("click", () => {
      state.viewMode = "table";
      elements.viewTableBtn.classList.add("active");
      elements.viewGridBtn?.classList.remove("active");
      renderProducts();
    });
  }

  // Refresh / Re-check API button
  if (elements.refreshBtn) {
    elements.refreshBtn.addEventListener("click", () => {
      fetchProductsFromAPI();
    });
  }

  // Theme Toggle (Dark / Light)
  if (elements.themeToggleBtn) {
    const savedTheme = localStorage.getItem("crossprice_theme") || "light";
    document.documentElement.setAttribute("data-theme", savedTheme);
    elements.themeToggleBtn.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme");
      const next = current === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("crossprice_theme", next);
    });
  }

  // Close Modal
  if (elements.modalClose) {
    elements.modalClose.addEventListener("click", closeProductModal);
  }
  if (elements.productModal) {
    elements.productModal.addEventListener("click", (e) => {
      if (e.target === elements.productModal) closeProductModal();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeProductModal();
  });

  // Direct JSON file load (Drag or browse products.json scraped file)
  if (elements.jsonFileInput) {
    elements.jsonFileInput.addEventListener("change", (e) => {
      const file = e.target.files[0];
      if (!file) return;

      const reader = new FileReader();
      reader.onload = (event) => {
        try {
          const parsed = JSON.parse(event.target.result);
          const items = Array.isArray(parsed) ? parsed : (parsed.products || parsed.items || []);
          if (!Array.isArray(items) || items.length === 0) {
            showToast("JSON loaded but found no product items array.", "warning");
            return;
          }
          state.rawProducts = items;
          state.dataSource = "file";
          setApiStatus("online", `Loaded ${file.name}`);
          showToast(`Imported ${items.length} products from ${file.name}`, "success");
          updateStats();
          applyFiltersAndSort();
        } catch (err) {
          showToast("Failed to parse JSON file: " + err.message, "danger");
        }
      };
      reader.readAsText(file);
    });
  }
}

// Bootstrap Application
document.addEventListener("DOMContentLoaded", () => {
  initEventListeners();
  updateStats();
  applyFiltersAndSort();
  fetchProductsFromAPI();
});
