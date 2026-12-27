/* OSENT Search front-end logic: query submission, streaming, export. */
"use strict";

const searchButton = document.getElementById("searchButton");
const searchInput = document.getElementById("searchQuery");
const resultsContainer = document.querySelector(".results-container");
const resultsContent = document.getElementById("resultsContent");
const optionButtons = document.querySelectorAll(".option-btn");
const exportJsonButton = document.getElementById("exportJson");
const exportCsvButton = document.getElementById("exportCsv");

let activeType = "email";
let lastResult = null;

optionButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
        optionButtons.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeType = btn.dataset.type;
        searchInput.focus();
    });
});

searchButton.addEventListener("click", runSearch);
searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") runSearch();
});

exportJsonButton.addEventListener("click", () => downloadFile("osent-result.json", JSON.stringify(lastResult, null, 2), "application/json"));
exportCsvButton.addEventListener("click", () => {
    const rows = flatten(lastResult).map(([k, v]) => [k, String(v)]);
    const csv = [ ["field", "value"], ...rows ].map((r) => r.map(csvEscape).join(",")).join("\n");
    downloadFile("osent-result.csv", csv, "text/csv");
});

function csvEscape(value) {
    const s = String(value);
    return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}

function flatten(data, prefix = "") {
    const rows = [];
    if (Array.isArray(data)) {
        data.forEach((item) => rows.push(...flatten(item, prefix)));
    } else if (data && typeof data === "object") {
        for (const [key, value] of Object.entries(data)) {
            if (value && typeof value === "object") rows.push(...flatten(value, `${prefix}${key}.`));
            else rows.push([prefix + key, value]);
        }
    } else if (data !== null && data !== undefined) {
        rows.push([prefix.replace(/\.$/, ""), data]);
    }
    return rows;
}

function downloadFile(filename, content, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
}

function rememberResult(payload) {
    lastResult = payload;
    exportJsonButton.classList.remove("d-none");
    exportCsvButton.classList.remove("d-none");
}

function statusBadge(status) {
    const map = {
        found: "badge-found",
        not_found: "badge-not-found",
        error: "badge-error",
        rate_limited: "badge-error",
        link: "badge-link",
    };
    const label = { found: "موجود", not_found: "غير موجود", error: "خطأ", rate_limited: "حد الطلبات", link: "رابط" };
    return `<span class="status-badge ${map[status] || "badge-not-found"}">${label[status] || status}</span>`;
}

function renderKeyValue(title, value) {
    if (value === null || value === undefined || value === "") return "";
    return `<div class="result-item"><span class="result-key">${title}</span><span class="result-value">${value}</span></div>`;
}

function renderList(title, items, renderItem) {
    if (!items || !items.length) return "";
    const rows = items.map(renderItem).join("");
    return `<div class="result-group"><h3>${title}</h3>${rows}</div>`;
}

function renderChecks(checks) {
    return renderList("المصادر", checks || [], (c) => `
        <div class="result-item">
            <span class="result-key">${c.source}</span>
            <span class="result-value">${statusBadge(c.status)} ${c.url ? `<a href="${c.url}" target="_blank" rel="noopener noreferrer">فتح الرابط</a>` : ""}</span>
        </div>`);
}

function siteRow(r) {
    return `<div class="result-item">
        <span class="result-key">${r.name}${r.message ? ` <small class="result-note">${r.message}</small>` : ""}</span>
        <span class="result-value">${statusBadge(r.status)} ${r.status === "found" ? `<a href="${r.url}" target="_blank" rel="noopener noreferrer">زيارة الملف</a>` : ""}</span>
    </div>`;
}

function renderResults(type, result) {
    if (result.error) {
        return `<div class="result-error"><i class="fas fa-exclamation-triangle"></i> ${result.message || result.error}</div>`;
    }

    switch (type) {
        case "username": {
            const head = renderKeyValue("اسم المستخدم", result.username) +
                renderKeyValue("عدد المنصات المفحوصة", result.total_checked) +
                renderKeyValue("الحسابات الموجودة", result.found_count);
            return head + renderList("النتائج", result.results, siteRow);
        }
        case "person": {
            const head = renderKeyValue("الاسم", result.name) +
                renderKeyValue("أسماء المستخدمين المشتقة", (result.derived_usernames || []).join(" / ")) +
                renderKeyValue("الحسابات المطابقة", result.found_count);
            const found = renderList("حسابات مطابقة", result.found, (f) => `
                <div class="result-item">
                    <span class="result-key">${f.name} (${f.derived_username})</span>
                    <span class="result-value"><a href="${f.url}" target="_blank" rel="noopener noreferrer">زيارة الملف</a></span>
                </div>`);
            const links = renderList("روابط البحث", result.search_links, (l) => `
                <div class="result-item">
                    <span class="result-key">${l.engine}</span>
                    <span class="result-value"><a href="${l.url}" target="_blank" rel="noopener noreferrer">بحث</a></span>
                </div>`);
            return head + found + links;
        }
        case "email": {
            const head = renderKeyValue("البريد", result.email) +
                renderKeyValue("النطاق", result.domain) +
                renderKeyValue("النتائج الإيجابية", result.found_count);
            return head + renderChecks(result.checks);
        }
        case "phone": {
            const head = renderKeyValue("الرقم الدولي", result.e164) +
                renderKeyValue("الدولة", result.country) +
                renderKeyValue("مشغل الاتصالات", result.carrier || "غير معروف") +
                renderKeyValue("المنطقة الزمنية", (result.timezones || []).join(", "));
            return head + renderChecks(result.checks);
        }
        case "mac": {
            return renderKeyValue("العنوان", result.address) +
                renderKeyValue("الشركة المصنعة", result.vendor) +
                renderKeyValue("OUI", result.oui) +
                renderKeyValue("الحالة", result.status) +
                renderKeyValue("الرسالة", result.message);
        }
        case "ip": {
            const geo = renderKeyValue("الدولة", result.country) +
                renderKeyValue("المدينة", result.city) +
                renderKeyValue("ISP", result.isp) +
                renderKeyValue("التنظيم", result.organization) +
                renderKeyValue("AS", result.as_number) +
                renderKeyValue("المنطقة الزمنية", result.timezone) +
                renderKeyValue("Reverse DNS", result.reverse_dns) +
                renderKeyValue("بروكسي", result.proxy) +
                renderKeyValue("استضافة", result.hosting);
            const links = renderList("فحص السمعة", result.reputation_links, (l) => `
                <div class="result-item">
                    <span class="result-key">${l.source}</span>
                    <span class="result-value"><a href="${l.url}" target="_blank" rel="noopener noreferrer">فتح</a></span>
                </div>`);
            return geo + links;
        }
        case "ipv6": {
            const net = result.network || {};
            return renderKeyValue("العنوان الموسع", net.expanded) +
                renderKeyValue("النطاق", net.scope) +
                renderKeyValue("الفئة", net.network_class) +
                renderKeyValue("IPv4 مدمج", net.ipv4_mapped) +
                renderKeyValue("ISP", (result.geolocation || {}).isp);
        }
        case "bitcoin": {
            const txs = renderList("أحدث المعاملات", result.recent_transactions, (tx) => `
                <div class="result-item">
                    <span class="result-key">${tx.hash ? tx.hash.slice(0, 16) + "…" : ""}</span>
                    <span class="result-value">${tx.total_output_btc} BTC</span>
                </div>`);
            return renderKeyValue("العنوان", result.address) +
                renderKeyValue("النوع", result.chain) +
                renderKeyValue("الرصيد الحالي", result.final_balance_btc + " BTC") +
                renderKeyValue("إجمالي المستلم", result.total_received_btc + " BTC") +
                renderKeyValue("إجمالي المرسل", result.total_sent_btc + " BTC") +
                renderKeyValue("عدد المعاملات", result.transaction_count) + txs;
        }
        case "website": {
            const whois = result.whois || {};
            const info = renderKeyValue("العنوان", result.url) +
                renderKeyValue("العنوان (Title)", result.title) +
                renderKeyValue("الخادم", result.server) +
                renderKeyValue("HTTPS", result.https) +
                renderKeyValue("المسجل", whois.registrar) +
                renderKeyValue("تاريخ الإنشاء", whois.creation_date) +
                renderKeyValue("البريد في الصفحة", (result.emails || []).join(", ")) +
                renderKeyValue("صفحات الدخول", (result.login_pages || []).join(", ")) +
                renderKeyValue("روبوتس", (result.robots_txt || {}).status);
            const robots = renderList("robots.txt", (result.robots_txt || {}).entries, (e) => `<div class="result-item"><code>${e}</code></div>`);
            return info + robots;
        }
        case "company": {
            const matches = renderList("نتائج مطابقة", result.matches, (m) => `
                <div class="result-item">
                    <span class="result-key">${m.name || ""}</span>
                    <span class="result-value">${m.domain || ""}</span>
                </div>`);
            const links = renderList("سجلات الأعمال", result.registry_links, (l) => `
                <div class="result-item">
                    <span class="result-key">${l.source}</span>
                    <span class="result-value"><a href="${l.url}" target="_blank" rel="noopener noreferrer">فتح</a></span>
                </div>`);
            return renderKeyValue("الشركة", result.company) + matches + links;
        }
        default:
            return renderList("", [result], (r) => `<div class="result-item"><pre>${JSON.stringify(r, null, 2)}</pre></div>`);
    }
}

async function runSearch() {
    const query = searchInput.value.trim();
    if (!query) {
        resultsContainer.classList.remove("d-none");
        resultsContent.innerHTML = '<div class="result-error">الرجاء إدخال قيمة للبحث.</div>';
        return;
    }

    resultsContainer.classList.remove("d-none");
    searchButton.disabled = true;
    exportJsonButton.classList.add("d-none");
    exportCsvButton.classList.add("d-none");
    lastResult = null;

    try {
        if (activeType === "username") {
            await runStreamingSearch(query);
        } else {
            resultsContent.innerHTML = '<div class="loading"><i class="fas fa-spinner fa-spin"></i> جارٍ البحث…</div>';
            const response = await fetch("/api/search", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ query, type: activeType }),
            });
            const data = await response.json();
            if (data.error) {
                resultsContent.innerHTML = `<div class="result-error"><i class="fas fa-exclamation-triangle"></i> ${data.message || data.error}</div>`;
                return;
            }
            rememberResult(data);
            resultsContent.innerHTML = renderResults(data.type, data.result);
        }
    } catch (err) {
        resultsContent.innerHTML = `<div class="result-error">تعذر الاتصال بالخادم: ${err.message}</div>`;
    } finally {
        searchButton.disabled = false;
    }
}

async function runStreamingSearch(query) {
    const response = await fetch("/api/search/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, type: "username" }),
    });
    if (!response.ok) {
        const data = await response.json().catch(() => ({ message: "HTTP " + response.status }));
        resultsContent.innerHTML = `<div class="result-error"><i class="fas fa-exclamation-triangle"></i> ${data.message || data.error}</div>`;
        return;
    }

    const head = document.createElement("div");
    head.innerHTML = `<div class="loading"><i class="fas fa-spinner fa-spin"></i> جارٍ فحص المنصات…</div>`;
    const list = document.createElement("div");
    list.className = "result-group";
    list.innerHTML = "<h3>النتائج المباشرة</h3>";
    resultsContent.innerHTML = "";
    resultsContent.append(head, list);

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let summary = null;

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        let separator;
        while ((separator = buffer.indexOf("\n\n")) !== -1) {
            const block = buffer.slice(0, separator);
            buffer = buffer.slice(separator + 2);
            const event = parseSseBlock(block);
            if (!event) continue;
            if (event.event === "site") {
                list.insertAdjacentHTML("beforeend", siteRow(event.data));
            } else if (event.event === "summary") {
                summary = event.data;
            }
        }
    }

    if (summary) {
        rememberResult({ type: "username", query, result: summary });
        resultsContent.innerHTML = renderResults("username", summary);
    }
}

function parseSseBlock(block) {
    let event = null;
    let data = "";
    for (const line of block.split("\n")) {
        if (line.startsWith("event: ")) event = line.slice(7).trim();
        else if (line.startsWith("data: ")) data += line.slice(6);
    }
    if (!event) return null;
    try {
        return { event, data: JSON.parse(data || "{}") };
    } catch {
        return { event, data: {} };
    }
}
