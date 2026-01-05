// frontend/js/config.js
// This file defines global configuration variables for the frontend.
// In a production environment, when the frontend is served by Nginx (or another web server)
// on the same domain as the API (with API requests proxied, e.g., under /api/v1/),
// BACKEND_API_BASE_URL should be an empty string. This makes API calls use relative paths.
// Example: fetch('/api/v1/users/me') instead of fetch('http://domain.com/api/v1/users/me')
window.BACKEND_API_BASE_URL = "";

// For Replit development environment, pointing to backend on port 8000
