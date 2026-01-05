// frontend/admin/js/admin_strategies.js
console.log("admin_strategies.js loaded");

document.addEventListener('DOMContentLoaded', () => {
    const authToken = localStorage.getItem('authToken');
    const isAdmin = localStorage.getItem('isAdmin') === 'true';

    if (!isAdmin && !authToken) { 
        alert("Access Denied. You are not authorized to view this page or your session has expired.");
        window.location.href = 'login.html'; 
        return;
    }
     if (!authToken) { 
        alert("Session expired. Please log in again.");
        window.location.href = 'login.html';
        return;
    }

    const strategiesTableBody = document.getElementById('strategiesTableBody');
    const addNewStrategyBtn = document.querySelector('header.page-header button'); 

    async function fetchAdminStrategies() {
        if (!strategiesTableBody) return;
        strategiesTableBody.innerHTML = '<tr><td colspan="9" style="text-align:center;">Loading strategies...</td></tr>'; // Updated colspan to 9

        try {
            const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/admin/strategies`, { 
                headers: { 'Authorization': `Bearer ${authToken}` } 
            });
            if (!response.ok) {
                if (response.status === 401 || response.status === 403) { window.location.href = 'login.html'; return; }
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json(); 
            
            if (data.status === "success" && data.strategies) {
                strategiesTableBody.innerHTML = '';
                if (data.strategies.length === 0) {
                    strategiesTableBody.innerHTML = '<tr><td colspan="9" style="text-align:center;">No strategies defined.</td></tr>'; // Updated colspan to 9
                    return;
                }
                data.strategies.forEach(strategy => {
                    const row = strategiesTableBody.insertRow();
                    row.insertCell().textContent = strategy.id;
                    row.insertCell().textContent = strategy.name;
                    row.insertCell().textContent = strategy.description || 'N/A'; // Added description
                    row.insertCell().textContent = strategy.strategy_file || 'N/A'; // Changed from python_code_path
                    row.insertCell().textContent = `$${(strategy.subscription_price_usd || 0).toFixed(2)}`; // Added price

                    // General Active Status
                    row.insertCell().innerHTML = `<span class="status-${strategy.is_active ? 'active' : 'inactive'}">${strategy.is_active ? 'Active' : 'Inactive'}</span>`;
                    
                    // Live Trading Active Status Toggle
                    const liveTradingCell = row.insertCell();
                    const liveTradingToggle = document.createElement('button');
                    liveTradingToggle.className = `btn btn-sm ${strategy.is_active_live_trading ? 'btn-success' : 'btn-danger'}`;
                    liveTradingToggle.textContent = strategy.is_active_live_trading ? 'Live ON' : 'Live OFF';
                    liveTradingToggle.onclick = () => handleToggleLiveTradingStatus(strategy.id, strategy.is_active_live_trading);
                    liveTradingCell.appendChild(liveTradingToggle);

                    // Backtesting Active Status Toggle
                    const backtestingCell = row.insertCell();
                    const backtestingToggle = document.createElement('button');
                    backtestingToggle.className = `btn btn-sm ${strategy.is_active_backtesting ? 'btn-success' : 'btn-danger'}`;
                    backtestingToggle.textContent = strategy.is_active_backtesting ? 'Backtest ON' : 'Backtest OFF';
                    backtestingToggle.onclick = () => handleToggleBacktestingStatus(strategy.id, strategy.is_active_backtesting);
                    backtestingCell.appendChild(backtestingToggle);

                    const actionsCell = row.insertCell();
                    const editButton = document.createElement('button');
                    editButton.className = 'btn btn-sm btn-outline';
                    editButton.textContent = 'Edit';
                    editButton.onclick = () => handleEditStrategyModal(strategy); 
                    actionsCell.appendChild(editButton);

                    // This button now only toggles the general 'is_active' status
                    const toggleActiveButton = document.createElement('button');
                    toggleActiveButton.className = `btn btn-sm ${strategy.is_active ? 'btn-warning' : 'btn-success'}`;
                    toggleActiveButton.textContent = strategy.is_active ? 'Disable General' : 'Enable General';
                    toggleActiveButton.style.marginLeft = '5px';
                    toggleActiveButton.onclick = () => handleToggleStrategyStatus(strategy.id, strategy.is_active);
                    actionsCell.appendChild(toggleActiveButton);

                    const deleteButton = document.createElement('button');
                    deleteButton.className = 'btn btn-sm btn-danger';
                    deleteButton.textContent = 'Delete';
                    deleteButton.style.marginLeft = '5px';
                    deleteButton.onclick = () => handleDeleteStrategy(strategy.id, strategy.name);
                    actionsCell.appendChild(deleteButton);
                });
            } else {
                throw new Error(data.message || "Failed to parse strategies list.");
            }
        } catch (error) {
            console.error("Error fetching admin strategies:", error);
            strategiesTableBody.innerHTML = `<tr><td colspan="9" style="text-align:center;">Error loading strategies: ${error.message}</td></tr>`; // Updated colspan to 9
        }
    }

    function handleEditStrategyModal(strategyData) {
        // This function would populate and show a modal.
        // For now, we'll use prompts for a simplified edit.
        console.log("Editing strategy:", strategyData);
        
        const newName = prompt("Enter new name (or leave blank to keep current):", strategyData.name);
        const newDescription = prompt("Enter new description (or leave blank):", strategyData.description);
        const newStrategyFile = prompt("Enter new Strategy File (or leave blank):", strategyData.strategy_file); // Changed from python_code_path
        const newSubscriptionPrice = prompt("Enter new Subscription Price (USD, or leave blank):", strategyData.subscription_price_usd); // Added
        const isActiveStr = prompt("Set general active? (true/false, or leave blank):", String(strategyData.is_active));
        const isActiveLiveTradingStr = prompt("Set active for Live Trading? (true/false, or leave blank):", String(strategyData.is_active_live_trading)); // Added
        const isActiveBacktestingStr = prompt("Set active for Backtesting? (true/false, or leave blank):", String(strategyData.is_active_backtesting)); // Added

        const updates = {};
        if (newName !== null && newName !== strategyData.name) updates.name = newName;
        if (newDescription !== null && newDescription !== strategyData.description) updates.description = newDescription;
        if (newStrategyFile !== null && newStrategyFile !== strategyData.strategy_file) updates.strategy_file = newStrategyFile; // Changed from python_code_path
        if (newSubscriptionPrice !== null && parseFloat(newSubscriptionPrice) !== strategyData.subscription_price_usd) updates.subscription_price_usd = parseFloat(newSubscriptionPrice); // Added
        if (isActiveStr !== null && isActiveStr !== String(strategyData.is_active)) {
            updates.is_active = isActiveStr.toLowerCase() === 'true';
        }
        if (isActiveLiveTradingStr !== null && isActiveLiveTradingStr !== String(strategyData.is_active_live_trading)) { // Added
            updates.is_active_live_trading = isActiveLiveTradingStr.toLowerCase() === 'true';
        }
        if (isActiveBacktestingStr !== null && isActiveBacktestingStr !== String(strategyData.is_active_backtesting)) { // Added
            updates.is_active_backtesting = isActiveBacktestingStr.toLowerCase() === 'true';
        }
        
        if (Object.keys(updates).length > 0) {
            handleUpdateStrategy(strategyData.id, updates);
        } else {
            alert("No changes made.");
        }
    }
    
    async function handleUpdateStrategy(strategyId, updatedData) {
        console.log(`Updating strategy ID ${strategyId} with:`, updatedData);
        try {
           const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/admin/strategies/${strategyId}`, {
               method: 'PUT',
               headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${authToken}` },
               body: JSON.stringify(updatedData)
           });
           const result = await response.json();
           if (!response.ok) {
                const errorDetail = result.detail || result.message || `HTTP error! status: ${response.status}`;
                if (Array.isArray(errorDetail)) { throw new Error(errorDetail.map(e => `${e.loc.join('->')}: ${e.msg}`).join(', ')); }
                throw new Error(errorDetail);
           }
           
           alert(result.message || "Strategy updated successfully.");
           fetchAdminStrategies(); 
        } catch (error) { 
            console.error("Error updating strategy:", error);
            alert("Error updating strategy: " + error.message);
        }
    }

    if (addNewStrategyBtn) {
        addNewStrategyBtn.addEventListener('click', async () => { 
            // Simplified: use prompts for new strategy data
            const name = prompt("Enter Strategy Name:");
            if (!name) return;
            const description = prompt("Enter Description:") || "";
            const strategy_file = prompt("Enter Strategy File (e.g., my_strategy.py):"); // Changed from python_code_path
            if (!strategy_file) return;
            const subscription_price_usd = prompt("Enter Subscription Price (USD):", "0.00"); // Added
            const is_active_live_trading_str = prompt("Is active for Live Trading? (true/false):", "true"); // Added
            const is_active_backtesting_str = prompt("Is active for Backtesting? (true/false):", "true"); // Added

            const newStrategyData = { 
                name, description, strategy_file, // Changed from python_code_path
                subscription_price_usd: parseFloat(subscription_price_usd), // Added
                is_active: true, // New strategies are active by default
                is_active_live_trading: is_active_live_trading_str.toLowerCase() === 'true', // Added
                is_active_backtesting: is_active_backtesting_str.toLowerCase() === 'true' // Added
            };
            
            console.log("Adding new strategy:", newStrategyData);
            try {
               const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/admin/strategies`, {
                   method: 'POST',
                   headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${authToken}` },
                   body: JSON.stringify(newStrategyData)
               });
               const result = await response.json();
               if (!response.ok) { // Check for non-2xx status codes
                    const errorDetail = result.detail || result.message || `HTTP error! status: ${response.status}`;
                    if (Array.isArray(errorDetail)) { throw new Error(errorDetail.map(e => `${e.loc.join('->')}: ${e.msg}`).join(', ')); }
                    throw new Error(errorDetail);
               }
               
               alert(result.message || "Strategy added successfully.");
               fetchAdminStrategies(); 
            } catch (error) { 
                console.error("Error adding new strategy:", error);
                alert("Error adding strategy: " + error.message);
            }
        });
    }
    
    if (authToken) { // Only fetch if authenticated
        fetchAdminStrategies();
    } else {
        if (strategiesTableBody) strategiesTableBody.innerHTML = '<tr><td colspan="9" style="text-align:center;">Please login as admin.</td></tr>'; // Updated colspan to 9
    }

    // --- Modal and New/Edit Logic Description (as per subtask) ---
    // To replace prompt()-based editing/adding:
    // 1. HTML Modal:
    //    - A hidden modal element would be added to admin_strategies.html.
    //    - It would contain a form with input fields for: Name, Description, Python Code Path,
    //      Default Parameters (textarea), Category, Risk Level, Payment Options JSON (textarea), and an Is Active checkbox.
    //    - A hidden input for 'strategyId' would be used for editing.
    //    - "Save" and "Cancel" buttons.
    // 2. openStrategyModal(strategyDataOrNull):
    //    - If strategyDataOrNull is provided (editing), populate form fields with this data and set strategyId.
    //    - If null (adding), clear form fields and strategyId.
    //    - Display the modal.
    // 3. Modal "Save" Button Listener:
    //    - Collects data from form fields.
    //    - Performs basic frontend validation (e.g., required fields, JSON validity for params/payment_options).
    //    - If strategyId exists, calls handleUpdateStrategy(strategyId, collectedData).
    //    - Else, calls a new handleCreateStrategy(collectedData) function (which would adapt current addNewStrategyBtn logic).
    //    - Handles API response and closes modal or shows errors.
    // 4. Modal "Cancel" Button: Hides the modal.
    // The existing handleUpdateStrategy and the logic inside addNewStrategyBtn's listener would be adapted.

    async function handleToggleStrategyStatus(strategyId, currentIsActive) {
        const newStatus = !currentIsActive;
        if (!confirm(`Are you sure you want to ${newStatus ? 'enable' : 'disable'} strategy ID ${strategyId}?`)) return;

        try {
            const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/admin/managed-strategies/${strategyId}`, {
                method: 'POST', // Changed to POST for toggle endpoint
                headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${authToken}` },
                // No body needed for this specific toggle endpoint
            });
            const result = await response.json();
            if (!response.ok) {
                throw new Error(result.detail || result.message || "Failed to toggle strategy status.");
            }
            alert(result.message || `Strategy status updated to ${newStatus ? 'Active' : 'Inactive'}.`);
            fetchAdminStrategies(); // Refresh the list
        } catch (error) {
            console.error(`Error toggling strategy ${strategyId} status:`, error);
            alert(`Error: ${error.message}`);
        }
    }

    async function handleToggleLiveTradingStatus(strategyId, currentIsActiveLiveTrading) {
        const newStatus = !currentIsActiveLiveTrading;
        if (!confirm(`Are you sure you want to ${newStatus ? 'enable' : 'disable'} live trading for strategy ID ${strategyId}?`)) return;

        try {
            const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/admin/strategies/${strategyId}/toggle-live-trading`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${authToken}` },
            });
            const result = await response.json();
            if (!response.ok) {
                throw new Error(result.detail || result.message || "Failed to toggle live trading status.");
            }
            alert(result.message || `Strategy live trading updated to ${newStatus ? 'Enabled' : 'Disabled'}.`);
            fetchAdminStrategies(); // Refresh the list
        } catch (error) {
            console.error(`Error toggling live trading for strategy ${strategyId}:`, error);
            alert(`Error: ${error.message}`);
        }
    }

    async function handleToggleBacktestingStatus(strategyId, currentIsActiveBacktesting) {
        const newStatus = !currentIsActiveBacktesting;
        if (!confirm(`Are you sure you want to ${newStatus ? 'enable' : 'disable'} backtesting for strategy ID ${strategyId}?`)) return;

        try {
            const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/admin/strategies/${strategyId}/toggle-backtesting`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${authToken}` },
            });
            const result = await response.json();
            if (!response.ok) {
                throw new Error(result.detail || result.message || "Failed to toggle backtesting status.");
            }
            alert(result.message || `Strategy backtesting updated to ${newStatus ? 'Enabled' : 'Disabled'}.`);
            fetchAdminStrategies(); // Refresh the list
        } catch (error) {
            console.error(`Error toggling backtesting for strategy ${strategyId}:`, error);
            alert(`Error: ${error.message}`);
        }
    }

    async function handleDeleteStrategy(strategyId, strategyName) {
        if (!confirm(`Are you sure you want to DELETE strategy ID ${strategyId} (${strategyName})? This action cannot be undone.`)) return;
        
        // Placeholder for backend API call, as DELETE endpoint might not exist yet.
        // console.warn(`Attempting to delete strategy ID ${strategyId}. Backend DELETE endpoint needs to be implemented.`);
        // alert(`Simulated delete for strategy ID ${strategyId}. Implement backend DELETE /api/v1/admin/strategies/${strategyId}`);
        
        // Actual call to the implemented backend endpoint:
        try {
            const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/admin/strategies/${strategyId}`, { // Updated endpoint
                method: 'DELETE',
                headers: { 'Authorization': `Bearer ${authToken}` }
            });
            if (!response.ok) {
                const result = await response.json().catch(() => ({})); // Try to get error message
                throw new Error(result.detail || result.message || `Failed to delete strategy (HTTP ${response.status})`);
            }
            // If response is 204 No Content, there might not be a JSON body
            if (response.status === 204) {
                 alert(`Strategy ID ${strategyId} (${strategyName}) deleted successfully.`);
            } else {
                const result = await response.json();
                alert(result.message || `Strategy ID ${strategyId} (${strategyName}) deleted successfully.`);
            }
            fetchAdminStrategies(); // Refresh the list
        } catch (error) {
            console.error(`Error deleting strategy ${strategyId}:`, error);
            alert(`Error: ${error.message}`);
        }
    }
});
