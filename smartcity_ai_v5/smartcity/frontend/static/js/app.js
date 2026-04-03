/**
 * SmartCity AI v5.0 — app.js
 * ────────────────────────────
 * All API calls use fetch() against the FastAPI backend at /api/*
 * SSE real-time alerts stream from /api/alerts/stream
 */

const API = "";   // same-origin; change to "http://localhost:5000" for dev

// ════════════════════════════════════════════════════════════
//  NAVIGATION
// ════════════════════════════════════════════════════════════
document.addEventListener("DOMContentLoaded", () => {
    initNavigation();
    initClock();
    initCityPicker();
    initUploadZone();
    initConfSlider();
    initButtons();
    initSSE();
    initPredictInputs();
});

function initNavigation() {
    const navItems = document.querySelectorAll(".nav-item[data-target]");
    navItems.forEach(item => {
        item.addEventListener("click", e => {
            e.preventDefault();
            navItems.forEach(n => n.classList.remove("active"));
            item.classList.add("active");

            document.querySelectorAll(".view").forEach(s => {
                s.classList.remove("active");
                s.classList.add("hidden");
            });

            const target = document.getElementById(item.dataset.target);
            if (target) {
                target.classList.remove("hidden");
                setTimeout(() => target.classList.add("active"), 10);
            }
        });
    });
}

// ════════════════════════════════════════════════════════════
//  SYSTEM CLOCK
// ════════════════════════════════════════════════════════════
function initClock() {
    const el = document.getElementById("system-time");
    if (!el) return;
    const tick = () => {
        el.textContent = new Date().toLocaleTimeString("en-IN", { hour12: false });
    };
    tick();
    setInterval(tick, 1000);
}

// ════════════════════════════════════════════════════════════
//  CITY PICKER
// ════════════════════════════════════════════════════════════
let currentCity = "Udaipur";
let stateCitiesMap = {};

async function initCityPicker() {
    try {
        const res  = await fetch(`${API}/api/weather/cities`);
        const data = await res.json();

        const stateSelect = document.getElementById("state-selector");
        const citySelect  = document.getElementById("city-selector");

        // Use the backend's state -> cities mapping if available
        stateCitiesMap = data.state_cities || {};
        const statesArr = Object.keys(stateCitiesMap).sort() || data.states.sort() || [];

        const allOpt = new Option("All India", "All India");
        stateSelect.add(allOpt);
        statesArr.forEach(st => stateSelect.add(new Option(st, st)));

        // Default to Rajasthan
        stateSelect.value = "Rajasthan";

        // Populate cities
        await populateCities(stateSelect.value, citySelect);

        // Set default city
        citySelect.value = "Udaipur";
        currentCity = "Udaipur";
        updateHeaderCity("Udaipur");

        stateSelect.addEventListener("change", async () => {
            await populateCities(stateSelect.value, citySelect);
            fetchAllData();
        });
        citySelect.addEventListener("change", () => {
            currentCity = citySelect.value;
            updateHeaderCity(currentCity);
            fetchAllData();
        });

        document.getElementById("btn-fetch-city").addEventListener("click", fetchAllData);

        // Initial data load
        fetchAllData();

        // Auto-refresh every 5 minutes
        setInterval(fetchAllData, 5 * 60 * 1000);

    } catch (err) {
        console.error("City picker init failed:", err);
        // Still try to load data for default city
        fetchAllData();
    }
}

async function populateCities(state, citySelect) {
    citySelect.innerHTML = "";

    let cities = [];
    if (state && state !== "All India" && stateCitiesMap[state]) {
        cities = stateCitiesMap[state];
    } else {
        // Flatten all cities if "All India" is selected
        Object.values(stateCitiesMap).forEach(list => cities.push(...list));
        // Remove duplicates and sort
        cities = [...new Set(cities)];
    }

    cities.sort().forEach(c => citySelect.add(new Option(c, c)));

    // Smart default city
    const defaults = { "Rajasthan": "Udaipur", "Maharashtra": "Mumbai", "Karnataka": "Bengaluru", "Delhi": "New Delhi", "Gujarat": "Ahmedabad", "Tamil Nadu": "Chennai" };
    if (defaults[state] && cities.includes(defaults[state])) {
        citySelect.value = defaults[state];
    } else if (cities.length > 0) {
        citySelect.value = cities[0];
    }
    currentCity = citySelect.value;
}

function updateHeaderCity(city) {
    const el = document.getElementById("hdr-city");
    if (el) el.textContent = city;
    const cn = document.getElementById("dash-city-name");
    if (cn) cn.textContent = city;
    const cc = document.getElementById("cong-city-name");
    if (cc) cc.textContent = city;
}

// ════════════════════════════════════════════════════════════
//  MASTER DATA FETCH
// ════════════════════════════════════════════════════════════
function fetchAllData() {
    const city = currentCity || "Udaipur";
    fetchWeather(city);
    fetchTraffic(city);
    fetchWaste(city);
}

// ── Weather ──────────────────────────────────────────────────
async function fetchWeather(city) {
    try {
        const res  = await fetch(`${API}/api/weather?city=${encodeURIComponent(city)}`);
        const data = await res.json();
        updateWeatherUI(data);
    } catch (err) {
        console.error("Weather fetch error:", err);
    }
}

function updateWeatherUI(d) {
    if (!d) return;

    // KPI strip
    setTextContent("kpi-temp",    `${d.temperature}°C`);
    setTextContent("kpi-cond",    d.condition || "--");
    setTextContent("kpi-hum",     `${d.humidity}%`);
    setTextContent("kpi-dew",     `Dew ${d.dew_point}°C`);
    setTextContent("kpi-aqi",     d.aqi);
    setTextContent("kpi-aqi-lbl", d.aqi_label);
    setTextContent("kpi-wind",    `${d.wind_speed} km/h`);
    setTextContent("kpi-wind-dir",`Dir ${d.wind_dir}°`);

    // Dashboard AQI ring
    setTextContent("dash-aqi-val",   d.aqi);
    setTextContent("dash-aqi-label", d.aqi_label);
    setTextContent("dash-pm25",      d.pm25);
    styleAqiRing(d.aqi);

    // Environment page
    setTextContent("env-temp",     d.temperature);
    setTextContent("env-aqi",      d.aqi);
    setTextContent("env-humidity", d.humidity);
    setTextContent("env-uv",       d.uv_index);
    setTextContent("env-uv-lbl",   d.uv_label);
    setTextContent("env-hi",       `Heat index: ${d.heat_index}°C`);
    setTextContent("env-dew",      `Dew point: ${d.dew_point}°C`);
    setTextContent("env-condition", d.condition);
    setTextContent("env-wind",     `${d.wind_speed} km/h`);
    setTextContent("env-feels",    `${d.feels_like}°C`);
    setTextContent("env-source",   d.source);

    const humBar = document.getElementById("hum-bar");
    if (humBar) humBar.style.width = `${d.humidity}%`;

    // AQI bars
    updateAqiBars(d.aqi);

    // Banner
    setTextContent("env-banner-title", `${d.condition} over ${d.city}`);
    setTextContent("env-banner-sub",   `${d.state} · Updated ${d.at} · Source: ${d.source}`);

    // Detail table
    setTextContent("ed-city",     d.city);
    setTextContent("ed-state",    d.state);
    setTextContent("ed-coords",   `${d.lat}°N  ${d.lon}°E`);
    setTextContent("ed-elev",     `${d.elev} m`);
    setTextContent("ed-time",     d.at);
    setTextContent("ed-pressure", `${d.pressure} hPa`);
    setTextContent("ed-cloud",    `${d.cloud_cover}%`);
    setTextContent("ed-rain",     `${d.rain_mm} mm`);
    setTextContent("ed-pm25",     `${d.pm25} μg/m³`);
    setTextContent("ed-pm10",     `${d.pm10} μg/m³`);

    // Auto-fill predict inputs
    const inTemp = document.getElementById("in-temp");
    const inHum  = document.getElementById("in-hum");
    if (inTemp && d.temperature) inTemp.value = d.temperature;
    if (inHum  && d.humidity)    inHum.value  = d.humidity;
    const hint = document.getElementById("autofill-hint");
    if (hint) hint.classList.remove("hidden");
}

function styleAqiRing(aqi) {
    const ring = document.getElementById("dash-aqi-ring");
    if (!ring) return;
    let color = "var(--neon-green)";
    if (aqi > 100) color = "var(--neon-red)";
    else if (aqi > 50) color = "var(--neon-amber)";
    ring.style.borderColor = color;
    ring.style.boxShadow = `0 0 20px ${color}33`;
}

function updateAqiBars(aqi) {
    const bars = document.querySelectorAll("#aqi-bars-row .ab");
    const filled = aqi <= 50 ? 1 : aqi <= 100 ? 2 : aqi <= 150 ? 3 : aqi <= 200 ? 4 : 5;
    const colorClass = aqi <= 50 ? "" : aqi <= 100 ? "amber" : "red";
    bars.forEach((b, i) => {
        b.className = "ab" + (i < filled ? ` active ${colorClass}` : "");
    });
}

// ── Traffic ──────────────────────────────────────────────────
async function fetchTraffic(city) {
    try {
        const res  = await fetch(`${API}/api/traffic?city=${encodeURIComponent(city)}`);
        const data = await res.json();
        updateTrafficUI(data);
    } catch (err) {
        console.error("Traffic fetch error:", err);
    }
}

function updateTrafficUI(d) {
    if (!d) return;
    const density = d.congestion_pct || d.density || "Low";
    const pct     = d.density_pct || 0;

    // KPI
    setTextContent("kpi-traffic",  density);
    setTextContent("kpi-rush",     d.is_rush_hour ? "⚡ Rush Hour" : "Normal flow");

    // Dashboard module
    const badge = document.getElementById("dash-traffic-density");
    if (badge) {
        badge.textContent = density;
        badge.className = `density-badge ${density.toUpperCase()}`;
    }
    const bar = document.getElementById("dash-traffic-bar");
    if (bar) {
        bar.style.width = `${pct}%`;
        bar.style.background = pct > 70 ? "var(--neon-red)" : pct > 45 ? "var(--neon-amber)" : "var(--neon-cyan)";
    }
    setTextContent("dash-rush-hint", d.is_rush_hour ? "⚡ Rush hour active" : `Score: ${d.score} pts`);

    // Congestion card in traffic view
    setTextContent("cong-density", density);
    setTextContent("cong-score",   d.score);
    setTextContent("cong-rush",    d.is_rush_hour ? "YES" : "NO");
    const congBar = document.getElementById("cong-bar");
    if (congBar) {
        congBar.style.width = `${pct}%`;
        congBar.style.background = pct > 70 ? "var(--neon-red)" : pct > 45 ? "var(--neon-amber)" : "var(--neon-cyan)";
    }
}

// ── Waste ─────────────────────────────────────────────────────
async function fetchWaste(city) {
    try {
        const res  = await fetch(`${API}/api/waste?city=${encodeURIComponent(city)}`);
        const data = await res.json();
        updateWasteUI(data);
    } catch (err) {
        console.error("Waste fetch error:", err);
    }
}

function updateWasteUI(d) {
    if (!d) return;
    const bins = d.bins || [];

    const total  = bins.length;
    const full   = bins.filter(b => ["FULL","CRITICAL"].includes(b.status)).length;
    const half   = bins.filter(b => b.status === "HALF").length;
    const empty  = bins.filter(b => ["EMPTY","QUARTER"].includes(b.status)).length;

    setTextContent("kpi-bins",     full);
    setTextContent("kpi-bins-sub", `of ${total} total`);
    setTextContent("wkpi-total",   total);
    setTextContent("wkpi-full",    full);
    setTextContent("wkpi-half",    half);
    setTextContent("wkpi-empty",   empty);

    // Dashboard waste alert
    const alertEl = document.getElementById("dash-waste-alert");
    if (alertEl) {
        if (full > 0) {
            alertEl.className = "inline-alert warn";
            alertEl.innerHTML = `<strong>⚠️ ${full} Bin(s) Full</strong><br>Immediate collection suggested`;
        } else {
            alertEl.className = "inline-alert ok";
            alertEl.innerHTML = `<strong>✅ All nominal</strong><br>Sectors below critical load`;
        }
    }

    // Bin cards
    renderBinCards(bins);

    // Zone bars
    renderZoneBars(d.zones || {});
}

function renderBinCards(bins) {
    const container = document.getElementById("bin-container");
    if (!container) return;

    container.innerHTML = bins.map(b => {
        const colorMap = { CRITICAL: "red", FULL: "red", HALF: "yellow", QUARTER: "green", EMPTY: "green" };
        const color    = colorMap[b.status] || "green";
        const barColor = { red: "#EF4444", yellow: "#FCD34D", green: "var(--neon-green)" }[color];
        const isCrit   = ["FULL","CRITICAL"].includes(b.status);
        return `
        <div class="bin-card ${isCrit ? "critical-bin" : ""}">
            <div class="bc-header">
                <span class="bin-icon ${color}">🗑️</span>
                <span class="badge-sm ${color}">${b.status}</span>
            </div>
            <div class="bin-name">${b.zone.split(" ").slice(0,2).join(" ")}</div>
            <div class="bin-zone">${b.loc}</div>
            <div class="progress-bar mb-2">
                <div class="progress" style="width:${b.fill}%;background:${barColor}"></div>
            </div>
            <div class="flex-between">
                <small>${b.fill.toFixed(0)}% Capacity</small>
                <small class="${isCrit ? "text-red" : ""}">${isCrit ? "Critical" : b.fill > 50 ? "Rising" : "Optimal"}</small>
            </div>
        </div>`;
    }).join("");
}

function renderZoneBars(zones) {
    const container = document.getElementById("zone-bars");
    if (!container) return;
    container.innerHTML = Object.entries(zones).map(([zone, pct]) => {
        const color = pct >= 80 ? "#EF4444" : pct >= 50 ? "#FCD34D" : "var(--neon-green)";
        return `
        <div class="zone-bar-row">
            <div class="zone-bar-label">${zone}</div>
            <div class="zone-bar-track">
                <div class="zone-bar-fill" style="width:${pct}%;background:${color}"></div>
            </div>
            <div class="zone-bar-pct" style="color:${color}">${pct.toFixed(0)}%</div>
        </div>`;
    }).join("");
}

// ════════════════════════════════════════════════════════════
//  YOLO IMAGE UPLOAD
// ════════════════════════════════════════════════════════════
let selectedFile = null;
const detectionHistory = [];

function initUploadZone() {
    const zone      = document.getElementById("upload-zone");
    const fileInput = document.getElementById("file-input");
    if (!zone || !fileInput) return;

    zone.addEventListener("click", () => fileInput.click());
    zone.addEventListener("dragover", e => { e.preventDefault(); zone.classList.add("drag-over"); });
    zone.addEventListener("dragleave", () => zone.classList.remove("drag-over"));
    zone.addEventListener("drop", e => {
        e.preventDefault();
        zone.classList.remove("drag-over");
        const file = e.dataTransfer.files[0];
        if (file) handleFileSelect(file);
    });

    fileInput.addEventListener("change", () => {
        if (fileInput.files[0]) handleFileSelect(fileInput.files[0]);
    });
}

function handleFileSelect(file) {
    selectedFile = file;
    const zone = document.getElementById("upload-zone");
    zone.classList.add("has-file");
    zone.querySelector("p").innerHTML = `📎 <strong>${file.name}</strong> (${(file.size/1024).toFixed(0)} KB)`;

    // Preview
    const reader = new FileReader();
    reader.onload = e => {
        const img = document.getElementById("annotated-img");
        const ph  = document.getElementById("image-placeholder");
        if (img && ph) {
            img.src = e.target.result;
            img.classList.remove("hidden");
            ph.classList.add("hidden");
        }
    };
    reader.readAsDataURL(file);

    const btn = document.getElementById("btn-detect");
    if (btn) btn.disabled = false;
}

function resizeImageBeforeUpload(file, maxWidth, maxHeight, quality) {
    return new Promise((resolve, reject) => {
        if (!file.type.startsWith("image/")) {
            resolve(file);
            return;
        }
        const reader = new FileReader();
        reader.readAsDataURL(file);
        reader.onload = event => {
            const img = new Image();
            img.src = event.target.result;
            img.onload = () => {
                let width = img.width;
                let height = img.height;
                
                if (width > maxWidth || height > maxHeight) {
                    if (width > height) {
                        height = Math.round((height * maxWidth) / width);
                        width = maxWidth;
                    } else {
                        width = Math.round((width * maxHeight) / height);
                        height = maxHeight;
                    }
                } else {
                    resolve(file); // No resize needed
                    return;
                }
                
                const canvas = document.createElement("canvas");
                canvas.width = width;
                canvas.height = height;
                const ctx = canvas.getContext("2d");
                ctx.drawImage(img, 0, 0, width, height);
                
                canvas.toBlob((blob) => {
                    resolve(new File([blob], file.name, {
                        type: 'image/jpeg',
                        lastModified: Date.now()
                    }));
                }, 'image/jpeg', quality);
            };
            img.onerror = error => reject(error);
        };
        reader.onerror = error => reject(error);
    });
}

function initConfSlider() {
    const slider = document.getElementById("conf-slider");
    const valEl  = document.getElementById("conf-val");
    if (!slider || !valEl) return;
    slider.addEventListener("input", () => valEl.textContent = parseFloat(slider.value).toFixed(2));
}

async function runDetection() {
    if (!selectedFile) return;
    const btn = document.getElementById("btn-detect");
    setButtonLoading(btn, "🔍 Detecting…");

    try {
        let uploadFile = selectedFile;
        // Resize if larger than 2MB and is an image
        if (uploadFile.size > 2 * 1024 * 1024 && uploadFile.type.startsWith("image/")) {
            console.log("Resizing large image...");
            uploadFile = await resizeImageBeforeUpload(uploadFile, 1920, 1920, 0.85);
        }
        
        // Strict guard against huge payloads (413 avoidance)
        if (uploadFile.size > 10 * 1024 * 1024) {
            alert("File is too large! Please upload a file smaller than 10MB.");
            resetButton(btn, "🔍 Run Detection");
            return;
        }

        const formData = new FormData();
        formData.append("file", uploadFile);
        formData.append("conf", document.getElementById("conf-slider").value);
        formData.append("city", currentCity);

        const res  = await fetch(`${API}/api/traffic/detect`, { method: "POST", body: formData });
        const data = await res.json();

        if (res.status === 413) throw new Error("File too large for backend processing.");
        if (data.error) throw new Error(data.error);

        // Show annotated image
        const img     = document.getElementById("annotated-img");
        const overlay = document.getElementById("img-overlay");
        if (img && data.annotated_image) {
            img.src = `data:image/jpeg;base64,${data.annotated_image}`;
            img.classList.remove("hidden");
            document.getElementById("image-placeholder").classList.add("hidden");
        }
        if (overlay) {
            overlay.classList.remove("hidden");
            setTextContent("img-density-text", `${data.density} DENSITY`);
            setTextContent("img-time-text",     `🕐 ${data.at}`);
        }

        // Results panel
        renderDetectionResults(data);

        // Add to history
        addDetectionHistory(data);

    } catch (err) {
        console.error("Detection error:", err);
        alert(`Detection failed: ${err.message}`);
    } finally {
        resetButton(btn, "🔍 Run Detection");
    }
}

function renderDetectionResults(data) {
    const panel = document.getElementById("detection-results");
    if (!panel) return;
    panel.classList.remove("hidden");

    const badge = document.getElementById("det-density-badge");
    if (badge) {
        badge.textContent = `${densityEmoji(data.density)} ${data.density}`;
        badge.className = `det-density ${data.density}`;
    }
    setTextContent("det-source",  `Source: ${data.source}`);
    setTextContent("det-score",   data.score);

    // Count chips
    const counts = document.getElementById("det-counts");
    if (counts && data.counts) {
        counts.innerHTML = Object.entries(data.counts)
            .filter(([,v]) => v > 0)
            .map(([k,v]) => `<span class="count-chip">🚗 ${k}: ${v}</span>`)
            .join("");
    }

    // Suggestions
    const sugBox = document.getElementById("det-suggestions");
    if (sugBox && data.suggestions) {
        sugBox.innerHTML = data.suggestions.map(s => `<div class="sug-item">${s}</div>`).join("");
    }
}

function addDetectionHistory(data) {
    detectionHistory.unshift(data);
    const list = document.getElementById("history-list");
    if (!list) return;

    list.innerHTML = detectionHistory.slice(0, 20).map(d => `
        <div class="history-item">
            <span>${densityEmoji(d.density)} ${d.density}</span>
            <span style="color:var(--text-muted)">${d.total} vehicles · score ${d.score}</span>
            <span style="color:var(--text-dim)">${d.at}</span>
        </div>
    `).join("");
}

function densityEmoji(d) {
    return d === "HIGH" ? "🔴" : d === "MEDIUM" ? "🟡" : "🟢";
}

// ════════════════════════════════════════════════════════════
//  ML PREDICT
// ════════════════════════════════════════════════════════════
function initPredictInputs() {
    // Already handled via inline oninput; nothing extra needed
}

async function runPredict() {
    const btn = document.getElementById("btn-run-predict");
    setButtonLoading(btn, "⚡ Predicting…");

    const body = {
        traffic_volume:    parseInt(document.getElementById("in-tv").value),
        temperature:       parseFloat(document.getElementById("in-temp").value),
        humidity:          parseFloat(document.getElementById("in-hum").value),
        population:        parseInt(document.getElementById("in-pop").value),
        hour:              parseInt(document.getElementById("in-hr").value),
        is_weekend:        document.getElementById("in-we").checked,
        weather_condition: document.getElementById("in-wc").value,
        road_quality:      document.getElementById("in-rq").value,
    };

    try {
        const res  = await fetch(`${API}/api/predict`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        const data = await res.json();
        renderPredictResult(data);
    } catch (err) {
        console.error("Predict error:", err);
    } finally {
        resetButton(btn, "⚡ Predict Resource Need");
    }
}

function renderPredictResult(data) {
    document.getElementById("predict-empty")?.classList.add("hidden");
    const out = document.getElementById("predict-output");
    if (!out) return;
    out.classList.remove("hidden");

    // Density display
    const display = document.getElementById("pred-density-display");
    if (display) {
        const emoji = { HIGH: "🔴", MEDIUM: "🟡", LOW: "🟢" }[data.density] || "";
        display.textContent = `${emoji} ${data.density} RESOURCE NEED`;
        display.className = `density-display ${data.density}`;
    }

    setTextContent("pred-explanation", data.explanation || "");
    setTextContent("pred-model-type",  `Model: ${data.model_type} · ${data.at}`);

    // Probability bars
    const probs = document.getElementById("pred-probs");
    if (probs) {
        probs.innerHTML = Object.entries(data.probabilities)
            .sort((a,b) => b[1]-a[1])
            .map(([cls, p]) => {
                const pct = (p * 100).toFixed(1);
                const color = { HIGH: "#EF4444", MEDIUM: "#FBBF24", LOW: "#00FF66" }[cls] || "#60A5FA";
                return `<div class="prob-row">
                    <div class="prob-label"><span>${cls}</span><span>${pct}%</span></div>
                    <div class="prob-track"><div class="prob-fill" style="width:${pct}%;background:${color}"></div></div>
                </div>`;
            }).join("");
    }

    // Feature importance
    const fi = document.getElementById("pred-fi");
    if (fi && data.feature_importance && Object.keys(data.feature_importance).length > 0) {
        fi.innerHTML = Object.entries(data.feature_importance)
            .sort((a,b) => b[1]-a[1])
            .slice(0, 6)
            .map(([name, val]) => {
                const pct = (val * 100).toFixed(1);
                return `<div class="prob-row">
                    <div class="prob-label"><span>${name}</span><span>${pct}%</span></div>
                    <div class="prob-track"><div class="prob-fill" style="width:${pct}%;background:var(--neon-cyan)"></div></div>
                </div>`;
            }).join("");
    }
}

// ════════════════════════════════════════════════════════════
//  SSE REAL-TIME ALERTS (BONUS FEATURE)
// ════════════════════════════════════════════════════════════
let alertCount = 0;

function initSSE() {
    try {
        const es = new EventSource(`${API}/api/alerts/stream`);
        es.onmessage = e => {
            const data = JSON.parse(e.data);
            if (data.type === "connected") return;
            showAlert(data);
        };
        es.onerror = () => {
            // SSE failed (backend not running) — ignore gracefully
        };
    } catch (e) { /* ignore */ }
}

function showAlert(alert) {
    alertCount++;
    const bar     = document.getElementById("alert-bar");
    const barText = document.getElementById("alert-bar-text");
    const bell    = document.getElementById("bell-count");

    if (barText) barText.textContent = `${alert.severity === "HIGH" ? "🚨" : "⚠️"} ${alert.title} — ${alert.body}`;
    if (bar)     bar.classList.remove("hidden");
    if (bell) {
        bell.textContent = alertCount;
        bell.classList.remove("hidden");
    }
}

// ════════════════════════════════════════════════════════════
//  BUTTONS
// ════════════════════════════════════════════════════════════
function initButtons() {
    document.getElementById("btn-detect")?.addEventListener("click", runDetection);
    document.getElementById("btn-run-predict")?.addEventListener("click", runPredict);

    document.getElementById("btn-predict-traffic")?.addEventListener("click", () => {
        // Navigate to traffic view
        document.querySelector(".nav-item[data-target='traffic']")?.click();
    });
    document.getElementById("btn-refresh-env")?.addEventListener("click", () => fetchWeather(currentCity));
    document.getElementById("env-refresh-btn")?.addEventListener("click",  () => fetchWeather(currentCity));

    document.getElementById("btn-schedule-pickup")?.addEventListener("click", schedulePickup);
    document.getElementById("waste-sch-btn")?.addEventListener("click", schedulePickup);
}

async function schedulePickup() {
    const btn = document.getElementById("btn-schedule-pickup") || document.getElementById("waste-sch-btn");
    setButtonLoading(btn, "🚛 Dispatching…");
    try {
        const res  = await fetch(`${API}/api/waste/dispatch?city=${encodeURIComponent(currentCity)}`, { method: "POST" });
        const data = await res.json();
        alert(`✅ Truck dispatched! ${data.cleared} bins scheduled for pickup. ETA ~${data.eta_minutes} min.`);
        setTimeout(() => fetchWaste(currentCity), 500);
    } catch (e) {
        alert("Could not dispatch — backend unreachable.");
    } finally {
        resetButton(btn, "🚛 Schedule Pickup");
    }
}

// ════════════════════════════════════════════════════════════
//  UTILITIES
// ════════════════════════════════════════════════════════════
function setTextContent(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value ?? "--";
}

function setButtonLoading(btn, text) {
    if (!btn) return;
    btn._orig = btn.innerHTML;
    btn.innerHTML = `<span class="spin">⟳</span> ${text}`;
    btn.disabled = true;
}

function resetButton(btn, text) {
    if (!btn) return;
    btn.innerHTML = btn._orig || text;
    btn.disabled = false;
    // Flash success
    const orig = btn.style.background;
    btn.style.background = "rgba(0,255,102,.2)";
    setTimeout(() => { btn.style.background = orig; }, 400);
}
