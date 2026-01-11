// frontend/js/exchanges.js
console.log("exchanges.js loaded");

document.addEventListener('DOMContentLoaded', () => {
    const authToken = localStorage.getItem('authToken');
    if (!authToken) {
        window.location.href = 'login.html';
        return;
    }

    const addExchangeForm = document.getElementById('addExchangeForm');
    const testConnectionBtn = document.getElementById('testConnectionBtn');
    const connectedExchangesTableBody = document.getElementById('connectedExchangesTableBody');

    async function fetchConnectedExchanges() {
        try {
            const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/user_data/exchanges`, {
                headers: { 'Authorization': `Bearer ${authToken}` }
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();

            if (data.status === "success" && data.exchanges) {
                renderExchanges(data.exchanges);
            } else {
                throw new Error(data.message || "Failed to parse exchanges data.");
            }
        } catch (error) {
            console.error("Failed to fetch connected exchanges:", error);
            connectedExchangesTableBody.innerHTML = `<tr><td colspan="4" class="error-message">Error loading exchanges.</td></tr>`;
        }
    }

    function renderExchanges(exchanges) {
        connectedExchangesTableBody.innerHTML = '';
        if (exchanges.length === 0) {
            connectedExchangesTableBody.innerHTML = `<tr><td colspan="4">No exchanges connected.</td></tr>`;
            return;
        }

        exchanges.forEach(exchange => {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>${exchange.exchange_name}</td>
                <td>${exchange.api_key.substring(0, 4)}...</td>
                <td><span class="status-${exchange.status.toLowerCase()}">${exchange.status}</span></td>
                <td>
                    <button class="btn btn-sm btn-danger">Delete</button>
                </td>
            `;
            connectedExchangesTableBody.appendChild(row);
        });
    }

    if (addExchangeForm) {
        addExchangeForm.addEventListener('submit', async (event) => {
            event.preventDefault();
            const formData = new FormData(addExchangeForm);
            const data = Object.fromEntries(formData.entries());

            try {
                const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/user_data/exchanges`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${authToken}`
                    },
                    body: JSON.stringify(data)
                });

                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                const result = await response.json();

                if (result.status === "success") {
                    alert('Exchange connected successfully!');
                    fetchConnectedExchanges();
                    addExchangeForm.reset();
                } else {
                    throw new Error(result.message || "Failed to connect exchange.");
                }
            } catch (error) {
                console.error("Failed to add exchange:", error);
                alert(`Error: ${error.message}`);
            }
        });
    }

    fetchConnectedExchanges();
});
