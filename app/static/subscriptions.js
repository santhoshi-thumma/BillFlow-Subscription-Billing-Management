
/* ============================================================
   BillFlow - Subscription Billing Management
   Module: Subscription Management
   Version: 1.0.0
   ============================================================ */

"use strict";


// ============================================================
// 1. APPLICATION CONFIGURATION
// ============================================================

const TOKEN_KEY = "billflow_access_token";

const SUBSCRIPTION_PAGE_SIZE = 20;
const HISTORY_PAGE_SIZE = 10;
const PLAN_PAGE_SIZE = 50;

const $ = (id) => document.getElementById(id);

const state = {
    subscription: null,
    subscriptions: [],
    plans: [],
    selectedPlanId: null,
    preview: null,
    requestId: null,

    subscriptionPage: 0,
    historyPage: 0,

    subscriptionVersion: 0,
    detailVersion: 0,
    historyVersion: 0,
    previewVersion: 0,

    busy: false,
    searchTimer: null
};


// ============================================================
// 2. FORMATTING UTILITIES
// ============================================================

const currencyFormatter = new Intl.NumberFormat(
    "en-IN",
    {
        style: "currency",
        currency: "INR",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }
);

function money(value) {
    return currencyFormatter.format(Number(value));
}

function signedMoney(value) {

    const amount = Number(value);

    if (amount < 0) {
        return `−${money(Math.abs(amount))}`;
    }

    if (amount > 0) {
        return `+${money(amount)}`;
    }

    return money(0);
}

function formatDate(value) {

    if (!value) {
        return "—";
    }

    const date = new Date(
        value.length === 10
            ? `${value}T00:00:00Z`
            : value
    );

    if (Number.isNaN(date.getTime())) {
        return "—";
    }

    return new Intl.DateTimeFormat(
        "en-IN",
        {
            day: "2-digit",
            month: "short",
            year: "numeric",
            timeZone: "UTC"
        }
    ).format(date);
}

function titleCase(value) {

    return String(value || "")
        .replaceAll("_", " ")
        .replace(/\b\w/g, char => char.toUpperCase());
}

function setText(id, value) {

    $(id).textContent = value ?? "—";
}

function show(id, visible = true) {

    $(id).hidden = !visible;
}

function setBadge(id, value) {

    const element = $(id);

    element.className = "status-badge";

    const allowed = [
        "active",
        "trial",
        "paused",
        "past_due",
        "cancelled",
        "upgrade",
        "downgrade",
        "lateral"
    ];

    if (allowed.includes(value)) {
        element.classList.add(value);
    }

    element.textContent = titleCase(value);
}

function amountClass(value) {

    const amount = Number(value);

    if (amount < 0) {
        return "amount-credit";
    }

    if (amount > 0) {
        return "amount-charge";
    }

    return "amount-neutral";
}


// ============================================================
// 3. NOTIFICATION SYSTEM
// ============================================================

function notify(message, type = "info") {

    const element = $("notification");

    element.className = `notification ${type}`;

    element.textContent = message;

    element.hidden = false;
}

function clearNotification() {

    $("notification").hidden = true;
}

function showDialogError(message) {

    const element = $("confirmationError");

    element.className = "notification error";

    element.textContent = message;

    element.hidden = false;
}


// ============================================================
// 4. AUTHENTICATION AND API CLIENT
// ============================================================

function redirectToSignin() {

    sessionStorage.removeItem(TOKEN_KEY);

    window.location.replace("/signin");
}

function getToken() {

    return sessionStorage.getItem(TOKEN_KEY);
}

class ApiError extends Error {

    constructor(message, status) {

        super(message);

        this.name = "ApiError";
        this.status = status;
    }
}

function extractError(data, status) {

    if (typeof data?.detail === "string") {
        return data.detail;
    }

    if (Array.isArray(data?.detail)) {

        return data.detail
            .map(item => item.msg || "Invalid input")
            .join("; ");
    }

    return `Request failed with status ${status}.`;
}

async function api(path, options = {}) {

    const token = getToken();

    if (!token) {

        redirectToSignin();

        throw new ApiError(
            "Authentication required.",
            401
        );
    }

    const headers = new Headers(
        options.headers || {}
    );

    headers.set(
        "Authorization",
        `Bearer ${token}`
    );

    headers.set(
        "Accept",
        "application/json"
    );

    if (options.body) {

        headers.set(
            "Content-Type",
            "application/json"
        );
    }

    const response = await fetch(
        path,
        {
            ...options,
            headers,
            cache: "no-store"
        }
    );

    if (response.status === 401) {

        redirectToSignin();

        throw new ApiError(
            "Your session has expired.",
            401
        );
    }

    let data = null;

    const contentType =
        response.headers.get("content-type") || "";

    if (contentType.includes("application/json")) {

        data = await response.json();
    }

    if (!response.ok) {

        throw new ApiError(
            extractError(data, response.status),
            response.status
        );
    }

    return data;
}

async function authenticateUser() {

    const token = getToken();

    // Keep the application hidden until authorization.
    show("appShell", false);

    if (!token) {

        redirectToSignin();

        return false;
    }

    const user = await api("/auth/me");

    // Prevent initialization after session changes.
    if (getToken() !== token) {

        return false;
    }

    // Restrict subscription management to administrators.
    if (user.role !== "admin") {

        window.location.replace("/home");

        return false;
    }

    setText(
        "userName",
        user.full_name || "User"
    );

    setText(
        "userEmail",
        user.email
    );

    setText(
        "userAvatar",
        (user.full_name || "U")
            .trim()
            .charAt(0)
            .toUpperCase()
    );

    show("pageLoader", false);

    show("appShell");

    return true;
}


// ============================================================
// 5. RESET AND LOADING CONTROLS
// ============================================================

function clearPreview() {

    state.previewVersion += 1;

    state.preview = null;
    state.requestId = null;

    show("prorationPanel", false);

    $("confirmPlanBtn").disabled = true;
    $("executePlanChangeBtn").disabled = true;

    if ($("confirmationDialog").open) {

        $("confirmationDialog").close();
    }

    $("confirmationError").hidden = true;
}

function resetSelection() {

    state.detailVersion += 1;
    state.historyVersion += 1;

    state.subscription = null;
    state.selectedPlanId = null;
    state.historyPage = 0;

    clearPreview();

    $("plansGrid").replaceChildren();
    $("historyTableBody").replaceChildren();

    $("previewBtn").disabled = true;

    show("subscriptionWorkspace", false);
    show("emptyState");
}

function canChangePlan() {

    return Boolean(
        state.subscription &&
        state.subscription.status === "active" &&
        state.subscription.billing_cycle
    );
}

function updateControls() {

    $("subscriptionSearch").disabled = state.busy;
    $("statusFilter").disabled = state.busy;
    $("subscriptionSelect").disabled = state.busy;

    $("refreshBtn").disabled = state.busy;
    $("refreshHistoryBtn").disabled = state.busy;

    $("previewBtn").disabled =
        state.busy ||
        !canChangePlan() ||
        state.selectedPlanId === null;

    $("confirmPlanBtn").disabled =
        state.busy || !state.preview;

    $("executePlanChangeBtn").disabled =
        state.busy || !state.preview;

    $("closeDialogBtn").disabled = state.busy;
    $("cancelPreviewBtn").disabled = state.busy;
    $("logoutBtn").disabled = state.busy;

    document
        .querySelectorAll(".plan-card")
        .forEach(card => {

            card.disabled =
                state.busy ||
                card.dataset.eligible !== "true";
        });

    if (state.busy) {

        $("subscriptionPrevBtn").disabled = true;
        $("subscriptionNextBtn").disabled = true;
        $("historyPrevBtn").disabled = true;
        $("historyNextBtn").disabled = true;
    }
}


// ============================================================
// 6. RETRIEVE AVAILABLE PLANS
// ============================================================

async function loadPlans() {

    const plans = [];

    let skip = 0;

    while (true) {

        const params = new URLSearchParams({
            include_archived: "false",
            skip: String(skip),
            limit: String(PLAN_PAGE_SIZE)
        });

        const page = await api(
            `/plans?${params.toString()}`
        );

        if (!Array.isArray(page)) {

            throw new Error(
                "Invalid plans response."
            );
        }

        plans.push(...page);

        if (page.length < PLAN_PAGE_SIZE) {
            break;
        }

        skip += page.length;

        // Prevent an endless loop if pagination
        // is not supported by the backend.
        if (skip >= 5000) {

            throw new Error(
                "Plan pagination limit exceeded."
            );
        }
    }

    state.plans = plans.filter(
        plan => !plan.archived
    );
}


// ============================================================
// 7. RETRIEVE SUBSCRIPTIONS
// ============================================================

async function loadSubscriptions(
    preferredId = null
) {

    const version =
        ++state.subscriptionVersion;

    resetSelection();

    const select = $("subscriptionSelect");

    select.replaceChildren(
        new Option("Loading subscriptions...", "")
    );

    select.disabled = true;

    $("subscriptionPrevBtn").disabled = true;
    $("subscriptionNextBtn").disabled = true;

    const params = new URLSearchParams({
        skip: String(
            state.subscriptionPage *
            SUBSCRIPTION_PAGE_SIZE
        ),

        limit: String(
            SUBSCRIPTION_PAGE_SIZE + 1
        )
    });

    const search =
        $("subscriptionSearch").value.trim();

    const status =
        $("statusFilter").value;

    if (search) {
        params.set("search", search);
    }

    if (status) {
        params.set("status", status);
    }

    try {

        const result = await api(
            `/subscriptions?${params.toString()}`
        );

        if (version !== state.subscriptionVersion) {
            return;
        }

        const hasNext =
            result.length > SUBSCRIPTION_PAGE_SIZE;

        state.subscriptions = result.slice(
            0,
            SUBSCRIPTION_PAGE_SIZE
        );

        select.replaceChildren(
            new Option("Select a subscription", "")
        );

        for (const subscription of state.subscriptions) {

            const plan = state.plans.find(
                item => item.id === subscription.plan_id
            );

            const planName = plan
                ? plan.name
                : `Plan #${subscription.plan_id}`;

            const label =
                `#${subscription.id} — ${planName}` +
                ` — Customer #${subscription.customer_id}`;

            select.add(
                new Option(
                    label,
                    String(subscription.id)
                )
            );
        }

        if (!state.subscriptions.length) {

            select.replaceChildren(
                new Option(
                    "No subscriptions found",
                    ""
                )
            );
        }

        select.disabled =
            state.busy ||
            !state.subscriptions.length;

        $("subscriptionPrevBtn").disabled =
            state.busy ||
            state.subscriptionPage === 0;

        $("subscriptionNextBtn").disabled =
            state.busy || !hasNext;

        setText(
            "subscriptionPageInfo",
            `Page ${state.subscriptionPage + 1}`
        );

        if (
            preferredId !== null &&
            state.subscriptions.some(
                item => item.id === preferredId
            )
        ) {

            select.value = String(preferredId);

            await loadSubscriptionDetails(
                preferredId
            );
        }

    } catch (error) {

        if (version !== state.subscriptionVersion) {
            return;
        }

        select.replaceChildren(
            new Option(
                "Unable to load subscriptions",
                ""
            )
        );

        throw error;
    }
}


// ============================================================
// 8. SUBSCRIPTION DETAILS
// ============================================================

async function loadSubscriptionDetails(id) {

    resetSelection();

    const version = state.detailVersion;

    if (!id) {
        return;
    }

    try {

        const subscription = await api(
            `/subscriptions/${id}`
        );

        if (version !== state.detailVersion) {
            return;
        }

        state.subscription = subscription;

        renderSubscriptionDetails();
        renderPlans();

        show("emptyState", false);
        show("subscriptionWorkspace");

        await loadHistory();

    } catch (error) {

        if (version !== state.detailVersion) {
            return;
        }

        throw error;
    }
}

function renderSubscriptionDetails() {

    const subscription = state.subscription;

    setText(
        "subscriptionId",
        `Subscription #${subscription.id}`
    );

    setBadge(
        "subscriptionStatus",
        subscription.status
    );

    setText(
        "currentPlanName",
        subscription.plan_name
    );

    setText(
        "currentPlanPrice",
        money(subscription.plan_price)
    );

    setText(
        "currentBillingInterval",
        subscription.billing_interval === "monthly"
            ? "/ month"
            : "/ year"
    );

    setText(
        "customerName",
        subscription.customer_name
    );

    setText(
        "customerEmail",
        subscription.customer_email
    );

    setText(
        "customerCompany",
        subscription.company_name || "—"
    );

    setText(
        "subscriptionStartDate",
        formatDate(subscription.start_date)
    );

    renderBillingCycle(
        subscription.billing_cycle
    );
}

function renderBillingCycle(cycle) {

    show("billingCycleEmpty", !cycle);
    show("billingCycleContent", Boolean(cycle));

    if (!cycle) {
        return;
    }

    setText(
        "renewalDate",
        formatDate(cycle.renewal_date)
    );

    setText(
        "cycleStartDate",
        formatDate(cycle.cycle_start_date)
    );

    setText(
        "cycleEndDate",
        formatDate(cycle.cycle_end_date)
    );

    setText("totalDays", cycle.total_days);

    setText(
        "remainingDays",
        cycle.remaining_days
    );

    const percentage = cycle.total_days > 0
        ? Math.round(
            (
                cycle.total_days -
                cycle.remaining_days
            ) / cycle.total_days * 100
        )
        : 0;

    const progress = Math.max(
        0,
        Math.min(100, percentage)
    );

    $("cycleProgressBar").value = progress;

    setText(
        "cycleProgressText",
        `${progress}%`
    );
}


// ============================================================
// 9. DYNAMIC PLAN CARDS
// ============================================================

function createElement(
    tag,
    className = "",
    text = ""
) {

    const element = document.createElement(tag);

    if (className) {
        element.className = className;
    }

    element.textContent = text;

    return element;
}

function renderPlans() {

    const subscription = state.subscription;

    const grid = $("plansGrid");

    grid.replaceChildren();

    if (!subscription) {
        return;
    }

    const eligiblePlans = state.plans.filter(
        plan =>
            plan.id !== subscription.plan_id &&
            plan.billing_interval ===
                subscription.billing_interval
    );

    show(
        "plansEmpty",
        eligiblePlans.length === 0
    );

    let notice = "";

    if (subscription.status !== "active") {

        notice =
            "Financial plan changes are available " +
            "only for active subscriptions.";

    } else if (!subscription.billing_cycle) {

        notice =
            "A current billing cycle and invoice " +
            "are required before changing plans.";

    } else {

        notice =
            "Mid-cycle plan changes must use " +
            "the same billing interval.";
    }

    setText("planEligibilityNotice", notice);

    show("planEligibilityNotice");

    const plans = [...state.plans].sort(
        (a, b) => Number(a.price) - Number(b.price)
    );

    for (const plan of plans) {

        grid.appendChild(
            createPlanCard(plan)
        );
    }

    updateControls();
}

function createPlanCard(plan) {

    const subscription = state.subscription;

    const isCurrent =
        plan.id === subscription.plan_id;

    const sameInterval =
        plan.billing_interval ===
        subscription.billing_interval;

    const eligible =
        canChangePlan() &&
        !isCurrent &&
        sameInterval &&
        !plan.archived;

    const selected =
        plan.id === state.selectedPlanId;

    const card = createElement(
        "button",
        "plan-card"
    );

    card.type = "button";

    card.dataset.planId = String(plan.id);
    card.dataset.eligible = String(eligible);

    card.disabled = !eligible || state.busy;

    card.setAttribute(
        "aria-pressed",
        String(selected)
    );

    if (selected) {
        card.classList.add("selected");
    }

    if (isCurrent) {
        card.classList.add("current");
    }

    const header = createElement(
        "span",
        "plan-card-header"
    );

    header.appendChild(
        createElement(
            "span",
            "plan-card-name",
            plan.name
        )
    );

    if (isCurrent) {

        header.appendChild(
            createElement(
                "span",
                "small-tag",
                "Current"
            )
        );
    }

    card.appendChild(header);

    card.appendChild(
        createElement(
            "span",
            "plan-card-price",
            money(plan.price)
        )
    );

    card.appendChild(
        createElement(
            "span",
            "plan-card-interval",
            plan.billing_interval === "monthly"
                ? "Per month"
                : "Per year"
        )
    );

    const features = createElement(
        "span",
        "plan-card-features"
    );

    const featureList =
        Array.isArray(plan.features)
            ? plan.features
            : [];

    if (featureList.length) {

        for (const feature of featureList) {

            features.appendChild(
                createElement(
                    "span",
                    "",
                    `✓ ${String(feature)}`
                )
            );
        }

    } else {

        features.appendChild(
            createElement(
                "span",
                "",
                "Standard subscription benefits"
            )
        );
    }

    card.appendChild(features);

    const footer = createElement(
        "span",
        "plan-card-footer"
    );

    footer.appendChild(
        createElement(
            "span",
            "plan-radio"
        )
    );

    let label = "Select plan";

    if (isCurrent) {

        label = "Current plan";

    } else if (!sameInterval) {

        label = "Different billing interval";

    } else if (!eligible) {

        label = "Unavailable";

    } else if (selected) {

        label = "Selected";
    }

    footer.appendChild(
        createElement("span", "", label)
    );

    card.appendChild(footer);

    card.addEventListener(
        "click",
        () => selectPlan(plan.id)
    );

    return card;
}

function selectPlan(planId) {

    if (state.busy || !canChangePlan()) {
        return;
    }

    const plan = state.plans.find(
        item => item.id === planId
    );

    if (
        !plan ||
        plan.archived ||
        plan.id === state.subscription.plan_id ||
        plan.billing_interval !==
            state.subscription.billing_interval
    ) {
        return;
    }

    clearPreview();

    state.selectedPlanId = planId;

    renderPlans();

    const selectedCard = document.querySelector(
        `.plan-card[data-plan-id="${planId}"]`
    );

    selectedCard?.focus();
}


// ============================================================
// 10. PRORATION PREVIEW
// ============================================================

async function calculatePreview() {

    if (
        state.busy ||
        !canChangePlan() ||
        state.selectedPlanId === null
    ) {
        return;
    }

    clearNotification();
    clearPreview();

    const version = state.previewVersion;

    const subscriptionId =
        state.subscription.id;

    const newPlanId =
        state.selectedPlanId;

    $("previewBtn").disabled = true;

    $("previewBtn").textContent =
        "Calculating...";

    try {

        const preview = await api(
            `/subscriptions/${subscriptionId}/proration-preview`,
            {
                method: "POST",

                body: JSON.stringify({
                    new_plan_id: newPlanId
                })
            }
        );

        if (
            version !== state.previewVersion ||
            state.subscription?.id !== subscriptionId ||
            state.selectedPlanId !== newPlanId
        ) {
            return;
        }

        state.preview = preview;

        state.requestId =
            `billflow-${crypto.randomUUID()}`;

        renderPreview();

        show("prorationPanel");

        $("prorationPanel").scrollIntoView({
            behavior: "smooth",
            block: "start"
        });

    } catch (error) {

        if (version === state.previewVersion) {

            notify(
                error.message,
                "error"
            );
        }

    } finally {

        $("previewBtn").textContent =
            "Calculate Proration →";

        updateControls();
    }
}

function getAdjustmentTotal(preview) {

    const net = Number(preview.net_amount);

    if (net < 0) {

        return {
            label: "Customer credit",
            amount: preview.customer_credit,
            description:
                "Recorded credit adjustment before tax"
        };
    }

    if (net > 0) {

        return {
            label: "Amount due",
            amount: preview.amount_due,
            description:
                "Additional charge adjustment before tax"
        };
    }

    return {
        label: "No additional adjustment",
        amount: 0,
        description:
            "No net financial adjustment"
    };
}

function renderPreview() {

    const preview = state.preview;

    setBadge(
        "adjustmentType",
        preview.adjustment_type
    );

    setText(
        "previewOldPlan",
        preview.old_plan_name
    );

    setText(
        "previewNewPlan",
        preview.new_plan_name
    );

    setText(
        "previewOldPrice",
        money(preview.old_plan_price)
    );

    setText(
        "previewNewPrice",
        money(preview.new_plan_price)
    );

    setText(
        "effectiveDate",
        formatDate(preview.effective_date)
    );

    setText(
        "previewRemainingDays",
        `${preview.remaining_days} of ${preview.total_days}`
    );

    setText(
        "previewInvoiceId",
        `#${preview.invoice_id}`
    );

    setText(
        "creditAmount",
        `−${money(preview.credit_amount)}`
    );

    setText(
        "chargeAmount",
        `+${money(preview.charge_amount)}`
    );

    setText(
        "netAmount",
        signedMoney(preview.net_amount)
    );

    $("netAmount").className =
        amountClass(preview.net_amount);

    const total = getAdjustmentTotal(preview);

    setText(
        "adjustmentTotalLabel",
        total.label
    );

    setText(
        "adjustmentDescription",
        total.description
    );

    setText(
        "adjustmentTotal",
        money(total.amount)
    );

    $("adjustmentTotal").className =
        Number(preview.net_amount) < 0
            ? "credit-text"
            : "";

    updateControls();
}


// ============================================================
// 11. CONFIRMATION DIALOG
// ============================================================

function openConfirmation() {

    if (!state.preview || state.busy) {
        return;
    }

    const preview = state.preview;

    const total = getAdjustmentTotal(preview);

    setText(
        "confirmOldPlan",
        preview.old_plan_name
    );

    setText(
        "confirmNewPlan",
        preview.new_plan_name
    );

    setText(
        "confirmAmountLabel",
        total.label
    );

    setText(
        "confirmAmount",
        money(total.amount)
    );

    $("confirmationError").hidden = true;

    $("confirmationDialog").showModal();

    updateControls();
}

function closeConfirmation() {

    if (!state.busy) {

        $("confirmationDialog").close();
    }
}


// ============================================================
// 12. EXECUTE PLAN CHANGE
// ============================================================

async function executePlanChange() {

    if (
        state.busy ||
        !state.preview ||
        !state.requestId ||
        !state.subscription
    ) {
        return;
    }

    const preview = state.preview;

    const subscriptionId =
        state.subscription.id;

    const requestId = state.requestId;

    state.busy = true;

    $("confirmationError").hidden = true;

    $("executePlanChangeBtn").textContent =
        "Applying changes...";

    updateControls();

    let applied = false;
    let stalePreview = false;

    try {

        await api(
            `/subscriptions/${subscriptionId}/change-plan`,
            {
                method: "POST",

                body: JSON.stringify({

                    new_plan_id:
                        preview.new_plan_id,

                    request_id:
                        requestId,

                    expected_old_plan_id:
                        preview.old_plan_id,

                    expected_net_amount:
                        preview.net_amount,

                    expected_effective_date:
                        preview.effective_date
                })
            }
        );

        applied = true;

    } catch (error) {

        if (error.status === 409) {

            stalePreview = true;

        } else {

            showDialogError(
                error.message +
                " If the result is uncertain, retry " +
                "using this same confirmation."
            );
        }

    } finally {

        state.busy = false;

        $("executePlanChangeBtn").textContent =
            "Confirm & Apply";

        updateControls();
    }

    if (stalePreview) {

        closeConfirmation();

        clearPreview();

        try {

            await loadSubscriptionDetails(
                subscriptionId
            );

        } catch (error) {

            notify(error.message, "error");

            return;
        }

        notify(
            "The plan change could not be confirmed. " +
            "Please review the current subscription " +
            "and calculate a new preview.",
            "warning"
        );

        return;
    }

    if (!applied) {

        // Keep the original request ID for retries.
        return;
    }

    closeConfirmation();

    clearPreview();

    try {

        await loadPlans();

        await loadSubscriptions(
            subscriptionId
        );

        notify(
            "Plan change completed successfully. " +
            "The financial adjustment has been recorded.",
            "success"
        );

    } catch (error) {

        notify(
            "The plan change was applied, but the " +
            "workspace could not be refreshed. " +
            "Please use Refresh Data.",
            "warning"
        );
    }
}


// ============================================================
// 13. PLAN CHANGE HISTORY
// ============================================================

async function loadHistory() {

    if (!state.subscription) {
        return;
    }

    const version = ++state.historyVersion;

    const subscriptionId =
        state.subscription.id;

    $("historyPrevBtn").disabled = true;
    $("historyNextBtn").disabled = true;

    show("historyEmpty", false);
    show("historyTableWrapper", false);

    $("historyTableBody").replaceChildren();

    const params = new URLSearchParams({

        skip: String(
            state.historyPage *
            HISTORY_PAGE_SIZE
        ),

        limit: String(
            HISTORY_PAGE_SIZE + 1
        )
    });

    try {

        const result = await api(
            `/subscriptions/${subscriptionId}/plan-changes?${params}`
        );

        if (
            version !== state.historyVersion ||
            state.subscription?.id !== subscriptionId
        ) {
            return;
        }

        const hasNext =
            result.length > HISTORY_PAGE_SIZE;

        const history = result.slice(
            0,
            HISTORY_PAGE_SIZE
        );

        renderHistory(history);

        $("historyPrevBtn").disabled =
            state.busy ||
            state.historyPage === 0;

        $("historyNextBtn").disabled =
            state.busy || !hasNext;

        setText(
            "historyPageInfo",
            `Page ${state.historyPage + 1}`
        );

    } catch (error) {

        if (version === state.historyVersion) {

            notify(
                `Unable to load history: ${error.message}`,
                "error"
            );
        }
    }
}

function renderHistory(history) {

    const body = $("historyTableBody");

    body.replaceChildren();

    show(
        "historyEmpty",
        history.length === 0
    );

    show(
        "historyTableWrapper",
        history.length > 0
    );

    for (const adjustment of history) {

        const row = document.createElement("tr");

        row.appendChild(
            createElement(
                "td",
                "",
                formatDate(
                    adjustment.effective_date
                )
            )
        );

        row.appendChild(
            createElement(
                "td",
                "",
                adjustment.old_plan_name
            )
        );

        row.appendChild(
            createElement(
                "td",
                "",
                adjustment.new_plan_name
            )
        );

        const typeCell =
            document.createElement("td");

        const typeBadge = createElement(
            "span",
            "status-badge",
            titleCase(
                adjustment.adjustment_type
            )
        );

        if (
            ["upgrade", "downgrade", "lateral"]
                .includes(adjustment.adjustment_type)
        ) {

            typeBadge.classList.add(
                adjustment.adjustment_type
            );
        }

        typeCell.appendChild(typeBadge);

        row.appendChild(typeCell);

        row.appendChild(
            createElement(
                "td",
                "amount-credit",
                `−${money(adjustment.credit_amount)}`
            )
        );

        row.appendChild(
            createElement(
                "td",
                "amount-charge",
                `+${money(adjustment.charge_amount)}`
            )
        );

        row.appendChild(
            createElement(
                "td",
                amountClass(adjustment.net_amount),
                signedMoney(adjustment.net_amount)
            )
        );

        row.appendChild(
            createElement(
                "td",
                "",
                adjustment.performed_by || "—"
            )
        );

        body.appendChild(row);
    }
}


// ============================================================
// 14. REFRESH WORKSPACE
// ============================================================

async function refreshWorkspace() {

    if (state.busy) {
        return;
    }

    clearNotification();

    const selectedId =
        state.subscription?.id ?? null;

    await loadPlans();

    await loadSubscriptions(selectedId);
}

function runSafely(action) {

    return async (...args) => {

        try {

            await action(...args);

        } catch (error) {

            if (error.status !== 401) {

                notify(
                    error.message,
                    "error"
                );
            }
        }
    };
}


// ============================================================
// 15. EVENT LISTENERS
// ============================================================

function registerEvents() {

    $("subscriptionSelect").addEventListener(
        "change",
        runSafely(async event => {

            if (state.busy) {
                return;
            }

            clearNotification();

            await loadSubscriptionDetails(
                Number(event.target.value)
            );
        })
    );

    $("subscriptionSearch").addEventListener(
        "input",
        () => {

            clearTimeout(state.searchTimer);

            state.searchTimer = setTimeout(
                runSafely(async () => {

                    if (state.busy) {
                        return;
                    }

                    state.subscriptionPage = 0;

                    await loadSubscriptions();

                }),
                350
            );
        }
    );

    $("statusFilter").addEventListener(
        "change",
        runSafely(async () => {

            if (state.busy) {
                return;
            }

            clearTimeout(state.searchTimer);

            state.subscriptionPage = 0;

            await loadSubscriptions();
        })
    );

    $("subscriptionPrevBtn").addEventListener(
        "click",
        runSafely(async () => {

            if (
                state.busy ||
                state.subscriptionPage === 0
            ) {
                return;
            }

            state.subscriptionPage -= 1;

            await loadSubscriptions();
        })
    );

    $("subscriptionNextBtn").addEventListener(
        "click",
        runSafely(async () => {

            if (state.busy) {
                return;
            }

            state.subscriptionPage += 1;

            await loadSubscriptions();
        })
    );

    $("previewBtn").addEventListener(
        "click",
        calculatePreview
    );

    $("cancelPreviewBtn").addEventListener(
        "click",
        () => {

            if (state.busy) {
                return;
            }

            clearPreview();

            state.selectedPlanId = null;

            renderPlans();
        }
    );

    $("confirmPlanBtn").addEventListener(
        "click",
        openConfirmation
    );

    $("closeDialogBtn").addEventListener(
        "click",
        closeConfirmation
    );

    $("executePlanChangeBtn").addEventListener(
        "click",
        executePlanChange
    );

    $("confirmationDialog").addEventListener(
        "cancel",
        event => {

            if (state.busy) {

                event.preventDefault();
            }
        }
    );

    $("refreshBtn").addEventListener(
        "click",
        runSafely(refreshWorkspace)
    );

    $("refreshHistoryBtn").addEventListener(
        "click",
        runSafely(async () => {

            if (state.busy) {
                return;
            }

            state.historyPage = 0;

            await loadHistory();
        })
    );

    $("historyPrevBtn").addEventListener(
        "click",
        runSafely(async () => {

            if (
                state.busy ||
                state.historyPage === 0
            ) {
                return;
            }

            state.historyPage -= 1;

            await loadHistory();
        })
    );

    $("historyNextBtn").addEventListener(
        "click",
        runSafely(async () => {

            if (state.busy) {
                return;
            }

            state.historyPage += 1;

            await loadHistory();
        })
    );

    $("menuToggle").addEventListener(
        "click",
        () => {

            const opened =
                $("sidebar").classList.toggle("open");

            $("menuToggle").setAttribute(
                "aria-expanded",
                String(opened)
            );
        }
    );

    document.addEventListener(
        "click",
        event => {

            if (
                window.innerWidth <= 1024 &&
                $("sidebar").classList.contains("open") &&
                !$("sidebar").contains(event.target) &&
                !$("menuToggle").contains(event.target)
            ) {

                $("sidebar").classList.remove("open");

                $("menuToggle").setAttribute(
                    "aria-expanded",
                    "false"
                );
            }
        }
    );

    $("logoutBtn").addEventListener(
        "click",
        () => {

            if (!state.busy) {

                redirectToSignin();
            }
        }
    );
}


// ============================================================
// 16. APPLICATION INITIALIZATION
// ============================================================
async function initialize() {

    let authenticated = false;

    show("appShell", false);

    registerEvents();

    try {

        authenticated = await authenticateUser();

        if (!authenticated) {
            return;
        }

        await loadPlans();

        await loadSubscriptions();

    } catch (error) {

        if (error.status === 401) {

            show("appShell", false);

            return;
        }

        if (!authenticated) {

            show("appShell", false);

            show("pageLoader");

            setText(
                "pageLoader",
                "Unable to verify your session. Please refresh or sign in again."
            );

            console.error(error);

            return;
        }

        show("pageLoader", false);

        show("appShell");

        notify(
            `Unable to initialize workspace: ${error.message}`,
            "error"
        );
    }
}

document.addEventListener(
    "DOMContentLoaded",
    initialize
);
