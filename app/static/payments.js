
"use strict";

/*
 * BillFlow - Payment Management Dashboard
 * Milestone 2 - Task 3
 */

const TOKEN_KEY = "billflow_access_token";

const $ = (id) => document.getElementById(id);

const PAGE_SIZE = 10;

let page = 0;
let hasNextPage = false;
let selectedPayment = null;
let refundBusy = false;
let refundRequestId = null;
let refundRequestReason = null;
let historyVersion = 0;
let detailsVersion = 0;
let summaryVersion = 0;
let notificationTimer = null;
let activeFilters = new URLSearchParams();

const moneyFormatter = new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
});

function money(value) {
    return moneyFormatter.format(Number(value ?? 0));
}

function formatDate(value) {
    if (!value) return "—";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
        ? "—"
        : date.toLocaleString("en-IN");
}

function methodName(value) {
    const methods = {
        mock_card: "Mock Card",
        mock_upi: "Mock UPI",
        mock_net_banking: "Mock Net Banking"
    };

    return methods[value] || value || "—";
}

function redirectToSignin() {
    sessionStorage.removeItem(TOKEN_KEY);
    window.location.replace("/signin");
}

function notify(message, isError = false) {
    const element = $("notification");

    clearTimeout(notificationTimer);

    element.textContent = message;
    element.className = isError
        ? "notification error"
        : "notification";

    element.hidden = false;

    notificationTimer = setTimeout(() => {
        element.hidden = true;
    }, 6000);
}

function errorMessage(data, fallback) {
    if (typeof data?.detail === "string") {
        return data.detail;
    }

    if (Array.isArray(data?.detail)) {
        return data.detail
            .map(item => item.msg)
            .join("; ");
    }

    return fallback;
}


// ============================================================
// AUTHENTICATED API CLIENT
// ============================================================

async function api(path, options = {}) {
    const token = sessionStorage.getItem(TOKEN_KEY);

    if (!token) {
        redirectToSignin();
        throw new Error("Authentication required");
    }

    const headers = new Headers(options.headers || {});

    headers.set("Authorization", `Bearer ${token}`);

    if (options.body) {
        headers.set("Content-Type", "application/json");
    }

    const response = await fetch(path, {
        ...options,
        headers,
        cache: "no-store"
    });

    if (response.status === 401) {
        redirectToSignin();
        throw new Error("Session expired");
    }

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            errorMessage(
                data,
                `Request failed (${response.status})`
            )
        );
    }

    if (data === null) {
        throw new Error("Invalid server response");
    }

    return data;
}


// ============================================================
// FINANCIAL SUMMARY
// ============================================================

async function loadSummary() {
    const version = ++summaryVersion;

    const summary = await api("/payments/summary");

    if (version !== summaryVersion) return;

    $("grossCollections").textContent =
        money(summary.total_collected);

    $("totalRefunds").textContent =
        money(summary.total_refunded);

    $("netCollections").textContent =
        money(summary.net_collected);

    $("successRate").textContent =
        `${Number(summary.success_rate).toFixed(2)}%`;

    $("totalPayments").textContent =
        summary.total_payments;

    $("successfulPayments").textContent =
        summary.successful_payments;

    $("failedPayments").textContent =
        summary.failed_payments;

    $("pendingPayments").textContent =
        summary.pending_payments;

    $("refundedPayments").textContent =
        summary.refunded_payments;
}


// ============================================================
// PAYMENT HISTORY
// ============================================================

function readFilters() {
    const params = new URLSearchParams();

    const values = {
        search: $("search").value.trim(),
        payment_status: $("paymentStatus").value,
        payment_method: $("paymentMethod").value,
        from_date: $("fromDate").value,
        to_date: $("toDate").value
    };

    if (
        values.from_date &&
        values.to_date &&
        values.from_date > values.to_date
    ) {
        throw new Error(
            "From date cannot be after to date"
        );
    }

    Object.entries(values).forEach(([key, value]) => {
        if (value) params.set(key, value);
    });

    return params;
}

function createCell(value, secondary = null) {
    const td = document.createElement("td");

    const main = document.createElement("span");

    main.textContent = value ?? "—";

    td.appendChild(main);

    if (secondary) {
        const small = document.createElement("small");

        small.textContent = secondary;
        small.title = secondary;

        td.appendChild(small);
    }

    return td;
}

function createStatus(value) {
    const td = document.createElement("td");

    const badge = document.createElement("span");

    const allowed = [
        "success",
        "failed",
        "pending",
        "refunded"
    ];

    badge.className = "status";

    if (allowed.includes(value)) {
        badge.classList.add(value);
    }

    badge.textContent = value || "Unknown";

    td.appendChild(badge);

    return td;
}

function renderPayments(payments) {
    const tbody = $("paymentRows");

    tbody.replaceChildren();

    $("emptyState").hidden = payments.length !== 0;

    payments.forEach(payment => {
        const row = document.createElement("tr");

        row.appendChild(
            createCell(
                `#${payment.id}`,
                payment.payment_reference
            )
        );

        row.appendChild(
            createCell(
                payment.customer_name,
                payment.customer_email
            )
        );

        row.appendChild(
            createCell(methodName(payment.payment_method))
        );

        row.appendChild(
            createCell(money(payment.amount))
        );

        row.appendChild(createStatus(payment.status));

        row.appendChild(
            createCell(formatDate(payment.created_at))
        );

        const actionCell = document.createElement("td");

        const button = document.createElement("button");

        button.className = "details-btn";
        button.textContent = "View details";

        button.addEventListener("click", () => {
            openDetails(payment.id);
        });

        actionCell.appendChild(button);
        row.appendChild(actionCell);
        tbody.appendChild(row);
    });
}

async function loadPayments(targetPage = page) {
    const version = ++historyVersion;

    const params = new URLSearchParams(activeFilters);

    params.set("skip", targetPage * PAGE_SIZE);

    // Request one additional record to detect the next page.
    params.set("limit", PAGE_SIZE + 1);

    $("prevBtn").disabled = true;
    $("nextBtn").disabled = true;

    try {
        const records = await api(`/payments?${params}`);

        if (version !== historyVersion) return;

        if (!Array.isArray(records)) {
            throw new Error("Invalid payment history response");
        }

        if (records.length === 0 && targetPage > 0) {
            return await loadPayments(targetPage - 1);
        }

        page = targetPage;
        hasNextPage = records.length > PAGE_SIZE;

        const visible = records.slice(0, PAGE_SIZE);

        renderPayments(visible);

        $("pageInfo").textContent =
            `Page ${page + 1} · ${visible.length} transactions`;

    } finally {
        if (version === historyVersion) {
            $("prevBtn").disabled = page === 0;
            $("nextBtn").disabled = !hasNextPage;
        }
    }
}

async function refreshDashboard() {
    $("refreshBtn").disabled = true;

    try {
        await Promise.all([
            loadSummary(),
            loadPayments()
        ]);
    } catch (error) {
        notify(error.message, true);
    } finally {
        $("refreshBtn").disabled = false;
    }
}


// ============================================================
// PAYMENT DETAILS
// ============================================================

function addDetail(container, label, value) {
    const item = document.createElement("div");

    item.className = "detail-item";

    const name = document.createElement("span");

    name.textContent = label;

    const content = document.createElement("strong");

    content.textContent = value ?? "—";

    item.append(name, content);

    container.appendChild(item);
}

function renderDetails(payment) {
    const container = $("detailsContent");

    container.replaceChildren();

    const details = [
        ["Payment ID", payment.id],
        ["Payment reference", payment.payment_reference],
        ["Customer", payment.customer_name],
        ["Customer email", payment.customer_email],
        ["Invoice number", payment.invoice_number],
        ["Subscription ID", payment.subscription_id],
        ["Plan", payment.plan_name],
        ["Amount", money(payment.amount)],
        ["Payment method", methodName(payment.payment_method)],
        ["Payment status", payment.status],
        ["Invoice status", payment.invoice_status],
        ["Request ID", payment.request_id],
        ["Gateway transaction", payment.gateway_transaction_id],
        ["Failure reason", payment.failure_reason],
        ["Payment date", formatDate(payment.payment_date)],
        ["Refunded at", formatDate(payment.refunded_at)],
        ["Created at", formatDate(payment.created_at)],
        ["Currency", payment.currency]
    ];

    details.forEach(([label, value]) => {
        addDetail(container, label, value);
    });

    $("refundBtn").hidden = !(
        payment.status === "success" &&
        payment.invoice_status === "paid"
    );
}

async function openDetails(paymentId) {
    const version = ++detailsVersion;

    selectedPayment = null;

    $("refundBtn").hidden = true;
    $("detailsContent").textContent = "Loading payment...";

    if (!$("detailsModal").open) {
        $("detailsModal").showModal();
    }

    try {
        const payment = await api(`/payments/${paymentId}`);

        if (
            version !== detailsVersion ||
            !$("detailsModal").open
        ) return;

        selectedPayment = payment;

        renderDetails(payment);

    } catch (error) {
        if (version !== detailsVersion) return;

        $("detailsContent").textContent = error.message;
    }
}


// ============================================================
// REFUND REQUEST IDEMPOTENCY
// ============================================================

function refundStorageKey(paymentId) {
    return `billflow_refund_request_${paymentId}`;
}

function readPendingRefund(paymentId) {
    try {
        return JSON.parse(
            sessionStorage.getItem(
                refundStorageKey(paymentId)
            )
        );
    } catch {
        return null;
    }
}

function openRefund() {
    if (!selectedPayment || refundBusy) return;

    if (
        selectedPayment.status !== "success" ||
        selectedPayment.invoice_status !== "paid"
    ) {
        notify("Payment is not eligible for a refund", true);
        return;
    }

    $("refundForm").reset();
    $("refundError").hidden = true;

    const pending = readPendingRefund(selectedPayment.id);

    refundRequestId = pending?.requestId || null;
    refundRequestReason = pending?.reason || null;

    if (refundRequestReason) {
        $("refundReason").value = refundRequestReason;
    }

    $("refundAmount").textContent =
        money(selectedPayment.amount);

    $("refundModal").showModal();
}

function closeRefund() {
    if (!refundBusy) {
        $("refundModal").close();
    }
}

function setRefundBusy(value) {
    refundBusy = value;

    $("submitRefund").disabled = value;
    $("cancelRefund").disabled = value;
    $("closeRefund").disabled = value;
    $("refundReason").disabled = value;
    $("confirmRefund").disabled = value;

    $("submitRefund").textContent = value
        ? "Processing refund..."
        : "Confirm refund";
}


// ============================================================
// EXECUTE FULL REFUND
// ============================================================

async function submitRefund(event) {
    event.preventDefault();

    if (refundBusy || !selectedPayment) return;

    const reason = $("refundReason").value.trim();

    const paymentId = selectedPayment.id;

    $("refundError").hidden = true;

    if (reason.length < 3 || reason.length > 255) {
        $("refundError").textContent =
            "Enter a refund reason of 3 to 255 characters.";

        $("refundError").hidden = false;
        return;
    }

    if (!$("confirmRefund").checked) return;

    if (
        refundRequestId &&
        refundRequestReason !== reason
    ) {
        $("refundError").textContent =
            "A previous refund attempt exists. " +
            "Retry using the original refund reason.";

        $("refundError").hidden = false;
        return;
    }

    try {
        if (!refundRequestId) {
            refundRequestId =
                `BF-REF-${crypto.randomUUID()}`;

            refundRequestReason = reason;
        }

        // Save the request before contacting the server.
        // Network retries reuse the same identifier.
        sessionStorage.setItem(
            refundStorageKey(paymentId),
            JSON.stringify({
                requestId: refundRequestId,
                reason: refundRequestReason
            })
        );

        setRefundBusy(true);

        const result = await api(
            `/payments/${paymentId}/refund`,
            {
                method: "POST",
                body: JSON.stringify({
                    reason,
                    request_id: refundRequestId
                })
            }
        );

        sessionStorage.removeItem(
            refundStorageKey(paymentId)
        );

        refundRequestId = null;
        refundRequestReason = null;

        selectedPayment = result.payment;

        $("refundModal").close();

        renderDetails(result.payment);

        notify(result.message);

        await refreshDashboard();

    } catch (error) {
        $("refundError").textContent = error.message;
        $("refundError").hidden = false;

    } finally {
        setRefundBusy(false);
    }
}


// ============================================================
// EVENT HANDLERS
// ============================================================

$("filterForm").addEventListener("submit", async event => {
    event.preventDefault();

    try {
        activeFilters = readFilters();

        await loadPayments(0);

    } catch (error) {
        notify(error.message, true);
    }
});

$("resetBtn").addEventListener("click", async () => {
    $("filterForm").reset();

    activeFilters = new URLSearchParams();

    try {
        await loadPayments(0);
    } catch (error) {
        notify(error.message, true);
    }
});

$("prevBtn").addEventListener("click", async () => {
    if (page === 0) return;

    try {
        await loadPayments(page - 1);
    } catch (error) {
        notify(error.message, true);
    }
});

$("nextBtn").addEventListener("click", async () => {
    if (!hasNextPage) return;

    try {
        await loadPayments(page + 1);
    } catch (error) {
        notify(error.message, true);
    }
});

$("refreshBtn").addEventListener(
    "click",
    refreshDashboard
);

$("closeDetails").addEventListener("click", () => {
    if (!refundBusy) {
        $("detailsModal").close();
    }
});

$("detailsModal").addEventListener("close", () => {
    detailsVersion++;
    selectedPayment = null;
});

$("refundBtn").addEventListener("click", openRefund);

$("closeRefund").addEventListener("click", closeRefund);

$("cancelRefund").addEventListener("click", closeRefund);

$("refundForm").addEventListener("submit", submitRefund);

$("refundModal").addEventListener("cancel", event => {
    if (refundBusy) event.preventDefault();
});

$("logoutBtn").addEventListener("click", redirectToSignin);


// ============================================================
// APPLICATION INITIALIZATION
// ============================================================

async function initialize() {

    const token = sessionStorage.getItem(TOKEN_KEY);

    $("app").hidden = true;

    if (!token) {
        redirectToSignin();
        return;
    }

    try {

        const user = await api("/auth/me");

        // Prevent initialization after session changes.
        if (sessionStorage.getItem(TOKEN_KEY) !== token) {
            return;
        }

        // Only administrators can access payment management.
        if (user.role !== "admin") {
            window.location.replace("/home");
            return;
        }

        $("userName").textContent =
            user.full_name || user.email || "BillFlow User";

        $("app").hidden = false;

        await refreshDashboard();

    } catch (error) {

        $("app").hidden = true;

        console.error(
            "Payment dashboard initialization failed:",
            error
        );

        if (sessionStorage.getItem(TOKEN_KEY) === token) {
            window.location.replace("/home");
        }
    }
}

initialize();