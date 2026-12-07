
import React from "react";
import { createRoot } from "react-dom/client";

import {
    ResponsiveContainer,
    BarChart,
    Bar,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
    PieChart,
    Pie,
    Cell,
    Legend
} from "recharts";


// ============================================================
// BILLFLOW CHART CONFIGURATION
// ============================================================

const COLORS = {
    active: "#16a34a",
    trial: "#6366f1",
    past_due: "#f59e0b",
    paused: "#0ea5e9",
    cancelled: "#64748b"
};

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


// ============================================================
// REVENUE BY PLAN CHART
// ============================================================

function RevenueChart({ records }) {

    const data = records.map(record => ({
        plan: record.plan,
        revenue: Number(record.revenue),
        subscriptions: Number(record.active_subscriptions)
    }));

    if (!data.length) {
        return (
            <div className="chart-empty">
                No active recurring revenue available.
            </div>
        );
    }

    return (
        <ResponsiveContainer width="100%" height={300}>

            <BarChart
                data={data}
                margin={{
                    top: 20,
                    right: 15,
                    left: 10,
                    bottom: 30
                }}
            >

                <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    stroke="#e2e8f0"
                />

                <XAxis
                    dataKey="plan"
                    tick={{ fontSize: 11 }}
                    interval={0}
                    tickMargin={10}
                />

                <YAxis
                    tick={{ fontSize: 11 }}
                    width={80}
                    tickFormatter={value =>
                        `₹${Number(value).toLocaleString("en-IN")}`
                    }
                />

                <Tooltip
                    formatter={value => [
                        money(value),
                        "Monthly revenue"
                    ]}
                    contentStyle={{
                        borderRadius: "10px",
                        border: "1px solid #e2e8f0"
                    }}
                />

                <Bar
                    dataKey="revenue"
                    name="Monthly revenue"
                    fill="#6366f1"
                    radius={[7, 7, 0, 0]}
                    maxBarSize={65}
                    animationDuration={600}
                />

            </BarChart>

        </ResponsiveContainer>
    );
}


// ============================================================
// SUBSCRIPTION DISTRIBUTION CHART
// ============================================================

function SubscriptionChart({ metrics }) {

    const data = [
        {
            name: "Active",
            value: Number(metrics.active ?? 0),
            color: COLORS.active
        },
        {
            name: "Trial",
            value: Number(metrics.trial ?? 0),
            color: COLORS.trial
        },
        {
            name: "Past due",
            value: Number(metrics.past_due ?? 0),
            color: COLORS.past_due
        },
        {
            name: "Paused",
            value: Number(metrics.paused ?? 0),
            color: COLORS.paused
        },
        {
            name: "Cancelled",
            value: Number(metrics.cancelled ?? 0),
            color: COLORS.cancelled
        }
    ];

    const total = data.reduce(
        (sum, item) => sum + item.value,
        0
    );

    if (total === 0) {
        return (
            <div className="chart-empty">
                No subscription records available.
            </div>
        );
    }

    return (
        <div>

            <ResponsiveContainer width="100%" height={280}>

                <PieChart>

                    <Pie
                        data={data}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="45%"
                        innerRadius="48%"
                        outerRadius="72%"
                        paddingAngle={2}
                        stroke="none"
                        animationDuration={600}
                    >

                        {data.map(item => (
                            <Cell
                                key={item.name}
                                fill={item.color}
                            />
                        ))}

                    </Pie>

                    <text
                        x="50%"
                        y="43%"
                        textAnchor="middle"
                        fontSize="28"
                        fontWeight="700"
                        fill="#172033"
                    >
                        {total}
                    </text>

                    <text
                        x="50%"
                        y="50%"
                        textAnchor="middle"
                        fontSize="11"
                        fill="#64748b"
                    >
                        Subscriptions
                    </text>

                    <Tooltip
                        formatter={(value, name) => [
                            `${value} subscriptions`,
                            name
                        ]}
                        contentStyle={{
                            borderRadius: "10px",
                            border: "1px solid #e2e8f0"
                        }}
                    />

                    <Legend
                        verticalAlign="bottom"
                        iconType="circle"
                        iconSize={9}
                        formatter={value => {

                            const item = data.find(
                                entry => entry.name === value
                            );

                            return `${value}: ${item?.value ?? 0}`;
                        }}
                    />

                </PieChart>

            </ResponsiveContainer>

        </div>
    );
}


// ============================================================
// REACT ROOT MANAGEMENT
// ============================================================

const roots = new WeakMap();

function getRoot(container) {

    if (!roots.has(container)) {

        roots.set(
            container,
            createRoot(container)
        );
    }

    return roots.get(container);
}


// ============================================================
// PUBLIC DASHBOARD CHART INTERFACE
// ============================================================

window.BillFlowCharts = {

    renderRevenue(container, records) {

        if (!container) return;

        getRoot(container).render(
            <RevenueChart records={records} />
        );
    },

    renderSubscriptions(container, metrics) {

        if (!container) return;

        getRoot(container).render(
            <SubscriptionChart metrics={metrics} />
        );
    }
};

console.info("BillFlow Recharts components loaded.");
