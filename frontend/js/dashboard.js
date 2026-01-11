// frontend/js/dashboard.js
console.log("dashboard.js loaded");

document.addEventListener('DOMContentLoaded', () => {
    const authToken = localStorage.getItem('authToken');
    if (!authToken) {
        window.location.href = 'login.html';
        return;
    }

    const elements = {
        username: document.getElementById('user-username'),
        email: document.getElementById('user-email'),
        joinedDate: document.getElementById('user-joined-date'),
        accountStatus: document.getElementById('user-account-status'),
        subscriptionSummary: document.getElementById('user-subscription-summary'),
        connectedExchanges: document.getElementById('user-connected-exchanges'),
        twoFactorStatus: document.getElementById('user-2fa-status'),
        lastLogin: document.getElementById('user-last-login'),
        changePasswordBtn: document.getElementById('changePasswordBtn'),
        changePasswordModal: document.getElementById('changePasswordModal'),
        closeChangePasswordModalBtn: document.getElementById('closeChangePasswordModalBtn'),
        changePasswordForm: document.getElementById('changePasswordForm')
    };

    async function fetchUserDashboardData() {
        try {
            const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/user_data/dashboard`, {
                headers: { 'Authorization': `Bearer ${authToken}` }
            });

            if (!response.ok) {
                if (response.status === 401 || response.status === 403) {
                    window.location.href = 'login.html';
                }
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();

            if (data.status === "success" && data.dashboard) {
                const dashboard = data.dashboard;
                elements.username.textContent = dashboard.username;
                elements.email.textContent = dashboard.email;
                elements.joinedDate.textContent = new Date(dashboard.joined_date).toLocaleDateString();
                elements.accountStatus.textContent = dashboard.account_status;
                elements.subscriptionSummary.textContent = dashboard.subscription_summary;
                elements.connectedExchanges.textContent = dashboard.connected_exchanges;
                elements.twoFactorStatus.textContent = dashboard.two_factor_status;
                elements.lastLogin.textContent = new Date(dashboard.last_login).toLocaleString();
            } else {
                throw new Error(data.message || "Failed to parse dashboard data.");
            }
        } catch (error) {
            console.error("Failed to fetch user dashboard data:", error);
            // Handle error display in UI
        }
    }

    if (elements.changePasswordBtn) {
        elements.changePasswordBtn.addEventListener('click', () => {
            elements.changePasswordModal.style.display = 'block';
        });
    }

    if (elements.closeChangePasswordModalBtn) {
        elements.closeChangePasswordModalBtn.addEventListener('click', () => {
            elements.changePasswordModal.style.display = 'none';
        });
    }

    window.addEventListener('click', (event) => {
        if (event.target == elements.changePasswordModal) {
            elements.changePasswordModal.style.display = 'none';
        }
    });

    fetchUserDashboardData();
});
