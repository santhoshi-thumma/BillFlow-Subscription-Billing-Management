
"use strict";

/*
 * BillFlow Business Analytics
 * Milestone 3 - Task 1
 * React and Recharts Integration
 */

(() => {

    const TOKEN_KEY = "billflow_access_token";

    const $ = id => document.getElementById(id);

    let loading = false;
    let initialized = false;


    // ========================================================
    // FORMATTING UTILITIES
    // ========================================================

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

        if (value === null || value === undefined) {
            return "—";
        }

        const amount = Number(value);

        return Number.isFinite(amount)
            ? currencyFormatter.format(amount)
            : "—";
    }


    function percentage(value) {

        if (value === null || value === undefined) {
            return "N/A";
        }

        const amount = Number(value);

        return Number.isFinite(amount)
            ? `${amount.toFixed(2)}%`
            : "N/A";
    }


    function setText(id, value) {

        const element = $(id);

        if (element) {
            element.textContent = value ?? "—";
        }
    }


    function formatDate(value) {

        if (!value) return "—";

        const date = new Date(value);

        return Number.isNaN(date.getTime())
            ? "—"
            : date.toLocaleString("en-IN");
    }


    function humanize(value) {

        return String(value || "")
            .replace(/_/g, " ")
            .replace(/\b\w/g, char => char.toUpperCase());
    }


    // ========================================================
    // AUTHENTICATED API REQUESTS
    // ========================================================

    async function api(path) {

        const token = sessionStorage.getItem(TOKEN_KEY);

        if (!token) {

            window.location.replace("/signin");

            throw new Error("Authentication required");
        }

        const response = await fetch(path, {

            headers: {
                Authorization: `Bearer ${token}`
            },

            cache: "no-store"
        });

        if (response.status === 401) {

            sessionStorage.removeItem(TOKEN_KEY);

            window.location.replace("/signin");

            throw new Error("Session expired");
        }

        if (!response.ok) {

            const data = await response.json()
                .catch(() => null);

            throw new Error(

                typeof data?.detail === "string"

                    ? data.detail

                    : `Analytics request failed (${response.status})`
            );
        }

        return await response.json();
    }


    // ========================================================
    // DASHBOARD SUMMARY
    // ========================================================

    function renderSummary(summary) {

        setText(
            "metricCustomers",
            summary.total_customers
        );

        setText(
            "metricActive",
            summary.active_subscriptions
        );

        setText(
            "metricSubscriptionTotal",
            `${summary.total_subscriptions} total subscriptions`
        );

        setText(
            "metricMRR",
            money(summary.mrr)
        );

        setText(
            "metricARR",
            money(summary.arr)
        );

        setText(
            "metricPlans",
            summary.total_plans
        );

        setText(
            "metricCancelled",
            summary.cancelled_subscriptions
        );

        setText(
            "metricChurn",
            percentage(summary.churn_rate)
        );

        setText(
            "metricConversion",
            percentage(summary.trial_conversion_rate)
        );

        setText(
            "metricTrialDetails",

            Number(summary.total_trials) > 0

                ? `${summary.converted_trials} of ` +
                  `${summary.total_trials} recorded trials converted`

                : "No recorded trial history"
        );

        setText(
            "metricCollected",
            money(summary.total_collected)
        );

        setText(
            "metricRefunded",
            money(summary.total_refunded)
        );

        setText(
            "metricNet",
            money(summary.net_collected)
        );

        setText(
            "metricOutstanding",
            money(summary.outstanding_amount)
        );
    }


    // ========================================================
    // RECHARTS REVENUE BAR CHART
    // ========================================================

    function renderRevenueChart(records) {

        const container = $("revenueChart");

        if (!container) {

            throw new Error(
                "Revenue chart container is missing."
            );
        }

        if (
            !window.BillFlowCharts ||
            typeof window.BillFlowCharts.renderRevenue !== "function"
        ) {

            throw new Error(
                "Recharts revenue component could not be loaded."
            );
        }

        if (!Array.isArray(records)) {

            throw new Error(
                "Invalid revenue chart response."
            );
        }

        window.BillFlowCharts.renderRevenue(
            container,
            records
        );
    }


    // ========================================================
    // RECHARTS SUBSCRIPTION DONUT CHART
    // ========================================================

    function renderSubscriptionChart(metrics) {

        const container = $("subscriptionChart");

        if (!container) {

            throw new Error(
                "Subscription chart container is missing."
            );
        }

        if (
            !window.BillFlowCharts ||
            typeof window.BillFlowCharts.renderSubscriptions !== "function"
        ) {

            throw new Error(
                "Recharts subscription component could not be loaded."
            );
        }

        if (!metrics || typeof metrics !== "object") {

            throw new Error(
                "Invalid subscription metrics response."
            );
        }

        window.BillFlowCharts.renderSubscriptions(
            container,
            metrics
        );
    }


    // ========================================================
    // RECENT ACTIVITY
    // ========================================================

    function renderActivity(records) {

        const tbody = $("activityRows");

        const emptyMessage = $("activityEmpty");

        if (!tbody) {

            throw new Error(
                "Recent activity table is missing."
            );
        }

        if (!Array.isArray(records)) {

            throw new Error(
                "Invalid recent activity response."
            );
        }

        tbody.replaceChildren();

        if (emptyMessage) {

            emptyMessage.hidden = records.length !== 0;
        }

        records.forEach(record => {

            const row = document.createElement("tr");

            const values = [

                humanize(record.action),

                `${humanize(record.entity_type)} ` +
                `#${record.entity_id}`,

                record.performed_by || "System",

                formatDate(record.created_at)
            ];

            values.forEach(value => {

                const cell = document.createElement("td");

                cell.textContent = value;

                row.appendChild(cell);
            });

            tbody.appendChild(row);
        });
    }


    // ========================================================
    // LOAD COMPLETE ANALYTICS
    // ========================================================

    async function loadAnalytics() {

    const dashboard = $("dashboard");

    if (
        !dashboard ||
        dashboard.dataset.role !== "admin" ||
        dashboard.dataset.authenticated !== "true"
    ) {
        return;
    }

    if (loading) return;

        const refreshButton = $("refreshAnalytics");

        const errorMessage = $("analyticsError");

        if (!refreshButton || !errorMessage) {

            console.error(
                "Required dashboard elements are missing."
            );

            return;
        }

        loading = true;

        refreshButton.disabled = true;

        errorMessage.hidden = true;

        errorMessage.textContent = "";

        setText(
            "analyticsUpdated",
            "Refreshing analytics..."
        );

        const token = sessionStorage.getItem(TOKEN_KEY);

        try {

            const [
                summary,
                revenue,
                metrics,
                activity
            ] = await Promise.all([

                api("/dashboard/summary"),

                api("/dashboard/revenue-by-plan"),

                api("/dashboard/subscription-metrics"),

                api("/dashboard/recent-activity?limit=10")

            ]);


            // Prevent rendering after logout.

            if (
                !token ||
                sessionStorage.getItem(TOKEN_KEY) !== token
            ) {
                return;
            }


            // Render dashboard data.

            renderSummary(summary);

            renderActivity(activity);

            renderRevenueChart(revenue);

            renderSubscriptionChart(metrics);


            // Display refresh timestamp.

            setText(

                "analyticsUpdated",

                `Last updated: ${
                    new Date().toLocaleString("en-IN")
                }`
            );

        } catch (error) {

            errorMessage.textContent =
                error.message || "Unable to load analytics.";

            errorMessage.hidden = false;

            setText(

                "analyticsUpdated",

                "Unable to refresh analytics. Displayed values may be outdated."
            );

            console.error(
                "BillFlow analytics error:",
                error
            );

        } finally {

            loading = false;

            refreshButton.disabled = false;
        }
    }


    // ========================================================
    // AUTHENTICATED DASHBOARD INITIALIZATION
    // ========================================================

    async function initialize() {

    if (initialized || !$("businessAnalytics")) {
        return;
    }

    if (!sessionStorage.getItem(TOKEN_KEY)) {

        window.location.replace("/signin");

        return;
    }

    const dashboard = $("dashboard");

    // Allow analytics only for authenticated administrators
    if (
        !dashboard ||
        dashboard.dataset.role !== "admin" ||
        dashboard.dataset.authenticated !== "true"
    ) {
        return;
    }

    const refreshButton = $("refreshAnalytics");

    if (!refreshButton) {

        console.error(
            "Dashboard refresh button is missing."
        );

        return;
    }

    initialized = true;

    refreshButton.addEventListener(
        "click",
        loadAnalytics
    );

    await loadAnalytics();
}
    // Wait until auth.js verifies the user session.

    document.addEventListener(
        "billflow:authenticated",
        initialize
    );

    // Also handle authentication that completed
    // before this script initialized.

    if (document.readyState === "loading") {

        document.addEventListener(
            "DOMContentLoaded",
            initialize
        );

    } else {

        initialize();
    }

})();