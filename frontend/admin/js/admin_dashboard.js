// frontend/admin/js/admin_dashboard.js
console.log("admin_dashboard.js loaded");

document.addEventListener('DOMContentLoaded', () => {
    const authToken = localStorage.getItem('admin_token');
    if (!authToken) {
        alert("Access Denied. Please log in as admin.");
        window.location.href = 'login.html';
        return;
    }

    const elements = {
        totalUsers: document.getElementById('adminTotalUsers'),
        totalUsersChange: document.getElementById('adminTotalUsersChange'),
        activeSubscriptions: document.getElementById('adminActiveSubscriptions'),
        activeSubscriptionsChange: document.getElementById('adminActiveSubscriptionsChange'),
        totalTrades: document.getElementById('adminTotalTrades'),
        totalTradesChange: document.getElementById('adminTotalTradesChange'),
        totalRevenue: document.getElementById('adminTotalRevenue'),
        totalRevenueChange: document.getElementById('adminTotalRevenueChange'),
        systemHealthStatus: document.getElementById('systemHealthStatus'),
        adminRecentActivity: document.getElementById('adminRecentActivity')
    };

    function renderSystemHealth(health) {
        if (!elements.systemHealthStatus) return;

        const overallStatusColor = health.overall_status === 'Operational' ? 'var(--success-color)' : 'var(--error-color)';
        let servicesHtml = '<ul class="system-health-list">';

        health.services.forEach(service => {
            const serviceStatusColor = service.status === 'Operational' ? 'var(--success-color)' : 'var(--error-color)';
            servicesHtml += `<li>
                <strong>${service.name}:</strong>
                <span style="color: ${serviceStatusColor};">${service.status}</span>
                <small>(${service.details})</small>
            </li>`;
        });
        servicesHtml += '</ul>';

        elements.systemHealthStatus.innerHTML = `
            <p class="overall-status">
                <strong>Overall Status:</strong>
                <span style="color: ${overallStatusColor}; font-weight: bold;">${health.overall_status}</span>
            </p>
            ${servicesHtml}
        `;
    }

    function updateStatCard(valueEl, changeEl, data, isCurrency = false) {
        if (valueEl && valueEl.firstChild) {
            valueEl.firstChild.textContent = (isCurrency
                ? `$${data.value.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`
                : data.value.toLocaleString()) + ' ';
        }
        if (changeEl) {
            changeEl.textContent = `(+${data.change.toLocaleString()})`;
            changeEl.style.color = data.change > 0 ? 'var(--success-color)' : 'inherit';
        }
    }

    async function fetchAdminDashboardData() {
        console.log("Fetching admin dashboard data...");
        try {
            const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/admin/dashboard`, {
                headers: { 'Authorization': `Bearer ${authToken}` }
            });

            if (!response.ok) {
                if (response.status === 401 || response.status === 403) {
                    alert("Session expired or unauthorized. Please log in again.");
                    window.location.href = 'login.html';
                }
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();

            if (data.status === "success" && data.summary) {
                const summary = data.summary;
                updateStatCard(elements.totalUsers, elements.totalUsersChange, summary.totalUsers);
                updateStatCard(elements.activeSubscriptions, elements.activeSubscriptionsChange, summary.activeSubscriptions);
                updateStatCard(elements.totalTrades, elements.totalTradesChange, summary.totalTrades);
                updateStatCard(elements.totalRevenue, elements.totalRevenueChange, summary.totalRevenue, true);
                
                if (summary.systemHealth) {
                    renderSystemHealth(summary.systemHealth);
                }

                if (elements.adminRecentActivity && summary.recentActivities) {
                    elements.adminRecentActivity.innerHTML = '<ul>' + summary.recentActivities.map(act => `<li>${act}</li>`).join('') + '</ul>';
                }
            } else {
                throw new Error(data.message || "Failed to parse dashboard summary.");
            }
        } catch (error) {
            console.error("Failed to fetch admin dashboard data:", error);
            Object.values(elements).forEach(el => {
                if (el) el.innerHTML = `<span class="error-message">Error</span>`;
            });
        }
    }

    fetchAdminDashboardData();
});
