// frontend/js/auth.js
console.log("auth.js loaded");

// Professional success message function
function showSuccessMessage(title, message) {
    // Remove any existing success modals
    const existingModal = document.querySelector('.success-modal');
    if (existingModal) {
        existingModal.remove();
    }

    // Create success modal
    const modal = document.createElement('div');
    modal.className = 'success-modal';
    modal.innerHTML = `
        <div class="success-modal-backdrop"></div>
        <div class="success-modal-content">
            <div class="success-icon">
                <i class="fas fa-check-circle"></i>
            </div>
            <h3 class="success-title">${title}</h3>
            <p class="success-message">${message}</p>
            <div class="success-loader">
                <div class="success-loader-bar"></div>
            </div>
        </div>
    `;

    document.body.appendChild(modal);

    // Trigger animation
    setTimeout(() => {
        modal.classList.add('show');
    }, 100);

    // Auto remove after 3 seconds
    setTimeout(() => {
        modal.classList.add('hide');
        setTimeout(() => {
            if (modal.parentNode) {
                modal.remove();
            }
        }, 300);
    }, 3000);
}

// Professional error message function
function showErrorMessage(title, message) {
    // Remove any existing error modals
    const existingModal = document.querySelector('.error-modal');
    if (existingModal) {
        existingModal.remove();
    }

    // Create error modal
    const modal = document.createElement('div');
    modal.className = 'error-modal';
    modal.innerHTML = `
        <div class="error-modal-backdrop"></div>
        <div class="error-modal-content">
            <div class="error-icon">
                <i class="fas fa-exclamation-triangle"></i>
            </div>
            <h3 class="error-title">${title}</h3>
            <p class="error-message">${message}</p>
            <button class="error-close-btn" onclick="this.closest('.error-modal').remove()">
                <i class="fas fa-times"></i>
            </button>
        </div>
    `;

    document.body.appendChild(modal);

    // Trigger animation
    setTimeout(() => {
        modal.classList.add('show');
    }, 100);
}

// const BACKEND_API_BASE_URL = 'http://127.0.0.1:8000'; // This will now be set globally via HTML script tag

document.addEventListener('DOMContentLoaded', () => {
    const registrationForm = document.getElementById('registrationForm');
    const loginForm = document.getElementById('loginForm'); // For regular users
    const adminLoginForm = document.getElementById('adminLoginForm'); // For admin users
    
    const logoutButton = document.getElementById('logoutButtonSidebar'); 

    if (registrationForm) {
        registrationForm.addEventListener('submit', async (event) => {
            event.preventDefault();
            const username = event.target.username.value;
            const email = event.target.email.value;
            const password = event.target.password.value;
            const confirm_password = event.target.confirm_password.value;
            const referral_code_used = event.target.referral_code.value.trim(); // Get referral code

            if (password !== confirm_password) {
                alert("Passwords do not match!");
                return;
            }

            const registrationData = { username, email, password };
            if (referral_code_used) {
                registrationData.referral_code_used = referral_code_used;
            }

            console.log("Registering:", registrationData);
            
            try {
                const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/auth/register`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(registrationData)
                });

                const result = await response.json();

                if (response.ok) { // Check if the HTTP status code is in the 2xx range
                    showSuccessMessage('Account Created Successfully!', 'Welcome to AlgoBridge! Please check your email to verify your account.');
                    // Redirect to login page after successful registration
                    setTimeout(() => {
                        window.location.href = '/login';
                    }, 2000); 
                } else {
                    // Handle backend errors (e.g., validation errors, user already exists)
                    showErrorMessage('Registration Failed', result.detail || result.message || "Unknown error occurred. Please try again.");
                }
            } catch (error) {
                console.error("Registration error:", error);
                showErrorMessage('Registration Error', "An error occurred during registration. Please check your connection and try again.");
            }
        });
    }

    if (loginForm) {
        loginForm.addEventListener('submit', async (event) => {
            event.preventDefault();
            const username_or_email = event.target.username_or_email.value;
            const password = event.target.password.value;

            console.log("Logging in:", { username_or_email });
            
            try {
                const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/auth/login`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, // Use form-urlencoded for OAuth2PasswordRequestForm
                    body: new URLSearchParams({ username: username_or_email, password: password }) // Use URLSearchParams for form data
                });

                const result = await response.json();

                if (response.ok) { // Check if the HTTP status code is in the 2xx range
                    // Store the token and user info
                    localStorage.setItem('authToken', result.access_token);
                    localStorage.setItem('tokenType', result.token_type);
                    localStorage.setItem('userId', result.user_id);
                    localStorage.setItem('username', result.username);
                    localStorage.setItem('isAdmin', result.is_admin.toString());
                    
                    showSuccessMessage('Login Successful!', `Welcome back${result.username ? ', ' + result.username : ''}! Redirecting to your dashboard...`);
                    // Redirect based on admin status
                    setTimeout(() => {
                        if (result.is_admin) {
                            window.location.href = '/admin/dashboard'; // Redirect to admin dashboard
                        } else {
                            window.location.href = '/dashboard'; // Redirect to regular user dashboard
                        }
                    }, 2000);
                } else {
                    // Handle backend errors (e.g., invalid credentials)
                    showErrorMessage('Login Failed', result.detail || result.message || "Invalid credentials. Please check your email/username and password.");
                }
            } catch (error) {
                console.error("Login error:", error);
                showErrorMessage('Login Error', "An error occurred during login. Please check your connection and try again.");
            }
        });
    }

    if (adminLoginForm) {
        adminLoginForm.addEventListener('submit', async (event) => {
            event.preventDefault();
            const username = event.target.admin_username.value;
            const password = event.target.admin_password.value;

            console.log("Admin logging in:", { username });
            
            try {
                // Assuming admin login uses the same /api/v1/auth/login endpoint but checks for admin status in response
                 const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/auth/login`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                    body: new URLSearchParams({ username: username, password: password })
                });

                const result = await response.json();

                if (response.ok && result.is_admin) { // Check for both success status and admin flag
                    localStorage.setItem('authToken', result.access_token);
                    localStorage.setItem('tokenType', result.token_type);
                    localStorage.setItem('userId', result.user_id);
                    localStorage.setItem('username', result.username);
                    localStorage.setItem('isAdmin', 'true');
                    alert("Admin login successful. Redirecting to admin dashboard.");
                    // Assuming admin dashboard is frontend/admin/dashboard.html
                    // Need to adjust the path relative to the current page (auth.js is in frontend/js)
                    // The correct path from frontend/js to frontend/admin/dashboard.html is ../admin/dashboard.html
                    window.location.href = '../admin/dashboard.html'; 
                } else if (response.ok && !result.is_admin) {
                    alert('Login successful, but you do not have admin privileges for the admin panel.');
                }
                else {
                    // Handle backend errors
                    alert('Admin login failed: ' + (result.detail || result.message || "Invalid credentials or not an admin."));
                }
            } catch (error) {
                console.error("Admin login error:", error);
                alert("An error occurred during admin login. Please try again.");
            }
        });
    }

    if (logoutButton) {
        logoutButton.addEventListener('click', () => {
            console.log("Logging out...");
            // In a real app, you might also send a request to a backend logout endpoint
            // to invalidate the token server-side if using a mechanism like refresh tokens or a token blacklist.
            // For JWT in Authorization header, clearing client-side storage is often sufficient
            // as the token will eventually expire.

            localStorage.removeItem('authToken');
            localStorage.removeItem('tokenType');
            localStorage.removeItem('userId');
            localStorage.removeItem('username');
            localStorage.removeItem('isAdmin');
            alert("Logged out successfully.");
            
            // Determine if current page is in admin area to redirect to correct login
            if (window.location.pathname.includes('/admin/')) {
                // Redirect to admin login page (relative path from admin directory)
                window.location.href = 'login.html'; 
            } else {
                // Redirect to main user login page (relative path from root frontend directory)
                window.location.href = 'login.html'; 
            }
        });
    }
});
