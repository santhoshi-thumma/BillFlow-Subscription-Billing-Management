"use strict";

/* ==========================================================
   BILLFLOW - CUSTOMER 360 INTELLIGENCE WORKSPACE
   ========================================================== */

const CUSTOMER_TOKEN_KEY = "billflow_access_token";

const customerState = {

    token: null,

    currentUser: null,

    customers: [],

    selectedCustomerId: null,

    summary: null,

    billingHistory: null,

    subscriptions: [],

    selectedSubscriptionId: null,

    subscriptionHistory: null,

    customerRequestId: 0,

    subscriptionRequestId: 0,

    activeTab: "timeline"

};


/* ==========================================================
   DOM UTILITIES
   ========================================================== */

function customerElement(id) {

    const element = document.getElementById(id);

    if (!element) {

        throw new Error(
            `Required interface element not found: ${id}`
        );

    }

    return element;

}


function customerSetText(id, value) {

    customerElement(id).textContent =
        value ?? "—";

}


function customerSetHidden(id, hidden) {

    customerElement(id).hidden = hidden;

}


function customerSetDisabled(id, disabled) {

    customerElement(id).disabled = disabled;

}


function customerCreateElement(
    tag,
    className = "",
    text = null
) {

    const element = document.createElement(tag);

    if (className) {

        element.className = className;

    }

    if (text !== null && text !== undefined) {

        element.textContent = String(text);

    }

    return element;

}


/* ==========================================================
   ERROR HANDLING
   ========================================================== */

function customerShowError(id, message) {

    customerSetText(id, message);

    customerSetHidden(id, false);

}


function customerClearError(id) {

    customerSetText(id, "");

    customerSetHidden(id, true);

}


function customerExtractError(data, fallback) {

    if (typeof data?.detail === "string") {

        return data.detail;

    }

    if (Array.isArray(data?.detail)) {

        const messages = data.detail
            .map(item => item?.msg)
            .filter(message =>
                typeof message === "string"
            );

        if (messages.length > 0) {

            return messages.join("; ");

        }

    }

    return fallback;

}


/* ==========================================================
   CURRENCY FORMATTING
   ========================================================== */

const customerCurrencyFormatter =
    new Intl.NumberFormat("en-IN", {

        style: "currency",

        currency: "INR",

        minimumFractionDigits: 2,

        maximumFractionDigits: 2

    });


function customerFormatCurrency(value) {

    if (
        value === null ||
        value === undefined ||
        value === ""
    ) {

        return "Not recorded";

    }

    if (
        typeof value !== "number" &&
        typeof value !== "string"
    ) {

        return "Not recorded";

    }

    if (
        typeof value === "string" &&
        value.trim() === ""
    ) {

        return "Not recorded";

    }

    const amount = Number(value);

    if (!Number.isFinite(amount)) {

        return "Not recorded";

    }

    return customerCurrencyFormatter.format(amount);

}


/* ==========================================================
   UTC DATE FORMATTING
   ========================================================== */

const customerDateFormatter =
    new Intl.DateTimeFormat("en-GB", {

        day: "2-digit",

        month: "short",

        year: "numeric",

        hour: "2-digit",

        minute: "2-digit",

        second: "2-digit",

        hourCycle: "h23",

        timeZone: "UTC"

    });


function customerFormatDate(value) {

    if (!value) {

        return "Not recorded";

    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {

        return "Not recorded";

    }

    return `${customerDateFormatter.format(date)} UTC`;

}


/* ==========================================================
   LABEL AND ID UTILITIES
   ========================================================== */

function customerFormatLabel(value) {

    if (
        typeof value !== "string" ||
        !value.trim()
    ) {

        return "Unknown";

    }

    return value

        .trim()

        .replace(/_/g, " ")

        .replace(/\b\w/g, character =>
            character.toUpperCase()
        );

}


function customerFormatInitials(name) {

    if (
        typeof name !== "string" ||
        !name.trim()
    ) {

        return "C";

    }

    return name

        .trim()

        .split(/\s+/)

        .slice(0, 2)

        .map(word => word.charAt(0).toUpperCase())

        .join("");

}


function customerValidId(value) {

    const id = Number(value);

    return Number.isSafeInteger(id) && id > 0;

}


/* ==========================================================
   CLEAR SENSITIVE WORKSPACE STATE
   ========================================================== */

function customerClearSessionState() {

    customerState.customerRequestId += 1;

    customerState.subscriptionRequestId += 1;

    customerState.token = null;

    customerState.currentUser = null;

    customerState.customers = [];

    customerState.selectedCustomerId = null;

    customerState.summary = null;

    customerState.billingHistory = null;

    customerState.subscriptions = [];

    customerState.selectedSubscriptionId = null;

    customerState.subscriptionHistory = null;

    customerSetHidden("appShell", true);

    customerSetHidden("customerWorkspace", true);

    customerSetHidden("subscriptionContent", true);

    customerElement("billingTimeline").replaceChildren();

    customerElement("subscriptionTimeline")
        .replaceChildren();

    customerElement("planChanges").replaceChildren();

    customerElement("customerSelect").replaceChildren();

    customerElement("subscriptionSelect")
        .replaceChildren();

    const sensitiveFields = [

        "userName",
        "userAvatar",
        "customerName",
        "customerCompany",
        "customerEmail",
        "customerAvatar",
        "customerReference",
        "totalBilled",
        "totalPaid",
        "totalRefunded",
        "netPaid",
        "totalOutstanding",
        "totalSubscriptions",
        "activeSubscriptions",
        "totalInvoices",
        "totalPayments",
        "failedPayments",
        "totalRefunds",
        "currentPlan",
        "currentStatus",
        "totalPlanChanges",
        "subscriptionEventCount",
        "timelineCount"

    ];

    for (const field of sensitiveFields) {

        customerSetText(field, "—");

    }

    customerClearError("workspaceError");

    customerClearError("subscriptionError");

}


/* ==========================================================
   AUTHORIZATION REDIRECTS
   ========================================================== */

function customerRedirectToSignin() {

    sessionStorage.removeItem(CUSTOMER_TOKEN_KEY);

    customerClearSessionState();

    window.location.replace("/signin");

}


function customerRedirectToHome() {

    customerClearSessionState();

    window.location.replace("/home");

}


/* ==========================================================
   SECURE API REQUEST
   ========================================================== */

async function customerApiRequest(
    path,
    options = {}
) {

    const token = customerState.token;

    if (
        !token ||
        sessionStorage.getItem(CUSTOMER_TOKEN_KEY) !== token
    ) {

        customerRedirectToSignin();

        throw new Error(
            "Authentication is required."
        );

    }

    const headers = new Headers(options.headers || {});

    headers.set(
        "Authorization",
        `Bearer ${token}`
    );

    headers.set(
        "Accept",
        "application/json"
    );

    const response = await fetch(path, {

        ...options,

        headers,

        cache: "no-store"

    });

    if (
        customerState.token !== token ||
        sessionStorage.getItem(CUSTOMER_TOKEN_KEY) !== token
    ) {

        throw new Error(
            "The authentication session has changed."
        );

    }

    if (response.status === 401) {

        customerRedirectToSignin();

        throw new Error(
            "Your session has expired."
        );

    }

    if (response.status === 403) {

        customerRedirectToHome();

        throw new Error(
            "Administrator privileges are required."
        );

    }

    let data = null;

    try {

        data = await response.json();

    } catch {

        data = null;

    }

    if (!response.ok) {

        throw new Error(

            customerExtractError(
                data,
                `Request failed (${response.status}).`
            )

        );

    }

    return data;

}


/* ==========================================================
   ADMINISTRATOR AUTHENTICATION
   ========================================================== */

async function customerAuthenticate() {

    customerSetHidden("appShell", true);

    customerSetHidden("authLoading", false);

    const token = sessionStorage.getItem(
        CUSTOMER_TOKEN_KEY
    );

    if (!token) {

        customerRedirectToSignin();

        return false;

    }

    customerState.token = token;

    try {

        const user = await customerApiRequest(
            "/auth/me"
        );

        if (
            !user ||
            typeof user !== "object" ||
            user.is_active === false
        ) {

            customerRedirectToSignin();

            return false;

        }

        if (user.role !== "admin") {

            customerRedirectToHome();

            return false;

        }

        customerState.currentUser = user;

        const name =
            user.full_name ||
            user.email ||
            "Administrator";

        customerSetText("userName", name);

        customerSetText(
            "userAvatar",
            customerFormatInitials(name)
        );

        customerSetHidden("authLoading", true);

        customerSetHidden("appShell", false);

        return true;

    } catch (error) {

        if (customerState.token !== null) {

            customerRedirectToSignin();

        }

        return false;

    }

}


/* ==========================================================
   LOGOUT
   ========================================================== */

async function customerLogout() {

    const token = customerState.token;

    sessionStorage.removeItem(CUSTOMER_TOKEN_KEY);

    customerClearSessionState();

    try {

        if (token) {

            await fetch("/auth/logout", {

                method: "POST",

                headers: {

                    Authorization: `Bearer ${token}`

                },

                cache: "no-store",

                signal: AbortSignal.timeout(3000)

            });

        }

    } catch {

        // Local authentication has already been cleared.

    } finally {

        window.location.replace("/signin");

    }

}
/* ==========================================================
   CUSTOMER DIRECTORY
   ========================================================== */

async function customerLoadDirectory() {

    customerClearError("workspaceError");

    customerSetDisabled("customerSelect", true);

    customerSetDisabled("loadCustomerButton", true);

    try {

        const customers = await customerApiRequest(
            "/customers"
        );

        if (!Array.isArray(customers)) {

            throw new Error(
                "Invalid customer directory response."
            );

        }

        customerState.customers = customers
            .filter(customer =>
                customerValidId(customer.id)
            )
            .sort((first, second) =>
                String(first.name || "").localeCompare(
                    String(second.name || "")
                )
            );

        const select = customerElement(
            "customerSelect"
        );

        select.replaceChildren();

        const placeholder = customerCreateElement(
            "option",
            "",
            customerState.customers.length > 0
                ? "Select a customer"
                : "No customers available"
        );

        placeholder.value = "";

        select.appendChild(placeholder);

        for (const customer of customerState.customers) {

            const option = customerCreateElement(

                "option",

                "",

                `${customer.name} (#${customer.id})`

            );

            option.value = String(customer.id);

            select.appendChild(option);

        }

        customerSetDisabled(
            "customerSelect",
            customerState.customers.length === 0
        );

    } catch (error) {

        if (!customerState.token) {

            return;

        }

        customerShowError(

            "workspaceError",

            error.message ||
                "Unable to retrieve customers."

        );

    }

}


/* ==========================================================
   RESET SUBSCRIPTION WORKSPACE
   ========================================================== */

function customerResetSubscriptionWorkspace() {

    customerState.subscriptionRequestId += 1;

    customerState.subscriptions = [];

    customerState.selectedSubscriptionId = null;

    customerState.subscriptionHistory = null;

    customerClearError("subscriptionError");

    customerSetHidden("subscriptionLoading", true);

    customerSetHidden("subscriptionContent", true);

    customerSetHidden("subscriptionInitial", false);

    customerSetHidden("planChangesEmpty", true);

    customerSetHidden(
        "subscriptionEventsEmpty",
        true
    );

    customerElement("planChanges")
        .replaceChildren();

    customerElement("subscriptionTimeline")
        .replaceChildren();

    const select = customerElement(
        "subscriptionSelect"
    );

    select.replaceChildren();

    const placeholder = customerCreateElement(

        "option",

        "",

        "Select a subscription"

    );

    placeholder.value = "";

    select.appendChild(placeholder);

    customerSetDisabled(
        "subscriptionSelect",
        true
    );

    customerSetDisabled(
        "loadSubscriptionButton",
        true
    );

    customerSetText("currentPlan", "—");

    customerSetText("currentStatus", "—");

    customerSetText("totalPlanChanges", "0");

    customerSetText(
        "subscriptionEventCount",
        "0"
    );

}


/* ==========================================================
   RESET CUSTOMER WORKSPACE
   ========================================================== */

function customerResetWorkspace() {

    customerState.customerRequestId += 1;

    customerState.selectedCustomerId = null;

    customerState.summary = null;

    customerState.billingHistory = null;

    customerResetSubscriptionWorkspace();

    customerSetHidden("customerWorkspace", true);

    customerSetHidden("workspaceLoading", true);

    customerSetHidden("initialState", false);

    customerSetDisabled("refreshButton", true);

    customerClearError("workspaceError");

    customerElement("billingTimeline")
        .replaceChildren();

    customerElement("eventTypeFilter").value = "";

    customerElement("timelineOrder").value = "asc";

    customerSetText("timelineCount", "0 events");

    customerSetHidden("timelineEmpty", true);

    const profileFields = [

        "customerName",
        "customerCompany",
        "customerEmail",
        "customerAvatar",
        "customerReference"

    ];

    for (const field of profileFields) {

        customerSetText(field, "—");

    }

    const financialFields = [

        "totalBilled",
        "totalPaid",
        "totalRefunded",
        "netPaid",
        "totalOutstanding"

    ];

    for (const field of financialFields) {

        customerSetText(field, "₹0.00");

    }

    const activityFields = [

        "totalSubscriptions",
        "activeSubscriptions",
        "totalInvoices",
        "totalPayments",
        "failedPayments",
        "totalRefunds"

    ];

    for (const field of activityFields) {

        customerSetText(field, "0");

    }

}


/* ==========================================================
   CUSTOMER SELECTION HANDLER
   ========================================================== */

function customerHandleSelection() {

    customerResetWorkspace();

    const selectedValue = customerElement(
        "customerSelect"
    ).value;

    const validSelection =

        customerValidId(selectedValue) &&

        customerState.customers.some(customer =>
            Number(customer.id) === Number(selectedValue)
        );

    customerSetDisabled(

        "loadCustomerButton",

        !validSelection

    );

}


/* ==========================================================
   CUSTOMER RESPONSE VALIDATION
   ========================================================== */

function customerValidateWorkspaceResponse(
    customerId,
    summary,
    history
) {

    if (
        !summary ||
        typeof summary !== "object" ||
        Array.isArray(summary)
    ) {

        throw new Error(
            "Invalid customer activity summary."
        );

    }

    if (
        !history ||
        typeof history !== "object" ||
        !Array.isArray(history.events)
    ) {

        throw new Error(
            "Invalid customer billing history."
        );

    }

    if (

        Number(summary.customer_id) !== customerId ||

        Number(history.customer_id) !== customerId

    ) {

        throw new Error(
            "Customer response identity mismatch."
        );

    }

    if (

        summary.currency !== "INR" ||

        history.currency !== "INR"

    ) {

        throw new Error(
            "Unsupported billing currency."
        );

    }

    const invalidEvent = history.events.some(event =>

        !event ||

        Number(event.customer_id) !== customerId

    );

    if (invalidEvent) {

        throw new Error(
            "Billing history contains an unrelated customer event."
        );

    }

    if (
        history.total_events !== history.events.length
    ) {

        throw new Error(
            "Billing history event count is inconsistent."
        );

    }

}


/* ==========================================================
   CUSTOMER WORKSPACE API INTEGRATION
   ========================================================== */

async function customerLoadWorkspace(
    requestedCustomerId = null
) {

    const customerId = Number(

        requestedCustomerId ??

        customerElement("customerSelect").value

    );

    if (

        !customerValidId(customerId) ||

        !customerState.customers.some(customer =>
            Number(customer.id) === customerId
        )

    ) {

        customerShowError(

            "workspaceError",

            "Please select a valid customer."

        );

        return;

    }

    customerResetWorkspace();

    const requestId =
        customerState.customerRequestId;

    customerSetDisabled("loadCustomerButton", true);

    customerSetDisabled("refreshButton", true);

    customerSetHidden("initialState", true);

    customerSetHidden("workspaceLoading", false);

    try {

        const [summary, history] = await Promise.all([

            customerApiRequest(
                `/customers/${customerId}/activity-summary`
            ),

            customerApiRequest(
                `/customers/${customerId}/billing-history`
            )

        ]);

        if (

            requestId !==
                customerState.customerRequestId ||

            !customerState.token ||

            Number(
                customerElement("customerSelect").value
            ) !== customerId

        ) {

            return;

        }

        customerValidateWorkspaceResponse(

            customerId,

            summary,

            history

        );

        customerState.selectedCustomerId =
            customerId;

        customerState.summary = summary;

        customerState.billingHistory = history;

        /*
         * Rendering functions will be implemented
         * in the following development steps.
         */

        customerRenderProfile(summary);

        customerRenderSummary(summary);

        customerRenderBillingTimeline();

        customerActivateTab("timeline");

        customerSetHidden(
            "customerWorkspace",
            false
        );

        customerSetDisabled(
            "refreshButton",
            false
        );

    } catch (error) {

        if (

            requestId !==
                customerState.customerRequestId ||

            !customerState.token

        ) {

            return;

        }

        customerResetWorkspace();

        customerShowError(

            "workspaceError",

            error.message ||
                "Unable to load customer intelligence."

        );

        customerSetDisabled(
            "loadCustomerButton",
            false
        );

    } finally {

        if (

            requestId ===
                customerState.customerRequestId &&

            customerState.token

        ) {

            customerSetHidden(
                "workspaceLoading",
                true
            );

            customerSetDisabled(
                "loadCustomerButton",
                false
            );

        }

    }

}


/* ==========================================================
   REFRESH CUSTOMER WORKSPACE
   ========================================================== */

async function customerRefreshWorkspace() {

    const customerId =
        customerState.selectedCustomerId;

    if (!customerValidId(customerId)) {

        return;

    }

    await customerLoadWorkspace(customerId);

}
/* ==========================================================
   CUSTOMER PROFILE RENDERING
   ========================================================== */

function customerRenderProfile(summary) {

    const customerName =
        summary.customer_name || "Unknown customer";

    customerSetText(
        "customerName",
        customerName
    );

    customerSetText(
        "customerCompany",
        summary.company_name || "Individual customer"
    );

    customerSetText(
        "customerEmail",
        summary.customer_email || "Not recorded"
    );

    customerSetText(
        "customerAvatar",
        customerFormatInitials(customerName)
    );

    customerSetText(
        "customerReference",
        `CUS-${String(summary.customer_id).padStart(5, "0")}`
    );

}


/* ==========================================================
   ACTIVITY COUNT FORMATTING
   ========================================================== */

const customerCountFormatter =
    new Intl.NumberFormat("en-IN");


function customerFormatCount(value) {

    if (
        typeof value !== "number" ||
        !Number.isSafeInteger(value) ||
        value < 0
    ) {

        return "Not recorded";

    }

    return customerCountFormatter.format(value);

}


/* ==========================================================
   FINANCIAL INTELLIGENCE RENDERING
   ========================================================== */

function customerRenderFinancialSummary(summary) {

    const financialFields = {

        totalBilled: summary.total_billed,

        totalPaid: summary.total_paid,

        totalRefunded: summary.total_refunded,

        netPaid: summary.net_paid,

        totalOutstanding: summary.total_outstanding

    };

    for (
        const [elementId, amount]
        of Object.entries(financialFields)
    ) {

        customerSetText(

            elementId,

            customerFormatCurrency(amount)

        );

    }

}


/* ==========================================================
   CUSTOMER ACTIVITY SUMMARY RENDERING
   ========================================================== */

function customerRenderActivitySummary(summary) {

    const activityFields = {

        totalSubscriptions:
            summary.total_subscriptions,

        activeSubscriptions:
            summary.active_subscriptions,

        totalInvoices:
            summary.total_invoices,

        totalPayments:
            summary.total_payments,

        failedPayments:
            summary.failed_payments,

        totalRefunds:
            summary.refunds

    };

    for (
        const [elementId, count]
        of Object.entries(activityFields)
    ) {

        customerSetText(

            elementId,

            customerFormatCount(count)

        );

    }

}


/* ==========================================================
   COMPLETE CUSTOMER SUMMARY RENDERING
   ========================================================== */

function customerRenderSummary(summary) {

    customerRenderFinancialSummary(summary);

    customerRenderActivitySummary(summary);

}
/* ==========================================================
   BILLING TIMELINE EVENT CONFIGURATION
   ========================================================== */

const CUSTOMER_EVENT_CONFIG = Object.freeze({

    subscription: {

        icon: "↻",

        label: "Subscription",

        className: "subscription"

    },

    invoice: {

        icon: "▤",

        label: "Invoice",

        className: "invoice"

    },

    payment: {

        icon: "₹",

        label: "Payment",

        className: "payment"

    },

    refund: {

        icon: "↶",

        label: "Refund",

        className: "refund"

    }

});


function customerGetEventConfig(event) {

    if (event.event_type === "payment_failed") {

        return {

            icon: "!",

            label: "Payment",

            className: "failed"

        };

    }

    if (

        Object.prototype.hasOwnProperty.call(

            CUSTOMER_EVENT_CONFIG,

            event.entity_type

        )

    ) {

        return CUSTOMER_EVENT_CONFIG[
            event.entity_type
        ];

    }

    return {

        icon: "•",

        label: "Billing event",

        className: ""

    };

}


/* ==========================================================
   TIMELINE METADATA UTILITIES
   ========================================================== */

function customerAppendTimelineMeta(
    container,
    label,
    value
) {

    if (

        value === null ||

        value === undefined ||

        value === ""

    ) {

        return;

    }

    const item = customerCreateElement(

        "span",

        "",

        `${label}: ${value}`

    );

    container.appendChild(item);

}


function customerCreateStatusBadge(status) {

    const allowedStatuses = new Set([

        "trial",
        "active",
        "past_due",
        "paused",
        "cancelled",
        "draft",
        "paid",
        "unpaid",
        "void",
        "failed",
        "pending",
        "success",
        "refunded"

    ]);

    const statusClass = allowedStatuses.has(status)

        ? status

        : "";

    return customerCreateElement(

        "span",

        `status-badge ${statusClass}`,

        customerFormatLabel(status)

    );

}


/* ==========================================================
   TIMELINE STATUS TRANSITIONS
   ========================================================== */

function customerCreateStatusTransition(event) {

    if (!event.old_status && !event.new_status) {

        return null;

    }

    const transition = customerCreateElement(

        "div",

        "timeline-meta"

    );

    transition.appendChild(

        customerCreateElement(

            "span",

            "",

            "Status"

        )

    );

    if (event.old_status) {

        transition.appendChild(

            customerCreateStatusBadge(
                event.old_status
            )

        );

    }

    if (event.old_status && event.new_status) {

        transition.appendChild(

            customerCreateElement(
                "span",
                "",
                "→"
            )

        );

    }

    if (event.new_status) {

        transition.appendChild(

            customerCreateStatusBadge(
                event.new_status
            )

        );

    }

    return transition;

}


/* ==========================================================
   TIMELINE PLAN TRANSITIONS
   ========================================================== */

function customerCreatePlanTransition(event) {

    if (
        !event.old_plan_name &&
        !event.new_plan_name
    ) {

        return null;

    }

    const transition = customerCreateElement(

        "div",

        "timeline-meta"

    );

    const oldPlan =
        event.old_plan_name || "Not recorded";

    const newPlan =
        event.new_plan_name || "Not recorded";

    transition.appendChild(

        customerCreateElement(

            "span",

            "",

            `Plan: ${oldPlan} → ${newPlan}`

        )

    );

    return transition;

}


/* ==========================================================
   TIMELINE AMOUNT LABELS
   ========================================================== */

function customerGetAmountLabel(event) {

    switch (event.event_type) {

        case "subscription_plan_changed":

            return "Net proration adjustment";

        case "invoice_generated":

            return "Invoice amount";

        case "payment_received":

            return "Payment received";

        case "payment_failed":

            return "Attempted payment";

        case "refund_issued":

            return "Refund amount";

        default:

            return "Amount";

    }

}


/* ==========================================================
   CREATE INDIVIDUAL TIMELINE EVENT
   ========================================================== */

function customerCreateTimelineEvent(event) {

    const config = customerGetEventConfig(event);

    const item = customerCreateElement(

        "article",

        "timeline-item"

    );

    /* Event marker */

    const marker = customerCreateElement(

        "div",

        `timeline-marker ${config.className}`,

        config.icon

    );

    marker.setAttribute(
        "aria-hidden",
        "true"
    );

    /* Event card */

    const card = customerCreateElement(

        "div",

        "timeline-card"

    );

    /* Header */

    const header = customerCreateElement(

        "div",

        "timeline-card-header"

    );

    const heading = customerCreateElement("div");

    const badgeClass =

        config.className === "failed"

            ? "payment"

            : config.className;

    const category = customerCreateElement(

        "span",

        `event-badge ${badgeClass}`,

        config.label

    );

    const title = customerCreateElement(

        "h3",

        "",

        event.title || "Billing event"

    );

    heading.append(category, title);

    const timestamp = customerCreateElement(

        "time",

        "timeline-date",

        customerFormatDate(event.occurred_at)

    );

    if (event.occurred_at) {

        timestamp.dateTime =
            event.occurred_at;

    }

    header.append(heading, timestamp);

    card.appendChild(header);

    /* Event description */

    const description = customerCreateElement(

        "p",

        "timeline-description",

        event.description ||
            "No additional description recorded."

    );

    card.appendChild(description);

    /* Financial information */

    if (

        event.amount !== null &&

        event.amount !== undefined

    ) {

        const amount = customerCreateElement(

            "p",

            "timeline-amount",

            `${customerGetAmountLabel(event)}: ${
                customerFormatCurrency(event.amount)
            }`

        );

        card.appendChild(amount);

    }

    /* Plan transition */

    const planTransition =
        customerCreatePlanTransition(event);

    if (planTransition) {

        card.appendChild(planTransition);

    }

    /* Status transition */

    const statusTransition =
        customerCreateStatusTransition(event);

    if (statusTransition) {

        card.appendChild(statusTransition);

    }

    /* Event metadata */

    const metadata = customerCreateElement(

        "div",

        "timeline-meta"

    );

    customerAppendTimelineMeta(

        metadata,

        "Subscription",

        event.subscription_id

    );

    customerAppendTimelineMeta(

        metadata,

        "Invoice",

        event.invoice_id

    );

    customerAppendTimelineMeta(

        metadata,

        "Payment",

        event.payment_id

    );

    customerAppendTimelineMeta(

        metadata,

        "Refund",

        event.refund_id

    );

    customerAppendTimelineMeta(

        metadata,

        "Reference",

        event.reference

    );

    customerAppendTimelineMeta(

        metadata,

        "Audit event",

        event.audit_log_id

    );

    if (metadata.childElementCount > 0) {

        card.appendChild(metadata);

    }

    /* Actor information */

    const actor = customerCreateElement(

        "p",

        "timeline-actor",

        `Performed by: ${
            event.performed_by || "Not recorded"
        }`

    );

    card.appendChild(actor);

    /* Historical data source */

    const sourceLabel =

        event.source === "audit_log"

            ? "Audit log"

            : event.source === "billing_record"

                ? "Billing record"

                : "Not recorded";

    const source = customerCreateElement(

        "p",

        "timeline-actor",

        `Source: ${sourceLabel}`

    );

    card.appendChild(source);

    item.append(marker, card);

    return item;

}


/* ==========================================================
   REUSABLE TIMELINE RENDERER
   ========================================================== */

function customerRenderTimelineEvents(
    containerId,
    events,
    emptyStateId
) {

    const container = customerElement(
        containerId
    );

    container.replaceChildren();

    const validEvents = Array.isArray(events)

        ? events

        : [];

    customerSetHidden(

        emptyStateId,

        validEvents.length > 0

    );

    if (validEvents.length === 0) {

        return;

    }

    const fragment =
        document.createDocumentFragment();

    for (const event of validEvents) {

        fragment.appendChild(

            customerCreateTimelineEvent(event)

        );

    }

    container.appendChild(fragment);

}


/* ==========================================================
   CUSTOMER BILLING TIMELINE FILTERING
   ========================================================== */

function customerRenderBillingTimeline() {

    const history =
        customerState.billingHistory;

    const allEvents =

        Array.isArray(history?.events)

            ? history.events

            : [];

    const category = customerElement(

        "eventTypeFilter"

    ).value;

    const order = customerElement(

        "timelineOrder"

    ).value;

    let filteredEvents = allEvents.filter(event =>

        !category ||

        event.entity_type === category

    );

    /*
     * The backend already returns events in
     * chronological order with deterministic
     * ordering for identical timestamps.
     *
     * Reverse a copy for newest-first display.
     * Do not mutate the original API response.
     */

    if (order === "desc") {

        filteredEvents =
            [...filteredEvents].reverse();

    }

    customerSetText(

        "timelineCount",

        `${filteredEvents.length} of ${
            allEvents.length
        } events`

    );

    customerRenderTimelineEvents(

        "billingTimeline",

        filteredEvents,

        "timelineEmpty"

    );

}
/* ==========================================================
   CUSTOMER-SPECIFIC SUBSCRIPTION DIRECTORY
   ========================================================== */

async function customerLoadSubscriptions() {

    const customerId =
        customerState.selectedCustomerId;

    if (!customerValidId(customerId)) {

        return;

    }

    customerResetSubscriptionWorkspace();

    const requestId =
        customerState.subscriptionRequestId;

    customerSetHidden("subscriptionInitial", true);

    customerSetHidden("subscriptionLoading", false);

    try {

        const subscriptions = [];

        const seenIds = new Set();

        const limit = 100;

        let skip = 0;

        while (true) {

            const parameters = new URLSearchParams({

                customer_id: String(customerId),

                skip: String(skip),

                limit: String(limit)

            });

            const page = await customerApiRequest(

                `/subscriptions?${parameters.toString()}`

            );

            if (

                requestId !==
                    customerState.subscriptionRequestId ||

                customerState.selectedCustomerId !==
                    customerId ||

                !customerState.token

            ) {

                return;

            }

            if (!Array.isArray(page)) {

                throw new Error(
                    "Invalid subscription directory response."
                );

            }

            if (page.length > limit) {

                throw new Error(
                    "Invalid subscription page size."
                );

            }

            for (const subscription of page) {

                if (

                    !subscription ||

                    !customerValidId(subscription.id) ||

                    Number(subscription.customer_id) !==
                        customerId

                ) {

                    throw new Error(
                        "Subscription customer identity mismatch."
                    );

                }

                const subscriptionId =
                    Number(subscription.id);

                if (seenIds.has(subscriptionId)) {

                    throw new Error(
                        "Duplicate subscription record detected."
                    );

                }

                seenIds.add(subscriptionId);

                subscriptions.push(subscription);

            }

            if (page.length < limit) {

                break;

            }

            skip += page.length;

        }

        customerState.subscriptions =
            subscriptions.sort(
                (first, second) =>
                    Number(first.id) - Number(second.id)
            );

        customerRenderSubscriptionOptions();

        customerSetHidden(
            "subscriptionInitial",
            false
        );

    } catch (error) {

        if (

            requestId !==
                customerState.subscriptionRequestId ||

            !customerState.token

        ) {

            return;

        }

        customerShowError(

            "subscriptionError",

            error.message ||
                "Unable to retrieve subscriptions."

        );

    } finally {

        if (

            requestId ===
                customerState.subscriptionRequestId &&

            customerState.token

        ) {

            customerSetHidden(
                "subscriptionLoading",
                true
            );

        }

    }

}


/* ==========================================================
   SUBSCRIPTION DROPDOWN RENDERING
   ========================================================== */

function customerRenderSubscriptionOptions() {

    const select = customerElement(
        "subscriptionSelect"
    );

    select.replaceChildren();

    const subscriptions =
        customerState.subscriptions;

    const placeholder = customerCreateElement(

        "option",

        "",

        subscriptions.length > 0

            ? "Select a subscription"

            : "No subscriptions available"

    );

    placeholder.value = "";

    select.appendChild(placeholder);

    for (const subscription of subscriptions) {

        const status = customerFormatLabel(
            subscription.status
        );

        const option = customerCreateElement(

            "option",

            "",

            `#${subscription.id} — Plan #${subscription.plan_id} — ${status}`

        );

        option.value = String(subscription.id);

        select.appendChild(option);

    }

    customerSetDisabled(

        "subscriptionSelect",

        subscriptions.length === 0

    );

    customerSetDisabled(
        "loadSubscriptionButton",
        true
    );

    const initial = customerElement(
        "subscriptionInitial"
    );

    const heading = initial.querySelector("h3");

    const description = initial.querySelector("p");

    if (subscriptions.length === 0) {

        heading.textContent =
            "No subscriptions available";

        description.textContent =
            "This customer has no recorded subscriptions.";

    } else {

        heading.textContent =
            "Select a subscription";

        description.textContent =
            "Discover its historical plan changes and billing activity.";

    }

}


/* ==========================================================
   SUBSCRIPTION SELECTION HANDLER
   ========================================================== */

function customerHandleSubscriptionSelection() {

    customerState.subscriptionRequestId += 1;

    customerState.selectedSubscriptionId = null;

    customerState.subscriptionHistory = null;

    customerClearError("subscriptionError");

    customerSetHidden(
        "subscriptionContent",
        true
    );

    customerSetHidden(
        "subscriptionLoading",
        true
    );

    customerSetHidden(
        "subscriptionInitial",
        false
    );

    customerElement("planChanges")
        .replaceChildren();

    customerElement("subscriptionTimeline")
        .replaceChildren();

    customerSetText("currentPlan", "—");

    customerSetText("currentStatus", "—");

    customerSetText("totalPlanChanges", "0");

    customerSetText("subscriptionEventCount", "0");

    const subscriptionId = Number(

        customerElement("subscriptionSelect").value

    );

    const validSelection =

        customerValidId(subscriptionId) &&

        customerState.subscriptions.some(

            subscription =>
                Number(subscription.id) === subscriptionId

        );

    customerSetDisabled(

        "loadSubscriptionButton",

        !validSelection

    );

}


/* ==========================================================
   SUBSCRIPTION HISTORY RESPONSE VALIDATION
   ========================================================== */

function customerValidateSubscriptionHistory(
    history,
    customerId,
    subscriptionId
) {

    if (

        !history ||

        typeof history !== "object" ||

        !Array.isArray(history.plan_changes) ||

        !Array.isArray(history.events)

    ) {

        throw new Error(
            "Invalid subscription history response."
        );

    }

    if (

        Number(history.customer_id) !== customerId ||

        Number(history.subscription_id) !== subscriptionId

    ) {

        throw new Error(
            "Subscription history identity mismatch."
        );

    }

    if (history.currency !== "INR") {

        throw new Error(
            "Unsupported subscription billing currency."
        );

    }

    if (

        history.total_plan_changes !==
            history.plan_changes.length ||

        history.total_events !==
            history.events.length

    ) {

        throw new Error(
            "Subscription history count is inconsistent."
        );

    }

    const invalidChange = history.plan_changes.some(

        change =>

            !change ||

            Number(change.subscription_id) !==
                subscriptionId

    );

    if (invalidChange) {

        throw new Error(
            "Unrelated plan change detected."
        );

    }

    const invalidEvent = history.events.some(

        event =>

            !event ||

            Number(event.customer_id) !==
                customerId ||

            Number(event.subscription_id) !==
                subscriptionId

    );

    if (invalidEvent) {

        throw new Error(
            "Unrelated subscription event detected."
        );

    }

}


/* ==========================================================
   SUBSCRIPTION HISTORY API INTEGRATION
   ========================================================== */

async function customerLoadSubscriptionHistory() {

    const customerId =
        customerState.selectedCustomerId;

    const subscriptionId = Number(

        customerElement("subscriptionSelect").value

    );

    if (

        !customerValidId(customerId) ||

        !customerValidId(subscriptionId) ||

        !customerState.subscriptions.some(

            subscription =>

                Number(subscription.id) ===
                    subscriptionId &&

                Number(subscription.customer_id) ===
                    customerId

        )

    ) {

        customerShowError(

            "subscriptionError",

            "Please select a valid subscription."

        );

        return;

    }

    customerHandleSubscriptionSelection();

    const requestId =
        customerState.subscriptionRequestId;

    customerSetDisabled(
        "loadSubscriptionButton",
        true
    );

    customerSetHidden(
        "subscriptionInitial",
        true
    );

    customerSetHidden(
        "subscriptionLoading",
        false
    );

    try {

        const history = await customerApiRequest(

            `/subscriptions/${subscriptionId}/history`

        );

        if (

            requestId !==
                customerState.subscriptionRequestId ||

            customerState.selectedCustomerId !==
                customerId ||

            Number(
                customerElement("subscriptionSelect").value
            ) !== subscriptionId ||

            !customerState.token

        ) {

            return;

        }

        customerValidateSubscriptionHistory(

            history,

            customerId,

            subscriptionId

        );

        customerState.selectedSubscriptionId =
            subscriptionId;

        customerState.subscriptionHistory =
            history;

        customerRenderSubscriptionOverview(history);

        /*
         * The visual plan change renderer will be
         * implemented in the next development step.
         */

        customerRenderPlanChanges(
            history.plan_changes
        );

        customerRenderTimelineEvents(

            "subscriptionTimeline",

            history.events,

            "subscriptionEventsEmpty"

        );

        customerSetHidden(
            "subscriptionContent",
            false
        );

    } catch (error) {

        if (

            requestId !==
                customerState.subscriptionRequestId ||

            !customerState.token

        ) {

            return;

        }

        customerState.selectedSubscriptionId = null;

        customerState.subscriptionHistory = null;

        customerSetHidden(
            "subscriptionContent",
            true
        );

        customerShowError(

            "subscriptionError",

            error.message ||
                "Unable to retrieve subscription history."

        );

        customerSetHidden(
            "subscriptionInitial",
            false
        );

    } finally {

        if (

            requestId ===
                customerState.subscriptionRequestId &&

            customerState.token

        ) {

            customerSetHidden(
                "subscriptionLoading",
                true
            );

            customerSetDisabled(
                "loadSubscriptionButton",
                false
            );

        }

    }

}


/* ==========================================================
   SUBSCRIPTION OVERVIEW RENDERING
   ========================================================== */

function customerRenderSubscriptionOverview(history) {

    customerSetText(

        "currentPlan",

        history.current_plan_name ||

            `Plan #${history.current_plan_id}`

    );

    customerSetText(

        "currentStatus",

        customerFormatLabel(
            history.current_status
        )

    );

    customerSetText(

        "totalPlanChanges",

        customerFormatCount(
            history.total_plan_changes
        )

    );

    customerSetText(

        "subscriptionEventCount",

        customerFormatCount(
            history.total_events
        )

    );

}
/* ==========================================================
   HISTORICAL PLAN DISPLAY
   ========================================================== */

function customerGetHistoricalPlanName(name, id) {

    if (
        typeof name === "string" &&
        name.trim()
    ) {

        return name.trim();

    }

    if (customerValidId(id)) {

        return `Plan #${id}`;

    }

    return "Not recorded";

}


/* ==========================================================
   PLAN TRANSITION BOX
   ========================================================== */

function customerCreatePlanBox(
    label,
    name,
    price,
    className
) {

    const box = customerCreateElement(

        "div",

        `plan-box ${className}`

    );

    const planLabel = customerCreateElement(

        "span",

        "",

        label

    );

    const planName = customerCreateElement(

        "strong",

        "",

        name

    );

    const planPrice = customerCreateElement(

        "p",

        "",

        customerFormatCurrency(price)

    );

    box.append(

        planLabel,

        planName,

        planPrice

    );

    return box;

}


/* ==========================================================
   PLAN CHANGE TYPE BADGE
   ========================================================== */

function customerCreateChangeBadge(change) {

    const adjustmentType =
        change.adjustment_type;

    const allowedTypes = [

        "upgrade",

        "downgrade"

    ];

    const className = allowedTypes.includes(
        adjustmentType
    )

        ? adjustmentType

        : "";

    const label = adjustmentType

        ? customerFormatLabel(adjustmentType)

        : "Plan Change";

    return customerCreateElement(

        "span",

        `change-badge ${className}`,

        label

    );

}


/* ==========================================================
   PRORATION FINANCIAL ITEM
   ========================================================== */

function customerCreateProrationItem(
    label,
    amount,
    className = ""
) {

    const item = customerCreateElement(

        "div",

        `proration-item ${className}`

    );

    const itemLabel = customerCreateElement(

        "span",

        "",

        label

    );

    const itemAmount = customerCreateElement(

        "strong",

        "",

        customerFormatCurrency(amount)

    );

    item.append(

        itemLabel,

        itemAmount

    );

    return item;

}


/* ==========================================================
   PRORATION AVAILABILITY CHECK
   ========================================================== */

function customerHasProrationDetails(change) {

    const values = [

        change.charge_amount,

        change.credit_amount,

        change.net_amount,

        change.amount_due,

        change.customer_credit

    ];

    return values.some(value =>

        value !== null &&

        value !== undefined &&

        value !== ""

    );

}


/* ==========================================================
   PRORATION INTELLIGENCE GRID
   ========================================================== */

function customerCreateProrationGrid(change) {

    const grid = customerCreateElement(

        "div",

        "proration-grid"

    );

    grid.append(

        customerCreateProrationItem(

            "Prorated charge",

            change.charge_amount,

            "charge"

        ),

        customerCreateProrationItem(

            "Prorated credit",

            change.credit_amount,

            "credit"

        ),

        customerCreateProrationItem(

            "Net adjustment",

            change.net_amount

        ),

        customerCreateProrationItem(

            "Amount due",

            change.amount_due,

            "charge"

        ),

        customerCreateProrationItem(

            "Customer credit",

            change.customer_credit,

            "credit"

        )

    );

    return grid;

}


/* ==========================================================
   INDIVIDUAL PLAN CHANGE CARD
   ========================================================== */

function customerCreatePlanChangeCard(change) {

    const card = customerCreateElement(

        "article",

        "plan-change-card"

    );

    /* Header */

    const header = customerCreateElement(

        "div",

        "plan-change-header"

    );

    const badge =
        customerCreateChangeBadge(change);

    const date = customerCreateElement(

        "time",

        "plan-change-date",

        customerFormatDate(change.occurred_at)

    );

    if (change.occurred_at) {

        date.dateTime = change.occurred_at;

    }

    header.append(badge, date);

    card.appendChild(header);

    /* Previous and new plan */

    const transition = customerCreateElement(

        "div",

        "plan-transition"

    );

    const oldPlan = customerCreatePlanBox(

        "Previous plan",

        customerGetHistoricalPlanName(

            change.old_plan_name,

            change.old_plan_id

        ),

        change.old_plan_price,

        "old-plan"

    );

    const arrow = customerCreateElement(

        "div",

        "transition-arrow",

        "→"

    );

    arrow.setAttribute(

        "aria-hidden",

        "true"

    );

    const newPlan = customerCreatePlanBox(

        "New plan",

        customerGetHistoricalPlanName(

            change.new_plan_name,

            change.new_plan_id

        ),

        change.new_plan_price,

        "new-plan"

    );

    transition.append(

        oldPlan,

        arrow,

        newPlan

    );

    card.appendChild(transition);

    /* Financial adjustment details */

    if (customerHasProrationDetails(change)) {

        card.appendChild(

            customerCreateProrationGrid(change)

        );

    } else {

        const note = customerCreateElement(

            "p",

            "history-note",

            "Historical proration details were not recorded for this plan change."

        );

        card.appendChild(note);

    }

    /* Audit traceability */

    const metadata = customerCreateElement(

        "div",

        "timeline-meta"

    );

    customerAppendTimelineMeta(

        metadata,

        "Audit event",

        change.audit_log_id

    );

    customerAppendTimelineMeta(

        metadata,

        "Subscription",

        change.subscription_id

    );

    if (metadata.childElementCount > 0) {

        card.appendChild(metadata);

    }

    const actor = customerCreateElement(

        "p",

        "timeline-actor",

        `Performed by: ${
            change.performed_by || "Not recorded"
        }`

    );

    card.appendChild(actor);

    return card;

}


/* ==========================================================
   COMPLETE PLAN EVOLUTION RENDERER
   ========================================================== */

function customerRenderPlanChanges(changes) {

    const container = customerElement(
        "planChanges"
    );

    container.replaceChildren();

    const planChanges = Array.isArray(changes)

        ? changes

        : [];

    customerSetHidden(

        "planChangesEmpty",

        planChanges.length > 0

    );

    if (planChanges.length === 0) {

        return;

    }

    const fragment =
        document.createDocumentFragment();

    for (const change of planChanges) {

        fragment.appendChild(

            customerCreatePlanChangeCard(change)

        );

    }

    container.appendChild(fragment);

}
/* ==========================================================
   ACCESSIBLE TAB NAVIGATION
   ========================================================== */

function customerActivateTab(
    tabName,
    moveFocus = false
) {

    if (
        tabName !== "timeline" &&
        tabName !== "subscription"
    ) {

        return;

    }

    const isTimeline =
        tabName === "timeline";

    const timelineTab =
        customerElement("timelineTab");

    const subscriptionTab =
        customerElement("subscriptionTab");

    customerState.activeTab = tabName;

    /* Update active tab styling */

    timelineTab.classList.toggle(
        "active",
        isTimeline
    );

    subscriptionTab.classList.toggle(
        "active",
        !isTimeline
    );

    /* Update accessibility attributes */

    timelineTab.setAttribute(
        "aria-selected",
        String(isTimeline)
    );

    subscriptionTab.setAttribute(
        "aria-selected",
        String(!isTimeline)
    );

    timelineTab.tabIndex =
        isTimeline ? 0 : -1;

    subscriptionTab.tabIndex =
        isTimeline ? -1 : 0;

    /* Display the selected panel */

    customerSetHidden(
        "timelinePanel",
        !isTimeline
    );

    customerSetHidden(
        "subscriptionPanel",
        isTimeline
    );

    if (moveFocus) {

        const activeTab = isTimeline

            ? timelineTab

            : subscriptionTab;

        activeTab.focus();

    }

}


/* ==========================================================
   SUBSCRIPTION TAB OPENING
   ========================================================== */

async function customerOpenSubscriptionTab() {

    customerActivateTab("subscription");

    if (
        !customerValidId(
            customerState.selectedCustomerId
        )
    ) {

        return;

    }

    if (
        !customerElement(
            "subscriptionLoading"
        ).hidden
    ) {

        return;

    }

    if (
        customerState.subscriptions.length > 0
    ) {

        return;

    }

    await customerLoadSubscriptions();

}


/* ==========================================================
   KEYBOARD TAB NAVIGATION
   ========================================================== */

function customerHandleTabKeyboard(event) {

    let targetTab = null;

    switch (event.key) {

        case "ArrowLeft":

        case "ArrowRight":

            targetTab =

                customerState.activeTab === "timeline"

                    ? "subscription"

                    : "timeline";

            break;

        case "Home":

            targetTab = "timeline";

            break;

        case "End":

            targetTab = "subscription";

            break;

        default:

            return;

    }

    event.preventDefault();

    customerActivateTab(
        targetTab,
        true
    );

    if (targetTab === "subscription") {

        void customerOpenSubscriptionTab();

    }

}


/* ==========================================================
   EVENT LISTENER REGISTRATION
   ========================================================== */

function customerRegisterEventListeners() {

    /* Customer selection */

    customerElement("customerSelect")
        .addEventListener(

            "change",

            customerHandleSelection

        );

    /* Load selected customer */

    customerElement("loadCustomerButton")
        .addEventListener(

            "click",

            () => {

                void customerLoadWorkspace();

            }

        );

    /* Refresh customer information */

    customerElement("refreshButton")
        .addEventListener(

            "click",

            () => {

                void customerRefreshWorkspace();

            }

        );

    /* Billing timeline filters */

    customerElement("eventTypeFilter")
        .addEventListener(

            "change",

            customerRenderBillingTimeline

        );

    customerElement("timelineOrder")
        .addEventListener(

            "change",

            customerRenderBillingTimeline

        );

    /* Billing timeline tab */

    customerElement("timelineTab")
        .addEventListener(

            "click",

            () => {

                customerActivateTab("timeline");

            }

        );

    /* Subscription history tab */

    customerElement("subscriptionTab")
        .addEventListener(

            "click",

            () => {

                void customerOpenSubscriptionTab();

            }

        );

    /* Keyboard accessibility */

    customerElement("timelineTab")
        .addEventListener(

            "keydown",

            customerHandleTabKeyboard

        );

    customerElement("subscriptionTab")
        .addEventListener(

            "keydown",

            customerHandleTabKeyboard

        );

    /* Subscription selection */

    customerElement("subscriptionSelect")
        .addEventListener(

            "change",

            customerHandleSubscriptionSelection

        );

    /* Load subscription history */

    customerElement("loadSubscriptionButton")
        .addEventListener(

            "click",

            () => {

                void customerLoadSubscriptionHistory();

            }

        );

    /* Logout */

    customerElement("logoutButton")
        .addEventListener(

            "click",

            () => {

                void customerLogout();

            }

        );

}


/* ==========================================================
   APPLICATION INITIALIZATION
   ========================================================== */

async function customerInitialize() {

    customerSetHidden(
        "appShell",
        true
    );

    customerSetHidden(
        "authLoading",
        false
    );

    try {

        /* Verify administrator authorization */

        const authenticated =
            await customerAuthenticate();

        if (!authenticated) {

            return;

        }

        /* Initialize default workspace */

        customerResetWorkspace();

        customerActivateTab("timeline");

        /* Register interface interactions */

        customerRegisterEventListeners();

        /* Retrieve customer directory */

        await customerLoadDirectory();

    } catch (error) {

        if (!customerState.token) {

            return;

        }

        customerSetHidden(
            "authLoading",
            true
        );

        customerShowError(

            "workspaceError",

            error.message ||
                "Unable to initialize Customer 360 workspace."

        );

        console.error(

            "Customer 360 initialization failed:",

            error

        );

    }

}


/* ==========================================================
   APPLICATION ENTRY POINT
   ========================================================== */

if (document.readyState === "loading") {

    document.addEventListener(

        "DOMContentLoaded",

        () => {

            void customerInitialize();

        },

        { once: true }

    );

} else {

    void customerInitialize();

}


/* ==========================================================
   END OF BILLFLOW CUSTOMER 360 WORKSPACE
   ========================================================== */