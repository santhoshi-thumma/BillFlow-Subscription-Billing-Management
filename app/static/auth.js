
"use strict";

/*
 * BillFlow - Authentication and Session Management
 * Milestone 3 - Dashboard Integration
 */

const TOKEN_KEY = "billflow_access_token";


// ============================================================
// DISPLAY SUCCESS OR ERROR MESSAGES
// ============================================================

function showMessage(text, type = "error") {

    const message = document.getElementById("message");

    if (message) {

        message.textContent = text;

        message.className = `message ${type}`;
    }
}


// ============================================================
// COMMON API REQUEST FUNCTION
// ============================================================

async function apiRequest(url, options = {}) {

    const response = await fetch(url, {

        ...options,

        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        },

        cache: "no-store"
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {

        let message = data.detail || "Something went wrong.";

        if (Array.isArray(message)) {

            message = message
                .map(error => error.msg)
                .join(", ");
        }

        if (typeof message !== "string") {
            message = "Something went wrong.";
        }

        const error = new Error(message);

        error.status = response.status;

        throw error;
    }

    return data;
}


// ============================================================
// SESSION MANAGEMENT
// ============================================================

function getAccessToken() {

    return sessionStorage.getItem(TOKEN_KEY);
}


function clearSession() {

    sessionStorage.removeItem(TOKEN_KEY);
}


function redirectToSignin() {

    clearSession();

    window.location.replace("/signin");
}


// ============================================================
// SAFE PROFILE TEXT UPDATE
// ============================================================

function setProfileText(id, value) {

    const element = document.getElementById(id);

    if (element) {

        element.textContent = value ?? "—";
    }
}


// ============================================================
// SIGNUP FUNCTIONALITY
// ============================================================

const signupForm = document.getElementById("signupForm");

if (signupForm) {

    signupForm.addEventListener("submit", async (event) => {

        event.preventDefault();

        const fullName = document
            .getElementById("full_name").value.trim();

        const email = document
            .getElementById("email").value.trim();

        const password = document
            .getElementById("password").value;

        const confirmPassword = document
            .getElementById("confirm_password").value;

        if (password !== confirmPassword) {

            showMessage("Passwords do not match.");

            return;
        }

        const button = signupForm.querySelector("button");

        button.disabled = true;

        button.textContent = "Creating account...";

        try {

            await apiRequest("/auth/signup", {

                method: "POST",

                body: JSON.stringify({

                    full_name: fullName,

                    email: email,

                    password: password
                })
            });

            showMessage(
                "Account created successfully! Redirecting...",
                "success"
            );

            setTimeout(() => {

                window.location.replace("/signin");

            }, 1200);

        } catch (error) {

            showMessage(error.message);

            button.disabled = false;

            button.textContent = "Create account";
        }
    });
}


// ============================================================
// SIGNIN FUNCTIONALITY
// ============================================================

const signinForm = document.getElementById("signinForm");

if (signinForm) {

    signinForm.addEventListener("submit", async (event) => {

        event.preventDefault();

        const email = document
            .getElementById("email").value.trim();

        const password = document
            .getElementById("password").value;

        const button = signinForm.querySelector("button");

        button.disabled = true;

        button.textContent = "Signing in...";

        try {

            const data = await apiRequest("/auth/signin", {

                method: "POST",

                body: JSON.stringify({

                    email: email,

                    password: password
                })
            });

            if (
                typeof data.access_token !== "string" ||
                !data.access_token.trim()
            ) {

                throw new Error(
                    "Invalid authentication response."
                );
            }

            sessionStorage.setItem(

                TOKEN_KEY,

                data.access_token
            );

            window.location.replace("/home");

        } catch (error) {

            showMessage(error.message);

            button.disabled = false;

            button.textContent = "Sign in";
        }
    });
}


// ============================================================
// LOAD AUTHENTICATED USER PROFILE
// ============================================================

async function loadDashboard() {

    const token = getAccessToken();

    if (!token) {
        redirectToSignin();
        return;
    }

    try {

        const user = await apiRequest("/auth/me", {
            headers: {
                Authorization: `Bearer ${token}`
            }
        });

        // Prevent restoration of an expired session
        if (getAccessToken() !== token) {
            return;
        }

        // Validate the role returned by the backend
        if (!["admin", "user"].includes(user.role)) {
            throw new Error("Invalid account role.");
        }

        const isAdmin = user.role === "admin";

        // Welcome banner and topbar
        setProfileText("userName", user.full_name);
        setProfileText("userEmail", user.email);

        // Account information
        setProfileText("profileName", user.full_name);
        setProfileText("profileEmail", user.email);

        // Display account role
        setProfileText(
            "profileRole",
            isAdmin ? "Administrator" : "Regular User"
        );

        setProfileText(
            "userRole",
            isAdmin ? "Administrator" : "Regular User"
        );

        // Control administrator-only elements
        document.querySelectorAll("[data-admin-only]")
            .forEach(element => {
                element.hidden = !isAdmin;
            });

        // Control regular-user-only elements
        document.querySelectorAll("[data-user-only]")
            .forEach(element => {
                element.hidden = isAdmin;
            });

        const loading = document.getElementById("loading");
        const dashboard = document.getElementById("dashboard");

        if (loading) {
            loading.hidden = true;
        }

        if (dashboard) {

            dashboard.dataset.role = user.role;

            dashboard.dataset.authenticated =
                isAdmin ? "true" : "false";

            dashboard.hidden = false;
        }

        // Load analytics only for administrators
        if (isAdmin) {

            document.dispatchEvent(
                new CustomEvent("billflow:authenticated")
            );
        }

    } catch (error) {

        if (
            error.status === 401 ||
            error.status === 403
        ) {
            redirectToSignin();
            return;
        }

        const loading = document.getElementById("loading");

        if (loading) {

            loading.hidden = false;

            loading.textContent =
                "Unable to verify your session. Please refresh the page.";
        }

        console.error(
            "Dashboard authentication failed:",
            error.message
        );
    }
}


// ============================================================
// DASHBOARD INITIALIZATION
// ============================================================

if (document.getElementById("dashboard")) {

    loadDashboard();
}


// ============================================================
// LOGOUT FUNCTIONALITY
// ============================================================

const logoutBtn = document.getElementById("logoutBtn");

if (logoutBtn) {

    logoutBtn.addEventListener("click", async () => {

        const token = getAccessToken();

        logoutBtn.disabled = true;

        logoutBtn.textContent = "Signing out...";

        // Clear the local session immediately.

        clearSession();

        try {

            if (token) {

                await apiRequest("/auth/logout", {

                    method: "POST",

                    headers: {

                        Authorization: `Bearer ${token}`
                    }
                });
            }

        } catch (error) {

            console.warn("Session ended.");

        } finally {

            window.location.replace("/signin");
        }
    });
}
