
"use strict";

/*
 * BillFlow Business Analytics
 * Milestone 3 - Task 1
 */

(() => {

    const TOKEN_KEY = "billflow_access_token";

    const $ = id => document.getElementById(id);

    let loading = false;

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
        return currencyFormatter.format(Number(value ?? 0));
    }

    function percentage(value) {
        if (value === null || value === undefined) {
            return "N/A";
        }

        return `${Number(value).toFixed(2)}%`;
    }

    function setText(id, value) {
        $(id).textContent = value ?? "—";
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

        setText("metricCustomers", summary.total_customers);

        setText("metricActive", summary.active_subscriptions);

        setText(
            "metricSubscriptionTotal",
            `${summary.total_subscriptions} total subscriptions`
        );

        setText("metricMRR", money(summary.mrr));

        setText("metricARR", money(summary.arr));

        setText("metricPlans", summary.total_plans);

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
            `${summary.converted_trials} of ` +
            `${summary.total_trials} recorded trials converted`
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
    // REVENUE BAR CHART
    // ========================================================

    function renderRevenueChart(records) {

        const container = $("revenueChart");

        container.replaceChildren();

        if (!records.length) {
            container.textContent =
                "No active recurring revenue available.";
            return;
        }

        const maximum = Math.max(
            1,
            ...records.map(record => Number(record.revenue))
        );

        records.forEach(record => {

            const item = document.createElement("div");

            item.className = "revenue-item";

            const label = document.createElement("div");

            label.className = "revenue-label";

            const name = document.createElement("span");

            name.textContent = record.plan;

            const amount = document.createElement("strong");

            amount.textContent = money(record.revenue);

            label.append(name, amount);

            const track = document.createElement("div");

            track.className = "revenue-track";

            const fill = document.createElement("div");

            fill.className = "revenue-fill";

            const width = Math.max(
                0,
                Math.min(
                    100,
                    Number(record.revenue) / maximum * 100
                )
            );

            fill.style.width = `${width}%`;

            track.setAttribute(
                "role",
                "img"
            );

            track.setAttribute(
                "aria-label",
                `${record.plan}: ${money(record.revenue)}`
            );

            track.appendChild(fill);

            item.append(label, track);

            container.appendChild(item);
        });
    }

    // ========================================================
    // SUBSCRIPTION DONUT CHART
    // ========================================================

    function renderSubscriptionChart(metrics) {

        const categories = [
            {
                name: "Active",
                count: Number(metrics.active),
                color: "#16a34a"
            },
            {
                name: "Trial",
                count: Number(metrics.trial),
                color: "#6366f1"
            },
            {
                name: "Past due",
                count: Number(metrics.past_due),
                color: "#f59e0b"
            },
            {
                name: "Paused",
                count: Number(metrics.paused),
                color: "#0ea5e9"
            },
            {
                name: "Cancelled",
                count: Number(metrics.cancelled),
                color: "#64748b"
            }
        ];

        const total = categories.reduce(
            (sum, item) => sum + item.count,
            0
        );

        const chart = $("subscriptionChart");

        const legend = $("subscriptionLegend");

        legend.replaceChildren();

        setText("chartTotal", total);

        let position = 0;

        const segments = [];

        categories.forEach(item => {

            if (total > 0 && item.count > 0) {

                const end =
                    position + item.count / total * 100;

                segments.push(
                    `${item.color} ${position}% ${end}%`
                );

                position = end;
            }

            const row = document.createElement("div");

            row.className = "legend-row";

            const dot = document.createElement("span");

            dot.className = "legend-dot";

            dot.style.background = item.color;

            const name = document.createElement("span");

            name.textContent = item.name;

            const count = document.createElement("strong");

            count.textContent = item.count;

            row.append(dot, name, count);

            legend.appendChild(row);
        });

        chart.style.background = segments.length
            ? `conic-gradient(${segments.join(", ")})`
            : "#e2e8f0";

        chart.setAttribute(
            "aria-label",
            categories.map(
                item => `${item.name}: ${item.count}`
            ).join(", ")
        );
    }

    // ========================================================
    // RECENT ACTIVITY
    // ========================================================

    function renderActivity(records) {

        const tbody = $("activityRows");

        tbody.replaceChildren();

        $("activityEmpty").hidden = records.length !== 0;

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

        if (loading) return;

        loading = true;

        $("refreshAnalytics").disabled = true;

        $("analyticsError").hidden = true;

        setText("analyticsUpdated", "Refreshing analytics...");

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

            renderSummary(summary);

            renderRevenueChart(revenue);

            renderSubscriptionChart(metrics);

            renderActivity(activity);

            setText(
                "analyticsUpdated",
                `Last updated: ${new Date().toLocaleString("en-IN")}`
            );

        } catch (error) {

            $("analyticsError").textContent = error.message;

            $("analyticsError").hidden = false;

            setText(
                "analyticsUpdated",
                "Unable to refresh analytics. Displayed values may be outdated."
            );

        } finally {

            loading = false;

            $("refreshAnalytics").disabled = false;
        }
    }

        // ========================================================
    // INITIALIZATION
    // ========================================================

    let initialized = false;

    async function initialize() {

        if (initialized || !$("businessAnalytics")) {
            return;
        }

        if (!sessionStorage.getItem(TOKEN_KEY)) {

            window.location.replace("/signin");

            return;
        }

        const dashboard = $("dashboard");

        if (
            !dashboard ||
            dashboard.dataset.authenticated !== "true"
        ) {
            return;
        }

        initialized = true;

        $("refreshAnalytics").addEventListener(
            "click",
            loadAnalytics
        );

        await loadAnalytics();
    }

    document.addEventListener(
        "billflow:authenticated",
        initialize
    );

    if (document.readyState === "loading") {

        document.addEventListener(
            "DOMContentLoaded",
            initialize
        );

    } else {

        initialize();
    }

})();
