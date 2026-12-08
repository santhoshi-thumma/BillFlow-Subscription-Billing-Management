
// ==========================================
// BILLFLOW - INVOICE MANAGEMENT
// ==========================================

(() => {

    "use strict";

    const TOKEN_KEY = "billflow_access_token";
    const PAGE_SIZE = 10;

    let currentPage = 1;
    let hasNextPage = false;
    let requestVersion = 0;
    let summaryVersion = 0;
    let detailsVersion = 0;
    let isGenerating = false;

    let activeFilters = new URLSearchParams();

    const $ = (id) => document.getElementById(id);

    const currencyFormatter = new Intl.NumberFormat(
        "en-IN",
        {
            style: "currency",
            currency: "INR",
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        }
    );

    const dateFormatter = new Intl.DateTimeFormat(
        "en-IN",
        {
            day: "2-digit",
            month: "short",
            year: "numeric",
            timeZone: "UTC"
        }
    );


    // ==========================================
    // AUTHENTICATED API REQUESTS
    // ==========================================

    function redirectToSignin() {

        sessionStorage.removeItem(TOKEN_KEY);

        window.location.replace("/signin");
    }


    async function invoiceRequest(url, options = {}) {

        const token = sessionStorage.getItem(TOKEN_KEY);

        if (!token) {

            redirectToSignin();

            throw new Error("Please sign in again.");
        }

        const response = await fetch(url, {

            ...options,

            headers: {

                "Content-Type": "application/json",

                ...(options.headers || {}),

                Authorization: `Bearer ${token}`
            }
        });

        if (response.status === 401) {

            redirectToSignin();

            throw new Error("Your session has expired.");
        }

        const data = await response.json()
            .catch(() => ({}));

        if (!response.ok) {

            let message =
                data.detail || "Unable to complete the request.";

            if (Array.isArray(message)) {

                message = message
                    .map(item => item.msg)
                    .join(", ");
            }

            if (typeof message !== "string") {

                message = "Unable to complete the request.";
            }

            throw new Error(message);
        }

        return data;
    }


    // ==========================================
    // UTILITY FUNCTIONS
    // ==========================================

    function notify(
        message,
        type = "error",
        target = "message"
    ) {

        const element = $(target);

        element.textContent = message;

        element.className = `message ${type}`;
    }


    function clearMessage(target = "message") {

        $(target).textContent = "";

        $(target).className = "message";
    }


    function formatCurrency(value) {

        const amount = Number(value);

        return Number.isFinite(amount)
            ? currencyFormatter.format(amount)
            : "—";
    }


    function formatDate(value) {

        if (!value) {
            return "—";
        }

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return "—";
        }

        return dateFormatter.format(date);
    }


    function capitalize(value) {

        const text = String(value || "");

        return text.charAt(0).toUpperCase()
            + text.slice(1);
    }


    function createElement(tag, className, text) {

        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        if (text !== undefined && text !== null) {
            element.textContent = String(text);
        }

        return element;
    }


    // Convert decimal money strings to integer paise.
    // This avoids floating-point addition errors.

    function toPaise(value) {

        const text = String(value ?? "0");

        if (!/^\d+(\.\d{1,2})?$/.test(text)) {

            throw new Error("Invalid monetary amount.");
        }

        const [whole, fraction = ""] = text.split(".");

        return BigInt(whole) * 100n
            + BigInt(fraction.padEnd(2, "0"));
    }


    function formatPaise(value) {

        const whole = value / 100n;

        const fraction = (value % 100n)
            .toString()
            .padStart(2, "0");

        return `₹${whole.toLocaleString("en-IN")}.${fraction}`;
    }


    // ==========================================
    // SESSION VERIFICATION
    // ==========================================

   async function initializeInvoiceDashboard() {

    const token = sessionStorage.getItem(TOKEN_KEY);

    $("invoiceDashboard").hidden = true;

    if (!token) {
        redirectToSignin();
        return;
    }

    try {

        const user = await invoiceRequest("/auth/me");

        // Prevent initialization after session changes.
        if (sessionStorage.getItem(TOKEN_KEY) !== token) {
            return;
        }

        // Restrict invoice management to administrators.
        if (user.role !== "admin") {
            window.location.replace("/home");
            return;
        }

        $("userEmail").textContent = user.email;

        $("loading").hidden = true;

        $("invoiceDashboard").hidden = false;

        await Promise.all([
            loadInvoices(),
            loadSummary()
        ]);

    } catch (error) {

        $("invoiceDashboard").hidden = true;

        $("loading").hidden = false;

        $("loading").textContent =
            "Unable to verify your session. "
            + "Please refresh the page or sign in again.";

        console.error(error);
    }
}


    // ==========================================
    // FINANCIAL SUMMARY
    // ==========================================

    async function loadSummary() {

        const version = ++summaryVersion;

        try {

            let totalInvoices = 0;

            let totalBilled = 0n;

            let outstanding = 0n;

            let paid = 0n;

            let skip = 0;

            const limit = 100;

            while (true) {

                const invoices = await invoiceRequest(
                    `/invoices?skip=${skip}&limit=${limit}`
                );

                if (version !== summaryVersion) {
                    return;
                }

                for (const invoice of invoices) {

                    totalInvoices++;

                    const amount = toPaise(
                        invoice.total_amount
                    );

                // Financial calculations must use the underlying
// invoice status, not the derived monitoring status.

const financialStatus = invoice.status;

// Total billed amount
if (
    financialStatus === "paid" ||
    financialStatus === "unpaid" ||
    financialStatus === "failed"
) {
    totalBilled += amount;
}

// Outstanding amount
if (
    financialStatus === "unpaid" ||
    financialStatus === "failed"
) {
    outstanding += amount;
}

// Successfully paid amount
if (financialStatus === "paid") {
    paid += amount;
}
                }

                if (invoices.length < limit) {
                    break;
                }

                skip += limit;
            }

            if (version !== summaryVersion) {
                return;
            }

            $("totalInvoices").textContent =
                totalInvoices.toLocaleString("en-IN");

            $("totalBilled").textContent =
                formatPaise(totalBilled);

            $("outstandingAmount").textContent =
                formatPaise(outstanding);

            $("paidAmount").textContent =
                formatPaise(paid);

        } catch (error) {

            if (version !== summaryVersion) {
                return;
            }

            $("totalInvoices").textContent = "—";

            $("totalBilled").textContent = "—";

            $("outstandingAmount").textContent = "—";

            $("paidAmount").textContent = "—";

            notify(
                "Unable to load financial summary: "
                + error.message
            );
        }
    }


    // ==========================================
    // SEARCH AND FILTERS
    // ==========================================

    function getFilters() {

        const params = new URLSearchParams();

        const search = $("searchInput").value.trim();

        const status = $("statusFilter").value;

        const dateFrom = $("dateFrom").value;

        const dateTo = $("dateTo").value;

        if (dateFrom && dateTo && dateFrom > dateTo) {

            throw new Error(
                "From date cannot be after To date."
            );
        }

        if (search) {
            params.set("search", search);
        }

        if (status) {
            params.set("status", status);
        }

        if (dateFrom) {
            params.set("date_from", dateFrom);
        }

        if (dateTo) {
            params.set("date_to", dateTo);
        }

        return params;
    }


    // ==========================================
    // RETRIEVE INVOICES
    // ==========================================

    async function loadInvoices() {

        const version = ++requestVersion;

        const requestedPage = currentPage;

        $("invoiceLoading").hidden = false;

        $("invoiceTableContainer").hidden = true;

        $("emptyState").hidden = true;

        $("previousPageBtn").disabled = true;

        $("nextPageBtn").disabled = true;

        $("recordCount").textContent =
            "Loading invoices...";

        try {

            const params = new URLSearchParams(
                activeFilters
            );

            params.set(
                "skip",
                (requestedPage - 1) * PAGE_SIZE
            );

            // Retrieve one extra record to determine
            // whether another page exists.

            params.set("limit", PAGE_SIZE + 1);

            const invoices = await invoiceRequest(
                `/invoices?${params.toString()}`
            );

            if (version !== requestVersion) {
                return;
            }

            if (
                invoices.length === 0 &&
                requestedPage > 1
            ) {

                currentPage--;

                return await loadInvoices();
            }

            hasNextPage = invoices.length > PAGE_SIZE;

            const visibleInvoices = invoices.slice(
                0,
                PAGE_SIZE
            );

            renderInvoices(visibleInvoices);

            updatePagination(visibleInvoices.length);

        } catch (error) {

            if (version !== requestVersion) {
                return;
            }

            $("invoiceTableBody").replaceChildren();

            $("recordCount").textContent =
                "Unable to load invoices";

            $("previousPageBtn").disabled =
                currentPage <= 1;

            $("nextPageBtn").disabled = true;

            notify(error.message);

        } finally {

            if (version === requestVersion) {

                $("invoiceLoading").hidden = true;
            }
        }
    }


    // ==========================================
    // INVOICE TABLE RENDERING
    // ==========================================

    function createStatusBadge(status) {

        const allowedStatuses = [
            "paid",
            "unpaid",
            "draft",
            "void",
            "failed",
            "refunded"
        ];

        const safeStatus = allowedStatuses.includes(status)
            ? status
            : "unknown";

        return createElement(
            "span",
            `status-badge ${safeStatus}`,
            capitalize(status)
        );
    }


    function renderInvoices(invoices) {

        const tbody = $("invoiceTableBody");

        tbody.replaceChildren();

        if (invoices.length === 0) {

            $("emptyState").hidden = false;

            $("invoiceTableContainer").hidden = true;

            return;
        }

        const fragment = document.createDocumentFragment();

        for (const invoice of invoices) {

            const row = document.createElement("tr");


            // Invoice number

            const numberCell = createElement("td");

            numberCell.append(

                createElement(
                    "span",
                    "invoice-number",
                    invoice.invoice_number
                ),

                createElement(
                    "span",
                    "cell-secondary",
                    `Invoice ID: ${invoice.id}`
                )
            );


            // Customer information

            const customerCell = createElement("td");

            customerCell.append(

                createElement(
                    "span",
                    "customer-name",
                    invoice.customer_name
                ),

                createElement(
                    "span",
                    "cell-secondary",
                    invoice.customer_email
                )
            );


            // Plan information

            const planCell = createElement("td");

            planCell.append(

                createElement(
                    "span",
                    "plan-name",
                    invoice.plan_name
                ),

                createElement(
                    "span",
                    "cell-secondary",
                    capitalize(invoice.billing_interval)
                )
            );


            // Invoice date

            const invoiceDateCell = createElement(
                "td",
                "invoice-date",
                formatDate(invoice.invoice_date)
            );


            // Due date

            const dueDateCell = createElement(
                "td",
                "invoice-date",
                formatDate(invoice.due_date)
            );


            // Total amount

            const amountCell = createElement(
                "td",
                "invoice-amount",
                formatCurrency(invoice.total_amount)
            );


            // Invoice status

            const statusCell = createElement("td");

            statusCell.append(
                createStatusBadge(invoice.monitoring_status ?? invoice.status)
            );


            // Action buttons

            const actionCell = createElement("td");

            const actions = createElement(
                "div",
                "table-actions"
            );

            const viewButton = createElement(
                "button",
                "action-btn",
                "View"
            );

            viewButton.type = "button";

            viewButton.addEventListener(
                "click",
                () => openInvoiceDetails(invoice.id)
            );

            actions.append(viewButton);

            actionCell.append(actions);


            // Add all cells

            row.append(

                numberCell,

                customerCell,

                planCell,

                invoiceDateCell,

                dueDateCell,

                amountCell,

                statusCell,

                actionCell
            );

            fragment.append(row);
        }

        tbody.append(fragment);

        $("emptyState").hidden = true;

        $("invoiceTableContainer").hidden = false;
    }


    // ==========================================
    // PAGINATION
    // ==========================================

    function updatePagination(count) {

        const firstRecord = count === 0
            ? 0
            : (currentPage - 1) * PAGE_SIZE + 1;

        const lastRecord = count === 0
            ? 0
            : firstRecord + count - 1;

        $("recordCount").textContent = count === 0

            ? "Showing 0 invoices"

            : `Showing invoices ${firstRecord}–${lastRecord}`;

        $("pageNumber").textContent =
            `Page ${currentPage}`;

        $("previousPageBtn").disabled =
            currentPage <= 1;

        $("nextPageBtn").disabled =
            !hasNextPage;
    }


    // ==========================================
    // GENERATE INVOICE
    // ==========================================

    function openGenerateModal() {

        clearMessage("generateMessage");

        $("generateInvoiceForm").reset();

        $("generateModal").showModal();

        $("subscriptionId").focus();
    }


    function closeGenerateModal() {

        if (!isGenerating) {

            $("generateModal").close();
        }
    }


    async function generateInvoice(event) {

        event.preventDefault();

        if (isGenerating) {
            return;
        }

        clearMessage("generateMessage");

        const subscriptionId = Number(
            $("subscriptionId").value
        );

        const taxRate = $("taxRate").value.trim();

        if (
            !Number.isSafeInteger(subscriptionId) ||
            subscriptionId <= 0
        ) {

            notify(
                "Enter a valid subscription ID.",
                "error",
                "generateMessage"
            );

            return;
        }

        if (
            !/^\d+(\.\d{1,2})?$/.test(taxRate) ||
            Number(taxRate) > 100
        ) {

            notify(
                "Enter a tax rate between 0 and 100 "
                + "with up to two decimal places.",
                "error",
                "generateMessage"
            );

            return;
        }

        const button = $("generateSubmitBtn");

        isGenerating = true;

        button.disabled = true;

        button.textContent = "Generating...";

        $("closeGenerateBtn").disabled = true;

        $("cancelGenerateBtn").disabled = true;

        try {

            const invoice = await invoiceRequest(
                "/invoices/generate",
                {
                    method: "POST",

                    body: JSON.stringify({

                        subscription_id: subscriptionId,

                        tax_rate: taxRate
                    })
                }
            );

            $("generateModal").close();

            $("filterForm").reset();

            activeFilters = new URLSearchParams();

            currentPage = 1;

            notify(
                `Invoice ${invoice.invoice_number} is ready.`,
                "success"
            );

            await Promise.all([

                loadInvoices(),

                loadSummary()
            ]);

        } catch (error) {

            notify(
                error.message,
                "error",
                "generateMessage"
            );

        } finally {

            isGenerating = false;

            button.disabled = false;

            button.textContent = "Generate Invoice";

            $("closeGenerateBtn").disabled = false;

            $("cancelGenerateBtn").disabled = false;
        }
    }


    // ==========================================
    // INVOICE DETAILS
    // ==========================================

    function createDetailItem(label, value) {

        const item = createElement(
            "div",
            "detail-item"
        );

        item.append(

            createElement(
                "span",
                "",
                label
            ),

            createElement(
                "strong",
                "",
                value ?? "—"
            )
        );

        return item;
    }


    function createAmountRow(label, amount, total = false) {

        const row = createElement(
            "div",
            total ? "amount-row total" : "amount-row"
        );

        row.append(

            createElement(
                "span",
                "",
                label
            ),

            createElement(
                "strong",
                "",
                formatCurrency(amount)
            )
        );

        return row;
    }


    function renderInvoiceDetails(invoice) {

        const container = $("invoiceDetailsContent");

        container.replaceChildren();

        const banner = createElement(
            "div",
            "detail-banner"
        );

        banner.append(

            createElement(
                "h3",
                "",
                "◈ BillFlow Invoice"
            ),

            createElement(
                "p",
                "",
                invoice.invoice_number
            ),

            createStatusBadge(invoice.monitoring_status ?? invoice.status)
        );


        const customerTitle = createElement(
            "h3",
            "detail-section-title",
            "Customer Information"
        );

        const customerGrid = createElement(
            "div",
            "detail-grid"
        );

        customerGrid.append(

            createDetailItem(
                "Customer Name",
                invoice.customer_name
            ),

            createDetailItem(
                "Email Address",
                invoice.customer_email
            ),

            createDetailItem(
                "Company",
                invoice.company_name || "Not specified"
            ),

            createDetailItem(
                "Customer ID",
                invoice.customer_id
            )
        );


        const billingTitle = createElement(
            "h3",
            "detail-section-title",
            "Subscription and Billing"
        );

        const billingGrid = createElement(
            "div",
            "detail-grid"
        );

        billingGrid.append(

            createDetailItem(
                "Plan",
                invoice.plan_name
            ),

            createDetailItem(
                "Billing Interval",
                capitalize(invoice.billing_interval)
            ),

            createDetailItem(
                "Subscription ID",
                invoice.subscription_id
            ),

            createDetailItem(
                "Billing Cycle ID",
                invoice.billing_cycle_id
            ),

            createDetailItem(
                "Invoice Date",
                formatDate(invoice.invoice_date)
            ),

            createDetailItem(
                "Due Date",
                formatDate(invoice.due_date)
            )
        );


        const amountTitle = createElement(
            "h3",
            "detail-section-title",
            "Billing Summary"
        );

        const amountSummary = createElement(
            "div",
            "amount-summary"
        );

        amountSummary.append(

            createAmountRow(
                "Subtotal",
                invoice.subtotal
            ),

            createAmountRow(
                `Tax (${invoice.tax_rate}%)`,
                invoice.tax_amount
            ),

            createAmountRow(
                "Total Amount",
                invoice.total_amount,
                true
            )
        );


        container.append(

            banner,

            customerTitle,

            customerGrid,

            billingTitle,

            billingGrid,

            amountTitle,

            amountSummary
        );
    }


    async function openInvoiceDetails(invoiceId) {

        const version = ++detailsVersion;

        $("invoiceDetailsContent").textContent =
            "Loading invoice details...";

        $("downloadPdfBtn").disabled = true;

        $("downloadPdfBtn").dataset.invoiceId =
            String(invoiceId);

        if (!$("detailsModal").open) {

            $("detailsModal").showModal();
        }

        try {

            const invoice = await invoiceRequest(
                `/invoices/${invoiceId}`
            );

            if (
                version !== detailsVersion ||
                !$("detailsModal").open
            ) {
                return;
            }

            renderInvoiceDetails(invoice);

$("downloadPdfBtn").disabled = false;
$("downloadPdfBtn").textContent = "↓ Download PDF";

        } catch (error) {

            if (version !== detailsVersion) {
                return;
            }

            $("invoiceDetailsContent").replaceChildren(

                createElement(
                    "p",
                    "message error",
                    error.message
                )
            );
        }
    }

// ==========================================
// AUTHENTICATED PDF DOWNLOAD
// ==========================================

async function downloadInvoicePdf() {

    const button = $("downloadPdfBtn");

    const invoiceId = Number(
        button.dataset.invoiceId
    );

    const version = detailsVersion;

    if (button.disabled) {
        return;
    }

    if (
        !Number.isSafeInteger(invoiceId) ||
        invoiceId <= 0
    ) {
        alert("Invalid invoice ID.");
        return;
    }

    const token = sessionStorage.getItem(TOKEN_KEY);

    if (!token) {
        redirectToSignin();
        return;
    }

    button.disabled = true;

    button.textContent = "Downloading...";

    try {

        const response = await fetch(
            `/invoices/${invoiceId}/pdf`,
            {
                method: "GET",

                headers: {
                    Authorization: `Bearer ${token}`,
                    Accept: "application/pdf"
                },

                cache: "no-store"
            }
        );

        // Handle expired authentication

        if (response.status === 401) {

            redirectToSignin();

            return;
        }

        // Handle API errors

        if (!response.ok) {

            const data = await response.json()
                .catch(() => ({}));

            let message =
                data.detail || "Unable to download invoice.";

            if (Array.isArray(message)) {

                message = message
                    .map(item => item.msg)
                    .join(", ");
            }

            throw new Error(
                typeof message === "string"
                    ? message
                    : "Unable to download invoice."
            );
        }

        // Verify the returned document type

        const contentType =
            response.headers.get("content-type") || "";

        if (!contentType.includes("application/pdf")) {

            throw new Error(
                "The server did not return a valid PDF."
            );
        }

        // Convert the response into a downloadable file

        const blob = await response.blob();

        if (blob.size === 0) {

            throw new Error(
                "The generated PDF is empty."
            );
        }

        // Prevent outdated requests from downloading
        // after another invoice has been opened.

        if (
            version !== detailsVersion ||
            !$("detailsModal").open
        ) {
            return;
        }

        const downloadUrl = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = downloadUrl;

        link.download =
            `BillFlow-Invoice-${invoiceId}.pdf`;

        document.body.appendChild(link);

        try {

            link.click();

        } finally {

            link.remove();

            setTimeout(() => {

                URL.revokeObjectURL(downloadUrl);

            }, 1000);
        }

        notify(
            `Invoice ${invoiceId} PDF download started.`,
            "success"
        );

    } catch (error) {

        if (
            version === detailsVersion &&
            $("detailsModal").open
        ) {

            alert(error.message);
        }

    } finally {

        if (
            version === detailsVersion &&
            $("detailsModal").open
        ) {

            button.disabled = false;

            button.textContent = "↓ Download PDF";
        }
    }
}


    function closeInvoiceDetails() {

        detailsVersion++;

        $("detailsModal").close();
    }


    // ==========================================
    // EVENT LISTENERS
    // ==========================================

    $("openGenerateBtn").addEventListener(
        "click",
        openGenerateModal
    );

    $("closeGenerateBtn").addEventListener(
        "click",
        closeGenerateModal
    );

    $("cancelGenerateBtn").addEventListener(
        "click",
        closeGenerateModal
    );

    $("generateModal").addEventListener(
        "cancel",
        (event) => {

            if (isGenerating) {
                event.preventDefault();
            }
        }
    );

    $("generateInvoiceForm").addEventListener(
        "submit",
        generateInvoice
    );

    $("closeDetailsBtn").addEventListener(
        "click",
        closeInvoiceDetails
    );

    $("dismissDetailsBtn").addEventListener(
        "click",
        closeInvoiceDetails
    );
    // Download invoice PDF

$("downloadPdfBtn").addEventListener(
    "click",
    downloadInvoicePdf
);

    $("detailsModal").addEventListener(
        "close",
        () => {
            detailsVersion++;
        }
    );


    // Apply search and filters

    $("filterForm").addEventListener(
        "submit",
        (event) => {

            event.preventDefault();

            clearMessage();

            try {

                activeFilters = getFilters();

                currentPage = 1;

                loadInvoices();

            } catch (error) {

                notify(error.message);
            }
        }
    );


    // Reset filters

    $("resetFiltersBtn").addEventListener(
        "click",
        () => {

            $("filterForm").reset();

            clearMessage();

            activeFilters = new URLSearchParams();

            currentPage = 1;

            loadInvoices();
        }
    );


    // Refresh invoice records and financial summary

    $("refreshBtn").addEventListener(
        "click",
        async () => {

            clearMessage();

            $("refreshBtn").disabled = true;

            try {

                await Promise.all([

                    loadInvoices(),

                    loadSummary()
                ]);

            } finally {

                $("refreshBtn").disabled = false;
            }
        }
    );


    // Previous page

    $("previousPageBtn").addEventListener(
        "click",
        () => {

            if (currentPage > 1) {

                currentPage--;

                loadInvoices();
            }
        }
    );


    // Next page

    $("nextPageBtn").addEventListener(
        "click",
        () => {

            if (hasNextPage) {

                currentPage++;

                loadInvoices();
            }
        }
    );


    initializeInvoiceDashboard();

})();
