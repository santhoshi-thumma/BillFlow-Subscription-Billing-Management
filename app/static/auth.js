const TOKEN_KEY = "billflow_access_token";


// Display success or error messages
function showMessage(text, type = "error") {
    const message = document.getElementById("message");

    if (message) {
        message.textContent = text;
        message.className = `message ${type}`;
    }
}


// Common API request function
async function apiRequest(url, options = {}) {

    const response = await fetch(url, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {

        let message = data.detail || "Something went wrong.";

        if (Array.isArray(message)) {
            message = message
                .map(error => error.msg)
                .join(", ");
        }

        throw new Error(message);
    }

    return data;
}


// Signup functionality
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


// Signin functionality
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


// Load authenticated user profile
async function loadDashboard() {

    const token = sessionStorage.getItem(TOKEN_KEY);

    if (!token) {
        window.location.replace("/signin");
        return;
    }

    try {

        const user = await apiRequest("/auth/me", {
            headers: {
                Authorization: `Bearer ${token}`
            }
        });

        document.getElementById("userName").textContent =
            user.full_name;

        document.getElementById("userEmail").textContent =
            user.email;

        document.getElementById("profileName").textContent =
            user.full_name;

        document.getElementById("profileEmail").textContent =
            user.email;

        document.getElementById("loading").hidden = true;

        document.getElementById("dashboard").hidden = false;

    } catch (error) {

        sessionStorage.removeItem(TOKEN_KEY);

        window.location.replace("/signin");
    }
}


// Dashboard initialization
if (document.getElementById("dashboard")) {
    loadDashboard();
}


// Logout functionality
const logoutBtn = document.getElementById("logoutBtn");

if (logoutBtn) {

    logoutBtn.addEventListener("click", async () => {

        const token = sessionStorage.getItem(TOKEN_KEY);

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

            sessionStorage.removeItem(TOKEN_KEY);

            window.location.replace("/signin");
        }
    });
}