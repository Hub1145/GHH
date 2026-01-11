#!/usr/bin/env python3
"""
AlgoBridge Trading Platform Flask Application
Main Flask application entry point for the trading platform webapp.
"""

import os
import logging
from flask import Flask, render_template, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_mail import Mail
from backend.flask_celery import make_celery
from backend.shared_limiter import limiter
import json
from datetime import timedelta

# Import models first
from backend.flask_models import db, init_models

# Initialize other extensions
migrate = Migrate()
jwt = JWTManager()
mail = Mail()

def create_app(config_name=None):
    """Create and configure the Flask application."""
    app = Flask(__name__, 
                static_folder='frontend', 
                template_folder='frontend')
    
    # Load configuration
    load_config(app)
    
    # Initialize extensions
    init_models(app)
    migrate.init_app(app, db)
    CORS(app, origins=app.config.get('ALLOWED_ORIGINS', ['*']))
    jwt.init_app(app)
    mail.init_app(app)
    limiter.init_app(app)
    
    # Register blueprints
    register_blueprints(app)
    
    # Register error handlers
    register_error_handlers(app)
    
    # Initialize Celery
    try:
        celery = make_celery(app)
        app.celery = celery
    except Exception as e:
        app.logger.warning(f"Celery initialization failed: {e}. Running without background tasks.")
    
    # Create database tables
    with app.app_context():
        db.create_all()
    
    return app

def load_config(app):
    """Load configuration from config.json file."""
    try:
        with open('backend/config.json', 'r') as f:
            config_data = json.load(f)
    except FileNotFoundError:
        raise FileNotFoundError("Configuration file not found at backend/config.json")
    except json.JSONDecodeError:
        raise ValueError("Error decoding JSON from backend/config.json")
    
    # Security-critical settings from environment variables with config fallbacks
    jwt_secret = os.getenv('JWT_SECRET_KEY', config_data.get('JWT_SECRET_KEY', 'dev-secret-key'))
    app.config['SECRET_KEY'] = jwt_secret
    app.config['JWT_SECRET_KEY'] = jwt_secret
    
    # Database configuration - use Flask instance path with proper directory creation
    instance_dir = app.instance_path
    os.makedirs(instance_dir, exist_ok=True)
    
    cfg_url = config_data.get('DATABASE_URL', 'sqlite:///trading_platform.db')
    if cfg_url.startswith('sqlite:'):
        db_name = os.path.basename(cfg_url.replace('sqlite:///', '')) or 'trading_platform.db'
        db_path = os.path.join(instance_dir, db_name)
        database_url = f"sqlite:///{db_path}"
        app.logger.info(f"DB path: {db_path}, dir exists: {os.path.isdir(instance_dir)}, writable: {os.access(instance_dir, os.W_OK)}")
    else:
        database_url = cfg_url
        
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    # JWT configuration
    expire_minutes = config_data.get('ACCESS_TOKEN_EXPIRE_MINUTES', 1440)  # Default 24 hours
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(minutes=expire_minutes)
    app.config['JWT_ALGORITHM'] = config_data.get('ALGORITHM', 'HS256')
    
    # Admin credentials from environment variables
    app.config['ADMIN_USERNAME'] = os.getenv('ADMIN_USERNAME', config_data.get('ADMIN_USERNAME', 'admin'))
    app.config['ADMIN_PASSWORD'] = os.getenv('ADMIN_PASSWORD', config_data.get('ADMIN_PASSWORD'))
    
    # Mail configuration
    app.config['MAIL_SERVER'] = config_data.get('SMTP_HOST', 'localhost')
    app.config['MAIL_PORT'] = config_data.get('SMTP_PORT', 587)
    app.config['MAIL_USE_TLS'] = config_data.get('SMTP_TLS', True)
    app.config['MAIL_USERNAME'] = config_data.get('SMTP_USER')
    app.config['MAIL_PASSWORD'] = config_data.get('SMTP_PASSWORD')
    app.config['MAIL_DEFAULT_SENDER'] = config_data.get('EMAILS_FROM_EMAIL', 'noreply@example.com')
    
    # App-specific configuration
    app.config['PROJECT_NAME'] = config_data.get('PROJECT_NAME', 'AlgoBridge API')
    app.config['PROJECT_VERSION'] = config_data.get('PROJECT_VERSION', '1.0.0')
    app.config['FRONTEND_URL'] = config_data.get('FRONTEND_URL', 'http://localhost:5000')
    
    # More restrictive CORS configuration - limit admin endpoints to specific origins
    environment = config_data.get('ENVIRONMENT', 'development')
    if environment == 'production':
        # In production, use specific allowed origins instead of wildcard
        default_origins = ['https://algobridge.online', 'https://www.algobridge.online']
    else:
        # In development, allow localhost origins but not wildcard
        default_origins = ['http://localhost:5000', 'http://127.0.0.1:5000']
    
    app.config['ALLOWED_ORIGINS'] = config_data.get('ALLOWED_ORIGINS', default_origins)
    
    # External API keys from environment variables
    app.config['API_ENCRYPTION_KEY'] = os.getenv('API_ENCRYPTION_KEY', config_data.get('API_ENCRYPTION_KEY'))
    app.config['COINBASE_COMMERCE_API_KEY'] = os.getenv('COINBASE_COMMERCE_API_KEY', config_data.get('COINBASE_COMMERCE_API_KEY'))
    app.config['COINBASE_COMMERCE_WEBHOOK_SECRET'] = os.getenv('COINBASE_COMMERCE_WEBHOOK_SECRET', config_data.get('COINBASE_COMMERCE_WEBHOOK_SECRET'))
    app.config['STRATEGIES_DIR'] = config_data.get('STRATEGIES_DIR', './strategies')
    app.config['ENVIRONMENT'] = environment
    app.config['REDIS_URL'] = config_data.get('REDIS_URL', 'redis://localhost:6379/0')

def register_blueprints(app):
    """Register Flask blueprints for API routes."""
    from backend.api.auth import auth_bp
    from backend.api.admin import admin_bp
    from backend.api.strategies import strategies_bp
    from backend.api.exchanges import exchanges_bp
    from backend.api.payments import payments_bp
    from backend.api.referrals import referrals_bp
    from backend.api.backtesting import backtesting_bp
    from backend.api.live_trading import live_trading_bp
    from backend.api.user_data import user_data_bp # Import the new blueprint
    
    # Register API blueprints with /api/v1 prefix
    app.register_blueprint(auth_bp, url_prefix='/api/v1/auth')
    app.register_blueprint(admin_bp, url_prefix='/api/v1/admin')
    app.register_blueprint(strategies_bp, url_prefix='/api/v1/strategies')
    app.register_blueprint(exchanges_bp, url_prefix='/api/v1/exchanges')
    app.register_blueprint(payments_bp, url_prefix='/api/v1/payments')
    app.register_blueprint(referrals_bp, url_prefix='/api/v1/referrals')
    app.register_blueprint(backtesting_bp, url_prefix='/api/v1/backtests')
    app.register_blueprint(live_trading_bp, url_prefix='/api/v1/live-trading')
    app.register_blueprint(user_data_bp, url_prefix='/api/v1/user_data') # Register the new blueprint

def register_error_handlers(app):
    """Register error handlers."""
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({'error': 'Not found'}), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({'error': 'Internal server error'}), 500

# Frontend routes
def register_frontend_routes(app):
    """Register frontend routes."""
    @app.route('/')
    def index():
        """Serve the main homepage."""
        return send_from_directory('frontend', 'index.html')
    
    @app.route('/dashboard')
    def dashboard():
        """Serve the dashboard page."""
        return send_from_directory('frontend', 'dashboard.html')
    
    @app.route('/register')
    def register_page():
        """Serve the registration page."""
        return send_from_directory('frontend', 'register.html')

    @app.route('/login.html')
    def login_html_page():
        """Serve the login page."""
        return send_from_directory('frontend', 'login.html')
    
    @app.route('/login')
    def login_page():
        """Serve the login page."""
        return send_from_directory('frontend', 'login.html')
    
    @app.route('/strategies')
    def strategies_page():
        """Serve the strategies page."""
        return send_from_directory('frontend', 'strategies.html')
    
    @app.route('/backtesting')
    def backtesting_page():
        """Serve the backtesting page."""
        return send_from_directory('frontend', 'backtesting.html')
    
    @app.route('/exchanges')
    def exchanges_page():
        """Serve the exchanges page."""
        return send_from_directory('frontend', 'exchanges.html')
    
    @app.route('/subscription')
    def subscription_page():
        """Serve the subscription page."""
        return send_from_directory('frontend', 'subscription.html')
    
    @app.route('/setup-exchange')
    def setup_exchange_page():
        """Serve the exchange setup page."""
        return send_from_directory('frontend', 'setup-exchange.html')
    
    @app.route('/admin')
    def admin_redirect():
        """Redirect /admin to admin login."""
        return send_from_directory('frontend/admin', 'login.html')
    
    @app.route('/admin/login.html')  
    def admin_login():
        """Serve the admin login page."""
        return send_from_directory('frontend/admin', 'login.html')

    @app.route('/admin/dashboard.html')
    def admin_dashboard():
        """Serve the admin dashboard page."""
        return send_from_directory('frontend/admin', 'dashboard.html')

    @app.route('/admin/<path:filename>')
    def admin_pages(filename):
        """Serve other admin HTML pages."""
        # Ensure only HTML files are served through this catch-all
        if filename.endswith('.html'):
            return send_from_directory('frontend/admin', filename)
        # For other static files, let the generic handlers take over or return 404
        return jsonify({'error': 'Not found'}), 404
    
    @app.route('/admin/js/<path:filename>')
    def admin_js(filename):
        """Serve admin JavaScript files."""
        return send_from_directory('frontend/admin/js', filename)
    
    # Static file routes
    @app.route('/css/<path:filename>')
    def serve_css(filename):
        """Serve CSS files."""
        return send_from_directory('frontend/css', filename)
    
    @app.route('/js/<path:filename>')
    def serve_js(filename):
        """Serve JavaScript files."""
        return send_from_directory('frontend/js', filename)
    
    @app.route('/images/<path:filename>')
    def serve_images(filename):
        """Serve image files."""
        return send_from_directory('frontend/images', filename)

# Create Flask app
app = create_app()
register_frontend_routes(app)

# Health check endpoint to stop 404 spam
@app.route('/api', methods=['GET', 'HEAD'])
@app.route('/api/', methods=['GET', 'HEAD'])
def api_health():
    """API health check endpoint."""
    return jsonify({'status': 'healthy'}), 200

@app.route('/api/v1/', methods=['GET'])
def api_info():
    """API information endpoint."""
    return jsonify({
        'name': app.config['PROJECT_NAME'],
        'version': app.config['PROJECT_VERSION'],
        'status': 'running',
        'environment': app.config['ENVIRONMENT']
    })

if __name__ == '__main__':
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    # Run the Flask application on port 5000 for Replit
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=app.config['ENVIRONMENT'] == 'development'
    )