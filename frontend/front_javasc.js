/**
 * ==========================================================================
 * CROSSPRICE — Intelligent Data Platform Engine
 * Handles Multi-Store, Multi-Category, Real-Time Comparison & Space UI
 * ==========================================================================
 */

// --------------------------------------------------------------------------
// Multi-Store, Multi-Category Master Catalog (Extensible Architecture)
// --------------------------------------------------------------------------
const CATALOG_DATABASE = [
  // --- MOBILES ---
  {
    id: "ip15-128-blk",
    badge: "iP 15",
    category: "mobiles",
    brand: "Apple",
    model: "iPhone 15",
    title: "Apple iPhone 15 · 128GB · Black",
    specsLine: "APPLE · 128GB · BLACK · 6.1\"",
    storage: "128GB",
    color: "Black",
    rating: 4.6,
    ratingSource: "Amazon.eg",
    lastChecked: "Today at 01:00",
    description: "Same listing, tracked on both stores since it first appeared. The price below is the lowest of the two right now.",
    image: "https://m.media-amazon.com/images/I/71d7rfSl0wL._AC_SL1500_.jpg",
    originalPrice: 45999,
    stores: {
      amazon: { name: "Amazon.eg", price: 42999, inStock: true, availability: "In stock", url: "https://www.amazon.eg/dp/B0CHX1W1XY" },
      noon: { name: "Noon", price: 41500, inStock: true, availability: "In stock", url: "https://www.noon.com/egypt-en/iphone-15-128gb-black-5g/N53432531A/p/" },
      jumia: { name: "Jumia", price: 43200, inStock: true, availability: "In stock", url: "#" }
    },
    history: [
      { day: "14 days ago", price: 45999 },
      { day: "12 days ago", price: 45500 },
      { day: "10 days ago", price: 44800 },
      { day: "8 days ago", price: 44200 },
      { day: "7 days ago", price: 43100 },
      { day: "6 days ago", price: 43400 },
      { day: "4 days ago", price: 42600 },
      { day: "2 days ago", price: 41800 },
      { day: "Today", price: 41500 }
    ]
  },
  {
    id: "ip15p-256-nat",
    badge: "iP15P",
    category: "mobiles",
    brand: "Apple",
    model: "iPhone 15 Pro",
    title: "Apple iPhone 15 Pro · 256GB · Natural Titanium",
    specsLine: "APPLE · 256GB · TITANIUM · 6.1\"",
    storage: "256GB",
    color: "Natural Titanium",
    rating: 4.7,
    ratingSource: "Amazon.eg",
    lastChecked: "Today at 01:00",
    description: "Aerospace-grade titanium design with A17 Pro chip and USB-C speed.",
    image: "https://m.media-amazon.com/images/I/81+GIkwqLUL._AC_SL1500_.jpg",
    originalPrice: 61000,
    stores: {
      amazon: { name: "Amazon.eg", price: 58200, inStock: true, availability: "In stock", url: "https://www.amazon.eg/dp/B0CHWV4JNT" },
      noon: { name: "Noon", price: 57400, inStock: true, availability: "Only 2 left", url: "https://www.noon.com" }
    },
    history: [
      { day: "14 days ago", price: 61000 },
      { day: "10 days ago", price: 59800 },
      { day: "6 days ago", price: 58900 },
      { day: "3 days ago", price: 57900 },
      { day: "Today", price: 57400 }
    ]
  },
  {
    id: "ip17p-256-slv",
    badge: "iP17P",
    category: "mobiles",
    brand: "Apple",
    model: "iPhone 17 Pro",
    title: "Apple iPhone 17 Pro · 256GB · Silver",
    specsLine: "APPLE · 256GB · SILVER · 6.3\"",
    storage: "256GB",
    color: "Silver",
    rating: 4.8,
    ratingSource: "Amazon.eg",
    lastChecked: "Today at 01:00",
    description: "Next-generation Apple flagship with pro optical zoom and titanium casing.",
    image: "https://m.media-amazon.com/images/I/61rK2UbzFTL._AC_UL320_.jpg",
    originalPrice: 91000,
    stores: {
      amazon: { name: "Amazon.eg", price: 86999, inStock: true, availability: "In stock", url: "https://www.amazon.eg" },
      noon: { name: "Noon", price: 88200, inStock: true, availability: "In stock", url: "https://www.noon.com" }
    },
    history: [
      { day: "14 days ago", price: 91000 },
      { day: "8 days ago", price: 89500 },
      { day: "4 days ago", price: 87800 },
      { day: "Today", price: 86999 }
    ]
  },
  {
    id: "ip17pm-256-org",
    badge: "i17PM",
    category: "mobiles",
    brand: "Apple",
    model: "iPhone 17 Pro Max",
    title: "Apple iPhone 17 Pro Max · 256GB · Cosmic Orange",
    specsLine: "APPLE · 256GB · COSMIC ORANGE · 6.7\"",
    storage: "256GB",
    color: "Cosmic Orange",
    rating: 4.9,
    ratingSource: "Noon",
    lastChecked: "Today at 01:00",
    description: "Ultra flagship with maximum screen estate, all-day thermal cooling and battery life.",
    image: "https://m.media-amazon.com/images/I/61yXZ6sG6GL._AC_UL320_.jpg",
    originalPrice: 99500,
    stores: {
      amazon: { name: "Amazon.eg", price: 94500, inStock: true, availability: "In stock", url: "https://www.amazon.eg" },
      noon: { name: "Noon", price: 95999, inStock: true, availability: "In stock", url: "https://www.noon.com" }
    },
    history: [
      { day: "14 days ago", price: 99500 },
      { day: "9 days ago", price: 97800 },
      { day: "5 days ago", price: 96200 },
      { day: "Today", price: 94500 }
    ]
  },
  {
    id: "ip14-128-mid",
    badge: "iP 14",
    category: "mobiles",
    brand: "Apple",
    model: "iPhone 14",
    title: "Apple iPhone 14 · 128GB · Midnight",
    specsLine: "APPLE · 128GB · MIDNIGHT · 6.1\"",
    storage: "128GB",
    color: "Midnight",
    rating: 4.5,
    ratingSource: "Amazon.eg",
    lastChecked: "Today at 01:00",
    description: "Durable Ceramic Shield front, all-day battery life, and Crash Detection safety.",
    image: "https://m.media-amazon.com/images/I/61bK6PMOC3L._AC_SL1500_.jpg",
    originalPrice: 36500,
    stores: {
      amazon: { name: "Amazon.eg", price: 33500, inStock: true, availability: "In stock", url: "https://www.amazon.eg" },
      noon: { name: "Noon", price: 34200, inStock: true, availability: "In stock", url: "https://www.noon.com" }
    },
    history: [
      { day: "14 days ago", price: 36500 },
      { day: "8 days ago", price: 35000 },
      { day: "Today", price: 33500 }
    ]
  },
  {
    id: "s23-256-blk",
    badge: "S23",
    category: "mobiles",
    brand: "Samsung",
    model: "Galaxy S23",
    title: "Samsung Galaxy S23 · 256GB · Phantom Black",
    specsLine: "SAMSUNG · 256GB · PHANTOM BLACK · 6.1\"",
    storage: "256GB",
    color: "Phantom Black",
    rating: 4.6,
    ratingSource: "Noon",
    lastChecked: "Today at 01:00",
    description: "Compact powerhouse with Snapdragon 8 Gen 2 and Dynamic AMOLED 2X 120Hz display.",
    image: "https://m.media-amazon.com/images/I/71qGismu6NL._AC_SL1500_.jpg",
    originalPrice: 34999,
    stores: {
      amazon: { name: "Amazon.eg", price: 32999, inStock: true, availability: "In stock", url: "https://www.amazon.eg" },
      noon: { name: "Noon", price: 31750, inStock: true, availability: "In stock", url: "https://www.noon.com" }
    },
    history: [
      { day: "14 days ago", price: 34999 },
      { day: "9 days ago", price: 33500 },
      { day: "4 days ago", price: 32400 },
      { day: "Today", price: 31750 }
    ]
  },
  {
    id: "s24u-512-gry",
    badge: "S24U",
    category: "mobiles",
    brand: "Samsung",
    model: "Galaxy S24 Ultra",
    title: "Samsung Galaxy S24 Ultra · 512GB · Titanium Gray",
    specsLine: "SAMSUNG · 512GB · TITANIUM GRAY · 6.8\"",
    storage: "512GB",
    color: "Titanium Gray",
    rating: 4.8,
    ratingSource: "Amazon.eg",
    lastChecked: "Today at 01:00",
    description: "Galaxy AI powerhouse with built-in S Pen, Titanium frame, and 200MP camera.",
    image: "https://m.media-amazon.com/images/I/71WjsZekwfL._AC_SL1500_.jpg",
    originalPrice: 79999,
    stores: {
      amazon: { name: "Amazon.eg", price: 74999, inStock: true, availability: "In stock", url: "https://www.amazon.eg" },
      noon: { name: "Noon", price: 73100, inStock: true, availability: "Only 1 left", url: "https://www.noon.com" }
    },
    history: [
      { day: "14 days ago", price: 79999 },
      { day: "10 days ago", price: 77500 },
      { day: "6 days ago", price: 75200 },
      { day: "Today", price: 73100 }
    ]
  },
  {
    id: "xi13-256-blk",
    badge: "Xi13",
    category: "mobiles",
    brand: "Xiaomi",
    model: "Xiaomi 13 Pro",
    title: "Xiaomi 13 Pro · 256GB · Ceramic Black",
    specsLine: "XIAOMI · 256GB · CERAMIC BLACK · 6.4\"",
    storage: "256GB",
    color: "Ceramic Black",
    rating: 4.5,
    ratingSource: "Noon",
    lastChecked: "Today at 01:00",
    description: "Leica professional optical lens with Snapdragon 8 Gen 2 and 120W HyperCharge.",
    image: "https://m.media-amazon.com/images/I/61vGkWnJALL._AC_SL1500_.jpg",
    originalPrice: 29500,
    stores: {
      amazon: { name: "Amazon.eg", price: 27800, inStock: true, availability: "In stock", url: "https://www.amazon.eg" },
      noon: { name: "Noon", price: 26950, inStock: true, availability: "In stock", url: "https://www.noon.com" }
    },
    history: [
      { day: "14 days ago", price: 29500 },
      { day: "8 days ago", price: 28400 },
      { day: "Today", price: 26950 }
    ]
  },

  // --- LAPTOPS & COMPUTERS ---
  {
    id: "mbp16-m3-blk",
    badge: "MBP16",
    category: "laptops",
    brand: "Apple",
    model: "MacBook Pro 16",
    title: "Apple MacBook Pro 16\" · M3 Max · 36GB RAM · 1TB SSD",
    specsLine: "APPLE · M3 MAX · 36GB RAM · 1TB SSD · SPACE BLACK",
    storage: "1TB",
    color: "Space Black",
    rating: 4.9,
    ratingSource: "Amazon.eg",
    lastChecked: "Today at 01:00",
    description: "Extreme performance for machine learning workflows and 8K rendering with Liquid Retina XDR display.",
    image: "https://m.media-amazon.com/images/I/61bxf25DDdL._AC_SL1500_.jpg",
    originalPrice: 198000,
    stores: {
      amazon: { name: "Amazon.eg", price: 189000, inStock: true, availability: "In stock", url: "https://www.amazon.eg" },
      noon: { name: "Noon", price: 184500, inStock: true, availability: "In stock", url: "https://www.noon.com" },
      btech: { name: "B.TECH", price: 192000, inStock: true, availability: "In stock", url: "#" }
    },
    history: [
      { day: "14 days ago", price: 198000 },
      { day: "8 days ago", price: 191000 },
      { day: "Today", price: 184500 }
    ]
  },
  {
    id: "dell-xps16-plt",
    badge: "XPS16",
    category: "laptops",
    brand: "Dell",
    model: "Dell XPS 16",
    title: "Dell XPS 16 (9640) · Intel Core Ultra 7 · 32GB RAM · 1TB",
    specsLine: "DELL · CORE ULTRA 7 · RTX 4060 · 32GB · 1TB · 4K OLED",
    storage: "1TB",
    color: "Platinum Silver",
    rating: 4.7,
    ratingSource: "Amazon.eg",
    lastChecked: "Today at 01:00",
    description: "Futuristic zero-lattice keyboard, haptic glass touchpad and edge-to-edge OLED InfinityEdge.",
    image: "https://m.media-amazon.com/images/I/71Y+P6f+x+L._AC_SL1500_.jpg",
    originalPrice: 125000,
    stores: {
      amazon: { name: "Amazon.eg", price: 119500, inStock: true, availability: "In stock", url: "https://www.amazon.eg" },
      noon: { name: "Noon", price: 121000, inStock: true, availability: "Only 1 left", url: "https://www.noon.com" }
    },
    history: [
      { day: "14 days ago", price: 125000 },
      { day: "9 days ago", price: 122000 },
      { day: "Today", price: 119500 }
    ]
  },
  {
    id: "len-x1c-blk",
    badge: "X1C12",
    category: "laptops",
    brand: "Lenovo",
    model: "ThinkPad X1 Carbon Gen 12",
    title: "Lenovo ThinkPad X1 Carbon Gen 12 · 32GB RAM · 1TB SSD",
    specsLine: "LENOVO · CORE ULTRA 7 155H · 32GB · 1TB · CARBON FIBER",
    storage: "1TB",
    color: "Deep Black",
    rating: 4.8,
    ratingSource: "Amazon.eg",
    lastChecked: "Today at 01:00",
    description: "The gold standard ultralight business laptop with legendary keyboard and MIL-SPEC durability.",
    image: "https://m.media-amazon.com/images/I/61k1jYqSfaL._AC_SL1500_.jpg",
    originalPrice: 112000,
    stores: {
      amazon: { name: "Amazon.eg", price: 106900, inStock: true, availability: "In stock", url: "https://www.amazon.eg" },
      noon: { name: "Noon", price: 108500, inStock: true, availability: "In stock", url: "https://www.noon.com" }
    },
    history: [
      { day: "14 days ago", price: 112000 },
      { day: "7 days ago", price: 109000 },
      { day: "Today", price: 106900 }
    ]
  },

  // --- TABLETS & ACCESSORIES ---
  {
    id: "ipad-pro-13-m4",
    badge: "iPP13",
    category: "tablets",
    brand: "Apple",
    model: "iPad Pro 13\"",
    title: "Apple iPad Pro 13\" (M4) · 256GB · Space Black",
    specsLine: "APPLE · M4 CHIP · TANDEM OLED · 256GB · 5.1MM THIN",
    storage: "256GB",
    color: "Space Black",
    rating: 4.9,
    ratingSource: "Noon",
    lastChecked: "Today at 01:00",
    description: "Ultra Retina XDR display driven by the groundbreaking M4 chip in the thinnest Apple product ever.",
    image: "https://m.media-amazon.com/images/I/61VbkhdE0rL._AC_SL1500_.jpg",
    originalPrice: 72000,
    stores: {
      amazon: { name: "Amazon.eg", price: 68500, inStock: true, availability: "In stock", url: "https://www.amazon.eg" },
      noon: { name: "Noon", price: 66900, inStock: true, availability: "In stock", url: "https://www.noon.com" }
    },
    history: [
      { day: "14 days ago", price: 72000 },
      { day: "8 days ago", price: 69200 },
      { day: "Today", price: 66900 }
    ]
  }
];

// Helper: Determine best price and store for any product
function computeProductPricing(product) {
  let minPrice = Infinity;
  let bestStoreKey = null;
  const storeEntries = Object.entries(product.stores);

  storeEntries.forEach(([key, store]) => {
    if (store && store.price && store.price < minPrice) {
      minPrice = store.price;
      bestStoreKey = key;
    }
  });

  const original = product.originalPrice || minPrice;
  const dropAmount = original - minPrice;
  const dropPercent = original > minPrice ? ((dropAmount / original) * 100).toFixed(1) : "0.0";

  return {
    bestPrice: minPrice,
    bestStoreKey: bestStoreKey,
    bestStoreName: product.stores[bestStoreKey]?.name || "Online",
    originalPrice: original,
    dropAmount: dropAmount,
    dropPercent: dropPercent
  };
}

// --------------------------------------------------------------------------
// Application State Controller
// --------------------------------------------------------------------------
const AppState = {
  activeView: "home", // "home" | "catalog" | "details"
  selectedCategory: "all",
  selectedBrand: "all",
  selectedStorage: "all",
  sortMethod: "lowest",
  searchKeyword: "",
  activeProduct: CATALOG_DATABASE[0],

  init() {
    this.bindEvents();
    this.renderHomeDrops();
    this.renderCatalog();
    this.handleRoute();
  },

  bindEvents() {
    // Navigation routing
    document.querySelectorAll("[data-nav-view]").forEach(btn => {
      btn.addEventListener("click", (e) => {
        e.preventDefault();
        const view = btn.getAttribute("data-nav-view");
        const cat = btn.getAttribute("data-category") || "all";
        this.navigateTo(view, { category: cat });
      });
    });

    // Hero search input
    const heroInput = document.getElementById("hero-search-input");
    const heroBtn = document.getElementById("hero-search-btn");
    if (heroBtn && heroInput) {
      const execSearch = () => {
        const val = heroInput.value.trim();
        this.searchKeyword = val;
        this.navigateTo("catalog", { search: val });
      };
      heroBtn.addEventListener("click", execSearch);
      heroInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") execSearch();
      });
    }

    // Hero suggestion tags
    document.querySelectorAll(".pill-item[data-query]").forEach(pill => {
      pill.addEventListener("click", () => {
        const query = pill.getAttribute("data-query");
        this.searchKeyword = query;
        this.navigateTo("catalog", { search: query });
      });
    });

    // Catalog search
    const catalogSearchInput = document.getElementById("catalog-search-input");
    if (catalogSearchInput) {
      catalogSearchInput.addEventListener("input", (e) => {
        this.searchKeyword = e.target.value.trim().toLowerCase();
        this.renderCatalog();
      });
    }

    // Category tabs in catalog
    document.querySelectorAll(".category-tab-btn[data-cat]").forEach(tab => {
      tab.addEventListener("click", () => {
        document.querySelectorAll(".category-tab-btn").forEach(t => t.classList.remove("active"));
        tab.classList.add("active");
        this.selectedCategory = tab.getAttribute("data-cat");
        this.updateBrandChips();
        this.renderCatalog();
      });
    });

    // Sort select
    const sortSelect = document.getElementById("catalog-sort-select");
    if (sortSelect) {
      sortSelect.addEventListener("change", (e) => {
        this.sortMethod = e.target.value;
        this.renderCatalog();
      });
    }

    // "How it works" Modal triggers
    const modal = document.getElementById("how-it-works-modal");
    const openModalBtns = document.querySelectorAll(".btn-open-modal");
    const closeModalBtn = document.getElementById("modal-close-x");
    if (modal) {
      openModalBtns.forEach(btn => {
        btn.addEventListener("click", (e) => {
          e.preventDefault();
          modal.classList.add("active");
        });
      });
      if (closeModalBtn) {
        closeModalBtn.addEventListener("click", () => modal.classList.remove("active"));
      }
      modal.addEventListener("click", (e) => {
        if (e.target === modal) modal.classList.remove("active");
      });
    }

    // Hash navigation listener
    window.addEventListener("hashchange", () => this.handleRoute());
  },

  navigateTo(view, options = {}) {
    this.activeView = view;
    if (options.category) this.selectedCategory = options.category;
    if (options.search !== undefined) this.searchKeyword = options.search;
    if (options.product) this.activeProduct = options.product;

    // Update active nav links
    document.querySelectorAll(".nav-item").forEach(item => {
      const targetView = item.getAttribute("data-nav-view");
      if (targetView === view) item.classList.add("active");
      else item.classList.remove("active");
    });

    // Switch view DOM elements
    document.querySelectorAll(".view-section").forEach(sec => sec.classList.remove("active"));
    const activeSec = document.getElementById(`view-${view}`);
    if (activeSec) activeSec.classList.add("active");

    window.scrollTo({ top: 0, behavior: "smooth" });

    if (view === "catalog") {
      this.syncCatalogInputs();
      this.renderCatalog();
    } else if (view === "details" && this.activeProduct) {
      this.renderProductDetails(this.activeProduct);
    }
  },

  handleRoute() {
    const hash = window.location.hash;
    if (!hash || hash === "#home") {
      this.navigateTo("home");
    } else if (hash === "#catalog") {
      this.navigateTo("catalog");
    } else if (hash.startsWith("#details-")) {
      const prodId = hash.replace("#details-", "");
      const found = CATALOG_DATABASE.find(p => p.id === prodId);
      if (found) {
        this.navigateTo("details", { product: found });
      }
    }
  },

  syncCatalogInputs() {
    const catInput = document.getElementById("catalog-search-input");
    if (catInput) catInput.value = this.searchKeyword;

    // Sync category tab state
    document.querySelectorAll(".category-tab-btn").forEach(tab => {
      if (tab.getAttribute("data-cat") === this.selectedCategory) tab.classList.add("active");
      else tab.classList.remove("active");
    });

    this.updateBrandChips();
  },

  updateBrandChips() {
    const container = document.getElementById("brand-chips-container");
    if (!container) return;

    // Filter brands for current category
    const relevantProducts = this.selectedCategory === "all"
      ? CATALOG_DATABASE
      : CATALOG_DATABASE.filter(p => p.category === this.selectedCategory);

    const brands = ["All", ...new Set(relevantProducts.map(p => p.brand))];

    container.innerHTML = brands.map(brand => {
      const brandVal = brand.toLowerCase();
      const isActive = (this.selectedBrand === brandVal) || (brand === "All" && this.selectedBrand === "all");
      return `<button class="chip ${isActive ? 'active' : ''}" data-brand="${brandVal}">${brand}</button>`;
    }).join("");

    container.querySelectorAll(".chip").forEach(btn => {
      btn.addEventListener("click", () => {
        container.querySelectorAll(".chip").forEach(c => c.classList.remove("active"));
        btn.classList.add("active");
        this.selectedBrand = btn.getAttribute("data-brand");
        this.renderCatalog();
      });
    });
  },

  // ------------------------------------------------------------------------
  // View 1: Render Today's Biggest Drops (Exact match to Image 1)
  // ------------------------------------------------------------------------
  renderHomeDrops() {
    const container = document.getElementById("home-drops-list");
    if (!container) return;

    // Sort items by highest discount percentage
    const sorted = [...CATALOG_DATABASE].sort((a, b) => {
      const pA = computeProductPricing(a);
      const pB = computeProductPricing(b);
      return parseFloat(pB.dropPercent) - parseFloat(pA.dropPercent);
    }).slice(0, 4);

    container.innerHTML = sorted.map((prod, idx) => {
      const pricing = computeProductPricing(prod);
      const indexStr = String(idx + 1).padStart(2, "0");
      const storeStr = Object.entries(prod.stores)
        .map(([k, s]) => `${s.name.toUpperCase()} ${s.price.toLocaleString()}`)
        .join(" · ") + " EGP";

      return `
        <div class="drop-item-row" data-product-id="${prod.id}">
          <div class="drop-id-badge">
            <span class="drop-index">${indexStr}</span>
            <span class="device-badge-box">${prod.badge}</span>
          </div>

          <div class="drop-info">
            <div class="drop-title">${prod.title}</div>
            <div class="drop-stores-sub">${storeStr}</div>
          </div>

          <div class="drop-pricing">
            <span class="drop-old-price">${pricing.originalPrice.toLocaleString()} EGP</span>
            <span class="drop-current-price">${pricing.bestPrice.toLocaleString()} EGP</span>
          </div>

          <div>
            <span class="drop-tag-pill">↓ -${pricing.dropPercent}%</span>
          </div>
        </div>
      `;
    }).join("");

    container.querySelectorAll(".drop-item-row").forEach(row => {
      row.addEventListener("click", () => {
        const id = row.getAttribute("data-product-id");
        const prod = CATALOG_DATABASE.find(p => p.id === id);
        if (prod) {
          window.location.hash = `#details-${prod.id}`;
        }
      });
    });
  },

  // ------------------------------------------------------------------------
  // View 2: Render Catalog Comparison Table (Exact match to Image 2)
  // ------------------------------------------------------------------------
  renderCatalog() {
    const tbody = document.getElementById("catalog-table-body");
    const countEl = document.getElementById("catalog-item-count");
    if (!tbody) return;

    // Filter pipeline
    let items = CATALOG_DATABASE.filter(prod => {
      // Category filter
      if (this.selectedCategory !== "all" && prod.category !== this.selectedCategory) return false;
      // Brand filter
      if (this.selectedBrand !== "all" && prod.brand.toLowerCase() !== this.selectedBrand) return false;
      // Search filter
      if (this.searchKeyword) {
        const query = this.searchKeyword.toLowerCase();
        const matchTitle = prod.title.toLowerCase().includes(query);
        const matchBrand = prod.brand.toLowerCase().includes(query);
        const matchModel = prod.model.toLowerCase().includes(query);
        if (!matchTitle && !matchBrand && !matchModel) return false;
      }
      return true;
    });

    // Sorting
    items.sort((a, b) => {
      const pA = computeProductPricing(a);
      const pB = computeProductPricing(b);
      if (this.sortMethod === "lowest") return pA.bestPrice - pB.bestPrice;
      if (this.sortMethod === "highest") return pB.bestPrice - pA.bestPrice;
      if (this.sortMethod === "drop") return parseFloat(pB.dropPercent) - parseFloat(pA.dropPercent);
      if (this.sortMethod === "rating") return b.rating - a.rating;
      return 0;
    });

    if (countEl) {
      countEl.textContent = `${items.length} models · prices refreshed at 01:00 today`;
    }

    if (items.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="4" style="text-align: center; padding: 3rem; color: var(--text-telemetry); font-family: var(--font-mono);">
            No matching models found in current sector. Relax search filters.
          </td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = items.map(prod => {
      const pricing = computeProductPricing(prod);
      const amz = prod.stores.amazon;
      const noon = prod.stores.noon;

      const amzIsBest = pricing.bestStoreKey === "amazon";
      const noonIsBest = pricing.bestStoreKey === "noon";

      const renderStorePrice = (storeObj, isBest) => {
        if (!storeObj) return `<span style="color: var(--text-dim); font-size: 0.8rem;">—</span>`;
        const formatted = `${storeObj.price.toLocaleString()} EGP`;
        const bestTag = isBest ? `<span class="best-pill-badge">BEST</span>` : "";
        return `
          <span class="cell-price-value ${isBest ? 'is-best' : 'is-higher'}">${formatted}</span>
          ${bestTag}
        `;
      };

      return `
        <tr data-product-id="${prod.id}">
          <td class="table-model-cell">
            <div class="model-badge-box">${prod.badge}</div>
            <div class="model-info-block">
              <span class="model-title-text">${prod.title}</span>
              <span class="model-specs-text">${prod.specsLine}</span>
            </div>
          </td>

          <td class="table-price-cell">
            ${renderStorePrice(amz, amzIsBest)}
          </td>

          <td class="table-price-cell">
            ${renderStorePrice(noon, noonIsBest)}
          </td>
        </tr>
      `;
    }).join("");

    tbody.querySelectorAll("tr[data-product-id]").forEach(tr => {
      tr.addEventListener("click", () => {
        const id = tr.getAttribute("data-product-id");
        const prod = CATALOG_DATABASE.find(p => p.id === id);
        if (prod) {
          window.location.hash = `#details-${prod.id}`;
        }
      });
    });
  },

  // ------------------------------------------------------------------------
  // View 3: Render Product Details View (Exact match to Image 3)
  // ------------------------------------------------------------------------
  renderProductDetails(prod) {
    if (!prod) return;

    // Breadcrumbs
    const breadcrumbTitle = document.getElementById("detail-breadcrumb-name");
    if (breadcrumbTitle) breadcrumbTitle.textContent = prod.title.toUpperCase();

    // Photo Box & Metadata
    const titleEl = document.getElementById("detail-product-title");
    if (titleEl) titleEl.textContent = `${prod.brand} ${prod.model}`;

    const pillsContainer = document.getElementById("detail-attr-pills");
    if (pillsContainer) {
      const pills = [prod.brand, prod.storage, prod.color].filter(Boolean);
      pillsContainer.innerHTML = pills.map(tag => `<span class="attr-tag">${tag}</span>`).join("");
    }

    const descEl = document.getElementById("detail-story-desc");
    if (descEl) descEl.textContent = prod.description;

    const imgContainer = document.getElementById("detail-photo-box");
    if (imgContainer) {
      imgContainer.innerHTML = `
        <img src="${prod.image}" alt="${prod.title}" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';" />
        <div style="display: none; height: 100%; align-items: center; justify-content: center;">
          [ PRODUCT PHOTO FROM LISTING ]
        </div>
      `;
    }

    // Multi-Store Offer Cards
    const offersContainer = document.getElementById("detail-store-offers");
    if (offersContainer) {
      const pricing = computeProductPricing(prod);
      offersContainer.innerHTML = Object.entries(prod.stores).map(([key, store]) => {
        if (!store) return "";
        const isBest = pricing.bestStoreKey === key;
        return `
          <div class="store-offer-row">
            <div class="store-meta-left">
              <div class="store-name-title">
                ${store.name}
                ${isBest ? '<span class="best-pill-badge" style="margin-left: 0.25rem;">BEST PRICE</span>' : ''}
              </div>
              <span class="stock-status-text">${store.availability}</span>
            </div>

            <div class="store-pricing-right">
              <span class="store-price-amount ${isBest ? 'is-best' : ''}">
                ${store.price.toLocaleString()} EGP
              </span>
              <a href="${store.url}" target="_blank" rel="noopener noreferrer" class="store-visit-link">
                Visit store →
              </a>
            </div>
          </div>
        `;
      }).join("");
    }

    // Specifications List
    const specsContainer = document.getElementById("detail-specs-table-body");
    if (specsContainer) {
      specsContainer.innerHTML = `
        <tr>
          <td class="spec-key">BRAND</td>
          <td class="spec-value">${prod.brand}</td>
        </tr>
        <tr>
          <td class="spec-key">MODEL</td>
          <td class="spec-value">${prod.model}</td>
        </tr>
        <tr>
          <td class="spec-key">STORAGE / RAM</td>
          <td class="spec-value">${prod.storage || "N/A"}</td>
        </tr>
        <tr>
          <td class="spec-key">COLOR</td>
          <td class="spec-value">${prod.color || "Standard"}</td>
        </tr>
        <tr>
          <td class="spec-key">RATING</td>
          <td class="spec-value">${prod.rating} / 5 on ${prod.ratingSource}</td>
        </tr>
        <tr>
          <td class="spec-key">LAST CHECKED</td>
          <td class="spec-value">${prod.lastChecked}</td>
        </tr>
      `;
    }

    // Render Dynamic SVG Price History Curve
    this.renderPriceChart(prod.history);
  },

  // ------------------------------------------------------------------------
  // Space Telemetry SVG Line Chart with Cubic Curve & Tooltips
  // ------------------------------------------------------------------------
  renderPriceChart(historyData) {
    const svg = document.getElementById("price-history-svg");
    const yMaxLabel = document.getElementById("chart-y-max");
    const yMinLabel = document.getElementById("chart-y-min");
    const tooltip = document.getElementById("chart-live-tooltip");
    if (!svg || !historyData || historyData.length < 2) return;

    const prices = historyData.map(h => h.price);
    const minP = Math.min(...prices) * 0.98;
    const maxP = Math.max(...prices) * 1.02;

    if (yMaxLabel) yMaxLabel.textContent = Math.round(maxP).toLocaleString();
    if (yMinLabel) yMinLabel.textContent = Math.round(minP).toLocaleString();

    const width = 800;
    const height = 200;
    const paddingX = 40;
    const paddingY = 30;

    const points = historyData.map((d, i) => {
      const x = paddingX + (i / (historyData.length - 1)) * (width - 2 * paddingX);
      const y = height - paddingY - ((d.price - minP) / (maxP - minP)) * (height - 2 * paddingY);
      return { x, y, day: d.day, price: d.price };
    });

    // Build smooth cubic Bezier path
    let pathD = `M ${points[0].x} ${points[0].y}`;
    for (let i = 0; i < points.length - 1; i++) {
      const p0 = points[i];
      const p1 = points[i + 1];
      const cpX1 = p0.x + (p1.x - p0.x) / 2;
      const cpY1 = p0.y;
      const cpX2 = p0.x + (p1.x - p0.x) / 2;
      const cpY2 = p1.y;
      pathD += ` C ${cpX1} ${cpY1}, ${cpX2} ${cpY2}, ${p1.x} ${p1.y}`;
    }

    // Gradient area closure
    const areaD = `${pathD} L ${points[points.length - 1].x} ${height - paddingY} L ${points[0].x} ${height - paddingY} Z`;

    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.innerHTML = `
      <defs>
        <linearGradient id="chartGradient" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#ff5c26" stop-opacity="0.45" />
          <stop offset="100%" stop-color="#ff5c26" stop-opacity="0.0" />
        </linearGradient>
      </defs>

      <!-- Horizontal gridlines -->
      <line x1="${paddingX}" y1="${paddingY}" x2="${width - paddingX}" y2="${paddingY}" class="chart-grid-line" />
      <line x1="${paddingX}" y1="${height / 2}" x2="${width - paddingX}" y2="${height / 2}" class="chart-grid-line" />
      <line x1="${paddingX}" y1="${height - paddingY}" x2="${width - paddingX}" y2="${height - paddingY}" class="chart-grid-line" />

      <!-- Area and Stroke -->
      <path d="${areaD}" class="chart-path-area" />
      <path d="${pathD}" class="chart-path-line" />

      <!-- Data Nodes -->
      ${points.map((pt, i) => `
        <circle 
          cx="${pt.x}" 
          cy="${pt.y}" 
          r="${i === points.length - 1 ? 5 : 3.5}" 
          class="chart-data-node"
          data-index="${i}"
        />
      `).join("")}
    `;

    // Interactive Hover Telemetry
    svg.querySelectorAll(".chart-data-node").forEach(circle => {
      circle.addEventListener("mouseenter", (e) => {
        const idx = circle.getAttribute("data-index");
        const pt = points[idx];
        if (tooltip) {
          tooltip.innerHTML = `<strong>${pt.price.toLocaleString()} EGP</strong> · ${pt.day}`;
          const rect = svg.getBoundingClientRect();
          const scaleX = rect.width / width;
          const scaleY = rect.height / height;
          tooltip.style.left = `${pt.x * scaleX}px`;
          tooltip.style.top = `${pt.y * scaleY}px`;
          tooltip.style.opacity = "1";
        }
      });

      circle.addEventListener("mouseleave", () => {
        if (tooltip) tooltip.style.opacity = "0";
      });
    });
  }
};

// Global Toast System
function showToast(msg) {
  const shelf = document.getElementById("toast-shelf");
  if (!shelf) return;
  const t = document.createElement("div");
  t.className = "toast-message";
  t.textContent = msg;
  shelf.appendChild(t);
  setTimeout(() => {
    t.style.opacity = "0";
    setTimeout(() => t.remove(), 300);
  }, 3500);
}

// Initialize on DOM Ready
document.addEventListener("DOMContentLoaded", () => {
  AppState.init();
});
