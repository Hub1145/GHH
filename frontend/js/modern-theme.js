// AlgoBridge Modern Theme and Interaction Manager
console.log("🎨 AlgoBridge Modern Theme System Loading...");

class ModernThemeManager {
    constructor() {
        this.currentTheme = this.getStoredTheme() || 'light';
        this.init();
    }

    getStoredTheme() {
        return localStorage.getItem('algobridge-theme');
    }

    setStoredTheme(theme) {
        localStorage.setItem('algobridge-theme', theme);
    }

    init() {
        this.applyTheme(this.currentTheme);
        this.setupEventListeners();
        this.initializeAnimations();
    }

    applyTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        this.updateThemeIcons(theme);
        this.setStoredTheme(theme);
        this.currentTheme = theme;
    }

    toggleTheme() {
        const newTheme = this.currentTheme === 'light' ? 'dark' : 'light';
        this.applyTheme(newTheme);
        
        // Add smooth transition animation
        const toggle = document.getElementById('themeToggle');
        if (toggle) {
            toggle.style.transition = 'transform 0.3s ease';
            toggle.style.transform = 'rotate(180deg)';
            setTimeout(() => {
                toggle.style.transform = 'rotate(0deg)';
            }, 300);
        }
    }

    updateThemeIcons(theme) {
        const sunIcon = document.getElementById('sunIcon');
        const moonIcon = document.getElementById('moonIcon');
        
        if (sunIcon && moonIcon) {
            if (theme === 'dark') {
                sunIcon.style.display = 'none';
                moonIcon.style.display = 'inline-block';
            } else {
                sunIcon.style.display = 'inline-block';
                moonIcon.style.display = 'none';
            }
        }
    }

    setupEventListeners() {
        const themeToggle = document.getElementById('themeToggle');
        if (themeToggle) {
            themeToggle.addEventListener('click', (e) => {
                e.preventDefault();
                this.toggleTheme();
            });
        }

        // System theme change detection
        if (window.matchMedia) {
            const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
            mediaQuery.addEventListener('change', (e) => {
                if (!this.getStoredTheme()) {
                    this.applyTheme(e.matches ? 'dark' : 'light');
                }
            });
        }
    }

    initializeAnimations() {
        this.setupScrollAnimations();
        this.setupParallaxEffects();
        this.setupIntersectionObserver();
    }

    setupScrollAnimations() {
        let ticking = false;
        
        const handleScroll = () => {
            const scrolled = window.pageYOffset;
            
            // Parallax floating elements
            const floatingElements = document.querySelectorAll('.floating-element');
            floatingElements.forEach((element, index) => {
                const speed = 0.2 + (index * 0.1);
                const yPos = -(scrolled * speed);
                element.style.transform = `translate3d(0, ${yPos}px, 0)`;
            });

            // Header backdrop blur
            const header = document.querySelector('.nav-container');
            if (header) {
                if (scrolled > 50) {
                    header.style.backdropFilter = 'blur(20px)';
                    header.style.boxShadow = '0 4px 20px rgba(0, 0, 0, 0.1)';
                } else {
                    header.style.backdropFilter = 'blur(0px)';
                    header.style.boxShadow = 'none';
                }
            }

            ticking = false;
        };

        window.addEventListener('scroll', () => {
            if (!ticking) {
                requestAnimationFrame(handleScroll);
                ticking = true;
            }
        });
    }

    setupParallaxEffects() {
        const heroBackground = document.querySelector('.hero-background');
        if (heroBackground) {
            window.addEventListener('scroll', () => {
                const scrolled = window.pageYOffset;
                const rate = scrolled * -0.3;
                heroBackground.style.transform = `translateY(${rate}px)`;
            });
        }
    }

    setupIntersectionObserver() {
        const observerOptions = {
            threshold: 0.1,
            rootMargin: '0px 0px -50px 0px'
        };

        const observer = new IntersectionObserver((entries) => {
            entries.forEach((entry, index) => {
                if (entry.isIntersecting) {
                    setTimeout(() => {
                        entry.target.classList.add('animate-in');
                    }, index * 100);
                }
            });
        }, observerOptions);

        // Observe animated elements
        const animatedElements = document.querySelectorAll('.feature-card, .stat-item, .hero-content');
        animatedElements.forEach(el => {
            observer.observe(el);
        });
    }
}

class InteractionEnhancer {
    constructor() {
        this.init();
    }

    init() {
        this.enhanceButtons();
        this.enhanceNavigation();
        this.enhanceFormInputs();
        this.addRippleEffects();
    }

    enhanceButtons() {
        const buttons = document.querySelectorAll('.btn-primary, .btn-secondary, button');
        
        buttons.forEach(button => {
            button.addEventListener('mouseenter', (e) => {
                e.target.style.transform = 'translateY(-2px)';
            });

            button.addEventListener('mouseleave', (e) => {
                e.target.style.transform = 'translateY(0px)';
            });

            button.addEventListener('click', (e) => {
                e.target.style.transform = 'scale(0.95)';
                setTimeout(() => {
                    e.target.style.transform = 'translateY(-2px)';
                }, 150);
            });
        });
    }

    enhanceNavigation() {
        const navLinks = document.querySelectorAll('.nav-link');
        const currentPath = window.location.pathname;

        navLinks.forEach(link => {
            const href = link.getAttribute('href');
            
            // Highlight active link
            if (href === currentPath || (currentPath === '/' && href === '/')) {
                link.classList.add('active');
            }

            // Add hover effects
            link.addEventListener('mouseenter', (e) => {
                if (!e.target.classList.contains('active')) {
                    e.target.style.transform = 'translateY(-1px)';
                }
            });

            link.addEventListener('mouseleave', (e) => {
                if (!e.target.classList.contains('active')) {
                    e.target.style.transform = 'translateY(0px)';
                }
            });
        });
    }

    enhanceFormInputs() {
        const inputs = document.querySelectorAll('input, textarea, select');
        
        inputs.forEach(input => {
            // Focus effects
            input.addEventListener('focus', (e) => {
                e.target.parentElement.classList.add('input-focused');
                e.target.style.transform = 'scale(1.02)';
            });

            input.addEventListener('blur', (e) => {
                e.target.parentElement.classList.remove('input-focused');
                e.target.style.transform = 'scale(1)';
            });

            // Real-time validation
            if (input.type === 'email') {
                input.addEventListener('input', this.debounce((e) => {
                    const isValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e.target.value);
                    e.target.classList.toggle('validation-error', e.target.value && !isValid);
                    e.target.classList.toggle('validation-success', e.target.value && isValid);
                }, 300));
            }
        });
    }

    addRippleEffects() {
        const rippleElements = document.querySelectorAll('.btn-primary, .btn-secondary, .feature-card');
        
        rippleElements.forEach(element => {
            element.addEventListener('click', (e) => {
                const ripple = document.createElement('span');
                const rect = element.getBoundingClientRect();
                const size = Math.max(rect.width, rect.height);
                
                ripple.style.width = ripple.style.height = size + 'px';
                ripple.style.left = (e.clientX - rect.left - size / 2) + 'px';
                ripple.style.top = (e.clientY - rect.top - size / 2) + 'px';
                ripple.classList.add('ripple-effect');
                
                element.appendChild(ripple);
                
                setTimeout(() => {
                    if (ripple.parentNode) {
                        ripple.parentNode.removeChild(ripple);
                    }
                }, 600);
            });
        });
    }

    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }
}

class PerformanceOptimizer {
    constructor() {
        this.init();
    }

    init() {
        this.lazyLoadImages();
        this.prefetchCriticalResources();
        this.optimizeForLowEndDevices();
    }

    lazyLoadImages() {
        if ('IntersectionObserver' in window) {
            const imageObserver = new IntersectionObserver((entries, observer) => {
                entries.forEach(entry => {
                    if (entry.isIntersecting) {
                        const img = entry.target;
                        if (img.dataset.src) {
                            img.src = img.dataset.src;
                            img.classList.remove('lazy-load');
                            observer.unobserve(img);
                        }
                    }
                });
            });

            document.querySelectorAll('img[data-src]').forEach(img => {
                imageObserver.observe(img);
            });
        }
    }

    prefetchCriticalResources() {
        const criticalPages = ['/dashboard', '/login', '/register'];
        
        criticalPages.forEach(page => {
            const link = document.createElement('link');
            link.rel = 'prefetch';
            link.href = page;
            document.head.appendChild(link);
        });
    }

    optimizeForLowEndDevices() {
        // Check for reduced motion preference
        const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
        
        if (prefersReducedMotion.matches) {
            document.documentElement.classList.add('reduced-motion');
        }

        // Check for low-end device indicators
        if (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 2) {
            document.documentElement.classList.add('low-end-device');
        }
    }
}

// Authentication Manager
class AuthenticationManager {
    constructor() {
        this.init();
    }

    init() {
        this.setupDashboardButton();
        this.checkAuthenticationStatus();
    }

    setupDashboardButton() {
        const dashboardBtn = document.getElementById('dashboardBtn');
        if (dashboardBtn) {
            dashboardBtn.addEventListener('click', (e) => {
                e.preventDefault();
                this.handleDashboardAccess();
            });
        }
    }

    handleDashboardAccess() {
        const isAuthenticated = this.checkAuthenticationStatus();
        
        if (isAuthenticated) {
            // Check if user has configured exchanges
            const hasExchangeSetup = this.checkExchangeConfiguration();
            
            if (!hasExchangeSetup) {
                // Redirect to exchange setup
                window.location.href = '/setup-exchange';
            } else {
                // Redirect to dashboard
                window.location.href = '/dashboard';
            }
        } else {
            // Redirect to login
            window.location.href = '/login';
        }
    }

    checkAuthenticationStatus() {
        // Check for JWT token in localStorage
        const token = localStorage.getItem('auth_token');
        const tokenExpiry = localStorage.getItem('token_expiry');
        
        if (!token || !tokenExpiry) {
            return false;
        }

        // Check if token is expired
        const currentTime = new Date().getTime();
        if (currentTime > parseInt(tokenExpiry)) {
            // Token expired, clear storage
            localStorage.removeItem('auth_token');
            localStorage.removeItem('token_expiry');
            localStorage.removeItem('user_data');
            return false;
        }

        return true;
    }

    checkExchangeConfiguration() {
        // Check if user has configured at least one exchange
        const exchangeConfig = localStorage.getItem('exchange_config');
        return exchangeConfig && JSON.parse(exchangeConfig).length > 0;
    }

    login(token, userData, expiresIn = 3600) {
        const expiryTime = new Date().getTime() + (expiresIn * 1000);
        
        localStorage.setItem('auth_token', token);
        localStorage.setItem('token_expiry', expiryTime.toString());
        localStorage.setItem('user_data', JSON.stringify(userData));
        
        // Redirect to exchange setup if not configured
        if (!this.checkExchangeConfiguration()) {
            window.location.href = '/setup-exchange';
        } else {
            window.location.href = '/dashboard';
        }
    }

    logout() {
        localStorage.removeItem('auth_token');
        localStorage.removeItem('token_expiry');
        localStorage.removeItem('user_data');
        localStorage.removeItem('exchange_config');
        
        window.location.href = '/login';
    }

    getCurrentUser() {
        const userData = localStorage.getItem('user_data');
        return userData ? JSON.parse(userData) : null;
    }

    getAuthToken() {
        return localStorage.getItem('auth_token');
    }
}

// Exchange Configuration Manager
class ExchangeConfigManager {
    constructor() {
        this.supportedExchanges = [
            {
                id: 'binance',
                name: 'Binance',
                requiresPassphrase: false,
                testnetAvailable: true
            },
            {
                id: 'coinbasepro',
                name: 'Coinbase Pro',
                requiresPassphrase: true,
                testnetAvailable: true
            },
            {
                id: 'kraken',
                name: 'Kraken',
                requiresPassphrase: false,
                testnetAvailable: false
            },
            {
                id: 'kucoin',
                name: 'KuCoin',
                requiresPassphrase: true,
                testnetAvailable: true
            }
        ];
    }

    getSupportedExchanges() {
        return this.supportedExchanges;
    }

    saveExchangeConfig(exchangeId, config) {
        const existingConfigs = this.getExchangeConfigs();
        const updatedConfigs = existingConfigs.filter(cfg => cfg.exchangeId !== exchangeId);
        
        updatedConfigs.push({
            exchangeId,
            name: this.supportedExchanges.find(ex => ex.id === exchangeId)?.name,
            apiKey: config.apiKey,
            apiSecret: config.apiSecret,
            passphrase: config.passphrase,
            testnet: config.testnet || false,
            isActive: true,
            createdAt: new Date().toISOString()
        });

        localStorage.setItem('exchange_config', JSON.stringify(updatedConfigs));
        return true;
    }

    getExchangeConfigs() {
        const configs = localStorage.getItem('exchange_config');
        return configs ? JSON.parse(configs) : [];
    }

    validateApiCredentials(exchangeId, credentials) {
        // Basic validation - in production, this would make an API call
        const { apiKey, apiSecret, passphrase } = credentials;
        
        if (!apiKey || !apiSecret) {
            return { valid: false, message: 'API Key and Secret are required' };
        }

        const exchange = this.supportedExchanges.find(ex => ex.id === exchangeId);
        if (exchange?.requiresPassphrase && !passphrase) {
            return { valid: false, message: 'Passphrase is required for this exchange' };
        }

        return { valid: true, message: 'Credentials validated successfully' };
    }
}

// Initialize everything when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    // Add dynamic CSS for animations and exchange setup
    const animationStyles = `
        <style id="modern-animations">
        .animate-in {
            opacity: 1 !important;
            transform: translateY(0px) !important;
            transition: all 0.6s cubic-bezier(0.4, 0, 0.2, 1);
        }
        
        .feature-card {
            opacity: 0;
            transform: translateY(30px);
            transition: all 0.6s cubic-bezier(0.4, 0, 0.2, 1);
        }
        
        .stat-item {
            opacity: 0;
            transform: translateY(20px);
            transition: all 0.6s cubic-bezier(0.4, 0, 0.2, 1);
        }
        
        .hero-content {
            opacity: 0;
            transform: translateY(40px);
            transition: all 0.8s cubic-bezier(0.4, 0, 0.2, 1);
        }
        
        .ripple-effect {
            position: absolute;
            border-radius: 50%;
            background: rgba(255, 255, 255, 0.3);
            transform: scale(0);
            animation: ripple-animation 0.6s linear;
            pointer-events: none;
            z-index: 0;
        }
        
        @keyframes ripple-animation {
            to {
                transform: scale(4);
                opacity: 0;
            }
        }
        
        .input-focused input {
            border-color: var(--primary-color);
            box-shadow: 0 0 0 3px rgba(30, 64, 175, 0.1);
        }
        
        .validation-error {
            border-color: var(--danger-color) !important;
            box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.1) !important;
        }
        
        .validation-success {
            border-color: var(--success-color) !important;
            box-shadow: 0 0 0 3px rgba(34, 197, 94, 0.1) !important;
        }
        
        .reduced-motion * {
            animation-duration: 0.01ms !important;
            animation-iteration-count: 1 !important;
            transition-duration: 0.01ms !important;
        }
        
        .low-end-device .floating-element,
        .low-end-device .hero-background {
            display: none;
        }
        
        .theme-toggle {
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        }
        
        .nav-link::after {
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        }
        
        .exchange-card {
            background: var(--bg-primary);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 1.5rem;
            margin-bottom: 1rem;
            transition: all 0.3s ease;
            cursor: pointer;
        }
        
        .exchange-card:hover {
            transform: translateY(-2px);
            box-shadow: var(--shadow-lg);
            border-color: var(--primary-color);
        }
        
        .exchange-card.selected {
            border-color: var(--primary-color);
            background: rgba(30, 64, 175, 0.05);
        }
        
        .exchange-logo {
            width: 40px;
            height: 40px;
            border-radius: 8px;
            margin-right: 1rem;
        }
        
        .setup-form {
            background: var(--bg-primary);
            border-radius: 16px;
            padding: 2rem;
            box-shadow: var(--shadow-lg);
        }
        
        @media (max-width: 768px) {
            .floating-element {
                display: none;
            }
        }
        </style>
    `;
    
    document.head.insertAdjacentHTML('beforeend', animationStyles);

    // Initialize all systems
    window.modernTheme = new ModernThemeManager();
    window.interactionEnhancer = new InteractionEnhancer();
    window.performanceOptimizer = new PerformanceOptimizer();
    window.authManager = new AuthenticationManager();
    window.exchangeManager = new ExchangeConfigManager();

    // Mark as loaded
    document.body.classList.add('platform-loaded');

    console.log('🚀 AlgoBridge Modern Platform - All Systems Ready!');
});