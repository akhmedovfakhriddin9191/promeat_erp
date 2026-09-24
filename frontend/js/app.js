// PROMEAT ERP 2.0 - Asosiy Javascript moduli

let customServerUrl = localStorage.getItem("promeat_server_url") || "";
function getApiBase() {
    if (customServerUrl && customServerUrl.trim()) {
        return customServerUrl.trim().replace(/\/+$/, "") + "/api";
    }
    return "/api";
}
let API_BASE = getApiBase();
let currentUser = null;

// Barcha API so'rovlariga sessiya tokenini avtomatik qo'shish va 401 javobida login oynasini ochish
const nativeFetch = window.fetch.bind(window);
window.fetch = async function (input, init = {}) {
    const url = typeof input === "string" ? input : (input && input.url) || "";
    const isApi = url.includes("/api/");
    const opts = { ...init };
    if (isApi) {
        const token = localStorage.getItem("promeat_token");
        const headers = new Headers(opts.headers || (typeof input !== "string" && input.headers) || {});
        if (token && !headers.has("Authorization")) {
            headers.set("Authorization", `Bearer ${token}`);
        }
        opts.headers = headers;
    }
    const res = await nativeFetch(input, opts);
    if (isApi && res.status === 401 && !url.includes("/auth/login") && !url.includes("/1c/webhook/")) {
        localStorage.removeItem("promeat_token");
        localStorage.removeItem("promeat_user");
        currentUser = null;
        openLoginModal();
    }
    return res;
};

function showServerToast(message, type = "info") {
    const container = document.getElementById("server-toast-container");
    if (!container) return;
    const toast = document.createElement("div");
    toast.className = "server-toast";
    let icon = "🔔";
    if (type === "success") icon = "✓";
    if (type === "error") icon = "⚠️";
    toast.innerHTML = `<span style="font-size: 16px;">${icon}</span><span>${message}</span>`;
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = "0";
        setTimeout(() => toast.remove(), 300);
    }, 4500);
}

function openServerConfigModal() {
    const modal = document.getElementById("modal-server-config");
    if (!modal) return;
    const inp = document.getElementById("cfg-server-url");
    if (inp) {
        inp.value = customServerUrl || window.location.origin;
    }
    modal.style.display = "flex";
    testServerConnectionNow();
}

async function testServerConnectionNow() {
    const badge = document.getElementById("modal-server-status-badge");
    const lastSyncEl = document.getElementById("modal-server-last-sync");
    const verTagEl = document.getElementById("modal-server-version-tag");
    const inp = document.getElementById("cfg-server-url");
    const targetBase = inp && inp.value.trim() ? inp.value.trim().replace(/\/+$/, "") + "/api" : API_BASE;
    
    if (badge) {
        badge.innerHTML = `<span style="color:#f59e0b;">⏳ Tekshirilmoqda...</span>`;
    }
    try {
        const res = await fetch(`${targetBase}/system/sync-status?_t=${Date.now()}`);
        const data = await res.json();
        if (data.status === "success") {
            if (badge) badge.innerHTML = `<span style="color:#10b981;">🟢 Online (Aloqa a'lo darajada)</span>`;
            if (lastSyncEl) lastSyncEl.textContent = data.server_time || new Date().toLocaleTimeString();
            if (verTagEl) verTagEl.textContent = `v${data.sync_version} (Routes: ${data.stats.routes_count}, Orders: ${data.stats.orders_count})`;
        } else {
            if (badge) badge.innerHTML = `<span style="color:#ef4444;">🔴 Xato: ${data.message}</span>`;
        }
    } catch(e) {
        if (badge) badge.innerHTML = `<span style="color:#ef4444;">🔴 Serverga ulanib bo'lmadi (${e.message})</span>`;
    }
}

function saveServerUrlConfig() {
    const inp = document.getElementById("cfg-server-url");
    if (!inp) return;
    const val = inp.value.trim();
    if (val && !val.startsWith("http://") && !val.startsWith("https://")) {
        alert("Server manzili http:// yoki https:// bilan boshlanishi kerak!\nMasalan: http://192.168.1.100:8080");
        return;
    }
    if (!val || val === window.location.origin) {
        localStorage.removeItem("promeat_server_url");
        customServerUrl = "";
    } else {
        localStorage.setItem("promeat_server_url", val);
        customServerUrl = val;
    }
    API_BASE = getApiBase();
    closeModal("modal-server-config");
    showServerToast("✓ Server manzili saqlandi. Ma'lumotlar qayta yuklanmoqda...", "success");
    pollLiveSync();
    refreshCurrentActiveView(false);
}

function getAuthHeaders(extraHeaders = {}) {
    const token = localStorage.getItem("promeat_token");
    const h = { "Content-Type": "application/json", ...extraHeaders };
    if (token) {
        h["Authorization"] = `Bearer ${token}`;
    }
    return h;
}

function openLoginModal() {
    const modal = document.getElementById("login-modal");
    if (modal) modal.style.display = "flex";
}

function closeLoginModal() {
    const modal = document.getElementById("login-modal");
    if (modal) modal.style.display = "none";
}

function fillLoginForm(username, password) {
    const uInput = document.getElementById("login-username");
    const pInput = document.getElementById("login-password");
    if (uInput) {
        uInput.value = username;
        uInput.classList.remove("input-highlight-pulse");
        void uInput.offsetWidth; // trigger reflow
        uInput.classList.add("input-highlight-pulse");
    }
    if (pInput) {
        pInput.value = password;
        pInput.classList.remove("input-highlight-pulse");
        void pInput.offsetWidth; // trigger reflow
        pInput.classList.add("input-highlight-pulse");
    }

    // Sync quick select dropdown if present
    const qSelect = document.getElementById("login-quick-select");
    if (qSelect) {
        let matched = false;
        for (let i = 0; i < qSelect.options.length; i++) {
            if (qSelect.options[i].value.startsWith(username + "|")) {
                qSelect.selectedIndex = i;
                matched = true;
                break;
            }
        }
        if (!matched) qSelect.selectedIndex = 0;
    }
}

function handleQuickUserSelect(val) {
    if (!val) return;
    const parts = val.split("|");
    if (parts.length === 2) {
        fillLoginForm(parts[0], parts[1]);
    }
}

function toggleDemoRoles() {
    const dropdown = document.getElementById("demo-roles-dropdown");
    const tag = document.getElementById("demo-toggle-tag");
    if (!dropdown) return;
    if (dropdown.style.display === "none" || !dropdown.style.display) {
        dropdown.style.display = "block";
        if (tag) tag.innerHTML = "Yopish ▴";
    } else {
        dropdown.style.display = "none";
        if (tag) tag.innerHTML = "Drop / Tag ▾";
    }
}

async function handleLoginSubmit(event) {
    if (event) event.preventDefault();
    const u = document.getElementById("login-username").value.trim();
    const p = document.getElementById("login-password").value.trim();
    if (!u || !p) {
        alert("Login va parolni kiriting!");
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/auth/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: u, password: p })
        });
        const json = await res.json();
        if (json.status === "success") {
            currentUser = json.user;
            localStorage.setItem("promeat_token", json.token);
            localStorage.setItem("promeat_user", JSON.stringify(currentUser));
            applyUserPermissions(currentUser);
            closeLoginModal();
            refreshCurrentActiveView(false);
            alert(`✓ Xush kelibsiz, ${currentUser.full_name}!\n\nSizning rolingiz: ${currentUser.role.toUpperCase()}\nHuquqingiz: ${currentUser.permission === 'read_only' ? 'FAQAT KO\'RISH (Read-Only)' : 'TO\'LIQ HUQUQ (Read/Write)'}`);
        } else {
            alert("Xatolik: " + json.message);
        }
    } catch (e) {
        alert("Tizimga kirishda xatolik: " + e.message);
    }
}

async function logoutUser() {
    try {
        await fetch(`${API_BASE}/auth/logout`, { method: "POST" });
    } catch (e) {}
    localStorage.removeItem("promeat_token");
    localStorage.removeItem("promeat_user");
    currentUser = null;
    openLoginModal();
}

function applyUserPermissions(user) {
    if (!user) return;
    const nameEl = document.getElementById("current-user-name");
    const topNameEl = document.getElementById("top-user-name");
    const dropdownFullName = document.getElementById("dropdown-user-fullname");
    const dropdownUsername = document.getElementById("dropdown-user-username");

    // Faqat xodimning to'liq ismi va logini chiqariladi (huquqlar va rollar ko'rsatilmaydi)
    if (nameEl) nameEl.textContent = user.full_name;
    if (topNameEl) topNameEl.textContent = user.full_name;
    if (dropdownFullName) dropdownFullName.textContent = user.full_name;
    if (dropdownUsername) dropdownUsername.textContent = user.username ? `@${user.username}` : "";

    // Tizim xavfsizligi va ma'lumotlarni tahrirlash cheklovi (Read-only rejimi foni)
    if (user.permission === "read_only") {
        document.body.classList.add("read-only-mode");
    } else {
        document.body.classList.remove("read-only-mode");
    }
}

async function initAuth() {
    const savedUser = localStorage.getItem("promeat_user");
    if (savedUser) {
        try {
            currentUser = JSON.parse(savedUser);
            // Agar saqlangan foydalanuvchi nomida eski '(Boshqaruvchi)' qolgan bo'lsa, tozalaymiz
            if (currentUser && currentUser.full_name && currentUser.full_name.includes("(Boshqaruvchi)")) {
                currentUser.full_name = currentUser.full_name.replace(/\s*\(Boshqaruvchi\)\s*/g, "").trim();
                localStorage.setItem("promeat_user", JSON.stringify(currentUser));
            }
            applyUserPermissions(currentUser);
        } catch (e) {}
    }

    // Sessiyani serverda tekshirish (token imzosi faqat server tomonida tasdiqlanadi)
    try {
        const res = await fetch(`${API_BASE}/auth/me`);
        const json = await res.json();
        if (json.status === "success" && json.user) {
            currentUser = json.user;
            localStorage.setItem("promeat_user", JSON.stringify(currentUser));
            applyUserPermissions(currentUser);
        } else {
            // Sessiya yo'q yoki eskirgan — login talab qilinadi
            localStorage.removeItem("promeat_token");
            localStorage.removeItem("promeat_user");
            currentUser = null;
            openLoginModal();
        }
    } catch (e) {
        console.error("Auth me error:", e);
    }
}

// Ko'p tillilik (O'zbekcha / Ruscha / O'zbekcha Kirill)
const I18N = {
    "uz_lat": {
        "appName": "PROMEAT ERP - Go'sht va Kolbasa Zavodi",
        "currentEmployee": "Joriy xodim",
        "switchUser": "Xodimni almashtirish",
        "changePassword": "Parolni o'zgartirish",
        "docTemplates": "Hujjat shablonlari",
        "exit": "Chiqish",
        "menu_routes": "Yo'nalish va Xarita",
        "menu_routes_manage": "Marshrutlarni boshqarish",
        "menu_products": "Mahsulotlar",
        "menu_customers": "Buyurtmachilar",
        "menu_orders": "Buyurtma",
        "menu_stock": "Ombor",
        "menu_suppliers": "Ta'minlovchilar & Qarz",
        "menu_c1": "1C bilan almashinuv",
        "menu_c1_logs": "1C Jurnali (Tarix)",
        "menu_reports": "Hisobot",
        "menu_quantity": "Mahsulot miqdori",
        "menu_realization": "Realizatsiya hisoboti",
        "menu_orders_edit": "Tahrirdagi buyurtmalar",
        "menu_users": "Foydalanuvchilar (Xodimlar)",
        "totalStockValue": "Ombordagi mahsulotlar qiymati",
        "totalSupplierDebt": "Ta'minlovchilarga qarzdorlik",
        "totalSales": "Jami sotuv (realizatsiya)",
        "totalOrders": "Buyurtmalar soni",
        "btn_new_product": "Yangi mahsulot",
        "btn_new_invoice": "Kirim nakladnoy",
        "btn_supplier_payment": "Ta'minlovchiga to'lov",
        "btn_new_order": "Yangi buyurtma",
        "btn_export_1c": "1C bilan almashinuv (XML)",
        "btn_import_1c": "1C dan qabul qilish (XML)"
    },
    "ru": {
        "appName": "PROMEAT ERP - Колбасный Завод",
        "currentEmployee": "Текущий сотрудник",
        "switchUser": "Сменить сотрудника",
        "changePassword": "Сменить пароль",
        "docTemplates": "Шаблоны документов",
        "exit": "Выход",
        "menu_routes": "Маршруты и Карта",
        "menu_routes_manage": "Управление маршрутами",
        "menu_products": "Продукция (Товары)",
        "menu_customers": "Заказчики (Клиенты)",
        "menu_orders": "Заказы",
        "menu_stock": "Склад",
        "menu_suppliers": "Поставщики и Задолженность",
        "menu_c1": "Обмен с 1С",
        "menu_c1_logs": "Журнал обмена 1С",
        "menu_reports": "Отчет",
        "menu_quantity": "Количество продукции",
        "menu_realization": "Отчет по реализации",
        "menu_orders_edit": "Заказы на редактирование",
        "menu_users": "Сотрудники (Пользователи)",
        "totalStockValue": "Стоимость остатков продукции",
        "totalSupplierDebt": "Задолженность поставщикам",
        "totalSales": "Всего реализация",
        "totalOrders": "Количество заказов",
        "btn_new_product": "Новая продукция",
        "btn_new_invoice": "Приходная накладная",
        "btn_supplier_payment": "Оплата поставщику",
        "btn_new_order": "Новый заказ",
        "btn_export_1c": "Обмен с 1С (Выгрузка XML)",
        "btn_import_1c": "Обмен с 1С (Загрузка XML)"
    },
    "uz_cyr": {
        "appName": "PROMEAT ERP - Гўшт ва Колбаса Заводи",
        "currentEmployee": "Жорий ходим",
        "switchUser": "Ходимни алмаштириш",
        "changePassword": "Паролни ўзгартириш",
        "docTemplates": "Ҳужжат шаблонлари",
        "exit": "Чиқиш",
        "menu_routes": "Йўналиш ва Харита",
        "menu_routes_manage": "Маршрутларни бошқариш",
        "menu_products": "Маҳсулотлар",
        "menu_customers": "Буюртмачилар",
        "menu_orders": "Буюртма",
        "menu_stock": "Омбор",
        "menu_suppliers": "Таъминловчилар & Қарз",
        "menu_c1": "1С билан алмашинув",
        "menu_c1_logs": "1С Журнали (Тарих)",
        "menu_reports": "Ҳисобот",
        "menu_quantity": "Маҳсулот миқдори",
        "menu_realization": "Реализация ҳисоботи",
        "menu_orders_edit": "Таҳрирдаги буюртмалар",
        "menu_users": "Фойдаланувчилар (Ходимлар)",
        "totalStockValue": "Омбордаги маҳсулотлар қиймати",
        "totalSupplierDebt": "Таъминловчиларга қарздорлик",
        "totalSales": "Жами сотув (реализация)",
        "totalOrders": "Буюртмалар сони",
        "btn_new_product": "Янги маҳсулот",
        "btn_new_invoice": "Кирим накладной",
        "btn_supplier_payment": "Таъминловчига тўлов",
        "btn_new_order": "Янги буюртма",
        "btn_export_1c": "1С билан алмашинув (XML)",
        "btn_import_1c": "1С дан қабул қилиш (XML)"
    }
};

let currentLang = "uz_lat";
let activeView = "news";
let globalProducts = [];
let globalSuppliers = [];
let globalWarehouses = [];
let globalCustomers = [];

// Formatlash yordamchilari
function formatMoney(amount) {
    if (amount === null || amount === undefined) return "0 so'm";
    return Number(amount).toLocaleString("uz-UZ", { minimumFractionDigits: 0, maximumFractionDigits: 2 }) + " so'm";
}

function formatQty(qty, unit = "dona") {
    return Number(qty).toLocaleString("uz-UZ") + " " + unit;
}

// Live Real-Time Sinxronizatsiya
let lastKnownSyncVersion = null;
let lastKnownOrderCount = null;
let lastKnownRouteCount = null;
let isSyncingNow = false;
let lastSeenNotificationTimestamp = null;

function refreshCurrentActiveView(silent = true) {
    if (!activeView) return;
    // Foydalanuvchi biror modalda forma to'ldirayotgan bo'lsa, xalaqit bermaslik uchun qayta yuklamaymiz
    const anyModalOpen = Array.from(document.querySelectorAll('.modal-overlay')).some(m => m.style.display === 'flex' || m.style.display === 'block');
    if (anyModalOpen) return;

    try {
        switch (activeView) {
            case "news":
                if (typeof loadDashboard === "function") loadDashboard();
                break;
            case "products":
                if (typeof loadProducts === "function") loadProducts();
                break;
            case "customers":
                if (typeof loadCustomersView === "function") loadCustomersView();
                break;
            case "stock":
            case "quantity":
                if (typeof loadStock === "function") loadStock();
                break;
            case "suppliers":
                if (typeof loadSuppliers === "function") loadSuppliers();
                break;
            case "orders":
                if (typeof loadOrders === "function") loadOrders();
                break;
            case "orders-edit":
                if (typeof loadOrders === "function") loadOrders("editing");
                break;
            case "routes":
            case "routes-manage":
                if (typeof loadRoutes === "function") loadRoutes();
                break;
            case "realization":
            case "reports":
                if (typeof loadRealization === "function") loadRealization();
                break;
            case "c1":
                if (typeof loadC1Center === "function") loadC1Center();
                break;
            case "c1-logs":
                if (typeof loadC1LogsView === "function") loadC1LogsView();
                break;
            case "users":
                if (typeof loadUsersList === "function") loadUsersList();
                break;
        }
    } catch(err) {
        console.warn("Silent refresh xatoligi:", err);
    }
}

async function pollLiveSync() {
    if (isSyncingNow) return;
    isSyncingNow = true;
    const pill = document.getElementById("server-live-pill");
    const label = document.getElementById("server-live-label");

    try {
        const res = await fetch(`${API_BASE}/system/sync-status?_t=${Date.now()}`, {
            headers: getAuthHeaders()
        });
        const data = await res.json();

        if (data.status === "success") {
            if (pill) {
                pill.classList.remove("offline");
                pill.classList.add("online");
            }
            if (label) label.textContent = "Server: Online";

            // Birinchi marta yuklanganda
            if (lastKnownSyncVersion === null) {
                lastKnownSyncVersion = data.sync_version;
                if (data.stats) {
                    lastKnownOrderCount = data.stats.orders_count;
                    lastKnownRouteCount = data.stats.routes_count;
                }
            } else if (lastKnownSyncVersion !== data.sync_version) {
                // Serverda o'zgarish sodir bo'ldi!
                console.log(`[LiveSync] Serverda yangilanish aniqlandi: ${lastKnownSyncVersion} -> ${data.sync_version}`);
                
                let changeMsg = "Server ma'lumotlari yangilandi";
                if (data.stats) {
                    if (lastKnownOrderCount !== null && data.stats.orders_count > lastKnownOrderCount) {
                        changeMsg = `📦 Yangi buyurtma kelib tushdi! (${data.stats.last_order_num || ''})`;
                    } else if (lastKnownRouteCount !== null && data.stats.routes_count !== lastKnownRouteCount) {
                        changeMsg = `🗺️ Marshrutlar ro'yxati yangilandi`;
                    }
                    lastKnownOrderCount = data.stats.orders_count;
                    lastKnownRouteCount = data.stats.routes_count;
                }

                lastKnownSyncVersion = data.sync_version;
                refreshCurrentActiveView(true);
                showServerToast(changeMsg, "info");
            }

            // Telegram botdan kelgan marshrut yakunlanish/qaytarilish habarnomasi
            if (data.latest_notification && data.latest_notification.timestamp !== lastSeenNotificationTimestamp) {
                lastSeenNotificationTimestamp = data.latest_notification.timestamp;
                const n = data.latest_notification;
                showServerToast(`📢 ${n.message || (n.route_name + ': ' + n.status)}`, "success");
            }
        } else {
            if (pill) {
                pill.classList.remove("online");
                pill.classList.add("offline");
            }
            if (label) label.textContent = "Server: Xato";
        }
    } catch(err) {
        if (pill) {
            pill.classList.remove("online");
            pill.classList.add("offline");
        }
        if (label) label.textContent = "Server: Aloqa yo'q";
    } finally {
        isSyncingNow = false;
    }
}

function startLiveSync() {
    // Dastur yuklanganda darhol bir marta tekshiramiz
    setTimeout(pollLiveSync, 1200);

    // Har 6 soniyada fonda tekshirib boradi
    setInterval(pollLiveSync, 6000);

    // Foydalanuvchi boshqa oynadan qaytib ochganda darhol tekshiradi
    window.addEventListener("focus", () => {
        pollLiveSync();
    });
}

// Sahifa yuklanganda ishga tushuvchi kod
document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    initAuth();
    setupNavigation();
    setupLanguageSelector();
    setupEventListeners();
    loadAllPrerequisites();
    initYandexMap();
    startLiveSync();

    // F5 / Obnovit qilinganda turgan menyuni eslab qolish va tiklash
    const savedView = (window.location.hash || "").replace("#", "") || localStorage.getItem("promeat_active_view") || "news";
    const targetView = document.getElementById(`view-${savedView}`) ? savedView : "news";
    switchView(targetView);
});

// Menyu bo'ylab o'tish (Navigation)
function setupNavigation() {
    const navButtons = document.querySelectorAll(".sidebar-btn");
    navButtons.forEach(btn => {
        btn.addEventListener("click", () => {
            const targetView = btn.getAttribute("data-view");
            switchView(targetView);
        });
    });

    window.addEventListener("hashchange", () => {
        const hash = (window.location.hash || "").replace("#", "");
        if (hash && hash !== activeView && document.getElementById(`view-${hash}`)) {
            switchView(hash);
        }
    });
}

function switchView(viewName) {
    activeView = viewName;
    localStorage.setItem("promeat_active_view", viewName);
    try {
        history.replaceState(null, "", `#${viewName}`);
    } catch(e) {}

    document.querySelectorAll(".sidebar-btn").forEach(b => {
        b.classList.toggle("active", b.getAttribute("data-view") === viewName);
    });

    document.querySelectorAll(".view-section").forEach(sec => {
        sec.classList.remove("active");
    });

    const activeSec = document.getElementById(`view-${viewName}`);
    if (activeSec) {
        activeSec.classList.add("active");
    }

    // Har bir bo'limga mos ma'lumotlarni yuklash
    switch (viewName) {
        case "news":
            loadDashboard();
            break;
        case "products":
            loadProducts();
            break;
        case "customers":
            loadCustomersView();
            break;
        case "stock":
        case "quantity":
            loadStock();
            break;
        case "suppliers":
            loadSuppliers();
            break;
        case "orders":
            loadOrders();
            break;
        case "orders-edit":
            loadOrders("editing");
            break;
        case "routes":
            loadRoutes();
            setTimeout(() => {
                if (yandexRouteMap) {
                    yandexRouteMap.container.fitToViewport();
                }
            }, 150);
            break;
        case "routes-manage":
            loadRoutes();
            break;
        case "realization":
        case "reports":
            loadRealization();
            break;
        case "c1":
            loadC1Center();
            break;
        case "c1-logs":
            loadC1LogsView();
            break;
        case "users":
            loadUsers();
            break;
        case "export":
            // Export center - tayyor ko'rinish
            break;
    }
}

// Boshlang'ich umumiy ma'lumotlarni olish
async function loadAllPrerequisites() {
    try {
        const [prodRes, supRes, whRes, custRes] = await Promise.all([
            fetch(`${API_BASE}/products`).then(r => r.json()),
            fetch(`${API_BASE}/suppliers`).then(r => r.json()),
            fetch(`${API_BASE}/warehouses`).then(r => r.json()),
            fetch(`${API_BASE}/customers`).then(r => r.json())
        ]);

        if (prodRes.data) globalProducts = prodRes.data;
        if (supRes.data) globalSuppliers = supRes.data;
        if (whRes.data) globalWarehouses = whRes.data;
        if (custRes.data) globalCustomers = custRes.data;
    } catch (e) {
        console.error("Dastlabki ma'lumotlarni olishda xatolik:", e);
    }
}

// Dashboard va KPI ko'rsatkichlari
async function loadDashboard() {
    try {
        const res = await fetch(`${API_BASE}/dashboard`);
        const json = await res.json();
        if (json.status === "success") {
            const d = json.data;
            if (document.getElementById("kpi-stock-val")) document.getElementById("kpi-stock-val").textContent = formatMoney(d.stock_value);
            if (document.getElementById("kpi-debt-val")) document.getElementById("kpi-debt-val").textContent = formatMoney(d.supplier_debt);
            if (document.getElementById("kpi-supplier-debt")) document.getElementById("kpi-supplier-debt").textContent = formatMoney(d.supplier_debt);
            if (document.getElementById("kpi-sales-val")) document.getElementById("kpi-sales-val").textContent = formatMoney(d.sales_total);
            if (document.getElementById("kpi-sales-total")) document.getElementById("kpi-sales-total").textContent = formatMoney(d.sales_total);
            if (document.getElementById("kpi-orders-count")) document.getElementById("kpi-orders-count").textContent = d.total_orders + " ta";

            // Qisman qaytarilgan marshrutlar va haydovchi izohlarini chiqarish
            renderDashboardPartialReturns(d.partial_returns || []);
        }
    } catch (e) {
        console.error("Dashboard yuklashda xatolik:", e);
    }
}

function renderDashboardPartialReturns(returns) {
    const listEl = document.getElementById("dashboard-partial-returns-list");
    const countEl = document.getElementById("dashboard-partial-count");
    if (!listEl) return;

    const count = returns ? returns.length : 0;
    if (countEl) countEl.textContent = `${count} ta`;

    if (!returns || returns.length === 0) {
        listEl.innerHTML = `
            <div style="text-align: center; color: #10b981; padding: 16px; font-size: 13px; display: flex; align-items: center; justify-content: center; gap: 8px;">
                <span style="font-size: 17px;">✅</span>
                <span>Hozirda qisman qaytarilgan marshrutlar yo'q — barcha yetkazib berishlar to'liq amalga oshirilmoqda.</span>
            </div>
        `;
        return;
    }

    let html = `
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 12px;">
    `;

    returns.forEach(r => {
        const comment = r.comment && r.comment.trim() ? escapeHtml(r.comment) : "Izoh kiritilmagan";
        const driver = r.driver_name ? `${escapeHtml(r.driver_name)} ${r.driver_phone ? `<span style="opacity: 0.8; font-size: 11px;">(${escapeHtml(r.driver_phone)})</span>` : ''}` : "Haydovchi belgilanmagan";
        const stores = r.stores ? escapeHtml(r.stores) : "Do'konlar biriktirilmagan";
        const total = r.total_amount ? formatMoney(r.total_amount) : "0";

        html += `
            <div style="background: rgba(15, 23, 42, 0.7); border: 1px solid rgba(249, 115, 22, 0.4); border-left: 4px solid #f97316; border-radius: 8px; padding: 14px; box-shadow: 0 4px 12px rgba(0,0,0,0.25);">
                <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 8px;">
                    <div>
                        <div style="font-weight: 700; font-size: 14.5px; color: #f8fafc; display: flex; align-items: center; gap: 6px;">
                            <span>🗺️</span>
                            <span>${escapeHtml(r.name)}</span>
                        </div>
                        <div style="font-size: 11.5px; color: #94a3b8; margin-top: 2px;">
                            🏢 <strong>Do'kon:</strong> ${stores}
                        </div>
                    </div>
                    <span class="badge-pill" style="background: rgba(249,115,22,0.18); color: #f97316; border: 1px solid rgba(249,115,22,0.4); font-weight: 700; font-size: 11px; white-space: nowrap;">
                        ⚠️ Qisman qaytarildi
                    </span>
                </div>

                <div style="background: rgba(249, 115, 22, 0.1); border: 1px solid rgba(249, 115, 22, 0.3); border-radius: 6px; padding: 10px 12px; margin: 10px 0;">
                    <div style="font-size: 11px; text-transform: uppercase; color: #fb923c; font-weight: 700; display: flex; align-items: center; gap: 4px; margin-bottom: 4px;">
                        <span>💬</span> Haydovchi Kommentariyasi (Qaytarilish sababi):
                    </div>
                    <div style="font-size: 13px; font-weight: 600; color: #fed7aa; line-height: 1.4;">
                        "${comment}"
                    </div>
                </div>

                <div style="display: flex; justify-content: space-between; align-items: center; font-size: 11.5px; color: #cbd5e1; margin-top: 8px; flex-wrap: wrap; gap: 6px;">
                    <div>
                        <span>🚚 <strong>Yetkazuvchi:</strong> ${driver}</span>
                    </div>
                    <div>
                        <span>💰 <strong>Qiymati:</strong> ${total} UZS</span>
                    </div>
                </div>

                ${r.updated_at ? `<div style="font-size: 10.5px; color: #64748b; margin-top: 4px;">⏰ Yangilangan vaqt: ${escapeHtml(r.updated_at)}</div>` : ''}

                <div style="display: flex; justify-content: flex-end; gap: 6px; margin-top: 10px; border-top: 1px solid rgba(255,255,255,0.08); padding-top: 8px;">
                    <button class="btn-secondary" style="font-size: 11px; padding: 3px 9px; display: inline-flex; align-items: center; gap: 4px;" onclick="viewRouteOnMap(${r.id})">
                        🗺️ Xaritada ko'rish
                    </button>
                    <button class="btn-secondary write-action" style="font-size: 11px; padding: 3px 9px; color: #f97316; border-color: rgba(249,115,22,0.4); display: inline-flex; align-items: center; gap: 4px;" onclick="openRouteCommentModal(${r.id}, '${escapeHtml(r.name.replace(/'/g, "\\'"))}', '${escapeHtml((r.comment || '').replace(/'/g, "\\'"))}', '${r.status || 'Qisman qaytarildi'}')">
                        ✏️ Izohni tahrirlash
                    </button>
                </div>
            </div>
        `;
    });

    html += `</div>`;
    listEl.innerHTML = html;
}

function openRouteCommentModal(routeId, routeName, currentComment = "", currentStatus = "Qisman qaytarildi") {
    document.getElementById("route-comment-modal-id").value = routeId;
    document.getElementById("route-comment-modal-name").textContent = routeName || `№${routeId}`;
    document.getElementById("route-comment-modal-status").value = currentStatus || "Qisman qaytarildi";
    document.getElementById("route-comment-modal-text").value = currentComment || "";
    openModal("modal-route-comment");
}

function setPresetComment(text) {
    const area = document.getElementById("route-comment-modal-text");
    if (area) {
        if (area.value.trim()) {
            area.value = area.value.trim() + " | " + text;
        } else {
            area.value = text;
        }
        area.focus();
    }
}

function handleRouteStatusChangeInModal(val) {
    const lbl = document.getElementById("route-comment-label");
    if (lbl) {
        if (val === "Qisman qaytarildi") {
            lbl.textContent = "Qaytarilish sababi / Izoh (Kommentariya) *:";
        } else {
            lbl.textContent = "Holat bo'yicha izoh (ixtiyoriy):";
        }
    }
}

async function submitRouteCommentModal() {
    const routeId = document.getElementById("route-comment-modal-id").value;
    const status = document.getElementById("route-comment-modal-status").value;
    const comment = document.getElementById("route-comment-modal-text").value.trim();

    if (!routeId) return;

    try {
        const res = await fetch(`${API_BASE}/routes/${routeId}/status`, {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({ status, comment })
        });
        const json = await res.json();
        if (json.status === "success") {
            closeModal("modal-route-comment");
            if (typeof showToast === "function") {
                showToast("Marshrut holati va izohi saqlandi", "success");
            } else {
                alert("✓ Marshrut holati va izohi muvaffaqiyatli saqlandi!");
            }
            loadDashboard();
            if (typeof loadRoutes === "function") loadRoutes();
        } else {
            alert("Xatolik: " + (json.message || "Saqlab bo'lmadi"));
        }
    } catch (e) {
        alert("Server bilan bog'lanishda xatolik: " + e.message);
    }
}


// ---------------- 1. Mahsulotlar (Tovarlar) ----------------
async function loadProducts() {
    try {
        const res = await fetch(`${API_BASE}/products`);
        const json = await res.json();
        const tbody = document.getElementById("products-table-body");
        tbody.innerHTML = "";

        if (json.data && json.data.length > 0) {
            globalProducts = json.data;
            json.data.forEach((p, idx) => {
                const isLow = p.total_stock <= p.min_stock;
                const statusBadge = isLow 
                    ? `<span class="badge badge-danger">Kam qolgan (${p.total_stock})</span>`
                    : `<span class="badge badge-success">Yetarli (${p.total_stock})</span>`;

                const currencyStr = p.currency || 'UZS';
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td>${idx + 1}</td>
                    <td><strong>${p.code_1c || '-'}</strong></td>
                    <td><code>${p.barcode || '-'}</code></td>
                    <td><strong>${p.name}</strong></td>
                    <td>${p.category || 'Umumiy'}</td>
                    <td>${p.unit || 'dona'}</td>
                    <td><span class="badge badge-info" style="font-size: 11px; font-weight: 700;">${currencyStr}</span></td>
                    <td class="num-col">${formatMoney(p.cost_price)}</td>
                    <td class="num-col"><strong>${formatMoney(p.price)}</strong></td>
                    <td class="num-col">${formatMoney(p.wholesale_price)}</td>
                    <td class="num-col" style="font-weight: bold; color: ${isLow ? '#ef4444' : '#10b981'};">${p.total_stock} ${p.unit || 'dona'}</td>
                    <td>${statusBadge}</td>
                    <td class="col-actions" style="text-align: center; white-space: nowrap;">
                        <button class="btn-secondary write-action" style="padding: 3px 8px; font-size: 11px; display: inline-flex; align-items: center; gap: 3px;" onclick="openEditProductModal(${p.id})">
                            ✏️ Tahrirlash
                        </button>
                    </td>
                `;
                tbody.appendChild(tr);
            });
        } else {
            tbody.innerHTML = `<tr><td colspan="13" style="text-align:center; padding: 20px;">Mahsulotlar mavjud emas</td></tr>`;
        }
    } catch (e) {
        console.error("Tovarlarni yuklashda xatolik:", e);
    }
}

async function openEditProductModal(productId) {
    try {
        const res = await fetch(`${API_BASE}/products/${productId}`, {
            headers: getAuthHeaders()
        });
        const json = await res.json();
        if (json.status !== "success" || !json.data) {
            alert("Mahsulot ma'lumotlarini yuklab bo'lmadi: " + (json.message || "Topilmadi"));
            return;
        }

        const p = json.data;
        document.getElementById("edit-prod-id").value = p.id;
        document.getElementById("edit-prod-c1").value = p.code_1c || "";
        document.getElementById("edit-prod-barcode").value = p.barcode || "";
        document.getElementById("edit-prod-name").value = p.name || "";
        document.getElementById("edit-prod-cat").value = p.category || "Umumiy";
        document.getElementById("edit-prod-unit").value = p.unit || "dona";
        document.getElementById("edit-prod-currency").value = p.currency || "UZS";
        document.getElementById("edit-prod-cost").value = p.cost_price || 0;
        document.getElementById("edit-prod-price").value = p.price || 0;
        document.getElementById("edit-prod-ws").value = p.wholesale_price || 0;

        // Ombor qoldig'i (Asosiy ombor #1)
        const wh1Stock = (p.warehouse_stocks || []).find(w => w.warehouse_id === 1);
        document.getElementById("edit-prod-stock").value = wh1Stock ? wh1Stock.quantity : (p.total_stock || 0);
        document.getElementById("edit-prod-min-stock").value = p.min_stock || 10;
        document.getElementById("edit-prod-warehouse-id").value = "1";

        openModal("modal-edit-product");
    } catch (e) {
        alert("Mahsulotni yuklashda xatolik: " + e.message);
    }
}

async function submitEditProduct() {
    const id = document.getElementById("edit-prod-id").value;
    if (!id) return;

    const name = document.getElementById("edit-prod-name").value.trim();
    const price = parseFloat(document.getElementById("edit-prod-price").value);
    if (!name) {
        alert("Mahsulot nomini kiritish shart!");
        return;
    }
    if (isNaN(price) || price < 0) {
        alert("Sotuv narxini to'g'ri kiriting!");
        return;
    }

    const payload = {
        name,
        code_1c: document.getElementById("edit-prod-c1").value.trim(),
        barcode: document.getElementById("edit-prod-barcode").value.trim(),
        category: document.getElementById("edit-prod-cat").value.trim(),
        unit: document.getElementById("edit-prod-unit").value,
        currency: document.getElementById("edit-prod-currency").value,
        cost_price: parseFloat(document.getElementById("edit-prod-cost").value) || 0,
        price: price,
        wholesale_price: parseFloat(document.getElementById("edit-prod-ws").value) || 0,
        quantity: parseFloat(document.getElementById("edit-prod-stock").value) || 0,
        warehouse_id: parseInt(document.getElementById("edit-prod-warehouse-id").value) || 1,
        min_stock: parseInt(document.getElementById("edit-prod-min-stock").value) || 10
    };

    try {
        const res = await fetch(`${API_BASE}/products/${id}`, {
            method: "PUT",
            headers: getAuthHeaders(),
            body: JSON.stringify(payload)
        });
        const json = await res.json();
        if (json.status === "success") {
            closeModal("modal-edit-product");
            loadProducts();
            loadStock();
            // Xabarnoma
            if (typeof showToast === "function") {
                showToast("Mahsulot narxlari va qoldig'i muvaffaqiyatli saqlandi!", "success");
            } else {
                alert("Mahsulot ma'lumotlari muvaffaqiyatli yangilandi!");
            }
        } else {
            alert("Xatolik: " + (json.message || "Saqlanmadi"));
        }
    } catch (e) {
        alert("Server bilan bog'lanishda xatolik: " + e.message);
    }
}

// ---------------- 2. Ombor va Qoldiqlar (Sklad va Mahsulot miqdori) ----------------
async function loadStock() {
    try {
        const res = await fetch(`${API_BASE}/stock`);
        const json = await res.json();
        const tbody = document.getElementById("stock-table-body");
        const tbodyQty = document.getElementById("quantity-table-body");
        if (tbody) tbody.innerHTML = "";
        if (tbodyQty) tbodyQty.innerHTML = "";

        if (json.data && json.data.length > 0) {
            json.data.forEach((s, idx) => {
                const isLow = s.quantity <= s.min_stock;
                const statusBadge = isLow 
                    ? `<span class="badge badge-warning">Minimal qoldiq</span>`
                    : `<span class="badge badge-success">Normal</span>`;

                const rowHtml = `
                    <td>${idx + 1}</td>
                    <td><code>${s.code_1c || '-'}</code></td>
                    <td><strong>${s.name}</strong></td>
                    <td>${s.category}</td>
                    <td><span class="badge badge-info">${s.warehouse_name}</span></td>
                    <td class="num-col"><strong>${s.quantity} ${s.unit}</strong></td>
                    <td class="num-col">${formatMoney(s.cost_price)}</td>
                    <td class="num-col"><strong>${formatMoney(s.total_cost_value)}</strong></td>
                    <td class="num-col">${formatMoney(s.total_retail_value)}</td>
                    <td>${statusBadge}</td>
                `;

                if (tbody) {
                    const tr = document.createElement("tr");
                    tr.innerHTML = rowHtml;
                    tbody.appendChild(tr);
                }
                if (tbodyQty) {
                    const tr2 = document.createElement("tr");
                    tr2.innerHTML = rowHtml;
                    tbodyQty.appendChild(tr2);
                }
            });
        }
    } catch (e) {
        console.error("Qoldiqlarni yuklashda xatolik:", e);
    }
}

// ---------------- 3. Ta'minlovchilar va Qarzdorlik ----------------
async function loadSuppliers() {
    try {
        const res = await fetch(`${API_BASE}/suppliers`);
        const json = await res.json();
        const tbody = document.getElementById("suppliers-table-body");
        tbody.innerHTML = "";

        if (json.data && json.data.length > 0) {
            globalSuppliers = json.data;
            json.data.forEach((s, idx) => {
                const debtColor = s.current_debt > 0 ? "color: #ef4444; font-weight: bold;" : "color: #10b981; font-weight: bold;";
                const debtStatus = s.current_debt > 0 
                    ? `<span class="badge badge-danger">Biz qarzdormiz</span>`
                    : (s.current_debt < 0 ? `<span class="badge badge-info">Avans to'langan</span>` : `<span class="badge badge-success">Hisob-kitob yopiq</span>`);

                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td>${idx + 1}</td>
                    <td><strong>${s.code_1c || '-'}</strong></td>
                    <td><strong>${s.name}</strong></td>
                    <td>${s.phone || '-'}</td>
                    <td>${s.contact_person || '-'}</td>
                    <td>${s.inn || '-'}</td>
                    <td class="num-col">${formatMoney(s.total_invoices_sum)}</td>
                    <td class="num-col">${formatMoney(s.total_paid_sum)}</td>
                    <td class="num-col" style="${debtColor}">${formatMoney(s.current_debt)}</td>
                    <td>${debtStatus}</td>
                    <td class="col-actions" style="text-align: center; white-space: nowrap;">
                        <button class="btn-secondary" style="padding: 2px 8px; font-size: 11px;" onclick="openStatementModal(${s.id})">
                            📄 Акт сверки
                        </button>
                        <button class="btn-primary" style="padding: 2px 8px; font-size: 11px; margin-left: 4px;" onclick="openPaymentModal(${s.id}, '${s.name}', ${s.current_debt})">
                            💰 To'lov
                        </button>
                    </td>
                `;
                tbody.appendChild(tr);
            });
        }
    } catch (e) {
        console.error("Ta'minlovchilarni yuklashda xatolik:", e);
    }
}

// Akt sverka (Solishtirma dalolatnoma)
async function openStatementModal(supplierId) {
    try {
        const res = await fetch(`${API_BASE}/suppliers/${supplierId}/statement`);
        const json = await res.json();
        if (json.status === "success") {
            const { supplier, statement, current_saldo } = json.data;
            document.getElementById("modal-statement-title").textContent = `Акт сверки: ${supplier.name}`;
            document.getElementById("statement-supplier-info").innerHTML = `
                <strong>Ta'minlovchi:</strong> ${supplier.name} | <strong>INN:</strong> ${supplier.inn || 'Kiritilmagan'} | <strong>Telefon:</strong> ${supplier.phone || '-'}<br>
                <strong>Hozirgi qarz (Yakuniy Saldo):</strong> <span style="color: #ef4444; font-weight: bold;">${formatMoney(current_saldo)}</span>
            `;

            const tbody = document.getElementById("statement-table-body");
            tbody.innerHTML = "";

            if (statement.length > 0) {
                statement.forEach((st, i) => {
                    const tr = document.createElement("tr");
                    tr.innerHTML = `
                        <td>${i + 1}</td>
                        <td>${st.doc_date}</td>
                        <td><strong>${st.doc_number}</strong></td>
                        <td>${st.operation}</td>
                        <td class="num-col">${st.credit > 0 ? formatMoney(st.credit) : '-'}</td>
                        <td class="num-col">${st.debit > 0 ? formatMoney(st.debit) : '-'}</td>
                        <td class="num-col"><strong>${formatMoney(st.saldo_after)}</strong></td>
                        <td>${st.notes || ''}</td>
                    `;
                    tbody.appendChild(tr);
                });
            } else {
                tbody.innerHTML = `<tr><td colspan="8" style="text-align: center; padding: 15px;">Harakatlar tarixi topilmadi</td></tr>`;
            }

            openModal("modal-statement");
        }
    } catch (e) {
        alert("Akt sverkani yuklashda xatolik: " + e.message);
    }
}

// Ta'minlovchiga to'lov qilish modali
function openPaymentModal(supplierId, supplierName, currentDebt) {
    document.getElementById("pay-supplier-id").value = supplierId;
    document.getElementById("pay-supplier-name").value = supplierName;
    document.getElementById("pay-amount").value = currentDebt > 0 ? currentDebt : "";
    document.getElementById("pay-notes").value = "Ta'minlovchi hisobiga to'lov";
    openModal("modal-payment");
}

async function submitPayment() {
    const supplier_id = document.getElementById("pay-supplier-id").value;
    const amount = document.getElementById("pay-amount").value;
    const payment_method = document.getElementById("pay-method").value;
    const notes = document.getElementById("pay-notes").value;

    if (!amount || Number(amount) <= 0) {
        alert("Iltimos, to'g'ri to'lov summasini kiriting!");
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/suppliers/payments`, {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({ supplier_id, amount, payment_method, notes })
        });
        const json = await res.json();
        if (json.status === "success") {
            alert("To'lov muvaffaqiyatli saqlandi! Ta'minlovchi qarzdorligi kamaytirildi.");
            closeModal("modal-payment");
            loadSuppliers();
            loadDashboard();
        } else {
            alert("Xatolik: " + json.message);
        }
    } catch (e) {
        alert("Server bilan bog'lanishda xatolik: " + e.message);
    }
}

// Kirim nakladnoy (Ta'minlovchidan tovar qabul qilish)
function openNewInvoiceModal() {
    const supSelect = document.getElementById("inv-supplier-select");
    supSelect.innerHTML = globalSuppliers.map(s => `<option value="${s.id}">${s.name} (Qarz: ${formatMoney(s.current_debt)})</option>`).join("");

    const prodSelect = document.getElementById("inv-prod-select");
    prodSelect.innerHTML = globalProducts.map(p => `<option value="${p.id}" data-cost="${p.cost_price}">${p.name} (Tannarx: ${p.cost_price})</option>`).join("");

    document.getElementById("inv-prod-qty").value = 100;
    if (globalProducts[0]) {
        document.getElementById("inv-prod-cost").value = globalProducts[0].cost_price;
    }

    prodSelect.onchange = () => {
        const selected = prodSelect.options[prodSelect.selectedIndex];
        document.getElementById("inv-prod-cost").value = selected.getAttribute("data-cost") || 0;
    };

    openModal("modal-invoice");
}

async function submitInvoice() {
    const supplier_id = document.getElementById("inv-supplier-select").value;
    const warehouse_id = 1;
    const product_id = document.getElementById("inv-prod-select").value;
    const quantity = document.getElementById("inv-prod-qty").value;
    const cost_price = document.getElementById("inv-prod-cost").value;
    const notes = document.getElementById("inv-notes").value;

    if (!quantity || quantity <= 0 || !cost_price || cost_price <= 0) {
        alert("Miqdor va narxni to'g'ri kiriting!");
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/suppliers/invoices`, {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({
                supplier_id,
                warehouse_id,
                notes,
                items: [{ product_id, quantity, cost_price }]
            })
        });
        const json = await res.json();
        if (json.status === "success") {
            alert("Kirim nakladnoy saqlandi! Tovarlar ombor qoldig'iga kiritildi va ta'minlovchi qarzi yangilandi.");
            closeModal("modal-invoice");
            loadSuppliers();
            loadStock();
            loadDashboard();
        } else {
            alert("Xatolik: " + json.message);
        }
    } catch (e) {
        alert("Server bilan bog'lanishda xatolik: " + e.message);
    }
}

// ---------------- 4. Buyurtmalar (Zakaz va Tahrirdagi buyurtmalar) ----------------
async function loadOrders(filterStatus = null) {
    try {
        let url = `${API_BASE}/orders`;
        if (filterStatus) url += `?status=${filterStatus}`;
        const res = await fetch(url);
        const json = await res.json();
        
        const tbody = filterStatus === "editing" 
            ? document.getElementById("orders-edit-table-body") 
            : document.getElementById("orders-table-body");
        tbody.innerHTML = "";

        if (json.data && json.data.length > 0) {
            json.data.forEach((o, idx) => {
                let badgeClass = "badge-info";
                if (o.status === "Yetkazildi") badgeClass = "badge-success";
                if (o.status === "Tahrirda") badgeClass = "badge-warning";
                if (o.status === "Bekor qilindi") badgeClass = "badge-danger";

                const itemsSummary = (o.items || []).map(i => `${i.product_name} (${i.quantity} ${i.unit})`).join(", ");

                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td>${idx + 1}</td>
                    <td><strong>${o.order_number}</strong></td>
                    <td>${o.order_date}</td>
                    <td><strong>${o.customer_name}</strong></td>
                    <td>${o.agent_name}</td>
                    <td class="num-col"><strong>${formatMoney(o.total_amount)}</strong></td>
                    <td>${o.payment_type}</td>
                    <td><span class="badge ${badgeClass}">${o.status}</span></td>
                    <td style="max-width: 250px; overflow: hidden; text-overflow: ellipsis;">${itemsSummary}</td>
                    <td class="col-actions" style="text-align: center; white-space: nowrap;">
                        ${o.status === "Tahrirda" ? `
                            <button class="btn-success write-action" style="padding: 2px 6px; font-size: 11px;" onclick="updateOrderStatus(${o.id}, 'Tasdiqlandi')">
                                ✓ Tasdiqlash
                            </button>
                        ` : `
                            <button class="btn-secondary write-action" style="padding: 2px 6px; font-size: 11px;" onclick="updateOrderStatus(${o.id}, 'Yetkazildi')">
                                Yetkazildi
                            </button>
                        `}
                    </td>
                `;
                tbody.appendChild(tr);
            });
        } else {
            tbody.innerHTML = `<tr><td colspan="10" style="text-align:center; padding: 20px;">Buyurtmalar topilmadi</td></tr>`;
        }
    } catch (e) {
        console.error("Buyurtmalarni yuklashda xatolik:", e);
    }
}

async function updateOrderStatus(orderId, newStatus) {
    try {
        const res = await fetch(`${API_BASE}/orders/${orderId}`, {
            method: "PUT",
            headers: getAuthHeaders(),
            body: JSON.stringify({ status: newStatus })
        });
        const json = await res.json();
        if (json.status === "success") {
            loadOrders(activeView === "orders-edit" ? "editing" : null);
            loadDashboard();
        } else {
            alert("Xatolik: " + json.message);
        }
    } catch (e) {
        alert("Xatolik: " + e.message);
    }
}

// Mini Yandex Map for Order Modal
let ordYandexMap = null;
let ordYandexPlacemark = null;

function populateOrderDrivers() {
    const driverSel = document.getElementById("ord-driver-select");
    if (!driverSel) return;
    let opts = '<option value="">-- Haydovchini tanlang --</option>';
    if (typeof usersListCache !== "undefined" && usersListCache && usersListCache.length > 0) {
        opts += usersListCache.map(u => `
            <option value="${u.id}" data-name="${escapeHtml(u.full_name)}" data-phone="${escapeHtml(u.phone || '')}">
                ${escapeHtml(u.full_name)} (${escapeHtml(u.role)} - ${escapeHtml(u.phone || 'Tel kiritilmagan')})
            </option>
        `).join("");
    } else {
        opts += `
            <option value="2" data-name="Собиров Элбек" data-phone="+998 90 123-45-67">Собиров Элбек (Haydovchi - +998 90 123-45-67)</option>
            <option value="1" data-name="Алимов Нодир С." data-phone="+998 93 456-78-90">Алимов Нодир С. (Savdo agenti - +998 93 456-78-90)</option>
            <option value="3" data-name="Иргашев Алишер Х." data-phone="+998 97 700-11-22">Иргашев Алишер Х. (Boshqaruvchi - +998 97 700-11-22)</option>
        `;
    }
    driverSel.innerHTML = opts;

    const firstDriver = Array.from(driverSel.options).find(o => o.text.includes("Собиров") || (o.value && o.value !== ""));
    if (firstDriver) {
        driverSel.value = firstDriver.value;
        const phoneIn = document.getElementById("ord-driver-phone");
        if (phoneIn) phoneIn.value = firstDriver.getAttribute("data-phone") || "+998 90 123-45-67";
    }
}

function toggleOrderDeliverySection() {
    const chk = document.getElementById("ord-delivery-check");
    const sec = document.getElementById("ord-delivery-section");
    const badge = document.getElementById("ord-delivery-badge");
    const submitBtn = document.getElementById("btn-submit-order");
    if (!chk || !sec) return;

    if (chk.checked) {
        sec.style.display = "block";
        if (badge) badge.style.display = "inline-block";
        if (submitBtn) submitBtn.innerHTML = "✓ Расходная накладная ва Маршрутни тасдиқлаш";
        onOrderCustomerChange();
        onOrderDriverChanged();
    } else {
        sec.style.display = "none";
        if (badge) badge.style.display = "none";
        if (submitBtn) submitBtn.innerHTML = "✓ Расходная накладнаяni tasdiqlash";
        const miniMapBox = document.getElementById("ord-mini-map-box");
        if (miniMapBox) miniMapBox.style.display = "none";
    }
}

function onOrderCustomerChange() {
    const custId = parseInt(document.getElementById("ord-customer-select")?.value);
    if (!custId || !globalCustomers) return;

    const found = globalCustomers.find(c => c.id === custId);
    if (!found) return;

    const latIn = document.getElementById("ord-delivery-lat");
    const lonIn = document.getElementById("ord-delivery-lon");
    const recNameIn = document.getElementById("ord-receiver-name");
    const recPhoneIn = document.getElementById("ord-receiver-phone");

    const defaultLat = 41.311081;
    const defaultLon = 69.240562;

    if (latIn && (!latIn.value || latIn.value === "41.311081" || latIn.value === "")) {
        latIn.value = (found.latitude && found.latitude !== 0) ? found.latitude : defaultLat;
    }
    if (lonIn && (!lonIn.value || lonIn.value === "69.240562" || lonIn.value === "")) {
        lonIn.value = (found.longitude && found.longitude !== 0) ? found.longitude : defaultLon;
    }

    if (recNameIn && (!recNameIn.value || recNameIn.value.trim() === "")) {
        recNameIn.value = found.contact_person || "Do'kon vakili";
    }
    if (recPhoneIn && (!recPhoneIn.value || recPhoneIn.value.trim() === "")) {
        recPhoneIn.value = found.phone || "";
    }

    updateOrderRoutePreviewName();
    updateOrderDeliveryMapPin();
}

function onOrderDriverChanged() {
    const driverSel = document.getElementById("ord-driver-select");
    const phoneIn = document.getElementById("ord-driver-phone");
    if (driverSel && driverSel.selectedIndex >= 0) {
        const opt = driverSel.options[driverSel.selectedIndex];
        if (phoneIn) {
            phoneIn.value = opt.getAttribute("data-phone") || "";
        }
    }
    updateOrderRoutePreviewName();
}

function updateOrderRoutePreviewName(force = false) {
    const previewIn = document.getElementById("ord-route-name-preview");
    if (!previewIn) return;

    let storeName = "";
    const custSel = document.getElementById("ord-customer-select");
    if (custSel && custSel.selectedIndex >= 0) {
        const custId = parseInt(custSel.value);
        const cust = globalCustomers ? globalCustomers.find(c => c.id === custId) : null;
        storeName = cust ? cust.name : (custSel.options[custSel.selectedIndex]?.text || "");
    }

    let driverName = "";
    const driverSel = document.getElementById("ord-driver-select");
    if (driverSel && driverSel.selectedIndex >= 0) {
        const opt = driverSel.options[driverSel.selectedIndex];
        driverName = opt.getAttribute("data-name") || opt.text || "";
    }

    const brand = typeof extractStoreBrandName === "function" ? extractStoreBrandName(storeName) : (storeName.split(" ")[0] || "Havas");
    const driverFirst = typeof extractDriverFirstName === "function" ? extractDriverFirstName(driverName) : (driverName.split(" ")[0] || "Alisher");

    const smartName = `${brand || 'Havas'} - ${driverFirst || 'Alisher'}`;
    previewIn.value = smartName;
}

function toggleOrderMiniMap() {
    const mapBox = document.getElementById("ord-mini-map-box");
    if (!mapBox) return;

    if (mapBox.style.display === "none" || !mapBox.style.display) {
        mapBox.style.display = "block";
        initOrderMiniMap();
    } else {
        mapBox.style.display = "none";
    }
}

function initOrderMiniMap() {
    if (typeof ymaps === "undefined") {
        console.warn("Yandex Maps kutubxonasi mavjud emas");
        return;
    }

    const lat = parseFloat(document.getElementById("ord-delivery-lat")?.value) || 41.311081;
    const lon = parseFloat(document.getElementById("ord-delivery-lon")?.value) || 69.240562;

    ymaps.ready(() => {
        const container = document.getElementById("ord-yandex-map");
        if (!container) return;

        if (!ordYandexMap) {
            ordYandexMap = new ymaps.Map("ord-yandex-map", {
                center: [lat, lon],
                zoom: 14,
                controls: ["zoomControl"]
            });

            ordYandexPlacemark = new ymaps.Placemark([lat, lon], {
                hintContent: "Do'kon lokatsiyasi (Surishingiz mumkin)"
            }, {
                draggable: true,
                preset: "islands#redDotIconWithCaption",
                iconCaption: "Yetkazish nuqtasi"
            });

            ordYandexPlacemark.events.add("dragend", () => {
                const coords = ordYandexPlacemark.geometry.getCoordinates();
                const latIn = document.getElementById("ord-delivery-lat");
                const lonIn = document.getElementById("ord-delivery-lon");
                if (latIn) latIn.value = coords[0].toFixed(6);
                if (lonIn) lonIn.value = coords[1].toFixed(6);
            });

            ordYandexMap.events.add("click", (e) => {
                const coords = e.get("coords");
                ordYandexPlacemark.geometry.setCoordinates(coords);
                const latIn = document.getElementById("ord-delivery-lat");
                const lonIn = document.getElementById("ord-delivery-lon");
                if (latIn) latIn.value = coords[0].toFixed(6);
                if (lonIn) lonIn.value = coords[1].toFixed(6);
            });

            ordYandexMap.geoObjects.add(ordYandexPlacemark);
        } else {
            ordYandexMap.container.fitToViewport();
            ordYandexMap.setCenter([lat, lon], 14);
            if (ordYandexPlacemark) {
                ordYandexPlacemark.geometry.setCoordinates([lat, lon]);
            }
        }
    });
}

function updateOrderDeliveryMapPin() {
    const lat = parseFloat(document.getElementById("ord-delivery-lat")?.value);
    const lon = parseFloat(document.getElementById("ord-delivery-lon")?.value);
    if (!isNaN(lat) && !isNaN(lon) && ordYandexMap && ordYandexPlacemark) {
        ordYandexPlacemark.geometry.setCoordinates([lat, lon]);
        ordYandexMap.setCenter([lat, lon]);
    }
}

function geolocateOrderDeliveryPosition() {
    if ("geolocation" in navigator) {
        navigator.geolocation.getCurrentPosition((pos) => {
            const lat = pos.coords.latitude;
            const lon = pos.coords.longitude;
            const latIn = document.getElementById("ord-delivery-lat");
            const lonIn = document.getElementById("ord-delivery-lon");
            if (latIn) latIn.value = lat.toFixed(6);
            if (lonIn) lonIn.value = lon.toFixed(6);
            updateOrderDeliveryMapPin();
            alert(`📍 Do'kon koordinatalari aniqlandi: ${lat.toFixed(5)}, ${lon.toFixed(5)}`);
        }, (err) => {
            alert("Joylashuvni aniqlab bo'lmadi: " + err.message);
        });
    } else {
        alert("Brauzeringiz geolokatsiyani qo'llab-quvvatlamaydi.");
    }
}

// Yangi buyurtma yaratish modali
function openNewOrderModal() {
    const custSelect = document.getElementById("ord-customer-select");
    custSelect.innerHTML = globalCustomers.map(c => `<option value="${c.id}">${c.name} (${c.address || ''})</option>`).join("");

    const prodSelect = document.getElementById("ord-prod-select");
    prodSelect.innerHTML = globalProducts.map(p => `<option value="${p.id}" data-price="${p.price}">${p.name} (Narxi: ${formatMoney(p.price)})</option>`).join("");

    document.getElementById("ord-prod-qty").value = 10;
    if (globalProducts[0]) {
        document.getElementById("ord-prod-price").value = globalProducts[0].price;
    }

    prodSelect.onchange = () => {
        const opt = prodSelect.options[prodSelect.selectedIndex];
        document.getElementById("ord-prod-price").value = opt.getAttribute("data-price") || 0;
    };

    // Yetkazib berish maydonlarini tayyorlash
    populateOrderDrivers();
    const chk = document.getElementById("ord-delivery-check");
    if (chk) chk.checked = false;
    toggleOrderDeliverySection();
    onOrderCustomerChange();

    openModal("modal-order");
}

async function submitOrder() {
    const customer_id = document.getElementById("ord-customer-select").value;
    const warehouse_id = 1;
    const product_id = document.getElementById("ord-prod-select").value;
    const quantity = document.getElementById("ord-prod-qty").value;
    const price = document.getElementById("ord-prod-price").value;
    const payment_type = document.getElementById("ord-payment-type").value;
    const notes = document.getElementById("ord-notes").value;

    if (!customer_id) {
        alert("Buyurtmachini (do'konni) tanlang!");
        return;
    }
    if (!quantity || quantity <= 0) {
        alert("Buyurtma miqdorini kiriting!");
        return;
    }

    const is_delivery = document.getElementById("ord-delivery-check")?.checked || false;
    let deliveryData = {};

    if (is_delivery) {
        const driverSel = document.getElementById("ord-driver-select");
        const driver_id = driverSel?.value ? parseInt(driverSel.value) : null;
        let driver_name = "";
        const driver_phone = document.getElementById("ord-driver-phone")?.value.trim() || "";
        if (driverSel && driverSel.selectedIndex >= 0) {
            const opt = driverSel.options[driverSel.selectedIndex];
            driver_name = opt.getAttribute("data-name") || opt.text || "";
        }
        const receiver_name = document.getElementById("ord-receiver-name")?.value.trim() || "";
        const receiver_phone = document.getElementById("ord-receiver-phone")?.value.trim() || "";
        const latitude = parseFloat(document.getElementById("ord-delivery-lat")?.value) || null;
        const longitude = parseFloat(document.getElementById("ord-delivery-lon")?.value) || null;
        const route_name = document.getElementById("ord-route-name-preview")?.value.trim() || "";
        const send_telegram = document.getElementById("ord-send-telegram")?.checked || false;

        deliveryData = {
            is_delivery: true,
            driver_id,
            driver_name,
            driver_phone,
            receiver_name,
            receiver_phone,
            latitude,
            longitude,
            route_name,
            send_telegram
        };
    }

    try {
        const res = await fetch(`${API_BASE}/orders`, {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({
                customer_id,
                warehouse_id,
                payment_type,
                notes,
                status: "Tasdiqlandi",
                items: [{ product_id, quantity, price }],
                ...deliveryData
            })
        });
        const json = await res.json();
        if (json.status === "success") {
            const msg = json.message || (is_delivery ? "Расходная накладная ва авто-маршрут муваффақиятли яратилди!" : "Расходная накладная muvaffaqiyatli rasmiylashtirildi!");
            alert(msg);
            closeModal("modal-order");
            loadOrders();
            loadRoutes();
            loadStock();
            loadDashboard();
        } else {
            alert("Xatolik: " + json.message);
        }
    } catch (e) {
        alert("Server bilan bog'lanishda xatolik: " + e.message);
    }
}

// ---------------- 5. Savdo Yo'nalishlari va Yandex Maps ----------------
let yandexMapReady = false;
let yandexRouteMap = null;
let pickerMap = null;
let pickerPlacemark = null;
let currentRoutesData = [];
let activeRouteFilterId = 'all'; // 'all' yoki route.id
let showDrivingRouteEnabled = false;
let currentMultiRoute = null;
let currentPlacemarkCollection = null;

function initYandexMap() {
    if (typeof ymaps === "undefined") {
        console.warn("Yandex Maps API yuklanmagan yoki internetga ulanish yo'q");
        const statusBadge = document.getElementById("map-status-badge");
        if (statusBadge) {
            statusBadge.innerHTML = "⚠️ Oflayn / Karta yuklanmadi";
            statusBadge.style.color = "#dc2626";
        }
        return;
    }

    ymaps.ready(() => {
        yandexMapReady = true;
        const statusBadge = document.getElementById("map-status-badge");
        if (statusBadge) {
            statusBadge.innerHTML = "● Yandex Maps Faol";
            statusBadge.style.color = "#16a34a";
        }

        const mapEl = document.getElementById("yandex-route-map");
        if (!mapEl || yandexRouteMap) return;

        // Toshkent shahri markazi [41.311081, 69.240562]
        yandexRouteMap = new ymaps.Map("yandex-route-map", {
            center: [41.311081, 69.240562],
            zoom: 12,
            controls: ["zoomControl", "typeSelector", "fullscreenControl", "searchControl"]
        });

        currentPlacemarkCollection = new ymaps.GeoObjectCollection();
        yandexRouteMap.geoObjects.add(currentPlacemarkCollection);

        if (currentRoutesData && currentRoutesData.length > 0) {
            renderMapPlacemarks();
        }
    });
}

async function loadRoutes() {
    try {
        const res = await fetch(`${API_BASE}/routes`);
        const json = await res.json();
        if (json.status !== "success") return;
        currentRoutesData = json.data || [];

        renderRoutePills();
        renderStopsList();
        renderRoutesTable();
        renderRoutesManagementTable();
        populateRouteSelectOptions();

        if (yandexMapReady && yandexRouteMap) {
            renderMapPlacemarks();
        } else {
            initYandexMap();
        }
    } catch (e) {
        console.error("Yo'nalishlarni yuklashda xatolik:", e);
    }
}

function renderRoutePills() {
    const pillsBar = document.getElementById("route-pills-bar");
    if (!pillsBar) return;

    let totalPoints = 0;
    currentRoutesData.forEach(r => {
        totalPoints += (r.customers || []).length;
    });

    let html = `
        <div class="route-pill ${activeRouteFilterId === 'all' ? 'active' : ''}" onclick="selectRouteFilter('all')">
            <span>🌐 Barcha yo'nalishlar</span>
            <span style="background: rgba(0,0,0,0.15); padding: 1px 6px; border-radius: 10px; font-size: 11px;">${totalPoints} ta nuqta</span>
        </div>
    `;

    currentRoutesData.forEach(r => {
        const isAct = String(activeRouteFilterId) === String(r.id);
        const count = (r.customers || []).length;
        const ordCount = (r.orders || []).length;
        const color = r.color || "#2563eb";
        html += `
            <div class="route-pill ${isAct ? 'active' : ''}" onclick="selectRouteFilter(${r.id})">
                <span class="route-dot" style="background: ${color};"></span>
                <span>${r.name} (${r.visit_day})</span>
                <span style="background: rgba(0,0,0,0.12); padding: 1px 6px; border-radius: 10px; font-size: 11px;">${count} nuqta${ordCount > 0 ? ` • ${ordCount} xujjat` : ''}</span>
                <span class="write-action" style="margin-left: 4px; opacity: 0.85;" title="Telegram (@Promeat_roadmapbot) ga jo'natish" onclick="event.stopPropagation(); openRouteTelegramModal(${r.id})">✈️</span>
                <span class="write-action" style="margin-left: 2px; opacity: 0.8;" title="Tahrirlash" onclick="event.stopPropagation(); openNewRouteModal(${r.id})">✏️</span>
                <span class="write-action" style="margin-left: 2px; color: #dc2626; opacity: 0.8;" title="O'chirish" onclick="event.stopPropagation(); deleteRoute(${r.id})">✕</span>
            </div>
        `;
    });

    pillsBar.innerHTML = html;
}

function selectRouteFilter(routeId) {
    activeRouteFilterId = routeId;
    renderRoutePills();
    renderStopsList();
    renderRoutesTable();
    if (yandexMapReady && yandexRouteMap) {
        renderMapPlacemarks();
    }
}

function renderMapPlacemarks() {
    if (!yandexRouteMap || !currentPlacemarkCollection) return;

    currentPlacemarkCollection.removeAll();
    if (currentMultiRoute) {
        yandexRouteMap.geoObjects.remove(currentMultiRoute);
        currentMultiRoute = null;
    }

    const titleEl = document.getElementById("active-route-map-title");
    let displayRoutes = currentRoutesData;
    if (activeRouteFilterId !== 'all') {
        displayRoutes = currentRoutesData.filter(r => String(r.id) === String(activeRouteFilterId));
        if (displayRoutes.length > 0 && titleEl) {
            titleEl.innerHTML = `📍 <strong>${displayRoutes[0].name}</strong> | Mas'ul: ${displayRoutes[0].agent_name} (${displayRoutes[0].visit_day})`;
        }
    } else {
        if (titleEl) {
            titleEl.innerHTML = `📍 Toshkent shahri bo'ylab barcha savdo nuqtalari (${currentRoutesData.length} ta yo'nalish)`;
        }
    }

    const drivingPoints = [];
    const allCoords = [];

    displayRoutes.forEach(r => {
        const routeColor = r.color || "#2563eb";
        const sortedCustomers = [...(r.customers || [])].sort((a, b) => (a.visit_order || 1) - (b.visit_order || 1));

        sortedCustomers.forEach((c, idx) => {
            const lat = parseFloat(c.latitude);
            const lon = parseFloat(c.longitude);
            if (isNaN(lat) || isNaN(lon) || lat === 0 || lon === 0) return;

            const point = [lat, lon];
            allCoords.push(point);
            drivingPoints.push(point);

            const orderNum = c.visit_order || (idx + 1);
            const debtText = c.debt_balance > 0 ? `<span style="color:#dc2626; font-weight:bold;">${formatMoney(c.debt_balance)}</span>` : `<span style="color:#16a34a; font-weight:bold;">Qarz yo'q</span>`;

            const balloonContent = `
                <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; font-size: 12.5px; line-height: 1.5; min-width: 230px;">
                    <div style="font-size: 14px; font-weight: bold; color: #0e3b6c; margin-bottom: 4px;">
                        #${orderNum}. ${c.name}
                    </div>
                    <div style="color: #64748b; font-size: 11px; margin-bottom: 6px;">
                        📍 ${c.address || 'Manzil ko\'rsatilmagan'}
                    </div>
                    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 4px; padding: 6px; margin-bottom: 8px;">
                        <div><strong>Yo'nalish:</strong> <span style="color:${routeColor}; font-weight:600;">${r.name}</span></div>
                        <div><strong>Mas'ul xodim:</strong> ${r.agent_name} (${r.visit_day})</div>
                        <div><strong>Telefon:</strong> <a href="tel:${c.phone}">${c.phone || '-'}</a></div>
                        <div><strong>Qarzdorlik:</strong> ${debtText}</div>
                    </div>
                    <div style="display: flex; justify-content: space-between; gap: 6px;">
                        <button class="btn-secondary write-action" style="padding: 2px 8px; font-size: 11px;" onclick="openNewCustomerLocationModal(${c.id})">✏️ Tahrirlash</button>
                        <button class="btn-secondary write-action" style="padding: 2px 8px; font-size: 11px; color:#dc2626; border-color:#fca5a5;" onclick="deleteCustomer(${c.id}, '${c.name.replace(/'/g, "\\'")}')">🗑️ O'chirish</button>
                    </div>
                </div>
            `;

            const placemark = new ymaps.Placemark(point, {
                hintContent: `#${orderNum} ${c.name} (${r.name})`,
                balloonContent: balloonContent,
                iconCaption: `#${orderNum} ${c.name}`
            }, {
                preset: "islands#dotIcon",
                iconColor: routeColor
            });

            // Placemarkni mijoz ID si bilan bog'laymiz
            placemark.customerId = c.id;
            placemark.customerCoords = point;

            currentPlacemarkCollection.add(placemark);
        });
    });

    // Avtomobil yo'li (MultiRoute)
    if (showDrivingRouteEnabled && drivingPoints.length >= 2) {
        let routeColor = "#2563eb";
        if (activeRouteFilterId !== 'all' && displayRoutes.length > 0) {
            routeColor = displayRoutes[0].color || "#2563eb";
        }

        currentMultiRoute = new ymaps.multiRouter.MultiRoute({
            referencePoints: drivingPoints,
            params: { routingMode: "auto" }
        }, {
            boundsAutoApply: false,
            wayPointVisible: false,
            routeStrokeWidth: 4,
            routeStrokeColor: routeColor,
            routeActiveStrokeColor: routeColor
        });

        yandexRouteMap.geoObjects.add(currentMultiRoute);
    }

    // Xaritani nuqtalarga qarab masshtablashtirish
    if (allCoords.length > 0) {
        if (allCoords.length === 1) {
            yandexRouteMap.setCenter(allCoords[0], 15);
        } else {
            const bounds = currentPlacemarkCollection.getBounds();
            if (bounds) {
                yandexRouteMap.setBounds(bounds, { checkZoomRange: true, zoomMargin: 40 });
            }
        }
    }
}

function renderStopsList() {
    const listEl = document.getElementById("route-stops-list");
    const countEl = document.getElementById("active-route-stops-count");
    const debtEl = document.getElementById("route-total-debt");
    if (!listEl) return;

    let displayRoutes = currentRoutesData;
    if (activeRouteFilterId !== 'all') {
        displayRoutes = currentRoutesData.filter(r => String(r.id) === String(activeRouteFilterId));
    }

    let allCustomers = [];
    displayRoutes.forEach(r => {
        (r.customers || []).forEach((c, idx) => {
            allCustomers.push({ ...c, routeName: r.name, routeColor: r.color || '#2563eb', routeDay: r.visit_day, autoIndex: idx + 1 });
        });
    });

    allCustomers.sort((a, b) => (a.visit_order || a.autoIndex) - (b.visit_order || b.autoIndex));

    if (countEl) countEl.innerText = `${allCustomers.length} ta nuqta`;

    let totalDebt = 0;
    allCustomers.forEach(c => {
        totalDebt += (c.debt_balance || 0);
    });
    if (debtEl) debtEl.innerText = formatMoney(totalDebt);

    if (allCustomers.length === 0) {
        listEl.innerHTML = `
            <div style="text-align: center; color: #94a3b8; padding: 24px 10px;">
                Belgilangan yo'nalishda savdo nuqtalari mavjud emas.<br>
                <button class="btn-primary write-action" style="margin-top: 8px; font-size: 11px;" onclick="openNewCustomerLocationModal()">+ Do'kon qo'shish</button>
            </div>
        `;
        return;
    }

    listEl.innerHTML = allCustomers.map(c => {
        const routeObj = displayRoutes.find(r => r.id === c.route_id);
        const attachedOrders = (routeObj && routeObj.orders) 
            ? routeObj.orders.filter(o => o.customer_id === c.id || o.customer_name === c.name) 
            : [];
        const receiver = c.contact_person || (attachedOrders[0] && attachedOrders[0].final_receiver_name) || '';
        const receiverPhone = c.phone || (attachedOrders[0] && attachedOrders[0].final_receiver_phone) || '';
        
        const ordersHtml = attachedOrders.length > 0 
            ? `<div style="margin-top: 4px; padding: 4px 6px; background: rgba(37,99,235,0.09); border-radius: 4px; border: 1px solid rgba(37,99,235,0.22); font-size: 11px;">
                ${attachedOrders.map(o => `<span style="color:#2563eb; font-weight:700;">📄 ${o.order_number} xujjat</span> <span style="color:#16a34a; font-weight:600;">(${formatMoney(o.total_amount || 0)})</span>`).join('<br>')}
               </div>` 
            : '';

        const receiverHtml = receiver 
            ? `<div style="font-size: 11px; color: var(--erp-text-muted); margin-top: 2px;">
                👤 Qabul: <b style="color: var(--erp-text-bright);">${receiver}</b> ${receiverPhone ? `(📞 ${receiverPhone})` : ''}
               </div>`
            : '';

        return `
        <div class="stop-item-card" onclick="focusStoreOnMap(${c.latitude}, ${c.longitude}, '${c.name.replace(/'/g, "\\'")}', ${c.id})">
            <div class="stop-order-badge" style="background: ${c.routeColor};">
                ${c.visit_order || c.autoIndex}
            </div>
            <div class="stop-info">
                <div class="stop-name">${c.name}</div>
                <div class="stop-address">📍 ${c.address || '-'}</div>
                ${receiverHtml}
                ${ordersHtml}
                <div class="stop-meta" style="margin-top: 5px;">
                    <span style="color: ${c.routeColor}; font-weight: 600;">${c.routeName}</span>
                    <span class="stop-debt">${c.debt_balance > 0 ? formatMoney(c.debt_balance) : 'Qarz yo\'q'}</span>
                </div>
            </div>
        </div>
        `;
    }).join("");
}

function focusStoreOnMap(lat, lon, name, customerId) {
    if (!yandexRouteMap || !lat || !lon) return;

    yandexRouteMap.setCenter([lat, lon], 16, { checkZoomRange: true, duration: 600 });

    if (currentPlacemarkCollection) {
        currentPlacemarkCollection.each(pm => {
            if (pm.customerId === customerId) {
                pm.balloon.open();
            }
        });
    }
}

function centerActiveRoute() {
    if (!yandexRouteMap || !currentPlacemarkCollection) return;
    const bounds = currentPlacemarkCollection.getBounds();
    if (bounds) {
        yandexRouteMap.setBounds(bounds, { checkZoomRange: true, zoomMargin: 40 });
    }
}

function toggleDrivingRoute() {
    showDrivingRouteEnabled = !showDrivingRouteEnabled;
    const btn = document.getElementById("btn-toggle-route-path");
    if (btn) {
        if (showDrivingRouteEnabled) {
            btn.classList.remove("btn-secondary");
            btn.classList.add("btn-primary");
            btn.innerText = "🚗 Avto yo'l (Faol)";
        } else {
            btn.classList.remove("btn-primary");
            btn.classList.add("btn-secondary");
            btn.innerText = "🚗 Avto yo'l chizig'i";
        }
    }
    renderMapPlacemarks();
}

function renderRoutesTable() {
    const tbody = document.getElementById("routes-table-body");
    if (!tbody) return;

    let displayRoutes = currentRoutesData;
    if (activeRouteFilterId !== 'all') {
        displayRoutes = currentRoutesData.filter(r => String(r.id) === String(activeRouteFilterId));
    }

    let rows = [];
    let counter = 1;
    displayRoutes.forEach(r => {
        const custs = r.customers || [];
        const routeOrders = r.orders || [];
        const driverHtml = r.driver_name 
            ? `<div style="font-size: 11px; color: #10b981; margin-top: 2px;">🚚 ${r.driver_name} <span style="font-size: 10px; color: var(--erp-text-muted);">${r.driver_phone || ''}</span></div>`
            : '';

        custs.forEach(c => {
            const custOrders = routeOrders.filter(o => o.customer_id === c.id || o.customer_name === c.name);
            const ordBadge = custOrders.length > 0 
                ? `<div style="font-size: 11px; color: #2563eb; font-weight: 600; margin-top: 2px;">${custOrders.map(o => '📄 ' + o.order_number + ' xujjat').join('<br>')}</div>`
                : '';
            const receiverText = c.contact_person 
                ? `<div style="font-size: 10.5px; color: var(--erp-text-muted);">👤 Qabul: ${c.contact_person}</div>` 
                : '';

            rows.push(`
                <tr>
                    <td>${counter++}</td>
                    <td>
                        <span class="route-dot" style="background: ${r.color || '#2563eb'};"></span>
                        <strong>${r.name}</strong> (${r.visit_day})
                        ${driverHtml}
                    </td>
                    <td>
                        <strong>${c.name}</strong>
                        ${ordBadge}
                        ${receiverText}
                    </td>
                    <td>${c.address || '-'}</td>
                    <td>${c.phone || '-'}</td>
                    <td>
                        <span style="font-family: monospace; font-size: 11px; background: rgba(255,255,255,0.08); padding: 2px 6px; border-radius: 4px; border: 1px solid var(--erp-border-subtle); color: var(--erp-text-main);">
                            ${c.latitude.toFixed(5)}, ${c.longitude.toFixed(5)}
                        </span>
                        <button class="btn-secondary" style="padding: 1px 6px; font-size: 10px; margin-left: 4px;" onclick="focusStoreOnMap(${c.latitude}, ${c.longitude}, '${c.name.replace(/'/g, "\\'")}', ${c.id})">🗺️</button>
                    </td>
                    <td class="num-col">${c.debt_balance > 0 ? `<span style="color:#ef4444; font-weight:bold;">${formatMoney(c.debt_balance)}</span>` : "<span style='color:#10b981; font-weight:600;'>Qarz yo'q</span>"}</td>
                    <td class="col-actions" style="text-align: center; white-space: nowrap;">
                        <button class="btn-secondary write-action" style="padding: 2px 7px; font-size: 11px; color:#0284c7; border-color: rgba(2, 132, 199, 0.4);" title="Telegram (@Promeat_roadmapbot) ga jo'natish" onclick="openRouteTelegramModal(${r.id})">✈️</button>
                        <button class="btn-secondary write-action" style="padding: 2px 7px; font-size: 11px;" onclick="openNewCustomerLocationModal(${c.id})">✏️</button>
                        <button class="btn-secondary write-action" style="padding: 2px 7px; font-size: 11px; color:#ef4444; border-color: rgba(239, 68, 68, 0.4);" onclick="deleteCustomer(${c.id}, '${c.name.replace(/'/g, "\\'")}')">🗑️</button>
                    </td>
                </tr>
            `);
        });
    });

    tbody.innerHTML = rows.length > 0 ? rows.join("") : `<tr><td colspan="8" style="text-align:center; color:#94a3b8;">Savdo nuqtalari mavjud emas</td></tr>`;
}

function populateRouteSelectOptions() {
    const sel = document.getElementById("cust-input-route");
    if (!sel) return;
    sel.innerHTML = currentRoutesData.map(r => `
        <option value="${r.id}">${r.name} (${r.visit_day} - ${r.agent_name})</option>
    `).join("");
}

function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

// ---------------- Marshrut Avto Nomi Generator (Do'kon va Haydovchi) ----------------
function extractStoreBrandName(storeName) {
    if (!storeName) return "";
    let s = String(storeName).trim().replace(/["'«»]/g, "");
    let parts = s.split(/[-–—]/);
    let brandPart = parts[0].trim();
    let words = brandPart.split(/\s+/);
    let first = words[0].replace(/\.uz$/i, "").trim();
    if (first.length > 1) return first;
    return brandPart;
}

function extractDriverFirstName(driverName) {
    if (!driverName) return "";
    let s = String(driverName).trim().replace(/["'«»]/g, "");
    const nameMap = {
        "алишер": "Alisher",
        "элбек": "Elbek",
        "нодир": "Nodir",
        "дилшод": "Dilshod",
        "зарина": "Zarina",
        "отабек": "Otabek",
        "жасур": "Jasur",
        "сардор": "Sardor",
        "рустам": "Rustam",
        "бобур": "Bobur",
        "фаррух": "Farrux"
    };

    let parts = s.split(/\s+/);
    let candidate = "";
    if (parts.length >= 2) {
        if (!parts[1].endsWith(".") && parts[1].length > 1) {
            candidate = parts[1];
        } else {
            candidate = parts[0];
        }
    } else {
        candidate = parts[0];
    }
    candidate = candidate.replace(/[.,;:]/g, "").trim();

    let lower = candidate.toLowerCase();
    if (nameMap[lower]) {
        return nameMap[lower];
    }
    return candidate.charAt(0).toUpperCase() + candidate.slice(1);
}

function generateAutoRouteName() {
    let storeName = "";
    if (currentRouteAttachedStops && currentRouteAttachedStops.length > 0) {
        storeName = currentRouteAttachedStops[0].customer_name || "";
    } else {
        const custSel = document.getElementById("route-picker-customer");
        if (custSel && custSel.selectedIndex > 0) {
            const opt = custSel.options[custSel.selectedIndex];
            storeName = opt.getAttribute("data-name") || opt.text || "";
        }
    }

    let driverName = "";
    const driverSel = document.getElementById("route-input-driver-select");
    const driverNameIn = document.getElementById("route-input-driver-name");
    if (driverSel && driverSel.selectedIndex > 0) {
        const opt = driverSel.options[driverSel.selectedIndex];
        driverName = opt.getAttribute("data-name") || opt.text || "";
    } else if (driverNameIn && driverNameIn.value.trim()) {
        driverName = driverNameIn.value.trim();
    } else {
        const agentSel = document.getElementById("route-input-agent");
        if (agentSel && agentSel.value) driverName = agentSel.value;
    }

    const brand = extractStoreBrandName(storeName);
    const driverFirst = extractDriverFirstName(driverName);

    if (brand && driverFirst) {
        return `${brand} - ${driverFirst}`;
    } else if (brand) {
        return `${brand} - Alisher`;
    } else if (driverFirst) {
        return `Havas - ${driverFirst}`;
    }
    return "Havas - Alisher";
}

function generateAndSetAutoRouteName(force = true) {
    const nameIn = document.getElementById("route-input-name");
    if (!nameIn) return;
    const currentVal = nameIn.value.trim();
    const autoName = generateAutoRouteName();

    if (force || !currentVal || currentVal.includes(" - ") || currentVal.startsWith("Yunusobod")) {
        nameIn.value = autoName;
    }
}

// ---------------- Marshrutlarni Boshqarish Jadvali (CRUD Table) ----------------
function renderRoutesManagementTable() {
    const tbody = document.getElementById("routes-manage-table-body");
    if (!tbody) return;

    const searchVal = (document.getElementById("routes-manage-search")?.value || "").toLowerCase().trim();
    const dayVal = (document.getElementById("routes-manage-day-filter")?.value || "").trim();

    let filtered = currentRoutesData || [];
    if (dayVal) {
        filtered = filtered.filter(r => (r.visit_day || "").toLowerCase() === dayVal.toLowerCase());
    }
    if (searchVal) {
        filtered = filtered.filter(r => {
            const name = (r.name || "").toLowerCase();
            const driver = (r.driver_name || "").toLowerCase();
            const phone = (r.driver_phone || "").toLowerCase();
            const agent = (r.agent_name || "").toLowerCase();
            const day = (r.visit_day || "").toLowerCase();
            return name.includes(searchVal) || driver.includes(searchVal) || phone.includes(searchVal) || agent.includes(searchVal) || day.includes(searchVal);
        });
    }

    const badge = document.getElementById("routes-manage-count-badge");
    if (badge) {
        badge.innerHTML = `Jami: <strong>${filtered.length} ta marshrut</strong>`;
    }

    if (filtered.length === 0) {
        tbody.innerHTML = `<tr><td colspan="9" style="text-align: center; color: var(--erp-text-muted); padding: 24px;">Marshrutlar topilmadi.</td></tr>`;
        return;
    }

    let rows = [];
    filtered.forEach((r, idx) => {
        const color = r.color || "#2563eb";
        const custs = r.customers || [];
        const orders = r.orders || [];
        const custCount = custs.length;
        const ordCount = orders.length;
        const totalAmount = r.total_orders_amount || orders.reduce((sum, o) => sum + (parseFloat(o.total_amount) || 0), 0);

        const custNames = custs.slice(0, 3).map(c => c.name).join(", ");
        const custTooltip = custCount > 3 ? `${custNames} va yana ${custCount - 3} ta do'kon` : custNames;

        const orderNumbers = orders.slice(0, 3).map(o => o.order_number).join(", ");
        const orderTooltip = ordCount > 3 ? `${orderNumbers}...` : orderNumbers;

        const driverName = r.driver_name || "Belgilanmagan";
        const driverPhone = r.driver_phone || "-";

        rows.push(`
            <tr>
                <td style="text-align: center; font-weight: 600; color: var(--erp-text-muted);">${idx + 1}</td>
                <td>
                    <div style="display: flex; align-items: center; gap: 8px;">
                        <span class="route-dot" style="background: ${color}; width: 12px; height: 12px; border-radius: 50%; display: inline-block; flex-shrink: 0;"></span>
                        <div>
                            <strong style="font-size: 13px; color: var(--erp-text-bright);">${escapeHtml(r.name)}</strong>
                            ${r.description ? `<div style="font-size: 11px; color: var(--erp-text-muted);">${escapeHtml(r.description)}</div>` : ''}
                        </div>
                    </div>
                </td>
                <td>
                    <div style="font-weight: 600; color: #10b981;">🚚 ${escapeHtml(driverName)}</div>
                    <div style="font-size: 11px; color: var(--erp-text-muted);">
                        📞 <a href="tel:${driverPhone}" style="color: inherit; text-decoration: none;">${escapeHtml(driverPhone)}</a>
                    </div>
                </td>
                <td>
                    <span class="badge-pill" style="background: rgba(37,99,235,0.15); color: #3b82f6; border: 1px solid rgba(37,99,235,0.3); font-weight: 600;">
                        📅 ${escapeHtml(r.visit_day || 'Har kuni')}
                    </span>
                </td>
                <td>
                    <div style="font-size: 12px; color: var(--erp-text-bright);">👤 ${escapeHtml(r.agent_name || '-')}</div>
                </td>
                <td>
                    <span style="font-weight: 700; color: var(--erp-text-bright);">${custCount} ta do'kon</span>
                    ${custCount > 0 ? `<div style="font-size: 10.5px; color: var(--erp-text-muted); max-width: 220px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" title="${escapeHtml(custTooltip)}">${escapeHtml(custTooltip)}</div>` : ''}
                </td>
                <td>
                    <span style="font-weight: 700; color: #0284c7;">${ordCount} ta hujjat</span>
                    ${ordCount > 0 ? `<div style="font-size: 10.5px; color: #2563eb; max-width: 200px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" title="${escapeHtml(orderTooltip)}">${escapeHtml(orderTooltip)}</div>` : ''}
                </td>
                <td style="font-weight: 700; color: #10b981;">
                    ${formatMoney(totalAmount)} UZS
                </td>
                <td>
                    ${(() => {
                        const st = r.status || "Jarayonda";
                        let badge = '';
                        if (st === "Yakunlandi" || st === "Yetkazildi") {
                            badge = `<span class="badge-pill" style="background: rgba(16,185,129,0.15); color: #10b981; border: 1px solid rgba(16,185,129,0.3); font-weight: 700;">✅ Yakunlandi</span>`;
                        } else if (st === "To'liq qaytarildi") {
                            badge = `<span class="badge-pill" style="background: rgba(239,68,68,0.15); color: #ef4444; border: 1px solid rgba(239,68,68,0.3); font-weight: 700;">❌ To'liq qaytarildi</span>`;
                        } else if (st === "Qisman qaytarildi") {
                            badge = `<span class="badge-pill" style="background: rgba(249,115,22,0.15); color: #f97316; border: 1px solid rgba(249,115,22,0.3); font-weight: 700;">⚠️ Qisman qaytarildi</span>`;
                        } else {
                            badge = `<span class="badge-pill" style="background: rgba(245,158,11,0.15); color: #f59e0b; border: 1px solid rgba(245,158,11,0.3); font-weight: 700;">⏳ Jarayonda</span>`;
                        }

                        const commentHtml = r.comment && r.comment.trim() ? `<div style="font-size: 11px; color: #ea580c; font-weight: 600; margin-top: 4px; max-width: 220px; line-height: 1.25; background: rgba(249,115,22,0.08); padding: 3px 6px; border-radius: 4px; border-left: 2px solid #f97316;" title="${escapeHtml(r.comment)}">💬 ${escapeHtml(r.comment)}</div>` : '';
                        const editBtn = `<button class="btn-secondary write-action" style="padding: 2px 6px; font-size: 10.5px; margin-top: 4px; display: inline-flex; align-items: center; gap: 3px; border-color: rgba(249,115,22,0.4); color: #f97316;" onclick="openRouteCommentModal(${r.id}, '${escapeHtml(r.name.replace(/'/g, "\\'"))}', '${escapeHtml((r.comment || '').replace(/'/g, "\\'"))}', '${escapeHtml(r.status || 'Jarayonda')}')">💬 Holat / Izoh</button>`;

                        return `<div>${badge}${commentHtml}<div>${editBtn}</div></div>`;
                    })()}
                </td>
                <td class="col-actions" style="text-align: center; white-space: nowrap;">
                    <div style="display: inline-flex; gap: 5px; align-items: center;">
                        <button class="btn-primary write-action" style="padding: 4px 10px; font-size: 11.5px; background: #2563eb; color: #fff; display: inline-flex; align-items: center; gap: 3px;" onclick="openNewRouteModal(${r.id})" title="Marshrutni tahrirlash">
                            ✏️ Tahrirlash
                        </button>
                        <button class="btn-secondary write-action" style="padding: 4px 9px; font-size: 11.5px; background: rgba(220,38,38,0.1); color: #ef4444; border-color: rgba(220,38,38,0.3); display: inline-flex; align-items: center; gap: 3px;" onclick="deleteRoute(${r.id})" title="Marshrutni o'chirish">
                            🗑️ O'chirish
                        </button>
                        <button class="btn-secondary" style="padding: 4px 8px; font-size: 11.5px; background: rgba(2,132,199,0.12); color: #0284c7; border-color: rgba(2,132,199,0.3); display: inline-flex; align-items: center; gap: 3px;" onclick="openRouteTelegramModal(${r.id})" title="Telegramga yuborish">
                            ✈️ Telegram
                        </button>
                        <button class="btn-secondary" style="padding: 4px 8px; font-size: 11.5px; background: rgba(16,185,129,0.12); color: #10b981; border-color: rgba(16,185,129,0.3); display: inline-flex; align-items: center; gap: 3px;" onclick="viewRouteOnMap(${r.id})" title="Xaritada ko'rish">
                            🗺️ Xarita
                        </button>
                    </div>
                </td>
            </tr>
        `);
    });

    tbody.innerHTML = rows.join("");
}

function filterRoutesManagementTable() {
    renderRoutesManagementTable();
}

function viewRouteOnMap(routeId) {
    switchView("routes");
    selectRouteFilter(routeId);
}

// ---------------- Yo'nalishlar Modallari va CRUD ----------------
let currentRouteAttachedStops = [];
let routeCustomersCache = [];
let routeOrdersCache = [];

async function openNewRouteModal(routeId = null, openMap = false) {
    const modal = document.getElementById("modal-route");
    const title = document.getElementById("modal-route-title");
    const editId = document.getElementById("route-edit-id");
    const nameIn = document.getElementById("route-input-name");
    const agentIn = document.getElementById("route-input-agent");
    const dayIn = document.getElementById("route-input-day");
    const colorIn = document.getElementById("route-input-color");
    const descIn = document.getElementById("route-input-desc");
    const driverNameIn = document.getElementById("route-input-driver-name");
    const driverPhoneIn = document.getElementById("route-input-driver-phone");
    const driverSel = document.getElementById("route-input-driver-select");
    const sendTgCheck = document.getElementById("route-input-send-telegram");

    // Xodimlar ro'yxatini to'ldirish
    if (agentIn) {
        if (usersListCache && usersListCache.length > 0) {
            agentIn.innerHTML = usersListCache.map(u => `
                <option value="${u.full_name}">${u.full_name} (${u.role})</option>
            `).join("");
        } else {
            agentIn.innerHTML = `
                <option value="Алимов Н.">Алимов Н. (Savdo agenti)</option>
                <option value="Собиров Э.">Собиров Э. (Haydovchi)</option>
                <option value="Иргашев А.">Иргашев А. (Boshqaruvchi)</option>
            `;
        }
    }

    // Haydovchilar ro'yxatini to'ldirish
    if (driverSel) {
        let opts = '<option value="">-- Haydovchini tanlang --</option>';
        if (usersListCache && usersListCache.length > 0) {
            opts += usersListCache.map(u => `
                <option value="${u.id}" data-name="${u.full_name}" data-phone="${u.phone || ''}">
                    ${u.full_name} (${u.role} - ${u.phone || 'Tel kiritilmagan'})
                </option>
            `).join("");
        } else {
            opts += `
                <option value="2" data-name="Собиров Элбек" data-phone="+998 90 123-45-67">Собиров Элбек (Haydovchi - +998 90 123-45-67)</option>
                <option value="1" data-name="Алимов Нодир С." data-phone="+998 93 456-78-90">Алимов Нодир С. (Savdo agenti - +998 93 456-78-90)</option>
                <option value="3" data-name="Иргашев Алишер Х." data-phone="+998 97 700-11-22">Иргашев Алишер Х. (Boshqaruvchi - +998 97 700-11-22)</option>
            `;
        }
        driverSel.innerHTML = opts;
    }

    let currentRoute = null;
    currentRouteAttachedStops = [];

    if (routeId) {
        currentRoute = currentRoutesData.find(x => x.id === routeId);
        if (!currentRoute) return;
        title.innerText = "🗺️ Yo'nalishni Tahrirlash";
        editId.value = currentRoute.id;
        nameIn.value = currentRoute.name;
        if (agentIn) agentIn.value = currentRoute.agent_name;
        dayIn.value = currentRoute.visit_day || "Dushanba";
        colorIn.value = currentRoute.color || "#2563eb";
        document.getElementById("route-color-hex").innerText = colorIn.value;
        descIn.value = currentRoute.description || "";
        if (driverNameIn) driverNameIn.value = currentRoute.driver_name || "Собиров Элбек";
        if (driverPhoneIn) driverPhoneIn.value = currentRoute.driver_phone || "+998 90 123-45-67";
        if (driverSel && currentRoute.driver_id) driverSel.value = currentRoute.driver_id;

        // Marshrutga biriktirilgan buyurtmalarni yuklash
        if (currentRoute.orders && currentRoute.orders.length > 0) {
            currentRouteAttachedStops = currentRoute.orders.map(o => ({
                order_id: o.id,
                order_number: o.order_number,
                customer_id: o.customer_id,
                customer_name: o.customer_name,
                customer_address: o.customer_address || o.shipping_address || '',
                receiver_name: o.final_receiver_name || o.receiver_name || '',
                receiver_phone: o.final_receiver_phone || o.receiver_phone || o.customer_phone || '',
                total_amount: o.total_amount || 0
            }));
        } else if (currentRoute.customers && currentRoute.customers.length > 0) {
            currentRouteAttachedStops = currentRoute.customers.map((c, idx) => ({
                order_id: null,
                order_number: `ORD-PM-${100 + idx + 1}`,
                customer_id: c.id,
                customer_name: c.name,
                customer_address: c.address || '',
                receiver_name: c.contact_person || '',
                receiver_phone: c.phone || '',
                total_amount: 0
            }));
        }
    } else {
        title.innerText = "🗺️ Yangi Yo'nalish Qo'shish";
        editId.value = "";
        nameIn.value = "";
        dayIn.value = "Dushanba";
        colorIn.value = "#2563eb";
        document.getElementById("route-color-hex").innerText = "#2563eb";
        descIn.value = "";
        if (driverNameIn) driverNameIn.value = "Собиров Элбек";
        if (driverPhoneIn) driverPhoneIn.value = "+998 90 123-45-67";
        if (driverSel) {
            const firstDriver = Array.from(driverSel.options).find(o => o.text.includes("Собиров") || (o.value && o.value !== ""));
            if (firstDriver) driverSel.value = firstDriver.value;
        }
    }

    if (sendTgCheck) sendTgCheck.checked = true;

    // Do'konlar va Buyurtma hujjatlarini yuklab selektorlarni to'ldirish
    await populateRouteOrderPickerSelectors(routeId);

    if (!routeId) {
        generateAndSetAutoRouteName(false);
    }

    renderRouteAttachedStops();

    colorIn.oninput = (e) => {
        document.getElementById("route-color-hex").innerText = e.target.value;
    };

    const delBtn = document.getElementById("btn-route-modal-delete");
    if (delBtn) {
        delBtn.style.display = routeId ? "inline-flex" : "none";
    }

    openModal("modal-route");

    if (openMap) {
        toggleRouteMapPicker(true);
    } else {
        const pickerBox = document.getElementById("route-map-picker-container");
        if (pickerBox) pickerBox.style.display = "none";
    }
}

async function populateRouteOrderPickerSelectors(routeId) {
    const custSel = document.getElementById("route-picker-customer");
    const orderSel = document.getElementById("route-picker-order");
    if (!custSel || !orderSel) return;

    custSel.innerHTML = '<option value="">-- Do\'konni tanlang --</option>';
    orderSel.innerHTML = '<option value="">-- Buyurtma xujjatini tanlang --</option>';

    try {
        // 1. Do'konlarni yuklaymiz
        const cRes = await fetch(`${API_BASE}/customers`, { headers: getAuthHeaders() });
        const cJson = await cRes.json();
        routeCustomersCache = (cJson && cJson.data) ? cJson.data : [];

        custSel.innerHTML = '<option value="">-- Do\'konni tanlang --</option>' +
            routeCustomersCache.map(c => `
                <option value="${c.id}" data-name="${c.name}" data-address="${c.address || ''}" data-contact="${c.contact_person || ''}" data-phone="${c.phone || ''}">
                    🏬 ${c.name} (${c.address || 'Toshkent'})
                </option>
            `).join("");

        // 2. Buyurtmalarni yuklaymiz
        const ordRes = await fetch(`${API_BASE}/orders?unassigned_or_route=${routeId || ''}`, { headers: getAuthHeaders() });
        const ordJson = await ordRes.json();
        routeOrdersCache = (ordJson && ordJson.data) ? ordJson.data : [];

        orderSel.innerHTML = '<option value="">-- Buyurtma xujjatini tanlang --</option>' +
            routeOrdersCache.map(o => `
                <option value="${o.id}" data-num="${o.order_number}" data-cust-id="${o.customer_id}" data-cust-name="${o.customer_name}" data-amount="${o.total_amount || 0}" data-receiver="${o.receiver_name || o.contact_person || ''}" data-phone="${o.receiver_phone || o.customer_phone || ''}">
                    📄 ${o.order_number} xujjat - ${o.customer_name} (${formatMoney(o.total_amount || 0)})
                </option>
            `).join("") +
            '<option value="custom">✏️ Boshqa xujjat raqami kiritish...</option>';

    } catch (e) {
        console.error("Selektorlarni to'ldirishda xatolik:", e);
    }
}

function onRoutePickerCustomerChange() {
    const custSel = document.getElementById("route-picker-customer");
    const orderSel = document.getElementById("route-picker-order");
    const recName = document.getElementById("route-picker-receiver-name");
    const recPhone = document.getElementById("route-picker-receiver-phone");
    const amountIn = document.getElementById("route-picker-order-amount");
    if (!custSel) return;

    const opt = custSel.options[custSel.selectedIndex];
    if (opt && opt.value) {
        const custId = parseInt(opt.value);
        const contact = opt.getAttribute("data-contact") || "";
        const phone = opt.getAttribute("data-phone") || "";
        if (recName) recName.value = contact;
        if (recPhone) recPhone.value = phone;

        // Agar ushbu do'konga tegishli buyurtma bo'lsa, avtomat tanlaymiz
        if (orderSel && routeOrdersCache) {
            const matchingOrder = routeOrdersCache.find(o => o.customer_id === custId);
            if (matchingOrder) {
                orderSel.value = matchingOrder.id;
                if (amountIn) amountIn.value = matchingOrder.total_amount || 0;
                if (matchingOrder.receiver_name && recName) recName.value = matchingOrder.receiver_name;
                if (matchingOrder.receiver_phone && recPhone) recPhone.value = matchingOrder.receiver_phone;
            }
        }
        generateAndSetAutoRouteName(false);
    }
}

function onRoutePickerOrderChange() {
    const orderSel = document.getElementById("route-picker-order");
    const custSel = document.getElementById("route-picker-customer");
    const customIn = document.getElementById("route-picker-custom-order");
    const recName = document.getElementById("route-picker-receiver-name");
    const recPhone = document.getElementById("route-picker-receiver-phone");
    const amountIn = document.getElementById("route-picker-order-amount");
    if (!orderSel) return;

    const val = orderSel.value;
    if (val === "custom") {
        if (customIn) {
            customIn.style.display = "block";
            customIn.focus();
        }
    } else {
        if (customIn) customIn.style.display = "none";
        if (val) {
            const opt = orderSel.options[orderSel.selectedIndex];
            const custId = opt.getAttribute("data-cust-id");
            const receiver = opt.getAttribute("data-receiver");
            const phone = opt.getAttribute("data-phone");
            const amount = opt.getAttribute("data-amount");

            if (custSel && custId) {
                custSel.value = custId;
            }
            if (recName && receiver) recName.value = receiver;
            if (recPhone && phone) recPhone.value = phone;
            if (amountIn && amount) amountIn.value = amount;
        }
    }
}

function addOrderStopToRoute() {
    const custSel = document.getElementById("route-picker-customer");
    const orderSel = document.getElementById("route-picker-order");
    const customIn = document.getElementById("route-picker-custom-order");
    const recNameIn = document.getElementById("route-picker-receiver-name");
    const recPhoneIn = document.getElementById("route-picker-receiver-phone");
    const amountIn = document.getElementById("route-picker-order-amount");

    const custId = custSel ? parseInt(custSel.value) : null;
    if (!custId) {
        alert("Iltimos, avval qabul qiluvchi do'konni tanlang!");
        if (custSel) custSel.focus();
        return;
    }

    const custOpt = custSel.options[custSel.selectedIndex];
    const customerName = custOpt.getAttribute("data-name") || "Do'kon";
    const customerAddress = custOpt.getAttribute("data-address") || "";

    let orderId = null;
    let orderNumber = "";
    const orderVal = orderSel ? orderSel.value : "";

    if (orderVal === "custom") {
        orderNumber = customIn ? customIn.value.trim() : "";
        if (!orderNumber) {
            alert("Buyurtma hujjati raqamini kiriting (masalan: ORD-PM-104)!");
            if (customIn) customIn.focus();
            return;
        }
    } else if (orderVal) {
        orderId = parseInt(orderVal);
        const ordOpt = orderSel.options[orderSel.selectedIndex];
        orderNumber = ordOpt.getAttribute("data-num") || `ORD-${orderId}`;
    } else {
        orderNumber = `ORD-PM-${100 + currentRouteAttachedStops.length + 1}`;
    }

    const receiverName = recNameIn ? recNameIn.value.trim() : (custOpt.getAttribute("data-contact") || "Do'kon vakili");
    const receiverPhone = recPhoneIn ? recPhoneIn.value.trim() : (custOpt.getAttribute("data-phone") || "-");
    const totalAmount = amountIn ? (parseFloat(amountIn.value) || 0) : 0;

    const exists = currentRouteAttachedStops.some(s => (orderId && s.order_id === orderId) || (s.order_number === orderNumber && s.customer_id === custId));
    if (exists) {
        alert(`Ushbu '${orderNumber}' xujjat yoki do'kon allaqachon marshrutga qo'shilgan!`);
        return;
    }

    currentRouteAttachedStops.push({
        order_id: orderId,
        order_number: orderNumber,
        customer_id: custId,
        customer_name: customerName,
        customer_address: customerAddress,
        receiver_name: receiverName,
        receiver_phone: receiverPhone,
        total_amount: totalAmount
    });

    renderRouteAttachedStops();
    generateAndSetAutoRouteName(false);

    if (customIn) {
        customIn.value = "";
        customIn.style.display = "none";
    }
    if (orderSel) orderSel.value = "";
    if (amountIn) amountIn.value = "0";
}

function removeOrderStopFromRoute(idx) {
    currentRouteAttachedStops.splice(idx, 1);
    renderRouteAttachedStops();
    generateAndSetAutoRouteName(false);
}

function renderRouteAttachedStops() {
    const container = document.getElementById("route-attached-stops-container");
    const countEl = document.getElementById("route-orders-selected-count");
    const sumEl = document.getElementById("route-orders-selected-sum");
    if (!container) return;

    if (currentRouteAttachedStops.length === 0) {
        container.innerHTML = '<div style="padding: 14px; text-align: center; color: var(--erp-text-muted); font-size: 11.5px;">Hozircha marshrutga buyurtma hujjatlari biriktirilmagan.<br>Yuqoridagi formadan <b>Qabul qiluvchi do\'kon</b> va <b>Order Document</b> tanlab, "➕ Biriktirish" tugmasini bosing.</div>';
        if (countEl) countEl.innerText = "0";
        if (sumEl) sumEl.innerText = "0 UZS";
        return;
    }

    let totalSum = 0;
    container.innerHTML = currentRouteAttachedStops.map((s, idx) => {
        totalSum += (s.total_amount || 0);
        return `
            <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 7px 10px; margin-bottom: 5px; border-radius: 5px; background: var(--erp-bg-card); border: 1px solid var(--erp-border-subtle);">
                <div style="display: flex; align-items: center; gap: 8px;">
                    <span style="background: #2563eb; color: #fff; border-radius: 50%; width: 20px; height: 20px; display: inline-flex; align-items: center; justify-content: center; font-size: 11px; font-weight: bold;">
                        ${idx + 1}
                    </span>
                    <div style="font-size: 11.5px; line-height: 1.4;">
                        <div>
                            <strong style="color: #2563eb; font-weight: 700;">📄 ${s.order_number} xujjat</strong> — 
                            <strong style="color: var(--erp-text-bright);">${s.customer_name}</strong>
                        </div>
                        <div style="font-size: 11px; color: var(--erp-text-muted); display: flex; flex-wrap: wrap; gap: 12px; margin-top: 2px;">
                            <span>📍 ${s.customer_address || 'Manzil ko\'rsatilmagan'}</span>
                            <span>👤 Qabul: <b style="color: var(--erp-text-bright);">${s.receiver_name || 'Do\'kon vakili'}</b></span>
                            <span>📞 Tel: <b style="color: var(--erp-text-bright);">${s.receiver_phone || '-'}</b></span>
                        </div>
                    </div>
                </div>
                <div style="display: flex; align-items: center; gap: 10px; white-space: nowrap;">
                    <span style="color: #16a34a; font-weight: 700; font-size: 12px;">${formatMoney(s.total_amount || 0)}</span>
                    <button type="button" class="btn-secondary" style="padding: 2px 7px; font-size: 11px; color: #ef4444; border-color: rgba(239, 68, 68, 0.35);" title="O'chirish" onclick="removeOrderStopFromRoute(${idx})">🗑️</button>
                </div>
            </div>
        `;
    }).join("");

    if (countEl) countEl.innerText = currentRouteAttachedStops.length;
    if (sumEl) sumEl.innerText = formatMoney(totalSum);
}

function onDriverSelectChange() {
    const sel = document.getElementById("route-input-driver-select");
    if (!sel) return;
    const opt = sel.options[sel.selectedIndex];
    if (opt && opt.value) {
        const name = opt.getAttribute("data-name") || "";
        const phone = opt.getAttribute("data-phone") || "";
        const nameIn = document.getElementById("route-input-driver-name");
        const phoneIn = document.getElementById("route-input-driver-phone");
        if (nameIn && name) nameIn.value = name;
        if (phoneIn && phone) phoneIn.value = phone;
    }
    generateAndSetAutoRouteName(false);
}

let routePickerMap = null;
let routePickerPlacemark = null;

function toggleRouteMapPicker(forceOpen = false) {
    const box = document.getElementById("route-map-picker-container");
    if (!box) return;
    const isVisible = box.style.display !== "none";
    if (forceOpen || !isVisible) {
        box.style.display = "block";
        setTimeout(() => {
            initRoutePickerMap();
        }, 150);
    } else {
        box.style.display = "none";
    }
}

function initRoutePickerMap(lat = 41.311081, lon = 69.240562) {
    if (typeof ymaps === "undefined") return;

    ymaps.ready(() => {
        const el = document.getElementById("route-picker-yandex-map");
        if (!el) return;

        if (!routePickerMap) {
            routePickerMap = new ymaps.Map("route-picker-yandex-map", {
                center: [lat, lon],
                zoom: 12,
                controls: ["zoomControl", "searchControl"]
            });

            routePickerPlacemark = new ymaps.Placemark([lat, lon], {
                hintContent: "Yo'nalish hududi / markazi"
            }, {
                draggable: true,
                preset: "islands#blueDotIconWithCaption",
                iconCaption: "Yo'nalish markazi"
            });

            routePickerPlacemark.events.add("dragend", () => {
                const coords = routePickerPlacemark.geometry.getCoordinates();
                reverseGeocodeRoute(coords);
            });

            routePickerMap.events.add("click", (e) => {
                const coords = e.get("coords");
                routePickerPlacemark.geometry.setCoordinates(coords);
                reverseGeocodeRoute(coords);
            });

            routePickerMap.geoObjects.add(routePickerPlacemark);
        } else {
            routePickerMap.container.fitToViewport();
            routePickerMap.setCenter([lat, lon], 12);
            if (routePickerPlacemark) {
                routePickerPlacemark.geometry.setCoordinates([lat, lon]);
            }
        }
    });
}

function reverseGeocodeRoute(coords) {
    if (typeof ymaps === "undefined" || !ymaps.geocode) return;
    ymaps.geocode(coords).then((res) => {
        const firstGeoObject = res.geoObjects.get(0);
        if (firstGeoObject) {
            const address = firstGeoObject.getAddressLine();
            const descIn = document.getElementById("route-input-desc");
            const nameIn = document.getElementById("route-input-name");
            if (descIn && !descIn.value) {
                descIn.value = address;
            }
            if (nameIn && (!nameIn.value || nameIn.value.trim() === "")) {
                const locality = (firstGeoObject.getLocalities && firstGeoObject.getLocalities()[0]) || 
                                 (firstGeoObject.getAdministrativeAreas && firstGeoObject.getAdministrativeAreas()[0]) || 
                                 "Yangi";
                nameIn.value = `${locality} savdo yo'nalishi`;
            }
        }
    }).catch(err => console.warn("Geocode error:", err));
}

function searchRouteLocation() {
    const q = (document.getElementById("route-search-address")?.value || "").trim();
    if (!q) {
        alert("Qidirilayotgan manzil yoki hududni kiriting!");
        return;
    }
    if (typeof ymaps === "undefined" || !ymaps.geocode) return;

    ymaps.geocode(q).then((res) => {
        const firstGeoObject = res.geoObjects.get(0);
        if (firstGeoObject) {
            const coords = firstGeoObject.geometry.getCoordinates();
            if (routePickerMap && routePickerPlacemark) {
                routePickerMap.setCenter(coords, 14);
                routePickerPlacemark.geometry.setCoordinates(coords);
            }
            const address = firstGeoObject.getAddressLine();
            const descIn = document.getElementById("route-input-desc");
            const nameIn = document.getElementById("route-input-name");
            if (descIn) descIn.value = address;
            if (nameIn && (!nameIn.value || nameIn.value.trim() === "")) {
                nameIn.value = `${q} yo'nalishi`;
            }
        } else {
            alert("Ko'rsatilgan manzil xaritadan topilmadi!");
        }
    }).catch(err => alert("Qidiruvda xatolik: " + err.message));
}

async function submitRouteForm() {
    const editId = document.getElementById("route-edit-id").value;
    const name = document.getElementById("route-input-name").value.trim();
    const agent_name = document.getElementById("route-input-agent").value.trim();
    const visit_day = document.getElementById("route-input-day").value.trim();
    const color = document.getElementById("route-input-color").value;
    const description = document.getElementById("route-input-desc").value.trim();
    const driver_name = document.getElementById("route-input-driver-name")?.value.trim() || "";
    const driver_phone = document.getElementById("route-input-driver-phone")?.value.trim() || "";
    const driver_id_val = document.getElementById("route-input-driver-select")?.value;
    const driver_id = driver_id_val ? parseInt(driver_id_val) : null;
    const send_telegram = document.getElementById("route-input-send-telegram")?.checked || false;

    if (!name) {
        alert("Yo'nalish nomini kiriting!");
        return;
    }

    // Biriktirilgan buyurtma hujjatlari va do'konlar
    const order_ids = currentRouteAttachedStops
        .map(s => s.order_id)
        .filter(id => id !== null && id !== undefined);

    const order_items = currentRouteAttachedStops;

    const payload = {
        name,
        agent_name,
        visit_day,
        color,
        description,
        driver_id,
        driver_name,
        driver_phone,
        order_ids,
        order_items,
        send_telegram
    };

    const url = editId ? `${API_BASE}/routes/${editId}` : `${API_BASE}/routes`;
    const method = editId ? "PUT" : "POST";

    try {
        const res = await fetch(url, {
            method,
            headers: getAuthHeaders(),
            body: JSON.stringify(payload)
        });
        const json = await res.json();
        if (json.status === "success") {
            let msg = json.message || "Yo'nalish muvaffaqiyatli saqlandi!";
            const tg = json.telegram || (json.data && json.data.telegram);
            if (tg) {
                if (tg.success) {
                    msg += "\n\n✈️ Telegram (@Promeat_roadmapbot) ga marshrut muvaffaqiyatli jo'natildi!";
                } else if (tg.error || tg.message) {
                    msg += `\n\n⚠️ Telegram xabarnomasi: ${tg.error || tg.message}`;
                }
            }
            alert(msg);
            closeModal("modal-route");
            loadRoutes();
        } else {
            alert("Xatolik: " + json.message);
        }
    } catch (e) {
        alert("Server bilan bog'lanishda xatolik: " + e.message);
    }
}

// ---------------- Telegram Bot Integratsiyasi Funksiyalari ----------------
async function openTelegramSettingsModal() {
    try {
        const res = await fetch(`${API_BASE}/telegram/settings`, { headers: getAuthHeaders() });
        const json = await res.json();
        if (json.status === "success" && json.data) {
            if (document.getElementById("tg-input-token")) {
                document.getElementById("tg-input-token").value = json.data.telegram_bot_token || "";
            }
            if (document.getElementById("tg-input-chat-id")) {
                document.getElementById("tg-input-chat-id").value = json.data.telegram_chat_id || "";
            }
        }
        const resBox = document.getElementById("tg-test-result-box");
        if (resBox) resBox.style.display = "none";
        openModal("modal-telegram-settings");
    } catch (e) {
        alert("Telegram sozlamalarini yuklashda xatolik: " + e.message);
    }
}

async function submitTelegramSettings() {
    const token = document.getElementById("tg-input-token")?.value.trim();
    const chat_id = document.getElementById("tg-input-chat-id")?.value.trim();
    if (!token) {
        alert("Telegram Bot Token kiritilishi shart!");
        return;
    }
    try {
        const res = await fetch(`${API_BASE}/telegram/settings`, {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({
                telegram_bot_token: token,
                telegram_chat_id: chat_id,
                telegram_enabled: "1"
            })
        });
        const json = await res.json();
        if (json.status === "success") {
            alert("Telegram bot sozlamalari muvaffaqiyatli saqlandi!");
            closeModal("modal-telegram-settings");
        } else {
            alert("Xatolik: " + json.message);
        }
    } catch (e) {
        alert("Saqlashda xatolik: " + e.message);
    }
}

async function autoDetectTelegramChat() {
    const resBox = document.getElementById("tg-test-result-box");
    if (resBox) {
        resBox.style.display = "block";
        resBox.style.background = "rgba(2,132,199,0.1)";
        resBox.style.color = "#0284c7";
        resBox.innerText = "Telegramdan eng so'nggi xabarlar qidirilmoqda...";
    }
    try {
        const res = await fetch(`${API_BASE}/telegram/auto-detect`, {
            method: "POST",
            headers: getAuthHeaders()
        });
        const json = await res.json();
        if (json.status === "success" && json.data && json.data.chat_id) {
            document.getElementById("tg-input-chat-id").value = json.data.chat_id;
            if (resBox) {
                resBox.style.background = "rgba(16,185,129,0.15)";
                resBox.style.color = "#10b981";
                resBox.innerHTML = `✓ Chat muvaffaqiyatli aniqlandi!<br><strong>Chat ID:</strong> ${json.data.chat_id}<br><strong>Foydalanuvchi/Guruh:</strong> ${json.data.first_name || ''} (@${json.data.username || ''})`;
            }
        } else {
            if (resBox) {
                resBox.style.background = "rgba(239,68,68,0.15)";
                resBox.style.color = "#ef4444";
                resBox.innerHTML = `⚠️ Chat topilmadi.<br>Iltimos, Telegramda <a href="https://t.me/Promeat_roadmapbot" target="_blank" style="color: #0284c7; font-weight: bold;">@Promeat_roadmapbot</a> ga kirib <b>/start</b> buyrug'ini yuboring va keyin ushbu tugmani qayta bosing!`;
            }
        }
    } catch (e) {
        if (resBox) {
            resBox.style.display = "block";
            resBox.style.background = "rgba(239,68,68,0.15)";
            resBox.style.color = "#ef4444";
            resBox.innerText = "Xatolik: " + e.message;
        }
    }
}

async function testTelegramConnection() {
    const token = document.getElementById("tg-input-token")?.value.trim();
    const chat_id = document.getElementById("tg-input-chat-id")?.value.trim();
    const resBox = document.getElementById("tg-test-result-box");

    if (!token) {
        alert("Bot tokenni kiriting!");
        return;
    }
    if (!chat_id) {
        alert("Test xabari yuborish uchun Chat ID kiritilishi yoki avtomat aniqlanishi lozim!");
        return;
    }

    if (resBox) {
        resBox.style.display = "block";
        resBox.style.background = "rgba(2,132,199,0.1)";
        resBox.style.color = "#0284c7";
        resBox.innerText = "Telegramga test signali yuborilmoqda...";
    }

    try {
        const res = await fetch(`${API_BASE}/telegram/test`, {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({ bot_token: token, chat_id: chat_id })
        });
        const json = await res.json();
        if (json.status === "success" && json.data && json.data.success) {
            if (resBox) {
                resBox.style.background = "rgba(16,185,129,0.15)";
                resBox.style.color = "#10b981";
                resBox.innerHTML = `✓ Telegram aloqasi muvaffaqiyatli o'rnatildi!<br>Bot (@${json.data.bot_username || 'Promeat_roadmapbot'}) xabarni qabul qildi.`;
            }
        } else {
            if (resBox) {
                resBox.style.background = "rgba(239,68,68,0.15)";
                resBox.style.color = "#ef4444";
                resBox.innerHTML = `⚠️ Xatolik: ${json.message || (json.data && json.data.error) || 'Xabar yuborilmadi'}`;
            }
        }
    } catch (e) {
        if (resBox) {
            resBox.style.display = "block";
            resBox.style.background = "rgba(239,68,68,0.15)";
            resBox.style.color = "#ef4444";
            resBox.innerText = "Aloqa xatosi: " + e.message;
        }
    }
}

function openRouteTelegramModal(routeId = null) {
    const sel = document.getElementById("dispatch-route-select");
    const statusBox = document.getElementById("dispatch-status-alert");
    if (statusBox) statusBox.style.display = "none";

    if (sel) {
        sel.innerHTML = currentRoutesData.map(r => `
            <option value="${r.id}" ${routeId && r.id === routeId ? 'selected' : ''}>
                ${r.name} (${r.visit_day} - ${r.driver_name || r.agent_name}) [${(r.orders || []).length} ta buyurtma]
            </option>
        `).join("");
        if (routeId) {
            sel.value = routeId;
        } else if (currentRoutesData.length > 0) {
            sel.value = currentRoutesData[0].id;
        }
    }

    onDispatchRouteChange();
    openModal("modal-telegram-dispatch");
}

function onDispatchRouteChange() {
    const sel = document.getElementById("dispatch-route-select");
    const previewEl = document.getElementById("dispatch-message-preview");
    if (!sel || !previewEl) return;

    const rId = parseInt(sel.value);
    const r = currentRoutesData.find(x => x.id === rId);
    if (!r) {
        previewEl.innerText = "Yo'nalish tanlanmagan";
        return;
    }

    let text = `🚚 PROMEAT ERP — MARSHRUT REYSI\n`;
    text += `━━━━━━━━━━━━━━━━━━━━━\n`;
    text += `🗺 Marshrut: ${r.name}\n`;
    text += `📅 Kun: ${r.visit_day}\n`;
    text += `👤 Yetkazib beruvchi: ${r.driver_name || 'Собиров Элбек'}\n`;
    text += `📞 Telefon: ${r.driver_phone || '+998 90 123-45-67'}\n`;
    text += `📋 Savdo agenti: ${r.agent_name || '-'}\n`;
    text += `━━━━━━━━━━━━━━━━━━━━━\n`;
    text += `📦 BIRIKTIRILGAN BUYURTMALAR RO'YHATI:\n\n`;

    const orders = r.orders || [];
    if (orders.length === 0) {
        (r.customers || []).forEach((c, idx) => {
            text += `${idx + 1}. 📍 ${c.name}\n`;
            text += `   👤 Qabul qiluvchi: ${c.contact_person || 'Do\'kon vakili'}\n`;
            text += `   📞 Tel: ${c.phone || '-'}\n`;
            text += `   🏢 Manzil: ${c.address || '-'}\n\n`;
        });
    } else {
        orders.forEach((o, idx) => {
            const receiver = o.final_receiver_name || o.receiver_name || 'Do\'kon vakili';
            const rPhone = o.final_receiver_phone || o.receiver_phone || o.customer_phone || '-';
            text += `${idx + 1}. 📄 ${o.order_number} xujjat - ${o.customer_name}\n`;
            text += `   👤 Qabul qiluvchi: ${receiver}\n`;
            text += `   📞 Tel: ${rPhone}\n`;
            text += `   🏢 Manzil: ${o.customer_address || o.shipping_address || '-'}\n`;
            text += `   💰 Summa: ${formatMoney(o.total_amount || 0)}\n\n`;
        });
    }

    previewEl.innerText = text;
}

async function submitTelegramDispatch() {
    const sel = document.getElementById("dispatch-route-select");
    const chatIdIn = document.getElementById("dispatch-chat-id");
    const statusBox = document.getElementById("dispatch-status-alert");

    const rId = sel ? parseInt(sel.value) : null;
    if (!rId) {
        alert("Marshrutni tanlang!");
        return;
    }

    if (statusBox) {
        statusBox.style.display = "block";
        statusBox.style.background = "rgba(2,132,199,0.1)";
        statusBox.style.color = "#0284c7";
        statusBox.innerText = "Telegramga yuborilmoqda...";
    }

    try {
        const payload = {};
        if (chatIdIn && chatIdIn.value.trim()) {
            payload.chat_id = chatIdIn.value.trim();
        }

        const res = await fetch(`${API_BASE}/routes/${rId}/send-telegram`, {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify(payload)
        });
        const json = await res.json();
        if (json.status === "success" && json.data && json.data.success) {
            if (statusBox) {
                statusBox.style.background = "rgba(16,185,129,0.15)";
                statusBox.style.color = "#10b981";
                statusBox.innerHTML = `✓ Marshrut muvaffaqiyatli jo'natildi!<br>Telegram Bot: @Promeat_roadmapbot`;
            }
            setTimeout(() => {
                closeModal("modal-telegram-dispatch");
            }, 1200);
        } else {
            if (statusBox) {
                statusBox.style.background = "rgba(239,68,68,0.15)";
                statusBox.style.color = "#ef4444";
                statusBox.innerHTML = `⚠️ Xatolik: ${json.message || (json.data && json.data.error) || 'Yuborib bo\'lmadi'}`;
            }
        }
    } catch (e) {
        if (statusBox) {
            statusBox.style.background = "rgba(239,68,68,0.15)";
            statusBox.style.color = "#ef4444";
            statusBox.innerText = "Yuborishda xatolik: " + e.message;
        }
    }
}

async function deleteRoute(routeId, routeName = null) {
    if (!routeName && currentRoutesData) {
        const found = currentRoutesData.find(x => String(x.id) === String(routeId));
        if (found) routeName = found.name;
    }
    const displayName = routeName || `№${routeId}`;
    if (!confirm(`Haqiqatdan ham '${displayName}' yo'nalishini o'chirmoqchimisiz?`)) return;

    try {
        const res = await fetch(`${API_BASE}/routes/${routeId}`, {
            method: "DELETE",
            headers: getAuthHeaders()
        });
        const json = await res.json();
        if (res.ok && json.status === "success") {
            alert(json.message || "Yo'nalish muvaffaqiyatli o'chirildi!");
            if (String(activeRouteFilterId) === String(routeId)) {
                activeRouteFilterId = 'all';
            }
            await loadRoutes();
        } else {
            alert("Xatolik: " + (json.message || "Yo'nalishni o'chirib bo'lmadi"));
        }
    } catch (e) {
        alert("Server bilan bog'lanishda xatolik: " + e.message);
    }
}

function deleteRouteFromModal() {
    const editId = document.getElementById("route-edit-id")?.value;
    const name = document.getElementById("route-input-name")?.value;
    if (editId) {
        closeModal("modal-route");
        deleteRoute(editId, name);
    }
}

// ---------------- Do'kon (Savdo Nuqtasi) va Xaritadan Tanlash ----------------
function openNewCustomerLocationModal(customerId = null) {
    populateRouteSelectOptions();
    const editId = document.getElementById("customer-edit-id");
    const nameIn = document.getElementById("cust-input-name");
    const routeIn = document.getElementById("cust-input-route");
    const phoneIn = document.getElementById("cust-input-phone");
    const orderIn = document.getElementById("cust-input-order");
    const addrIn = document.getElementById("cust-input-address");
    const latIn = document.getElementById("cust-input-lat");
    const lonIn = document.getElementById("cust-input-lon");
    const debtIn = document.getElementById("cust-input-debt");
    const innIn = document.getElementById("cust-input-inn");
    const title = document.getElementById("modal-customer-title");

    let initialLat = 41.311081;
    let initialLon = 69.240562;

    if (customerId) {
        let found = null;
        for (let r of currentRoutesData) {
            const c = (r.customers || []).find(x => x.id === customerId);
            if (c) {
                found = c;
                break;
            }
        }
        if (!found) return;

        title.innerText = "📍 Do'kon ma'lumotlari va lokatsiyasini tahrirlash";
        editId.value = found.id;
        nameIn.value = found.name;
        if (routeIn && found.route_id) routeIn.value = found.route_id;
        phoneIn.value = found.phone || "";
        orderIn.value = found.visit_order || 1;
        addrIn.value = found.address || "";
        latIn.value = found.latitude || 41.311081;
        lonIn.value = found.longitude || 69.240562;
        debtIn.value = found.debt_balance || 0;
        innIn.value = found.inn || "";

        initialLat = parseFloat(found.latitude) || 41.311081;
        initialLon = parseFloat(found.longitude) || 69.240562;
    } else {
        title.innerText = "📍 Yangi Do'kon Qo'shish va Xaritadan Tanlash";
        editId.value = "";
        nameIn.value = "";
        if (routeIn && activeRouteFilterId !== 'all') {
            routeIn.value = activeRouteFilterId;
        }
        phoneIn.value = "";
        orderIn.value = 1;
        addrIn.value = "";
        latIn.value = "41.311081";
        lonIn.value = "69.240562";
        debtIn.value = "0";
        innIn.value = "";
    }

    openModal("modal-customer-location");
    setTimeout(() => {
        initPickerMap(initialLat, initialLon);
    }, 250);
}

function initPickerMap(lat, lon) {
    if (typeof ymaps === "undefined") return;

    ymaps.ready(() => {
        const pickerBox = document.getElementById("picker-yandex-map");
        if (!pickerBox) return;

        if (!pickerMap) {
            pickerMap = new ymaps.Map("picker-yandex-map", {
                center: [lat, lon],
                zoom: 14,
                controls: ["zoomControl", "searchControl"]
            });

            pickerPlacemark = new ymaps.Placemark([lat, lon], {
                hintContent: "Do'kon lokatsiyasi (Xaritani bosing yoki suring)"
            }, {
                draggable: true,
                preset: "islands#redDotIconWithCaption",
                iconCaption: "Do'kon lokatsiyasi"
            });

            pickerPlacemark.events.add("dragend", () => {
                const coords = pickerPlacemark.geometry.getCoordinates();
                document.getElementById("cust-input-lat").value = coords[0].toFixed(6);
                document.getElementById("cust-input-lon").value = coords[1].toFixed(6);
            });

            pickerMap.events.add("click", (e) => {
                const coords = e.get("coords");
                pickerPlacemark.geometry.setCoordinates(coords);
                document.getElementById("cust-input-lat").value = coords[0].toFixed(6);
                document.getElementById("cust-input-lon").value = coords[1].toFixed(6);
            });

            pickerMap.geoObjects.add(pickerPlacemark);
        } else {
            pickerMap.container.fitToViewport();
            pickerMap.setCenter([lat, lon], 14);
            if (pickerPlacemark) {
                pickerPlacemark.geometry.setCoordinates([lat, lon]);
            }
        }
    });
}

function updatePickerPinFromInputs() {
    const lat = parseFloat(document.getElementById("cust-input-lat").value);
    const lon = parseFloat(document.getElementById("cust-input-lon").value);
    if (!isNaN(lat) && !isNaN(lon) && pickerMap && pickerPlacemark) {
        pickerPlacemark.geometry.setCoordinates([lat, lon]);
        pickerMap.setCenter([lat, lon]);
    }
}

function geolocateCurrentPosition() {
    if ("geolocation" in navigator) {
        navigator.geolocation.getCurrentPosition((pos) => {
            const lat = pos.coords.latitude;
            const lon = pos.coords.longitude;
            document.getElementById("cust-input-lat").value = lat.toFixed(6);
            document.getElementById("cust-input-lon").value = lon.toFixed(6);
            if (pickerMap && pickerPlacemark) {
                pickerPlacemark.geometry.setCoordinates([lat, lon]);
                pickerMap.setCenter([lat, lon], 15);
            }
            alert(`📍 Joylashuvingiz aniqlandi: ${lat.toFixed(5)}, ${lon.toFixed(5)}`);
        }, (err) => {
            alert("Joylashuvni aniqlab bo'lmadi: " + err.message);
        });
    } else {
        alert("Brauzeringiz geolokatsiyani qo'llab-quvvatlamaydi.");
    }
}

let openedCustomerFromOrder = false;

function openNewCustomerFromOrderModal() {
    openedCustomerFromOrder = true;
    openNewCustomerLocationModal(null);
}

function openNewSupplierModal() {
    const name = document.getElementById("new-sup-name");
    const phone = document.getElementById("new-sup-phone");
    const inn = document.getElementById("new-sup-inn");
    const contact = document.getElementById("new-sup-contact");
    const debt = document.getElementById("new-sup-debt");
    if (name) name.value = "";
    if (phone) phone.value = "";
    if (inn) inn.value = "";
    if (contact) contact.value = "";
    if (debt) debt.value = "0";
    openModal("modal-supplier");
}

async function submitCustomerLocationForm() {
    const editId = document.getElementById("customer-edit-id").value;
    const name = document.getElementById("cust-input-name").value.trim();
    const route_id = parseInt(document.getElementById("cust-input-route").value) || null;
    const phone = document.getElementById("cust-input-phone").value.trim();
    const visit_order = parseInt(document.getElementById("cust-input-order").value) || 1;
    const address = document.getElementById("cust-input-address").value.trim();
    const latitude = parseFloat(document.getElementById("cust-input-lat").value) || 41.311081;
    const longitude = parseFloat(document.getElementById("cust-input-lon").value) || 69.240562;
    const debt_balance = parseFloat(document.getElementById("cust-input-debt").value) || 0;
    const inn = document.getElementById("cust-input-inn").value.trim();

    if (!name) {
        alert("Buyurtmachi / Do'kon nomini kiriting!");
        return;
    }

    const payload = {
        name,
        route_id,
        phone,
        visit_order,
        address,
        latitude,
        longitude,
        debt_balance,
        inn
    };

    const url = editId ? `${API_BASE}/customers/${editId}` : `${API_BASE}/customers`;
    const method = editId ? "PUT" : "POST";

    try {
        const res = await fetch(url, {
            method,
            headers: getAuthHeaders(),
            body: JSON.stringify(payload)
        });
        const json = await res.json();
        if (json.status === "success") {
            alert(json.message);
            closeModal("modal-customer-location");

            // Ma'lumotlarni qayta yuklash
            await loadAllPrerequisites();
            if (activeView === "customers") {
                loadCustomersView();
            } else if (activeView === "routes") {
                loadRoutes();
            }

            // Agar yangi buyurtma olish oynasidan chaqirilgan bo'lsa
            if (openedCustomerFromOrder) {
                const newId = json.customer_id;
                try {
                    const custRes = await fetch(`${API_BASE}/customers`);
                    const custJson = await custRes.json();
                    if (custJson.data) {
                        allCustomersCache = custJson.data;
                        const ordSelect = document.getElementById("ord-customer-select");
                        if (ordSelect) {
                            ordSelect.innerHTML = custJson.data.map(c => `
                                <option value="${c.id}">${c.name} (${c.phone || c.address || 'Do\'kon'})</option>
                            `).join("");
                            if (newId) ordSelect.value = newId;
                        }
                    }
                } catch(e) {}
                openedCustomerFromOrder = false;
            }
        } else {
            alert("Xatolik: " + json.message);
        }
    } catch (e) {
        alert("Server bilan bog'lanishda xatolik: " + e.message);
    }
}

async function deleteCustomer(customerId, name) {
    if (!confirm(`Haqiqatdan ham '${name}' buyurtmachisini tizimdan o'chirmoqchimisiz?`)) return;

    try {
        const res = await fetch(`${API_BASE}/customers/${customerId}`, {
            method: "DELETE",
            headers: getAuthHeaders()
        });
        const json = await res.json();
        if (json.status === "success") {
            alert(json.message);
            if (activeView === "customers") {
                loadCustomersView();
            } else {
                loadRoutes();
            }
        } else {
            alert("Xatolik: " + json.message);
        }
    } catch (e) {
        alert("Server bilan bog'lanishda xatolik: " + e.message);
    }
}

// ---------------- 5.2 Buyurtmachilar Ro'yxati Ko'rinishi (Customers View) ----------------
let allCustomersCache = [];

async function loadCustomersView() {
    try {
        const [custRes, routeRes] = await Promise.all([
            fetch(`${API_BASE}/customers`).then(r => r.json()),
            fetch(`${API_BASE}/routes`).then(r => r.json())
        ]);
        allCustomersCache = custRes.data || [];
        const routes = routeRes.data || [];
        currentRoutesData = routes;

        // Yo'nalishlar filtrini to'ldirish
        const routeFilter = document.getElementById("customers-route-filter");
        if (routeFilter) {
            routeFilter.innerHTML = `<option value="all">🌐 Barcha yo'nalishlar</option>` + routes.map(r => `
                <option value="${r.id}">${r.name} (${r.visit_day})</option>
            `).join("");
        }

        // Statistika hisoblash
        const totalCount = allCustomersCache.length;
        let totalDebt = 0;
        let debtorCount = 0;
        allCustomersCache.forEach(c => {
            const d = c.debt_balance || 0;
            totalDebt += d;
            if (d > 0) debtorCount++;
        });

        const totalEl = document.getElementById("cust-stat-total-count");
        const debtEl = document.getElementById("cust-stat-total-debt");
        const debtorEl = document.getElementById("cust-stat-debtor-count");

        if (totalEl) totalEl.innerText = `${totalCount} ta`;
        if (debtEl) {
            debtEl.innerText = formatMoney(totalDebt);
            debtEl.style.color = totalDebt > 0 ? "#dc2626" : "#16a34a";
        }
        if (debtorEl) debtorEl.innerText = `${debtorCount} ta`;

        filterCustomersTable();
    } catch (e) {
        console.error("Buyurtmachilarni yuklashda xatolik:", e);
    }
}

function filterCustomersTable() {
    const q = (document.getElementById("customers-search-input")?.value || "").toLowerCase().trim();
    const routeId = document.getElementById("customers-route-filter")?.value || "all";
    const debtFilter = document.getElementById("customers-debt-filter")?.value || "all";
    const tbody = document.getElementById("customers-table-body");
    if (!tbody) return;

    let filtered = allCustomersCache.filter(c => {
        const matchQ = !q || 
            (c.name || "").toLowerCase().includes(q) ||
            (c.phone || "").toLowerCase().includes(q) ||
            (c.inn || "").toLowerCase().includes(q) ||
            (c.address || "").toLowerCase().includes(q);

        const matchRoute = routeId === "all" || String(c.route_id) === String(routeId);

        let matchDebt = true;
        if (debtFilter === "debt") matchDebt = (c.debt_balance || 0) > 0;
        else if (debtFilter === "nodebt") matchDebt = (c.debt_balance || 0) <= 0;

        return matchQ && matchRoute && matchDebt;
    });

    if (filtered.length === 0) {
        tbody.innerHTML = `<tr><td colspan="9" style="text-align: center; color: #94a3b8; padding: 20px;">Mos keluvchi buyurtmachi topilmadi</td></tr>`;
        return;
    }

    tbody.innerHTML = filtered.map((c, idx) => {
        const route = currentRoutesData.find(r => r.id === c.route_id);
        const routeBadge = route 
            ? `<div style="display: flex; align-items: flex-start; gap: 5px; max-width: 175px;">
                 <span class="route-dot" style="background: ${route.color || '#2563eb'}; margin-top: 3px; flex-shrink: 0;"></span>
                 <div style="line-height: 1.2;">
                   <strong style="color: var(--erp-text-bright); font-size: 11.5px; white-space: nowrap;">${route.name}</strong>
                   <div style="font-size: 10px; color: var(--erp-text-dim); white-space: nowrap;">${route.visit_day}</div>
                 </div>
               </div>`
            : `<span style="color: #94a3b8; font-size: 11px;">Yo'nalishsiz</span>`;

        const debtClass = c.debt_balance > 0 ? 'style="color:#ef4444; font-weight:bold;"' : 'style="color:#10b981; font-weight:bold;"';
        const debtText = c.debt_balance > 0 ? formatMoney(c.debt_balance) : "Qarz yo'q";

        const gpsBtn = (c.latitude && c.longitude)
            ? `<button class="btn-secondary" style="padding: 2px 6px; font-size: 10.5px; display: inline-flex; align-items: center; gap: 3px; border-radius: 4px;" title="Xaritada ko'rish (${c.latitude}, ${c.longitude})" onclick="viewCustomerOnMap(${c.latitude}, ${c.longitude}, '${c.name.replace(/'/g, "\\'")}', ${c.id}, ${c.route_id || 'null'})">
                 <span>📍</span>
                 <span style="font-family: monospace; font-size: 10px;">${parseFloat(c.latitude).toFixed(4)}, ${parseFloat(c.longitude).toFixed(4)}</span>
               </button>`
            : `<span style="color: #94a3b8; font-size: 11px;">-</span>`;

        return `
            <tr>
                <td style="text-align: center; width: 35px;">${idx + 1}</td>
                <td style="max-width: 210px; white-space: normal; line-height: 1.25;"><strong style="color: var(--erp-text-bright); font-size: 12.5px;">${c.name}</strong></td>
                <td style="text-align: center;"><span style="font-family: monospace; font-size: 11px;">${c.inn || '-'}</span></td>
                <td><a href="tel:${c.phone}" style="color: var(--erp-accent-cyan); text-decoration: none; font-size: 11.5px; font-weight: 600;">${c.phone || '-'}</a></td>
                <td style="max-width: 170px; white-space: normal; font-size: 11.5px; line-height: 1.25; color: var(--erp-text-muted);">${c.address || '-'}</td>
                <td>${routeBadge}</td>
                <td style="text-align: center;">${gpsBtn}</td>
                <td class="num-col" ${debtClass} style="font-size: 12px;">${debtText}</td>
                <td class="col-actions" style="text-align: center; white-space: nowrap;">
                    <div style="display: inline-flex; align-items: center; gap: 4px;">
                        <button class="btn-primary write-action" style="padding: 3px 8px; font-size: 11px; font-weight: 600; display: inline-flex; align-items: center; gap: 3px;" title="Yangi buyurtma" onclick="openNewOrderForCustomer(${c.id})">
                            <span>📝</span> <span>Buyurtma</span>
                        </button>
                        <button class="btn-secondary write-action" style="padding: 3px 6px; font-size: 11px;" title="Tahrirlash" onclick="openNewCustomerLocationModal(${c.id})">✏️</button>
                        <button class="btn-secondary write-action" style="padding: 3px 6px; font-size: 11px; color:#ef4444; border-color: rgba(239, 68, 68, 0.4);" title="O'chirish" onclick="deleteCustomer(${c.id}, '${c.name.replace(/'/g, "\\'")}')">🗑️</button>
                    </div>
                </td>
            </tr>
        `;
    }).join("");
}

function viewCustomerOnMap(lat, lon, name, customerId, routeId) {
    if (routeId) {
        activeRouteFilterId = routeId;
    } else {
        activeRouteFilterId = 'all';
    }
    switchView("routes");
    setTimeout(() => {
        focusStoreOnMap(lat, lon, name, customerId);
    }, 300);
}

function openNewOrderForCustomer(customerId) {
    openNewOrderModal();
    setTimeout(() => {
        const sel = document.getElementById("ord-customer-select");
        if (sel) sel.value = customerId;
    }, 150);
}

// ---------------- 6. Realizatsiya va Hisobotlar ----------------
async function loadRealization() {
    try {
        const res = await fetch(`${API_BASE}/reports/realization`);
        const json = await res.json();
        const tbody = document.getElementById("realization-table-body");
        tbody.innerHTML = "";

        if (json.data && json.data.length > 0) {
            json.data.forEach((r, idx) => {
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td>${idx + 1}</td>
                    <td><strong>${r.product_name}</strong></td>
                    <td>${r.category}</td>
                    <td class="num-col"><strong>${r.sold_quantity} ${r.unit}</strong></td>
                    <td class="num-col">${formatMoney(r.total_cost_amount)}</td>
                    <td class="num-col"><strong>${formatMoney(r.total_sales_amount)}</strong></td>
                    <td class="num-col" style="color: #2b78c9; font-weight: bold;">${formatMoney(r.gross_profit)}</td>
                `;
                tbody.appendChild(tr);
            });
        }
    } catch (e) {
        console.error("Realizatsiyani yuklashda xatolik:", e);
    }
}

// ---------------- 7. 1C Integratsiya Markazi (1C bilan almashinuv) ----------------
function showC1Result(msg, isSuccess = true) {
    const box = document.getElementById("c1-action-result-box");
    if (!box) return;
    box.style.display = "block";
    box.style.background = isSuccess ? "rgba(16, 185, 129, 0.15)" : "rgba(239, 68, 68, 0.15)";
    box.style.border = isSuccess ? "1px solid rgba(16, 185, 129, 0.4)" : "1px solid rgba(239, 68, 68, 0.4)";
    box.style.color = isSuccess ? "#34d399" : "#f87171";
    box.innerHTML = msg;
}

async function loadC1Settings() {
    try {
        const res = await fetch(`${API_BASE}/1c/settings`, { headers: getAuthHeaders() });
        const json = await res.json();
        if (json.status === "success" && json.data) {
            const d = json.data;
            const urlInput = document.getElementById("c1-cfg-url");
            const userInput = document.getElementById("c1-cfg-user");
            const passInput = document.getElementById("c1-cfg-pass");
            const enabledInput = document.getElementById("c1-cfg-enabled");
            if (urlInput) urlInput.value = d.c1_server_url || "";
            if (userInput) userInput.value = d.c1_username || "";
            if (passInput) passInput.value = "";
            const webhookBox = document.getElementById("c1-webhook-key-box");
            const webhookInput = document.getElementById("c1-cfg-webhook-token");
            if (webhookBox && webhookInput && d.c1_webhook_token) {
                webhookInput.value = d.c1_webhook_token;
                webhookBox.style.display = "block";
            }
            if (enabledInput) enabledInput.checked = (d.c1_enabled === "1");
        }
    } catch (e) {
        console.error("1C sozlamalarini yuklashda xatolik:", e);
    }
}

async function saveC1Settings() {
    try {
        const payload = {
            c1_server_url: (document.getElementById("c1-cfg-url")?.value || "").trim(),
            c1_username: (document.getElementById("c1-cfg-user")?.value || "").trim(),
            c1_password: document.getElementById("c1-cfg-pass")?.value || "",
            c1_enabled: document.getElementById("c1-cfg-enabled")?.checked ? "1" : "0"
        };
        const res = await fetch(`${API_BASE}/1c/settings`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...getAuthHeaders()
            },
            body: JSON.stringify(payload)
        });
        const json = await res.json();
        if (json.status === "success") {
            showC1Result("✓ 1C ulanish sozlamalari muvaffaqiyatli saqlandi!", true);
            update1CConnectionIndicator();
        } else {
            showC1Result("✗ Sozlamalarni saqlashda xatolik: " + (json.message || "Noma'lum xato"), false);
        }
    } catch (e) {
        showC1Result("✗ Bog'lanish xatosi: " + e.message, false);
    }
}

function useMock1CServer() {
    const origin = window.location.origin;
    const urlInput = document.getElementById("c1-cfg-url");
    const userInput = document.getElementById("c1-cfg-user");
    const passInput = document.getElementById("c1-cfg-pass");
    const enabledInput = document.getElementById("c1-cfg-enabled");
    if (urlInput) urlInput.value = `${origin}/api/mock-1c`;
    if (userInput) userInput.value = "promeat_sync";
    if (passInput) passInput.value = "sync_pass_123";
    if (enabledInput) enabledInput.checked = true;
    saveC1Settings();
    showC1Result("🧪 Sinov rejimi (Ichki Mock 1C Server) faollashtirildi va saqlandi! Endi bemalol 'Aloqani tekshirish' yoki 'Sinxronlash' tugmalarini sinab ko'rishingiz mumkin.", true);
}

async function ping1CServer() {
    showC1Result("⏳ 1C Server bilan aloqa tekshirilmoqda...", true);
    try {
        const res = await fetch(`${API_BASE}/1c/client/ping`, {
            method: "POST",
            headers: getAuthHeaders()
        });
        const json = await res.json();
        const r = json.result || {};
        if (r.success) {
            const dataStr = r.data ? (r.data.service || JSON.stringify(r.data)) : "Javob olindi";
            showC1Result(`✓ 1C Server bilan aloqa MAVJUD! Javob vaqti: <strong>${r.elapsed_ms}ms</strong>. (${dataStr})`, true);
        } else {
            showC1Result(`✗ 1C Serverga bog'lanib bo'lmadi: ${r.error || json.message || "Xatolik"}. Server manzili va tarmoqni tekshiring.`, false);
        }
        loadC1Center();
    } catch (e) {
        showC1Result("✗ So'rov jo'natishda xatolik: " + e.message, false);
    }
}

async function pullStockFrom1C() {
    showC1Result("⏳ 1C Serverdan tovarlar qoldig'i va narxlar tortib olinmoqda (GET /stock)...", true);
    try {
        const res = await fetch(`${API_BASE}/1c/client/pull-stock`, {
            method: "POST",
            headers: getAuthHeaders()
        });
        const json = await res.json();
        const r = json.result || {};
        if (r.success) {
            const st = r.stats || {};
            showC1Result(`✓ 1C dan qoldiq va narxlar muvaffaqiyatli olindi (${r.elapsed_ms}ms)!<br>
                Yangilangan tovarlar: <strong>${st.products_updated || 0} ta</strong>,
                Yangi qo'shilgan: <strong>${st.products_created || 0} ta</strong>,
                Ombor qoldiqlari: <strong>${st.stock_records_updated || 0} ta</strong> yozildi.`, true);
            loadProducts();
            loadStock();
            loadDashboard();
            loadC1Center();
        } else {
            showC1Result(`✗ 1C dan qoldiqlarni olishda xatolik: ${r.error || json.message}`, false);
        }
    } catch (e) {
        showC1Result("✗ Bog'lanishda xatolik: " + e.message, false);
    }
}

async function pullDebtsFrom1C() {
    showC1Result("⏳ 1C Serverdan ta'minlovchilar qarzdorligi olinmoqda (GET /debts)...", true);
    try {
        const res = await fetch(`${API_BASE}/1c/client/pull-debts`, {
            method: "POST",
            headers: getAuthHeaders()
        });
        const json = await res.json();
        const r = json.result || {};
        if (r.success) {
            const st = r.stats || {};
            showC1Result(`✓ 1C dan ta'minlovchilar qarzdorligi muvaffaqiyatli olindi (${r.elapsed_ms}ms)!<br>
                Qarzdorliklari yangilangan ta'minlovchilar: <strong>${st.suppliers_updated || 0} ta</strong>,
                Yangi kiritilganlar: <strong>${st.suppliers_created || 0} ta</strong>.`, true);
            loadSuppliers();
            loadDashboard();
            loadC1Center();
        } else {
            showC1Result(`✗ Ta'minlovchilar qarzini olishda xatolik: ${r.error || json.message}`, false);
        }
    } catch (e) {
        showC1Result("✗ Bog'lanishda xatolik: " + e.message, false);
    }
}

async function pushOrdersTo1C() {
    showC1Result("⏳ ERP dagi yangi buyurtmalar 1C serveriga yuborilmoqda (POST /orders)...", true);
    try {
        const res = await fetch(`${API_BASE}/1c/client/push-orders`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...getAuthHeaders()
            },
            body: JSON.stringify({})
        });
        const json = await res.json();
        const r = json.result || {};
        if (r.success) {
            showC1Result(`✓ Buyurtmalar 1C ga muvaffaqiyatli uzatildi!<br>
                1C ga qabul qilingan yangi buyurtmalar soni: <strong>${r.orders_pushed || 0} ta</strong>.`, true);
            loadOrders();
            loadDashboard();
            loadC1Center();
        } else {
            showC1Result(`✗ Buyurtmalarni 1C ga jo'natishda xatolik: ${r.error || json.message}`, false);
        }
    } catch (e) {
        showC1Result("✗ Bog'lanishda xatolik: " + e.message, false);
    }
}

async function syncAllWith1C(triggerBtn) {
    const btn = triggerBtn || document.getElementById("btn-orders-sync");
    let originalHtml = "";
    if (btn) {
        originalHtml = btn.innerHTML;
        btn.classList.add("syncing");
        btn.innerHTML = `<span class="sync-icon">🔄</span> Sinxronlanmoqda...`;
    }

    is1CSyncingCurrently = true;
    update1CConnectionIndicator();
    showC1Result("⏳ 1C bilan umumiy sinxronizatsiya bajarilmoqda (Ping ➔ Stock ➔ Debts ➔ Orders)...", true);

    try {
        const res = await fetch(`${API_BASE}/1c/client/sync-all`, {
            method: "POST",
            headers: getAuthHeaders()
        });
        const json = await res.json();
        const r = json.result || {};
        if (r.success) {
            const stockStats = r.results?.stock?.stats || {};
            const debtStats = r.results?.debts?.stats || {};
            const orderStats = r.results?.orders || {};

            const summaryText = `✓ 1C bilan umumiy sinxronizatsiya muvaffaqiyatli yakunlandi! (${r.elapsed_ms || 0}ms)\n\n` +
                `• Ombor qoldiqlari va narxlar: ${stockStats.products_updated || 0} ta yangilandi, ${stockStats.stock_records_updated || 0} ta qoldiq yozildi\n` +
                `• Ta'minlovchilar qarzdorligi: ${debtStats.suppliers_updated || 0} ta yangilandi\n` +
                `• 1C ga uzatilgan yangi buyurtmalar: ${orderStats.orders_pushed || 0} ta`;

            showC1Result(`✓ <strong>To'liq sinxronizatsiya muvaffaqiyatli yakunlandi (${r.elapsed_ms}ms)!</strong><br>
                ${r.summary || "Barcha ma'lumotlar 1C bilan muvofiqlashtirildi."}`, true);

            loadProducts();
            loadStock();
            loadSuppliers();
            loadOrders();
            loadDashboard();
            loadC1Center();

            alert(summaryText);
        } else {
            const errMsg = r.error || r.summary || json.message || "1C serveri bilan bog'lanishda xatolik yuz berdi.";
            showC1Result(`⚠️ Sinxronizatsiya xatosi: ${errMsg}`, false);
            alert(`⚠️ 1C Bilan Sinxronizatsiya Xatosi:\n\n${errMsg}\n\nIltimos, 1C serveri manzili va tarmoq ulanishini tekshiring.`);
        }
    } catch (e) {
        showC1Result("✗ Bog'lanishda xatolik: " + e.message, false);
        alert("✗ 1C ga so'rov jo'natishda xatolik: " + e.message);
    } finally {
        is1CSyncingCurrently = false;
        if (btn) {
            btn.classList.remove("syncing");
            btn.innerHTML = originalHtml || `<span class="sync-icon">🔄</span> Umumiy sinxronizatsiya`;
        }
        update1CConnectionIndicator();
    }
}

async function loadC1Center() {
    loadC1Settings();
    try {
        const res = await fetch(`${API_BASE}/1c/logs?limit=10`);
        const json = await res.json();
        const tbody = document.getElementById("c1-logs-table-body");
        if (tbody) {
            tbody.innerHTML = "";
            if (json.data && json.data.length > 0) {
                json.data.forEach((l, idx) => {
                    const tr = document.createElement("tr");
                    tr.innerHTML = `
                        <td style="text-align: center; width: 35px;">${idx + 1}</td>
                        <td style="font-family: monospace; font-size: 11px;">${l.timestamp}</td>
                        <td><strong>${l.operation}</strong></td>
                        <td style="text-align: center;"><span class="badge ${l.status === 'Muvaffaqiyatli' ? 'badge-success' : 'badge-danger'}">${l.status}</span></td>
                        <td style="max-width: 320px; white-space: normal; font-size: 11px;">${l.details || '-'}</td>
                        <td class="col-actions" style="text-align: center;">${l.file_path ? `<a href="/exports/${l.file_path.split('/').pop()}" target="_blank" class="btn-secondary" style="padding: 1px 6px; font-size: 10px; text-decoration: none;">📄 Fayl</a>` : '-'}</td>
                    `;
                    tbody.appendChild(tr);
                });
            } else {
                tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: #94a3b8; padding: 15px;">Loglar mavjud emas</td></tr>`;
            }
        }
        update1CConnectionIndicator();
    } catch (e) {
        console.error("1C loglarini olishda xatolik:", e);
    }
}

// ---------------- 1C Almashinuv Jurnali (Alohida Bo'lim) ----------------
let allC1LogsCache = [];

async function loadC1LogsView() {
    const limitSelect = document.getElementById("c1-logs-limit-select");
    const limit = limitSelect ? limitSelect.value : 100;
    const tbody = document.getElementById("c1-logs-view-table-body");
    if (tbody) {
        tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; color: #94a3b8; padding: 25px;">⏳ Loglar jurnali yuklanmoqda...</td></tr>`;
    }

    try {
        const res = await fetch(`${API_BASE}/1c/logs?limit=${limit}`);
        const json = await res.json();
        if (json.status !== "success" || !json.data) return;

        allC1LogsCache = json.data;

        // Statistika kartalarini yangilash
        if (json.stats) {
            const totEl = document.getElementById("c1-logstat-total");
            const succEl = document.getElementById("c1-logstat-success");
            const errEl = document.getElementById("c1-logstat-error");
            if (totEl) totEl.textContent = `${json.stats.total.toLocaleString()} ta`;
            if (succEl) succEl.textContent = `${json.stats.success.toLocaleString()} ta`;
            if (errEl) errEl.textContent = `${json.stats.error.toLocaleString()} ta`;
        }

        // Oxirgi sinxron vaqti
        if (allC1LogsCache.length > 0) {
            const lastTimeEl = document.getElementById("c1-logstat-last");
            const lastRelEl = document.getElementById("c1-logstat-rel");
            const latest = allC1LogsCache[0];
            if (lastTimeEl) lastTimeEl.textContent = latest.timestamp.split(" ")[1] || latest.timestamp;
            if (lastRelEl) lastRelEl.textContent = latest.timestamp.split(" ")[0] || "";
        }

        // Operatsiya filtri variantlarini to'ldirish
        const opFilter = document.getElementById("c1-logs-op-filter");
        if (opFilter && opFilter.options.length <= 1) {
            const uniqueOps = Array.from(new Set(allC1LogsCache.map(l => l.operation))).filter(Boolean);
            uniqueOps.forEach(op => {
                const opt = document.createElement("option");
                opt.value = op;
                opt.textContent = op;
                opFilter.appendChild(opt);
            });
        }

        filterC1LogsTable();
        update1CConnectionIndicator();
    } catch (e) {
        console.error("Loglarni yuklashda xatolik:", e);
        if (tbody) {
            tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; color: #ef4444; padding: 20px;">Xatolik: Loglarni yuklab bo'lmadi</td></tr>`;
        }
    }
}

function filterC1LogsTable() {
    const q = (document.getElementById("c1-logs-search")?.value || "").toLowerCase().trim();
    const opVal = document.getElementById("c1-logs-op-filter")?.value || "all";
    const statusVal = document.getElementById("c1-logs-status-filter")?.value || "all";
    const tbody = document.getElementById("c1-logs-view-table-body");
    if (!tbody) return;

    let filtered = allC1LogsCache.filter(l => {
        const matchQ = !q || 
            (l.operation || "").toLowerCase().includes(q) ||
            (l.timestamp || "").toLowerCase().includes(q) ||
            (l.details || "").toLowerCase().includes(q);

        const matchOp = opVal === "all" || l.operation === opVal;
        const matchStatus = statusVal === "all" || l.status === statusVal;

        return matchQ && matchOp && matchStatus;
    });

    if (filtered.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; color: #94a3b8; padding: 25px;">Mos keluvchi loglar topilmadi</td></tr>`;
        return;
    }

    tbody.innerHTML = filtered.map((l, idx) => {
        const isSuccess = l.status === "Muvaffaqiyatli";
        const statusBadge = isSuccess 
            ? `<span class="badge badge-success" style="font-size: 11px;">🟢 Muvaffaqiyatli</span>`
            : `<span class="badge badge-danger" style="font-size: 11px;">🔴 Xatolik</span>`;

        let opIcon = "🔄";
        if ((l.operation || "").includes("Ping") || (l.operation || "").includes("Ulanish")) opIcon = "📡";
        else if ((l.operation || "").includes("Eksport") || (l.operation || "").includes("push")) opIcon = "📤";
        else if ((l.operation || "").includes("Import") || (l.operation || "").includes("pull")) opIcon = "📥";
        else if ((l.operation || "").includes("Daemon") || (l.operation || "").includes("Avtomatik")) opIcon = "⚡";

        const fileLink = l.file_path 
            ? `<a href="/exports/${l.file_path.split('/').pop()}" target="_blank" class="btn-secondary" style="padding: 2px 7px; font-size: 10.5px; text-decoration: none; display: inline-flex; align-items: center; gap: 3px;">
                <span>📄</span> <span>Yuklab olish</span>
               </a>`
            : `<span style="color: #64748b; font-size: 11px;">-</span>`;

        const detailsSafe = (l.details || "-").replace(/"/g, "&quot;");

        return `
            <tr>
                <td style="text-align: center; width: 40px; color: var(--erp-text-dim); font-size: 11px;">${idx + 1}</td>
                <td style="font-family: monospace; font-size: 11.5px; white-space: nowrap; color: var(--erp-text-main);">
                    <strong>${l.timestamp}</strong>
                </td>
                <td style="white-space: nowrap;">
                    <span style="margin-right: 5px;">${opIcon}</span>
                    <strong style="color: var(--erp-text-bright); font-size: 12px;">${l.operation}</strong>
                </td>
                <td style="text-align: center;">${statusBadge}</td>
                <td style="max-width: 380px; white-space: normal; line-height: 1.35; font-size: 11.5px; color: ${isSuccess ? 'var(--erp-text-main)' : '#fca5a5'};">
                    ${l.details || '-'}
                </td>
                <td style="text-align: center;">${fileLink}</td>
                <td class="col-actions" style="text-align: center; white-space: nowrap;">
                    <button class="btn-secondary" style="padding: 2px 7px; font-size: 10.5px;" title="Tafsilotlarni ko'rish" onclick="alert('Operatsiya: ${l.operation}\\nVaqt: ${l.timestamp}\\nHolat: ${l.status}\\n\\nTafsilotlar:\\n${detailsSafe.replace(/\n/g, ' ')}')">
                        🔍 Ko'rish
                    </button>
                </td>
            </tr>
        `;
    }).join("");
}

async function cleanupOldC1Logs() {
    if (!confirm("Eski loglarni tozalab, faqat eng so'nggi 100 ta qaydni qoldirishni tasdiqlaysizmi?")) {
        return;
    }
    try {
        const res = await fetch(`${API_BASE}/1c/logs`, {
            method: "DELETE",
            headers: getAuthHeaders()
        });
        const json = await res.json();
        if (json.status === "success") {
            alert("✓ " + json.message);
            loadC1LogsView();
        } else {
            alert("Xatolik: " + (json.message || "Tozalab bo'lmadi"));
        }
    } catch (e) {
        alert("Xatolik: " + e.message);
    }
}

// 1C ga eksport (Buyurtmalar)
async function exportOrdersTo1C() {
    try {
        const res = await fetch(`${API_BASE}/1c/export/orders`, {
            method: "POST",
            headers: getAuthHeaders()
        });
        const json = await res.json();
        if (json.status === "success") {
            const link = document.createElement("a");
            link.href = json.download_url;
            link.download = json.file_name;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            alert("✓ " + json.message + "\nXML fayl kompyuteringizga yuklandi!");
            loadC1Center();
        } else {
            alert("Eksportda xatolik: " + json.message);
        }
    } catch (e) {
        alert("Bog'lanishda xatolik: " + e.message);
    }
}

// 1C ga eksport (Ta'minlovchilar va qarzlar)
async function exportSuppliersTo1C() {
    try {
        const res = await fetch(`${API_BASE}/1c/export/suppliers`, {
            method: "POST",
            headers: getAuthHeaders()
        });
        const json = await res.json();
        if (json.status === "success") {
            const link = document.createElement("a");
            link.href = json.download_url;
            link.download = json.file_name;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            alert("✓ " + json.message + "\nXML fayl yuklab olindi!");
            loadC1Center();
        } else {
            alert("Eksportda xatolik: " + json.message);
        }
    } catch (e) {
        alert("Xatolik: " + e.message);
    }
}

// 1C dan kelgan XML ni import qilish
async function upload1CXmlFile() {
    const fileInput = document.getElementById("c1-xml-file-input");
    if (!fileInput.files || fileInput.files.length === 0) {
        alert("Iltimos, 1C dan chiqarilgan XML faylni tanlang!");
        return;
    }

    const file = fileInput.files[0];
    const formData = new FormData();
    formData.append("file", file);

    try {
        const res = await fetch(`${API_BASE}/1c/import/xml`, {
            method: "POST",
            body: formData
        });
        const json = await res.json();
        if (json.status === "success") {
            alert("✓ " + json.message);
            loadC1Center();
            loadProducts();
            loadStock();
            loadSuppliers();
            loadDashboard();
        } else {
            alert("Importda xatolik: " + json.message);
        }
    } catch (e) {
        alert("Bog'lanishda xatolik: " + e.message);
    }
}

// ---------------- Modal Oynalar Boshqaruvi ----------------
function openModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.add("active");
}

function closeModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.remove("active");
}

function setupEventListeners() {
    // Esc tugmasi bosilganda modallarni yopish
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            document.querySelectorAll(".modal-overlay").forEach(m => m.classList.remove("active"));
        }
    });

    // Qidiruv maydonlari
    const prodSearch = document.getElementById("products-search-input");
    if (prodSearch) {
        prodSearch.addEventListener("input", (e) => {
            const val = e.target.value.toLowerCase();
            document.querySelectorAll("#products-table-body tr").forEach(tr => {
                const text = tr.innerText.toLowerCase();
                tr.style.display = text.includes(val) ? "" : "none";
            });
        });
    }

    const stockSearch = document.getElementById("stock-search-input");
    if (stockSearch) {
        stockSearch.addEventListener("input", (e) => {
            const val = e.target.value.toLowerCase();
            document.querySelectorAll("#stock-table-body tr").forEach(tr => {
                const text = tr.innerText.toLowerCase();
                tr.style.display = text.includes(val) ? "" : "none";
            });
        });
    }

    const userSearch = document.getElementById("users-search-input");
    if (userSearch) {
        userSearch.addEventListener("input", (e) => {
            const val = e.target.value.toLowerCase();
            document.querySelectorAll("#users-table-body tr").forEach(tr => {
                const text = tr.innerText.toLowerCase();
                tr.style.display = text.includes(val) ? "" : "none";
            });
        });
    }
}

// Tilni almashtirish
function setupLanguageSelector() {
    const langBtns = document.querySelectorAll(".lang-btn");
    langBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            langBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            currentLang = btn.getAttribute("data-lang");
            applyLanguage();
        });
    });
}

function applyLanguage() {
    const dict = I18N[currentLang] || I18N["uz_lat"];
    document.querySelectorAll("[data-i18n]").forEach(el => {
        const key = el.getAttribute("data-i18n");
        if (dict[key]) {
            el.textContent = dict[key];
        }
    });
}

// ----------------- Mavzu (Theme - Dark Titanium / Stealth) -----------------
function setAppTheme(themeName) {
    const validThemes = ['dark-stealth', 'light'];
    if (!validThemes.includes(themeName)) themeName = 'dark-stealth';

    document.body.classList.remove('theme-dark-stealth', 'theme-dark-cyber', 'theme-light');
    document.body.classList.add(`theme-${themeName}`);
    localStorage.setItem('promeat_theme', themeName);

    // Headerdagi tugmalarni faollashtirish
    document.querySelectorAll('.theme-btn').forEach(btn => {
        const t = btn.getAttribute('data-theme') || (btn.id ? btn.id.replace('btn-theme-', '') : '');
        if (t === themeName) {
            btn.classList.add('active');
        } else {
            btn.classList.remove('active');
        }
    });
}

function initTheme() {
    const savedTheme = localStorage.getItem('promeat_theme') || 'dark-stealth';
    setAppTheme(savedTheme);
}

// Excelga tezkor eksport (Faol jadvalni yuklab olish)
function exportCurrentTableToExcel(filename = "PROMEAT_Hisobot.xls") {
    let activeSection = document.querySelector(".view-section.active");
    let table = activeSection ? activeSection.querySelector("table") : null;
    if (!table) {
        table = document.querySelector("#view-orders table") || document.querySelector("table");
    }
    if (!table) {
        alert("Eksport qilish uchun jadval topilmadi! Iltimos, Buyurtmalar, Ombor yoki Mahsulotlar bo'limiga o'ting.");
        return;
    }

    let html = `
        <html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:x="urn:schemas-microsoft-com:office:excel" xmlns="http://www.w3.org/TR/REC-html40">
        <head><meta charset="utf-8"/></head>
        <body>${table.outerHTML}</body></html>
    `;

    const blob = new Blob([html], { type: "application/vnd.ms-excel;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}

// Wordga eksport
function exportCurrentViewToWord(filename = "PROMEAT_Hujjat.doc") {
    const activeSection = document.querySelector(".view-section.active");
    if (!activeSection) return;

    let targetEl = activeSection;
    if (activeSection.id === "view-export") {
        targetEl = document.querySelector("#view-orders") || activeSection;
    }

    let content = `
        <html xmlns:w="urn:schemas-microsoft-com:office:word">
        <head><meta charset="utf-8"/><title>PROMEAT Export</title></head>
        <body style="font-family: Arial; padding: 20px;">
            <h2>PROMEAT ERP - Hujjat</h2>
            ${targetEl.innerHTML}
        </body></html>
    `;

    const blob = new Blob([content], { type: "application/msword;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}

// TXT matn fayliga eksport
function exportCurrentTableToTxt(filename = "PROMEAT_Eksport.txt") {
    let activeSection = document.querySelector(".view-section.active");
    let table = activeSection ? activeSection.querySelector("table") : null;
    
    if (!table) {
        table = document.querySelector("#view-orders table") || document.querySelector("table");
    }
    
    if (!table) {
        alert("Eksport qilish uchun jadval topilmadi! Iltimos, Buyurtmalar, Ombor yoki Mahsulotlar bo'limiga o'ting.");
        return;
    }

    const rows = Array.from(table.querySelectorAll("tr"));
    if (rows.length === 0) {
        alert("Jadvalda ma'lumotlar topilmadi!");
        return;
    }

    const titleText = activeSection ? (activeSection.querySelector(".view-title")?.innerText || "PROMEAT HISOBOT") : "PROMEAT HISOBOT";
    const lines = [];
    lines.push("================================================================================");
    lines.push(`PROMEAT ERP 2.0 - MATNLI EKSPORT: ${titleText.toUpperCase()}`);
    lines.push(`Sana va vaqt: ${new Date().toLocaleString()}`);
    lines.push("================================================================================");
    lines.push("");

    rows.forEach(tr => {
        const cells = Array.from(tr.querySelectorAll("th, td"));
        if (cells.length === 0) return;
        const rowText = cells
            .map(td => td.innerText.replace(/\r?\n|\r/g, ' ').replace(/\s+/g, ' ').trim())
            .filter(t => t.length > 0)
            .join("\t|\t");
        lines.push(rowText);
    });

    lines.push("");
    lines.push("================================================================================");
    lines.push("PROMEAT ERP Axborot Tizimi | Barcha huquqlar himoyalangan");

    const textContent = lines.join("\r\n");
    const blob = new Blob([textContent], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

// Shablonlar modalini ochish
function openTemplatesModal() {
    openModal("modal-templates");
}

// Standart andozalar va shablonlarni yuklab olish (Word va Excel)
function downloadTemplateDoc(docType, format) {
    let title = "Hujjat";
    let filename = `PROMEAT_Shablon_${docType}`;
    let tableHtml = "";

    if (docType === "nakladnoy") {
        title = "BUYURTMA NAKLADNOYI (TOVARLAR RO'YXATI VA SCHYOT)";
        filename = "PROMEAT_Buyurtma_Nakladnoyi";
        tableHtml = `
            <table border="1" cellpadding="6" cellspacing="0" style="width:100%; border-collapse:collapse; font-family:Arial, sans-serif;">
                <thead>
                    <tr style="background:#e2e8f0; font-weight:bold; text-align:center;">
                        <th>№</th>
                        <th>Mahsulot / Tovar nomi</th>
                        <th>Artikul</th>
                        <th>Birlik</th>
                        <th>Miqdor</th>
                        <th>Narxi (so'm)</th>
                        <th>Jami summa (so'm)</th>
                    </tr>
                </thead>
                <tbody>
                    <tr>
                        <td align="center">1</td>
                        <td>Mol go'shti (A'lo nav / Latta go'sht)</td>
                        <td>PRM-BEEF-01</td>
                        <td align="center">kg</td>
                        <td align="right">150.0</td>
                        <td align="right">85 000</td>
                        <td align="right">12 750 000</td>
                    </tr>
                    <tr>
                        <td align="center">2</td>
                        <td>Qo'y go'shti (To'sh va son qismi)</td>
                        <td>PRM-MTN-02</td>
                        <td align="center">kg</td>
                        <td align="right">60.0</td>
                        <td align="right">92 000</td>
                        <td align="right">5 520 000</td>
                    </tr>
                    <tr>
                        <td align="center">3</td>
                        <td>Dudlangan kolbasa "Halol Musulmanskaya"</td>
                        <td>PRM-SAUS-05</td>
                        <td align="center">dona</td>
                        <td align="right">80</td>
                        <td align="right">42 000</td>
                        <td align="right">3 360 000</td>
                    </tr>
                    <tr>
                        <td align="center">4</td>
                        <td>Qaynatilgan sosiska "Bolajon"</td>
                        <td>PRM-FRNK-03</td>
                        <td align="center">kg</td>
                        <td align="right">40.0</td>
                        <td align="right">38 000</td>
                        <td align="right">1 520 000</td>
                    </tr>
                </tbody>
                <tfoot>
                    <tr style="font-weight:bold; background:#f1f5f9;">
                        <td colspan="4" align="right">JAMI:</td>
                        <td align="right">330.0</td>
                        <td></td>
                        <td align="right">23 150 000 so'm</td>
                    </tr>
                </tfoot>
            </table>
            <div style="margin-top:30px; display:flex; justify-content:space-between; font-size:13px;">
                <div><strong>Topshirdi (Ekspeditor):</strong> _________________ / _________________ /</div>
                <div><strong>Qabul qildi (Mijoz):</strong> _________________ / _________________ /</div>
            </div>
        `;
    } else if (docType === "kirim") {
        title = "GO'SHT XOM-ASHYOSI KIRIM HUJJATI (DALOLATNOMA)";
        filename = "PROMEAT_Gosht_Kirim_Hujjati";
        tableHtml = `
            <table border="1" cellpadding="6" cellspacing="0" style="width:100%; border-collapse:collapse; font-family:Arial, sans-serif;">
                <thead>
                    <tr style="background:#e2e8f0; font-weight:bold; text-align:center;">
                        <th>№</th>
                        <th>Xom-ashyo / Go'sht turi</th>
                        <th>Ta'minlovchi (Fermer/Firma)</th>
                        <th>Partiya №</th>
                        <th>Tirik vazn (kg)</th>
                        <th>Sof go'sht (kg)</th>
                        <th>Chiqish %</th>
                        <th>Narxi (so'm/kg)</th>
                        <th>Jami summa (so'm)</th>
                    </tr>
                </thead>
                <tbody>
                    <tr>
                        <td align="center">1</td>
                        <td>Mol go'shti (Tirik vaznda topshirilgan qora-mollar)</td>
                        <td>Chinoz Agro Go'sht MCHJ</td>
                        <td>PART-2026-0901</td>
                        <td align="right">1 240.0</td>
                        <td align="right">682.0</td>
                        <td align="center">55.0%</td>
                        <td align="right">78 000</td>
                        <td align="right">53 196 000</td>
                    </tr>
                    <tr>
                        <td align="center">2</td>
                        <td>Qo'y go'shti (Hisori zotli qo'ylar)</td>
                        <td>Jizzax Naslchilik Fermasi</td>
                        <td>PART-2026-0902</td>
                        <td align="right">450.0</td>
                        <td align="right">238.5</td>
                        <td align="center">53.0%</td>
                        <td align="right">88 000</td>
                        <td align="right">20 988 000</td>
                    </tr>
                </tbody>
                <tfoot>
                    <tr style="font-weight:bold; background:#f1f5f9;">
                        <td colspan="4" align="right">JAMI:</td>
                        <td align="right">1 690.0 kg</td>
                        <td align="right">920.5 kg</td>
                        <td></td>
                        <td></td>
                        <td align="right">74 184 000 so'm</td>
                    </tr>
                </tfoot>
            </table>
            <div style="margin-top:30px; display:flex; justify-content:space-between; font-size:13px;">
                <div><strong>Qabul qildi (Sex mudiri / Texnolog):</strong> _________________ / _________________ /</div>
                <div><strong>Topshirdi (Ta'minlovchi vakili):</strong> _________________ / _________________ /</div>
            </div>
        `;
    } else if (docType === "akt_sverka") {
        title = "O'ZARO HISOB-KITOBLARNI SOLISHTIRISH DALOLATNOMASI (AKT SVERKA)";
        filename = "PROMEAT_Akt_Sverka";
        tableHtml = `
            <p><strong>Tashkilot:</strong> "PROMEAT" MCHJ &nbsp;&nbsp;&nbsp;&nbsp; <strong>Kontragent:</strong> Ta'minlovchi / Buyurtmachi korxona</p>
            <p><strong>Davr:</strong> 01.01.2026 dan 12.09.2026 gacha</p>
            <table border="1" cellpadding="6" cellspacing="0" style="width:100%; border-collapse:collapse; font-family:Arial, sans-serif;">
                <thead>
                    <tr style="background:#e2e8f0; font-weight:bold; text-align:center;">
                        <th colspan="3">PROMEAT MCHJ hisobi bo'yicha</th>
                        <th colspan="3">Kontragent hisobi bo'yicha</th>
                    </tr>
                    <tr style="background:#f8fafc; font-weight:bold; text-align:center;">
                        <th>Sana / Hujjat</th>
                        <th>Debet (so'm)</th>
                        <th>Kredit (so'm)</th>
                        <th>Sana / Hujjat</th>
                        <th>Debet (so'm)</th>
                        <th>Kredit (so'm)</th>
                    </tr>
                </thead>
                <tbody>
                    <tr>
                        <td>Boshlang'ich qoldiq (01.01.2026)</td>
                        <td align="right">0</td>
                        <td align="right">0</td>
                        <td>Boshlang'ich qoldiq</td>
                        <td align="right">0</td>
                        <td align="right">0</td>
                    </tr>
                    <tr>
                        <td>02.09.2026 Kirim nakladnoy №412</td>
                        <td align="right">0</td>
                        <td align="right">53 196 000</td>
                        <td>02.09.2026 Chiqim №412</td>
                        <td align="right">53 196 000</td>
                        <td align="right">0</td>
                    </tr>
                    <tr>
                        <td>05.09.2026 To'lov topshirig'i №89</td>
                        <td align="right">35 000 000</td>
                        <td align="right">0</td>
                        <td>05.09.2026 Bank to'lovi №89</td>
                        <td align="right">0</td>
                        <td align="right">35 000 000</td>
                    </tr>
                </tbody>
                <tfoot>
                    <tr style="font-weight:bold; background:#f1f5f9;">
                        <td>Yakuniy qoldiq (Qarz):</td>
                        <td align="right">35 000 000</td>
                        <td align="right">53 196 000</td>
                        <td>Yakuniy qoldiq:</td>
                        <td align="right">53 196 000</td>
                        <td align="right">35 000 000</td>
                    </tr>
                </tfoot>
            </table>
            <p style="margin-top:15px;"><strong>PROMEAT foydasiga qarz:</strong> 0 so'm | <strong>PROMEAT ning qarzi:</strong> 18 196 000 so'm</p>
            <div style="margin-top:30px; display:flex; justify-content:space-between; font-size:13px;">
                <div><strong>Bosh buxgalter (PROMEAT):</strong> _________________ (M.O'.)</div>
                <div><strong>Bosh buxgalter (Kontragent):</strong> _________________ (M.O'.)</div>
            </div>
        `;
    } else if (docType === "prays") {
        title = "PROMEAT MAHSULOTLAR VA NARXLAR PRISKURANTI (PRAYS-LIST)";
        filename = "PROMEAT_Prays_List";
        tableHtml = `
            <table border="1" cellpadding="6" cellspacing="0" style="width:100%; border-collapse:collapse; font-family:Arial, sans-serif;">
                <thead>
                    <tr style="background:#e2e8f0; font-weight:bold; text-align:center;">
                        <th>№</th>
                        <th>Artikul</th>
                        <th>Mahsulot nomi</th>
                        <th>Kategoriya</th>
                        <th>O'lchov birligi</th>
                        <th>Ulgurji narx (so'm)</th>
                        <th>Tavsiya etilgan chakana narx (so'm)</th>
                    </tr>
                </thead>
                <tbody>
                    <tr>
                        <td align="center">1</td>
                        <td>PRM-BEEF-01</td>
                        <td>Mol go'shti (Latta / A'lo nav)</td>
                        <td>Yangi go'sht</td>
                        <td align="center">kg</td>
                        <td align="right">85 000</td>
                        <td align="right">95 000</td>
                    </tr>
                    <tr>
                        <td align="center">2</td>
                        <td>PRM-MTN-02</td>
                        <td>Qo'y go'shti (To'sh va son)</td>
                        <td>Yangi go'sht</td>
                        <td align="center">kg</td>
                        <td align="right">92 000</td>
                        <td align="right">105 000</td>
                    </tr>
                    <tr>
                        <td align="center">3</td>
                        <td>PRM-SAUS-05</td>
                        <td>Dudlangan kolbasa "Halol Musulmanskaya"</td>
                        <td>Kolbasa mahsulotlari</td>
                        <td align="center">dona</td>
                        <td align="right">42 000</td>
                        <td align="right">48 000</td>
                    </tr>
                    <tr>
                        <td align="center">4</td>
                        <td>PRM-FRNK-03</td>
                        <td>Sosiska "Bolajon" sersut</td>
                        <td>Sosiska va saradelkalar</td>
                        <td align="center">kg</td>
                        <td align="right">38 000</td>
                        <td align="right">44 000</td>
                    </tr>
                </tbody>
            </table>
        `;
    }

    if (format === "word") {
        const wordHtml = `
            <html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word" xmlns="http://www.w3.org/TR/REC-html40">
            <head><meta charset="utf-8"/><title>${title}</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 30px; }
                h2 { text-align: center; color: #1e293b; margin-bottom: 5px; }
                .meta-header { text-align: center; font-size: 13px; color: #64748b; margin-bottom: 25px; }
                table { width: 100%; border-collapse: collapse; margin-top: 15px; }
                th, td { border: 1px solid #94a3b8; padding: 8px; font-size: 12px; }
            </style>
            </head>
            <body>
                <div style="border-bottom: 2px solid #0284c7; padding-bottom: 10px; margin-bottom: 20px;">
                    <h3 style="margin:0; color:#0369a1;">PROMEAT AGRO INDUSTRIAL HOLDING</h3>
                    <div style="font-size:11px; color:#64748b;">Go'sht va go'sht mahsulotlari ishlab chiqarish korxonasi</div>
                </div>
                <h2>${title}</h2>
                <div class="meta-header">Hujjat sanasi: ${new Date().toLocaleDateString()} | Holati: Tasdiqlangan namuna</div>
                ${tableHtml}
            </body>
            </html>
        `;
        const blob = new Blob([wordHtml], { type: "application/msword;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${filename}.doc`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    } else if (format === "excel") {
        const excelHtml = `
            <html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:x="urn:schemas-microsoft-com:office:excel" xmlns="http://www.w3.org/TR/REC-html40">
            <head><meta charset="utf-8"/></head>
            <body>
                <h3>PROMEAT ERP 2.0 - ${title}</h3>
                <p>Sana: ${new Date().toLocaleDateString()}</p>
                ${tableHtml}
            </body>
            </html>
        `;
        const blob = new Blob([excelHtml], { type: "application/vnd.ms-excel;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${filename}.xls`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }
}

// Sidebar Export menyusi accordion ochib-yopish
function toggleSidebarExportMenu(event) {
    if (event) event.stopPropagation();
    const container = document.getElementById("sidebar-export-menu-container");
    const chevron = document.getElementById("export-chevron");
    if (container) {
        const isOpen = container.classList.toggle("open");
        if (chevron) {
            chevron.textContent = isOpen ? "▾" : "▸";
        }
    }
    switchView("export");
}

// Sidebar pastki Foydalanuvchi droptag menyusi boshqaruvi
function toggleSidebarUserMenu(event) {
    if (event) event.stopPropagation();
    const menu = document.getElementById("sidebar-user-dropdown-menu");
    const chevron = document.getElementById("user-menu-chevron");
    const droptag = document.getElementById("sidebar-user-droptag");
    if (!menu) return;
    const isOpen = menu.classList.toggle("open");
    menu.classList.toggle("show", isOpen);
    if (droptag) droptag.classList.toggle("open", isOpen);
    if (chevron) {
        chevron.textContent = isOpen ? "▴" : "▾";
    }
}

function closeSidebarUserMenu() {
    const menu = document.getElementById("sidebar-user-dropdown-menu");
    const chevron = document.getElementById("user-menu-chevron");
    const droptag = document.getElementById("sidebar-user-droptag");
    if (menu) {
        menu.classList.remove("open");
        menu.classList.remove("show");
    }
    if (droptag) droptag.classList.remove("open");
    if (chevron) {
        chevron.textContent = "▾";
    }
}

// Header Xodim Dropdowni (Alfainvest uslubi)
function toggleHeaderUserDropdown(event) {
    if (event) event.stopPropagation();
    const wrapper = document.getElementById("header-user-dropdown-wrapper");
    if (wrapper) {
        wrapper.classList.toggle("open");
    }
}

function closeHeaderUserDropdown() {
    const wrapper = document.getElementById("header-user-dropdown-wrapper");
    if (wrapper) {
        wrapper.classList.remove("open");
    }
}

// Parol almashtirish modali
function openChangePasswordModal() {
    let user = null;
    try {
        user = JSON.parse(localStorage.getItem("promeat_user") || "{}");
    } catch(e) {}
    const userDisplay = document.getElementById("change-pass-user-display");
    if (userDisplay) {
        userDisplay.textContent = (user && user.full_name) ? user.full_name : "Xodim";
    }
    const p1 = document.getElementById("input-new-password");
    const p2 = document.getElementById("input-confirm-password");
    if (p1) p1.value = "";
    if (p2) p2.value = "";
    const errEl = document.getElementById("change-pass-error");
    if (errEl) {
        errEl.style.display = "none";
        errEl.textContent = "";
    }
    openModal("modal-change-password");
}

async function submitChangePassword() {
    const p1 = document.getElementById("input-new-password")?.value.trim() || "";
    const p2 = document.getElementById("input-confirm-password")?.value.trim() || "";
    const errEl = document.getElementById("change-pass-error");

    if (!p1 || p1.length < 3) {
        if (errEl) {
            errEl.textContent = "Yangi parol kamida 3 ta belgidan iborat bo'lishi shart!";
            errEl.style.display = "block";
        }
        return;
    }

    if (p1 !== p2) {
        if (errEl) {
            errEl.textContent = "Yangi parol va uni tasdiqlash bir xil emas!";
            errEl.style.display = "block";
        }
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/users/change-password`, {
            method: "POST",
            headers: getAuthHeaders(),
            body: JSON.stringify({ new_password: p1 })
        });
        const json = await res.json();
        if (json.status === "success") {
            alert("✓ " + (json.message || "Parol muvaffaqiyatli yangilandi!"));
            closeModal("modal-change-password");
        } else {
            if (errEl) {
                errEl.textContent = json.message || "Xatolik yuz berdi";
                errEl.style.display = "block";
            }
        }
    } catch(e) {
        if (errEl) {
            errEl.textContent = "Server bilan aloqa xatosi: " + e.message;
            errEl.style.display = "block";
        }
    }
}

// Tashqariga bosilganda Xodim menyularini yopish
document.addEventListener("click", function(e) {
    const headerWrapper = document.getElementById("header-user-dropdown-wrapper");
    if (headerWrapper && headerWrapper.classList.contains("open")) {
        if (!headerWrapper.contains(e.target)) {
            closeHeaderUserDropdown();
        }
    }
    const droptag = document.getElementById("sidebar-user-droptag");
    const menu = document.getElementById("sidebar-user-dropdown-menu");
    if (menu && (menu.classList.contains("open") || menu.classList.contains("show"))) {
        if (droptag && !droptag.contains(e.target) && !menu.contains(e.target)) {
            closeSidebarUserMenu();
        }
    }
});

// ---------------- Avtomatik 1C Sinxronizatsiyasi & Jonli Aloqa Indikatori ----------------
let is1CSyncingCurrently = false;

async function update1CConnectionIndicator() {
    try {
        const res = await fetch(`${API_BASE}/1c/auto-sync/status`);
        const json = await res.json();
        if (json.status !== "success" || !json.data) return;
        const d = json.data;

        // 1. Header widget elementlari (Minimal yashil va qizil indikator)
        const pill = document.getElementById("c1-header-pill");
        const dot = document.getElementById("c1-header-dot");
        const statusText = document.getElementById("c1-header-status-text");
        const pingEl = document.getElementById("c1-header-ping");
        const freshnessVal = document.getElementById("c1-header-freshness");
        const widget = document.getElementById("c1-live-badge-widget");

        if (pill) {
            pill.classList.remove("online", "offline", "syncing");
            if (is1CSyncingCurrently || d.in_progress) {
                pill.classList.add("syncing");
                pill.title = "1C Server: Sinxronlanmoqda...";
            } else if (d.is_online) {
                pill.classList.add("online");
                pill.title = `1C Server: Aloqa bor (Online) ${d.ping_ms ? '(' + d.ping_ms + 'ms)' : ''} - Yashil`;
            } else {
                pill.classList.add("offline");
                pill.title = "1C Server: Aloqa yo'q (Oflayn) - Qizil";
            }
        }

        if (dot) {
            dot.classList.remove("online", "offline", "syncing");
            if (is1CSyncingCurrently || d.in_progress) {
                dot.classList.add("syncing");
            } else if (d.is_online) {
                dot.classList.add("online");
            } else {
                dot.classList.add("offline");
            }
        }

        if (statusText) {
            statusText.textContent = d.is_online ? "1C: Aloqa bor" : "1C: Aloqa yo'q";
        }

        if (pingEl) {
            if (d.ping_ms !== null && d.ping_ms !== undefined) {
                pingEl.textContent = `${d.ping_ms}ms`;
                pingEl.style.display = "inline-block";
            } else if (d.is_online) {
                pingEl.textContent = "OK";
                pingEl.style.display = "inline-block";
            } else {
                pingEl.textContent = "Offline";
                pingEl.style.display = "inline-block";
            }
        }

        if (freshnessVal) {
            freshnessVal.textContent = d.last_sync_relative || "Hali sinxronlanmagan";
        }

        if (widget) {
            const statusSummary = d.is_online 
                ? `1C Server bilan aloqa faol (Ping: ${d.ping_ms ? d.ping_ms + 'ms' : 'OK'})`
                : "1C Server bilan aloqa uzilgan (Dastur avtonom rejimda ishlamoqda)";
            widget.title = `${statusSummary}\nBaza yangiligi: ${d.last_sync_relative || '-'}\nOxirgi sinxron: ${d.last_sync || '-'}\nServer manzili: ${d.server_url || '-'}\nNavbatdagi buyurtmalar: ${d.pending_orders || 0} ta\n(Bosilganda 1C boshqaruv bo'limiga o'tadi)`;
        }

        // 2. View #view-c1 kartasi elementlari
        const c1ConnDot = document.getElementById("c1-conn-indicator");
        const autoSyncBadge = document.getElementById("auto-sync-badge");
        const viewLastSync = document.getElementById("view-c1-last-sync-time");
        const viewLastSyncRel = document.getElementById("view-c1-last-sync-rel");
        const viewLatency = document.getElementById("view-c1-latency");
        const targetServerLabel = document.getElementById("c1-target-server-label");
        const pendingCountEl = document.getElementById("auto-sync-pending-count");
        const timeEl = document.getElementById("auto-sync-last-time");

        if (c1ConnDot) {
            if (d.is_online) {
                c1ConnDot.style.background = "#10b981";
                c1ConnDot.style.boxShadow = "0 0 10px #10b981";
            } else {
                c1ConnDot.style.background = "#ef4444";
                c1ConnDot.style.boxShadow = "0 0 10px #ef4444";
            }
        }

        if (autoSyncBadge) {
            if (is1CSyncingCurrently || d.in_progress) {
                autoSyncBadge.className = "badge badge-primary";
                autoSyncBadge.textContent = "🔄 1C Bilan Sinxronlanmoqda...";
            } else if (d.is_online) {
                autoSyncBadge.className = "badge badge-success";
                autoSyncBadge.textContent = "🟢 1C Bilan Aloqa Mavjud (Online)";
            } else {
                autoSyncBadge.className = "badge badge-warning";
                autoSyncBadge.textContent = "🟡 Avtonom rejim (1C aloqasi kutilmoqda)";
            }
        }

        if (viewLastSync) {
            viewLastSync.textContent = d.last_sync || "Hali bajarilmagan";
        }
        if (viewLastSyncRel) {
            viewLastSyncRel.textContent = `Baza yangiligi: ${d.last_sync_relative || '-'}`;
        }
        if (viewLatency) {
            if (d.ping_ms !== null && d.ping_ms !== undefined) {
                viewLatency.textContent = `${d.ping_ms} ms (${d.ping_ms < 100 ? 'Tez' : 'O\'rta'})`;
                viewLatency.style.color = d.ping_ms < 150 ? '#34d399' : '#fbbf24';
            } else {
                viewLatency.textContent = d.is_online ? "Mavjud" : "Aloqa yo'q";
                viewLatency.style.color = d.is_online ? '#34d399' : '#ef4444';
            }
        }
        if (targetServerLabel && d.server_url) {
            targetServerLabel.textContent = d.server_url;
        }
        if (pendingCountEl) {
            pendingCountEl.textContent = `${d.pending_orders || 0} ta to'plandi`;
        }
        if (timeEl) {
            timeEl.textContent = d.last_sync || "Hali bajarilmagan";
        }
    } catch (e) {
        console.error("1C holatini yangilashda xatolik:", e);
    }
}

async function refresh1CConnectionNow() {
    const syncBtn = document.getElementById("c1-header-sync-btn");
    const statusText = document.getElementById("c1-header-status-text");
    const pill = document.getElementById("c1-header-pill");

    if (syncBtn) syncBtn.classList.add("spinning");
    if (pill) {
        pill.classList.remove("online", "offline");
        pill.classList.add("syncing");
    }
    if (statusText) statusText.textContent = "1C: Tekshirilmoqda...";

    try {
        await fetch(`${API_BASE}/1c/client/ping`, {
            method: "POST",
            headers: getAuthHeaders()
        });
    } catch (e) {
        console.error("1C ping xatosi:", e);
    } finally {
        await update1CConnectionIndicator();
        if (syncBtn) syncBtn.classList.remove("spinning");
    }
}

function checkAutoSyncStatus() {
    return update1CConnectionIndicator();
}

async function triggerAutoSyncNow() {
    is1CSyncingCurrently = true;
    update1CConnectionIndicator();
    try {
        const res = await fetch(`${API_BASE}/1c/auto-sync/trigger`, {
            method: "POST",
            headers: getAuthHeaders()
        });
        const json = await res.json();
        if (json.status === "success") {
            alert("✓ " + json.message + `\nEksport qilindi: ${json.result.exported_orders} ta buyurtma.`);
            loadC1Center();
            loadOrders();
            loadStock();
            loadSuppliers();
            loadDashboard();
        } else {
            alert("Xatolik: " + json.message);
        }
    } catch (e) {
        alert("Bog'lanishda xatolik: " + e.message);
    } finally {
        is1CSyncingCurrently = false;
        update1CConnectionIndicator();
    }
}

async function check1CConnection() {
    refresh1CConnectionNow();
}

// Har 15 soniyada 1C holati va baza yangiligini jonli tekshirish
setInterval(update1CConnectionIndicator, 15000);
update1CConnectionIndicator();

// ---------------- 8. Foydalanuvchilar va Xodimlar (User Management & RBAC) ----------------
let usersListCache = [];

function getRoleBadge(role) {
    switch (role) {
        case "admin": return `<span class="badge badge-success">👑 Boshqaruvchi / Admin</span>`;
        case "operator": return `<span class="badge badge-info">📊 Buxgalter</span>`;
        case "warehouse": return `<span class="badge badge-warning">🏭 Ombor mudiri</span>`;
        case "agent": return `<span class="badge badge-primary">🚚 Savdo agenti</span>`;
        case "driver": return `<span class="badge" style="background:#e0e7ff; color:#3730a3; border:1px solid #c7d2fe;">🚛 Ekspeditor / Haydovchi</span>`;
        case "technologist": return `<span class="badge" style="background:#fce7f3; color:#9d174d; border:1px solid #fbcfe8;">🥩 Sex texnologi / Usta</span>`;
        case "viewer": return `<span class="badge badge-warning">👁️ Auditor / Kuzatuvchi</span>`;
        default: return `<span class="badge badge-secondary">${role}</span>`;
    }
}

async function loadUsers() {
    try {
        const res = await fetch(`${API_BASE}/users`);
        const json = await res.json();
        const tbody = document.getElementById("users-table-body");
        if (!tbody) return;
        tbody.innerHTML = "";

        if (json.data && json.data.length > 0) {
            usersListCache = json.data;
            json.data.forEach((u, index) => {
                const tr = document.createElement("tr");
                const roleBadge = getRoleBadge(u.role);
                const permBadge = u.permission === "read_write" 
                    ? `<span class="badge-role badge-admin">✍️ To'liq huquq (Read/Write)</span>`
                    : `<span class="badge-role badge-viewer">🔒 Faqat ko'rish (Read-Only)</span>`;
                const statusBadge = u.is_active 
                    ? `<span style="color:#166534; font-weight:700;">● Faol</span>`
                    : `<span style="color:#991b1b; font-weight:700;">✕ Bloklangan</span>`;

                tr.innerHTML = `
                    <td>${index + 1}</td>
                    <td><strong style="color: #0b589c;">${u.username}</strong></td>
                    <td><strong>${u.full_name}</strong></td>
                    <td>${roleBadge}</td>
                    <td>${permBadge}</td>
                    <td>${statusBadge}</td>
                    <td style="font-size: 11px; color: #64748b;">${u.created_at || '-'}</td>
                    <td class="col-actions" style="text-align: center; white-space: nowrap;">
                        <button class="btn-secondary write-action" style="padding: 2px 8px; font-size: 11px; margin-right: 4px;" onclick="openEditUserModal(${u.id})">
                            ✏️ Tahrirlash
                        </button>
                        ${u.id !== 1 ? `
                            <button class="btn-secondary write-action" style="padding: 2px 8px; font-size: 11px; color: #dc2626; border-color: #fca5a5;" onclick="deleteUser(${u.id}, '${u.username}')">
                                🗑️ O'chirish
                            </button>
                        ` : `<span style="font-size: 10.5px; color: #94a3b8; font-style: italic;">Bosh admin</span>`}
                    </td>
                `;
                tbody.appendChild(tr);
            });
        } else {
            tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding: 20px;">Foydalanuvchilar topilmadi</td></tr>`;
        }
    } catch (e) {
        console.error("Foydalanuvchilarni yuklashda xatolik:", e);
    }
}

function transliterateToLogin(fullName) {
    if (!fullName) return "";
    const ruToEn = {
        'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'yo','ж':'j','з':'z','и':'i','й':'y','к':'k','л':'l','м':'m',
        'н':'n','о':'o','п':'p','р':'r','с':'s','т':'t','у':'u','ф':'f','х':'x','ц':'ts','ч':'ch','ш':'sh','щ':'sh',
        'ъ':'','ы':'i','ь':'','э':'e','ю':'yu','я':'ya','ў':'o','қ':'q','ғ':'g','ҳ':'h'
    };
    
    const parts = fullName.trim().toLowerCase().split(/\s+/);
    if (parts.length === 0 || !parts[0]) return "";
    
    const translitWord = (word) => {
        return word.split('').map(ch => ruToEn[ch] || ch).join('').replace(/[^a-z0-9]/g, '');
    };
    
    const surname = translitWord(parts[0]);
    if (parts.length > 1 && parts[1]) {
        const firstLetter = translitWord(parts[1]).charAt(0);
        if (firstLetter) {
            return `${surname}.${firstLetter}`;
        }
    }
    return surname;
}

function openNewUserModal() {
    document.getElementById("user-edit-id").value = "";
    document.getElementById("modal-user-title").textContent = "👤 Yangi Xodim Qo'shish";
    document.getElementById("user-input-username").value = "";
    document.getElementById("user-input-username").disabled = false;
    document.getElementById("user-input-password").value = "";
    document.getElementById("user-password-label").textContent = "Maxfiy parol *:";
    document.getElementById("user-password-hint").style.display = "none";
    document.getElementById("user-input-fullname").value = "";
    document.getElementById("user-input-role").value = "agent";
    document.getElementById("user-input-permission").value = "read_write";
    document.getElementById("user-status-group").style.display = "none";

    const fnInput = document.getElementById("user-input-fullname");
    if (fnInput && !fnInput.hasAutoLoginListener) {
        fnInput.addEventListener("input", (e) => {
            const editId = document.getElementById("user-edit-id").value;
            if (!editId) {
                const uInput = document.getElementById("user-input-username");
                uInput.value = transliterateToLogin(e.target.value);
            }
        });
        fnInput.hasAutoLoginListener = true;
    }

    openModal("modal-user");
}

function openEditUserModal(userId) {
    const user = usersListCache.find(u => u.id === userId);
    if (!user) return;

    document.getElementById("user-edit-id").value = user.id;
    document.getElementById("modal-user-title").textContent = `✏️ Xodimni Tahrirlash: ${user.full_name}`;
    document.getElementById("user-input-username").value = user.username;
    document.getElementById("user-input-username").disabled = true;
    document.getElementById("user-input-password").value = "";
    document.getElementById("user-password-label").textContent = "Yangi parol (ixtiyoriy):";
    document.getElementById("user-password-hint").style.display = "block";
    document.getElementById("user-input-fullname").value = user.full_name;
    document.getElementById("user-input-role").value = user.role;
    document.getElementById("user-input-permission").value = user.permission;
    document.getElementById("user-status-group").style.display = "block";
    document.getElementById("user-input-status").value = user.is_active ? "1" : "0";
    openModal("modal-user");
}

async function submitUserForm() {
    const editId = document.getElementById("user-edit-id").value;
    const username = document.getElementById("user-input-username").value.trim();
    const password = document.getElementById("user-input-password").value.trim();
    const fullName = document.getElementById("user-input-fullname").value.trim();
    const role = document.getElementById("user-input-role").value;
    const permission = document.getElementById("user-input-permission").value;
    const isActive = document.getElementById("user-input-status").value;

    if (!fullName) {
        alert("Xodimning to'liq ismini (F.I.Sh) kiriting!");
        return;
    }

    if (!editId) {
        // Yangi xodim
        if (!username || !password) {
            alert("Login va parolni kiriting!");
            return;
        }

        try {
            const res = await fetch(`${API_BASE}/users`, {
                method: "POST",
                headers: getAuthHeaders(),
                body: JSON.stringify({
                    username: username,
                    password: password,
                    full_name: fullName,
                    role: role,
                    permission: permission
                })
            });
            const text = await res.text();
            let json;
            try {
                json = JSON.parse(text);
            } catch (err) {
                if (res.status === 405) {
                    alert("⚠️ Внимание: Сервер запущен со старой версией в терминале. Пожалуйста, перезапустите сервер в терминале (нажмите Ctrl+C и запустите ./run.sh) или откройте http://localhost:8000");
                } else {
                    alert(`Ошибка сервера (${res.status}): ` + text.slice(0, 150));
                }
                return;
            }

            if (json.status === "success") {
                alert("✓ " + json.message);
                closeModal("modal-user");
                loadUsers();
            } else {
                alert("Ошибка: " + json.message);
            }
        } catch (e) {
            alert("Ошибка подключения к серверу: " + e.message);
        }
    } else {
        // Mavjud xodimni tahrirlash
        try {
            const payload = {
                full_name: fullName,
                role: role,
                permission: permission,
                is_active: parseInt(isActive)
            };
            if (password) {
                payload.password = password;
            }

            const res = await fetch(`${API_BASE}/users/${editId}`, {
                method: "PUT",
                headers: getAuthHeaders(),
                body: JSON.stringify(payload)
            });
            const text = await res.text();
            let json;
            try {
                json = JSON.parse(text);
            } catch (err) {
                alert(`Ошибка сервера (${res.status}): ` + text.slice(0, 150));
                return;
            }

            if (json.status === "success") {
                alert("✓ " + json.message);
                closeModal("modal-user");
                loadUsers();
            } else {
                alert("Ошибка: " + json.message);
            }
        } catch (e) {
            alert("Ошибка подключения к серверу: " + e.message);
        }
    }
}

async function deleteUser(userId, username) {
    if (userId === 1) {
        alert("Нельзя удалить главного Администратора!");
        return;
    }
    if (!confirm(`Вы действительно хотите удалить сотрудника '${username}'?`)) {
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/users/${userId}`, {
            method: "DELETE",
            headers: getAuthHeaders()
        });
        const text = await res.text();
        let json;
        try {
            json = JSON.parse(text);
        } catch (err) {
            alert(`Ошибка сервера (${res.status}): ` + text.slice(0, 150));
            return;
        }

        if (json.status === "success") {
            alert("✓ " + json.message);
            loadUsers();
        } else {
            alert("Ошибка: " + json.message);
        }
    } catch (e) {
        alert("Ошибка подключения к серверу: " + e.message);
    }
}

// ---------------- 20. Android PWA & Mobile Integratsiyasi ----------------
let deferredPwaPrompt = null;

if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
        navigator.serviceWorker.register('/service-worker.js')
            .then((reg) => console.log('[PWA] ServiceWorker muvaffaqiyatli faollashtirildi:', reg.scope))
            .catch((err) => console.warn('[PWA] ServiceWorker xatosi:', err));
    });
}

window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPwaPrompt = e;
    const banner = document.getElementById('pwa-install-banner');
    if (banner) {
        banner.style.display = 'flex';
    }
    console.log('[PWA] Android ilovani o\'rnatish taklifi tayyor');
});

function triggerPwaInstall() {
    if (deferredPwaPrompt) {
        deferredPwaPrompt.prompt();
        deferredPwaPrompt.userChoice.then((choiceResult) => {
            if (choiceResult.outcome === 'accepted') {
                console.log('[PWA] Foydalanuvchi ilovani o\'rnatishni qabul qildi');
                dismissPwaBanner();
            }
            deferredPwaPrompt = null;
        });
    } else {
        alert("📱 Android o'rnatish qo'llanmasi:\n\n1. Brauzeringizning (Chrome / Samsung) yuqori o'ng burchagidagi uch nuqta (⋮) menyusini bosing.\n2. 'Установить приложение' yoki 'Добавить на главный экран' (Add to Home screen) tugmasini tanlang.\n3. Dastur telefoningizga to'liq mustaqil ilova sifatida o'rnatiladi!");
    }
}

function dismissPwaBanner() {
    const banner = document.getElementById('pwa-install-banner');
    if (banner) banner.style.display = 'none';
}

function toggleMobileSidebar() {
    const sidebar = document.querySelector('.sidebar');
    if (sidebar) {
        sidebar.classList.toggle('mobile-open');
    }
}



