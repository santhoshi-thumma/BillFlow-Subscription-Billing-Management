
"use strict";

/* ==========================================================
   BILLFLOW - AUDIT LOG VIEWER
   Authentication and API Integration
   ========================================================== */

const AUDIT_TOKEN_KEY = "billflow_access_token";

const auditState = {
    token: null,
    currentUser: null,
    records: [],
    customers: [],
    page: 1,
    pageSize: 10,
    hasNext: false,
    loading: false,
    filters: {}
};


/* ==========================================================
   DOM UTILITIES
   ========================================================== */

function auditElement(id) {
    return document.getElementById(id);
}


function auditSetText(id, value) {

    const element = auditElement(id);

    if (element) {
        element.textContent = value ?? "—";
    }

}


function auditSetHidden(id, hidden) {

    const element = auditElement(id);

    if (element) {
        element.hidden = hidden;
    }

}


function auditShowError(id, message) {

    auditSetText(id, message);

    auditSetHidden(id, false);

}


function auditClearError(id) {

    auditSetText(id, "");

    auditSetHidden(id, true);

}


/* ==========================================================
   AUTHENTICATION SESSION
   ========================================================== */

function auditGetToken() {

    return sessionStorage.getItem(AUDIT_TOKEN_KEY);

}


function auditRedirectToSignin() {
    auditCloseDetails();
    auditState.token = null;

    sessionStorage.removeItem(AUDIT_TOKEN_KEY);

    auditSetHidden("auditApp", true);

    window.location.replace("/signin");

}


function auditRedirectToHome() {
    auditCloseDetails();
    auditSetHidden("auditApp", true);

    window.location.replace("/home");

}


/* ==========================================================
   API ERROR HANDLING
   ========================================================== */

function auditExtractError(data, fallback) {

    if (typeof data?.detail === "string") {

        return data.detail;

    }

    if (Array.isArray(data?.detail)) {

        return data.detail
            .map(item => item.msg || "Invalid request")
            .join("; ");

    }

    return fallback;

}


/* ==========================================================
   SECURE API REQUEST
   ========================================================== */

async function auditApiRequest(path, options = {}) {

    const token = auditGetToken();

    if (!token || token !== auditState.token) {

        auditRedirectToSignin();

        throw new Error("Authentication session expired.");

    }

    const headers = new Headers(options.headers || {});

    headers.set(
        "Authorization",
        `Bearer ${token}`
    );

    headers.set("Accept", "application/json");

    const response = await fetch(path, {
        ...options,
        headers,
        cache: "no-store"
    });

    // Prevent stale responses from a previous session.

    if (auditGetToken() !== token) {

        throw new Error("Authentication session changed.");

    }

    if (response.status === 401) {

        auditRedirectToSignin();

        throw new Error("Authentication session expired.");

    }

    if (response.status === 403) {

        auditRedirectToHome();

        throw new Error(
            "Administrator privileges are required."
        );

    }

    const data = await response.json().catch(() => null);

    if (!response.ok) {

        throw new Error(
            auditExtractError(
                data,
                `Request failed: HTTP ${response.status}`
            )
        );

    }

    return data;

}


/* ==========================================================
   ADMINISTRATOR AUTHENTICATION
   ========================================================== */

async function auditAuthenticateAdministrator() {

    const token = auditGetToken();

    if (!token) {

        auditRedirectToSignin();

        return false;

    }

    auditState.token = token;

    const user = await auditApiRequest("/auth/me");

    if (!user || user.role !== "admin") {

        auditRedirectToHome();

        return false;

    }

    auditState.currentUser = user;

    const name = user.full_name || user.email || "Administrator";

    auditSetText("auditUserName", name);

    auditSetText("auditUserRole", "Administrator");

    auditSetText(
        "auditUserAvatar",
        name.charAt(0).toUpperCase()
    );

    auditSetHidden("auditAuthLoading", true);

    auditSetHidden("auditApp", false);

    return true;

}


/* ==========================================================
   CUSTOMER FILTER DATA
   ========================================================== */

async function auditLoadCustomers() {

    const customers = await auditApiRequest("/customers");

    if (!Array.isArray(customers)) {

        throw new Error("Invalid customer list response.");

    }

    auditState.customers = customers;

    const select = auditElement("auditCustomerFilter");

    select.replaceChildren();

    const defaultOption = document.createElement("option");

    defaultOption.value = "";

    defaultOption.textContent = "All customers";

    select.appendChild(defaultOption);

    for (const customer of customers) {

        const option = document.createElement("option");

        option.value = String(customer.id);

        option.textContent =
            `${customer.name} (#${customer.id})`;

        select.appendChild(option);

    }

}


/* ==========================================================
   DATE AND LABEL FORMATTING
   ========================================================== */

function auditFormatDate(value) {

    if (!value) {

        return "—";

    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {

        return "Invalid date";

    }

    return new Intl.DateTimeFormat("en-GB", {

        year: "numeric",

        month: "short",

        day: "2-digit",

        hour: "2-digit",

        minute: "2-digit",

        second: "2-digit",

        hourCycle: "h23",

        timeZone: "UTC"

    }).format(date) + " UTC";

}


function auditFormatLabel(value) {

    if (!value) {

        return "Unknown";

    }

    return String(value)
        .replace(/_/g, " ")
        .replace(/\b\w/g, char => char.toUpperCase());

}


function auditFormatAction(action) {

    const labels = {

        created: "Created",

        updated: "Updated",

        deleted: "Deleted",

        archived: "Archived",

        plan_changed: "Plan Changed",

        status_changed: "Status Changed",

        payment_status_changed: "Invoice Status Changed",

        payment_success: "Payment Received",

        payment_failed: "Payment Failed",

        payment_refunded: "Payment Refunded",

        refund_completed: "Refund Completed"

    };

    return Object.hasOwn(labels, action)
        ? labels[action]
        : auditFormatLabel(action);

}


/* ==========================================================
   SAFE TABLE CELL CREATION
   ========================================================== */

function auditCreateCell(value) {

    const cell = document.createElement("td");

    cell.textContent = value ?? "—";

    return cell;

}


function auditCreateBadge(value, type) {

    const badge = document.createElement("span");

    const safeValue = String(value || "unknown")
        .replace(/[^a-zA-Z0-9_-]/g, "");

    badge.classList.add(
        `audit-${type}-badge`,
        `audit-${type}-${safeValue}`
    );

    badge.textContent = type === "action"
        ? auditFormatAction(value)
        : auditFormatLabel(value);

    return badge;

}


/* ==========================================================
   CURRENT PAGE METRIC CARDS
   ========================================================== */

function auditRenderMetrics(records) {

    auditSetText(
        "auditMetricRecords",
        records.length
    );

    auditSetText(
        "auditMetricSubscriptions",
        records.filter(
            record => record.entity_type === "subscription"
        ).length
    );

    auditSetText(
        "auditMetricInvoices",
        records.filter(
            record => record.entity_type === "invoice"
        ).length
    );

    auditSetText(
        "auditMetricPayments",
        records.filter(
            record => record.entity_type === "payment"
        ).length
    );

}


/* ==========================================================
   AUDIT TABLE RENDERING
   ========================================================== */

function auditRenderTable(records) {

    const tbody = auditElement("auditTableBody");

    tbody.replaceChildren();

    auditRenderMetrics(records);

    auditSetText(
        "auditRecordCount",
        `${records.length} record(s) on page`
    );

    if (records.length === 0) {

        auditSetHidden("auditTableContainer", true);

        auditSetHidden("auditEmptyState", false);

        return;

    }

    auditSetHidden("auditEmptyState", true);

    for (const record of records) {

        const row = document.createElement("tr");

        // Date and time

        row.appendChild(
            auditCreateCell(
                auditFormatDate(record.created_at)
            )
        );

        // Action

        const actionCell = document.createElement("td");

        actionCell.appendChild(
            auditCreateBadge(record.action, "action")
        );

        row.appendChild(actionCell);

        // Entity type

        const entityCell = document.createElement("td");

        entityCell.appendChild(
            auditCreateBadge(record.entity_type, "entity")
        );

        row.appendChild(entityCell);

        // Entity ID

        row.appendChild(
            auditCreateCell(`#${record.entity_id}`)
        );

        // Performed by

        row.appendChild(
            auditCreateCell(record.performed_by)
        );

        // Details button

        const detailsCell = document.createElement("td");

        const button = document.createElement("button");

        button.type = "button";

        button.className = "audit-details-button";

        button.textContent = "View details";

        button.dataset.auditId = String(record.id);

        // Enabled in Step 195.57.6.

        button.addEventListener("click", () => {
    auditOpenDetails(record.id);
});

        detailsCell.appendChild(button);

        row.appendChild(detailsCell);

        tbody.appendChild(row);

    }

    auditSetHidden("auditTableContainer", false);

}


/* ==========================================================
   PAGINATION INFORMATION
   ========================================================== */

function auditRenderPagination() {

    const start = auditState.records.length
        ? ((auditState.page - 1) * auditState.pageSize) + 1
        : 0;

    const end = start
        ? start + auditState.records.length - 1
        : 0;

    const message = auditState.records.length
        ? `Page ${auditState.page} | Records ${start}–${end}`
        : `Page ${auditState.page} | No records`;

    auditSetText(
        "auditPaginationInfo",
        message
    );

    auditElement("auditPreviousButton").disabled =
        auditState.loading || auditState.page <= 1;

    auditElement("auditNextButton").disabled =
        auditState.loading || !auditState.hasNext;

}


/* ==========================================================
   FETCH AUDIT RECORDS
   ========================================================== */


async function auditLoadRecords() {

    if (auditState.loading) {

        return;

    }

    auditState.loading = true;

    auditSetControlsLoading(true);

    auditClearError("auditApiError");

    auditSetHidden("auditTableLoading", false);

    auditSetHidden("auditTableContainer", true);

    auditSetHidden("auditEmptyState", true);

    auditSetText(
        "auditRecordCount",
        "Loading records..."
    );

    try {

        const params = new URLSearchParams();

        params.set(
            "skip",
            String(
                (auditState.page - 1) * auditState.pageSize
            )
        );

        params.set(
            "limit",
            String(auditState.pageSize + 1)
        );

        // Add the selected filters.

        for (const [key, value] of Object.entries(
            auditState.filters
        )) {

            if (value !== "" && value != null) {

                params.set(key, String(value));

            }

        }

        const records = await auditApiRequest(
            `/audit-logs?${params.toString()}`
        );

        if (!Array.isArray(records)) {

            throw new Error(
                "Invalid audit records response."
            );

        }

        auditState.hasNext =
            records.length > auditState.pageSize;

        auditState.records =
            records.slice(0, auditState.pageSize);

        auditRenderTable(auditState.records);

    } catch (error) {

        auditState.records = [];

        auditState.hasNext = false;

        auditElement("auditTableBody").replaceChildren();

        auditSetText("auditMetricRecords", "—");

        auditSetText("auditMetricSubscriptions", "—");

        auditSetText("auditMetricInvoices", "—");

        auditSetText("auditMetricPayments", "—");

        auditSetText(
            "auditRecordCount",
            "Unable to load records"
        );

        auditShowError(
            "auditApiError",
            error.message || "Unable to retrieve audit records."
        );

    } finally {

        auditState.loading = false;

        auditSetHidden("auditTableLoading", true);

        auditSetControlsLoading(false);

        auditRenderPagination();

    }

}



/* ==========================================================
   SECURE LOGOUT
   ========================================================== */

async function auditLogout() {
    auditCloseDetails();
    const token = auditGetToken();

    auditSetHidden("auditApp", true);

    sessionStorage.removeItem(AUDIT_TOKEN_KEY);

    auditState.token = null;

    auditState.currentUser = null;

    auditState.records = [];

    auditState.customers = [];

    try {

        if (token) {

            await fetch("/auth/logout", {

                method: "POST",

                headers: {

                    Authorization: `Bearer ${token}`

                },

                cache: "no-store"

            });

        }

    } catch {

        // Local session has already been cleared.

    } finally {

        window.location.replace("/signin");

    }

}

/* ==========================================================
   ADVANCED FILTERS AND PAGINATION
   ========================================================== */

function auditReadFilters() {

    const filters = {

        customer_id:
            auditElement("auditCustomerFilter").value.trim(),

        entity_type:
            auditElement("auditEntityFilter").value.trim(),

        entity_id:
            auditElement("auditEntityIdFilter").value.trim(),

        action:
            auditElement("auditActionFilter").value.trim(),

        performed_by:
            auditElement("auditPerformedByFilter").value.trim(),

        from_date:
            auditElement("auditFromDate").value,

        to_date:
            auditElement("auditToDate").value

    };

    // Validate customer ID.

    if (
        filters.customer_id &&
        (
            !Number.isSafeInteger(Number(filters.customer_id)) ||
            Number(filters.customer_id) <= 0
        )
    ) {

        throw new Error(
            "Customer ID must be a positive integer."
        );

    }

    // Validate entity ID.

    if (
        filters.entity_id &&
        (
            !Number.isSafeInteger(Number(filters.entity_id)) ||
            Number(filters.entity_id) <= 0
        )
    ) {

        throw new Error(
            "Entity ID must be a positive integer."
        );

    }

    // Validate performed-by filter.

    if (filters.performed_by.length > 255) {

        throw new Error(
            "Performed by cannot exceed 255 characters."
        );

    }

    // Validate date range.

    if (
        filters.from_date &&
        filters.to_date &&
        filters.from_date > filters.to_date
    ) {

        throw new Error(
            "From date cannot be after to date."
        );

    }

    // Remove empty filters.

    return Object.fromEntries(

        Object.entries(filters).filter(
            ([key, value]) => value !== ""
        )

    );

}


/* ==========================================================
   APPLY FILTERS
   ========================================================== */

async function auditApplyFilters(event) {

    event.preventDefault();

    if (auditState.loading) {

        return;

    }

    auditClearError("auditFilterError");

    try {

        const filters = auditReadFilters();

        const pageSize = Number(
            auditElement("auditPageSize").value
        );

        if (![10, 25, 50].includes(pageSize)) {

            throw new Error(
                "Invalid records-per-page selection."
            );

        }

        auditState.filters = filters;

        auditState.pageSize = pageSize;

        auditState.page = 1;

        await auditLoadRecords();

    } catch (error) {

        auditShowError(
            "auditFilterError",
            error.message || "Unable to apply filters."
        );

    }

}


/* ==========================================================
   RESET FILTERS
   ========================================================== */

async function auditResetFilters() {

    if (auditState.loading) {

        return;

    }

    auditElement("auditFilterForm").reset();

    auditClearError("auditFilterError");

    auditState.filters = {};

    auditState.page = 1;

    auditState.pageSize = 10;

    auditState.hasNext = false;

    await auditLoadRecords();

}


/* ==========================================================
   PREVIOUS PAGE
   ========================================================== */

async function auditPreviousPage() {

    if (
        auditState.loading ||
        auditState.page <= 1
    ) {

        return;

    }

    auditState.page -= 1;

    await auditLoadRecords();

}


/* ==========================================================
   NEXT PAGE
   ========================================================== */

async function auditNextPage() {

    if (
        auditState.loading ||
        !auditState.hasNext
    ) {

        return;

    }

    auditState.page += 1;

    await auditLoadRecords();

}


/* ==========================================================
   PAGE SIZE CHANGE
   ========================================================== */

async function auditChangePageSize() {

    if (auditState.loading) {

        return;

    }

    const pageSize = Number(
        auditElement("auditPageSize").value
    );

    if (![10, 25, 50].includes(pageSize)) {

        auditShowError(
            "auditFilterError",
            "Invalid records-per-page selection."
        );

        return;

    }

    auditState.pageSize = pageSize;

    auditState.page = 1;

    await auditLoadRecords();

}


/* ==========================================================
   LOADING CONTROL
   ========================================================== */

function auditSetControlsLoading(loading) {

    auditElement("auditFilterForm")
        .querySelectorAll("input, select, button")
        .forEach(element => {

            element.disabled = loading;

        });

    auditElement("auditRefreshButton").disabled =
        loading;

    auditElement("auditPreviousButton").disabled =
        loading || auditState.page <= 1;

    auditElement("auditNextButton").disabled =
        loading || !auditState.hasNext;

}


/* ==========================================================
   AUDIT RECORD DETAILS
   ========================================================== */

let auditDetailsRequestId = 0;


/* ==========================================================
   FORMAT AUDIT SNAPSHOTS
   ========================================================== */

function auditFormatSnapshot(value) {

    if (value === null || value === undefined) {

        return "No values recorded.";

    }

    if (
        typeof value === "object" &&
        Object.keys(value).length === 0
    ) {

        return "No values recorded.";

    }

    return JSON.stringify(value, null, 4);

}


/* ==========================================================
   CLEAR PREVIOUS DETAILS
   ========================================================== */

function auditClearDetails() {

    const fields = [

        "detailAuditId",

        "detailAction",

        "detailEntityType",

        "detailEntityId",

        "detailPerformedBy",

        "detailCreatedAt",

        "detailOldValue",

        "detailNewValue"

    ];

    for (const field of fields) {

        auditSetText(field, "—");

    }

    auditClearError("auditDetailsError");

    auditSetHidden("auditDetailsContent", true);

}


/* ==========================================================
   RENDER AUDIT DETAILS
   ========================================================== */

function auditRenderDetails(record) {

    auditSetText(
        "detailAuditId",
        `#${record.id}`
    );

    auditSetText(
        "detailAction",
        auditFormatAction(record.action)
    );

    auditSetText(
        "detailEntityType",
        auditFormatLabel(record.entity_type)
    );

    auditSetText(
        "detailEntityId",
        `#${record.entity_id}`
    );

    auditSetText(
        "detailPerformedBy",
        record.performed_by || "Unknown"
    );

    auditSetText(
        "detailCreatedAt",
        auditFormatDate(record.created_at)
    );

    auditSetText(
        "detailOldValue",
        auditFormatSnapshot(record.old_value)
    );

    auditSetText(
        "detailNewValue",
        auditFormatSnapshot(record.new_value)
    );

    auditSetHidden("auditDetailsContent", false);

}


/* ==========================================================
   OPEN AND FETCH AUDIT DETAILS
   ========================================================== */

async function auditOpenDetails(auditId) {

    const id = Number(auditId);

    if (
        !Number.isSafeInteger(id) ||
        id <= 0
    ) {

        auditShowError(
            "auditApiError",
            "Invalid audit record ID."
        );

        return;

    }

    const dialog = auditElement("auditDetailsDialog");

    const requestId = ++auditDetailsRequestId;

    auditClearDetails();

    auditSetText(
        "auditDetailsTitle",
        `Audit event #${id}`
    );

    auditSetHidden("auditDetailsLoading", false);

    if (!dialog.open) {

        dialog.showModal();

    }

    try {

        const record = await auditApiRequest(
            `/audit-logs/${id}`
        );

        // Ignore responses belonging to an older request
        // or a dialog that has already been closed.

        if (
            requestId !== auditDetailsRequestId ||
            !dialog.open
        ) {

            return;

        }

        if (
            !record ||
            typeof record !== "object" ||
            Number(record.id) !== id
        ) {

            throw new Error(
                "Invalid audit record response."
            );

        }

        auditRenderDetails(record);

    } catch (error) {

        if (
            requestId !== auditDetailsRequestId ||
            !dialog.open
        ) {

            return;

        }

        auditShowError(
            "auditDetailsError",
            error.message ||
            "Unable to retrieve audit record details."
        );

    } finally {

        if (requestId === auditDetailsRequestId) {

            auditSetHidden(
                "auditDetailsLoading",
                true
            );

        }

    }

}


/* ==========================================================
   CLOSE AUDIT DETAILS
   ========================================================== */

function auditCloseDetails() {

    auditDetailsRequestId += 1;

    const dialog = auditElement("auditDetailsDialog");

    if (dialog.open) {

        dialog.close();

    }

    auditClearDetails();

    auditSetHidden("auditDetailsLoading", true);

}


/* ==========================================================
   AUDIT DETAILS EVENT LISTENERS
   ========================================================== */

function auditBindDetailsEvents() {

    const dialog = auditElement("auditDetailsDialog");

    auditElement("auditCloseDetails")
        .addEventListener(
            "click",
            auditCloseDetails
        );

    auditElement("auditDetailsDone")
        .addEventListener(
            "click",
            auditCloseDetails
        );

    // Handle Escape key.

    dialog.addEventListener("cancel", event => {

        event.preventDefault();

        auditCloseDetails();

    });

    // Close when clicking outside the dialog.

    dialog.addEventListener("click", event => {

        if (event.target !== dialog) {

            return;

        }

        const bounds = dialog.getBoundingClientRect();

        const outside =

            event.clientX < bounds.left ||

            event.clientX > bounds.right ||

            event.clientY < bounds.top ||

            event.clientY > bounds.bottom;

        if (outside) {

            auditCloseDetails();

        }

    });

}

/* ==========================================================
   EVENT LISTENERS
   ========================================================== */


function auditBindEvents() {
    auditBindDetailsEvents();
    auditElement("auditRefreshButton")
        .addEventListener(
            "click",
            auditLoadRecords
        );

    auditElement("auditLogoutButton")
        .addEventListener(
            "click",
            auditLogout
        );

    auditElement("auditFilterForm")
        .addEventListener(
            "submit",
            auditApplyFilters
        );

    auditElement("auditResetButton")
        .addEventListener(
            "click",
            auditResetFilters
        );

    auditElement("auditPreviousButton")
        .addEventListener(
            "click",
            auditPreviousPage
        );

    auditElement("auditNextButton")
        .addEventListener(
            "click",
            auditNextPage
        );

    auditElement("auditPageSize")
        .addEventListener(
            "change",
            auditChangePageSize
        );

}



/* ==========================================================
   APPLICATION INITIALIZATION
   ========================================================== */

async function auditInitialize() {

    try {

        const authorized =
            await auditAuthenticateAdministrator();

        if (!authorized) {

            return;

        }

        auditBindEvents();

        try {

            await auditLoadCustomers();

        } catch (error) {

            auditShowError(
                "auditFilterError",
                error.message || "Unable to load customers."
            );

        }

        await auditLoadRecords();

    } catch (error) {

        auditSetHidden("auditApp", true);

        const loading = auditElement("auditAuthLoading");

        loading.replaceChildren();

        const message = document.createElement("p");

        message.textContent =
            "Unable to verify administrator access. " +
            "Please sign in again.";

        const link = document.createElement("a");

        link.href = "/signin";

        link.textContent = "Return to sign in";

        loading.append(message, link);

    }

}


document.addEventListener(
    "DOMContentLoaded",
    auditInitialize
);
