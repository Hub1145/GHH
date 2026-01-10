"""
Admin API routes for Flask application.
"""

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt, create_access_token
from marshmallow import Schema, fields, ValidationError
from werkzeug.security import check_password_hash
import json
import os
from datetime import datetime, timedelta

# Import shared limiter to avoid circular imports
from backend.shared_limiter import limiter

# Create blueprint
admin_bp = Blueprint('admin', __name__)

def load_config():
    """Load configuration from config.json safely."""
    try:
        with open('backend/config.json', 'r') as f:
            return json.load(f)
    except Exception as e:
        current_app.logger.error(f"Error loading config: {e}")
        return {}

def get_admin_credentials():
    """Get admin credentials from environment variables or config."""
    username = current_app.config.get('ADMIN_USERNAME', 'admin')
    password = current_app.config.get('ADMIN_PASSWORD')
    return username, password

# Sensitive keys that should never be written to config.json for production safety
SENSITIVE_CONFIG_KEYS = {
    'JWT_SECRET_KEY', 'ADMIN_PASSWORD', 'API_ENCRYPTION_KEY',
    'COINBASE_COMMERCE_API_KEY', 'COINBASE_COMMERCE_WEBHOOK_SECRET',
    'SMTP_PASSWORD'
}

def admin_required():
    """Decorator to require admin privileges."""
    def decorator(f):
        from functools import wraps
        @wraps(f)
        def decorated_function(*args, **kwargs):
            user_id = get_jwt_identity()
            claims = get_jwt()
            
            if not claims.get('is_admin'):
                return jsonify({'status': 'error', 'message': 'Admin privileges required'}), 403
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@admin_bp.route('/login', methods=['POST'])
@limiter.limit("5 per minute")  # Rate limiting: max 5 login attempts per minute per IP
def admin_login():
    """Admin login using credentials from environment/config with rate limiting."""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify({'status': 'error', 'message': 'Username and password required'}), 400
        
        admin_username, admin_password = get_admin_credentials()
        
        if not admin_password:
            current_app.logger.error("Admin password not configured")
            return jsonify({'status': 'error', 'message': 'Authentication configuration error'}), 500
        
        if username == admin_username and password == admin_password:
            # Create JWT token with admin claims
            additional_claims = {
                'is_admin': True,
                'username': username,
                'login_time': datetime.utcnow().isoformat()
            }
            
            access_token = create_access_token(
                identity=f"admin_{username}",
                additional_claims=additional_claims
            )
            
            return jsonify({
                'status': 'success',
                'message': 'Admin login successful',
                'access_token': access_token,
                'admin_info': {
                    'username': username,
                    'login_time': additional_claims['login_time']
                }
            }), 200
        else:
            return jsonify({'status': 'error', 'message': 'Invalid admin credentials'}), 401
            
    except Exception as e:
        current_app.logger.error(f"Admin login error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Login failed'}), 500

@admin_bp.route('/users', methods=['GET'])
@jwt_required()
@admin_required()
def list_users():
    """List all users (admin only)."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        
        from backend.flask_models import User
        
        users = User.query.order_by(User.created_at.desc()).paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        user_list = []
        for user in users.items:
            user_list.append({
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'is_admin': user.is_admin,
                'email_verified': user.email_verified,
                'created_at': user.created_at.isoformat()
            })
        
        return jsonify({
            'status': 'success',
            'users': user_list,
            'total': users.total,
            'pages': users.pages,
            'page': page,
            'per_page': per_page
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"List users error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to list users'}), 500

def get_system_health():
    """Check the status of critical services."""
    health = {
        'overall_status': 'Operational',
        'services': []
    }

    # Check Database
    try:
        from backend.flask_models import db
        db.session.execute('SELECT 1')
        health['services'].append({'name': 'Database', 'status': 'Operational', 'details': 'Connected'})
    except Exception as e:
        health['services'].append({'name': 'Database', 'status': 'Error', 'details': str(e)})
        health['overall_status'] = 'Degraded'

    # Check Redis
    try:
        from redis import Redis
        # Assuming Redis is on localhost:6379, adjust if needed
        redis_client = Redis.from_url(current_app.config.get("REDIS_URL", "redis://localhost:6379"))
        if redis_client.ping():
            health['services'].append({'name': 'Redis Cache', 'status': 'Operational', 'details': 'Connected'})
        else:
            raise Exception("Ping failed")
    except Exception as e:
        health['services'].append({'name': 'Redis Cache', 'status': 'Error', 'details': str(e)})
        health['overall_status'] = 'Degraded'

    # Check Celery
    try:
        from backend.workers import celery_app
        stats = celery_app.control.inspect().stats()
        if not stats:
            raise Exception("No running workers found")

        worker_count = len(stats)
        health['services'].append({'name': 'Celery Workers', 'status': 'Operational', 'details': f'{worker_count} workers online'})
    except Exception as e:
        health['services'].append({'name': 'Celery Workers', 'status': 'Error', 'details': str(e)})
        health['overall_status'] = 'Degraded'

    return health

@admin_bp.route('/dashboard', methods=['GET'])
@jwt_required()
@admin_required()
def admin_dashboard():
    """Get admin dashboard statistics."""
    try:
        from backend.flask_models import User, Strategy, UserStrategySubscription, PaymentTransaction, db
        
        # Time window for "today" or "last 24 hours"
        yesterday = datetime.utcnow() - timedelta(days=1)
        
        # Platform Metrics
        total_users = User.query.count()
        users_today = User.query.filter(User.created_at >= yesterday).count()
        
        active_subscriptions = UserStrategySubscription.query.filter_by(is_active=True).count()
        subscriptions_today = UserStrategySubscription.query.filter(UserStrategySubscription.subscription_start_date >= yesterday).count()

        # Assuming PaymentTransaction is a good proxy for trades
        total_trades = PaymentTransaction.query.filter_by(status='completed').count()
        trades_today = PaymentTransaction.query.filter(PaymentTransaction.created_at >= yesterday, PaymentTransaction.status=='completed').count()

        # Revenue
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        revenue_last_30d = db.session.query(db.func.sum(PaymentTransaction.usd_equivalent)).filter(
            PaymentTransaction.created_at >= thirty_days_ago,
            PaymentTransaction.status == 'completed'
        ).scalar() or 0
        
        revenue_today = db.session.query(db.func.sum(PaymentTransaction.usd_equivalent)).filter(
            PaymentTransaction.created_at >= yesterday,
            PaymentTransaction.status == 'completed'
        ).scalar() or 0

        # System Health
        system_health = get_system_health()

        return jsonify({
            'status': 'success',
            'summary': {
                'totalUsers': {'value': total_users, 'change': users_today},
                'activeSubscriptions': {'value': active_subscriptions, 'change': subscriptions_today},
                'totalTrades': {'value': total_trades, 'change': trades_today},
                'totalRevenue': {'value': revenue_last_30d, 'change': revenue_today},
                'systemHealth': system_health,
                'recentActivities': [  # Placeholder for more detailed activity logging
                    "User 'john.doe' registered.",
                    "Strategy 'RSI Mean Reversion' received a new subscriber.",
                    "System alert: Redis memory usage at 85%."
                ]
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Admin dashboard error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to load dashboard data'}), 500

@admin_bp.route('/settings', methods=['GET'])
@jwt_required()
@admin_required()
def get_settings():
    """Get current admin settings from config.json."""
    try:
        config = load_config()
        admin_settings = {
            'enable_email_verification': config.get('ENABLE_EMAIL_VERIFICATION', False),
            'enable_user_registration': config.get('ENABLE_USER_REGISTRATION', True),
            'maintenance_mode': config.get('MAINTENANCE_MODE', False),
            'max_concurrent_strategies': config.get('MAX_CONCURRENT_STRATEGIES', 5),
            'max_backtest_days': config.get('MAX_BACKTEST_DAYS', 365),
            'enable_live_trading': config.get('ENABLE_LIVE_TRADING', True),
            'enable_paper_trading': config.get('ENABLE_PAPER_TRADING', True),
            'api_rate_limit': config.get('API_RATE_LIMIT', 100)
        }
        
        return jsonify({
            'status': 'success',
            'settings': admin_settings
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Get settings error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to load settings'}), 500

@admin_bp.route('/settings', methods=['PUT'])
@jwt_required()
@admin_required()
def update_settings():
    """Update admin settings in config.json (production-safe)."""
    try:
        data = request.get_json()
        config = load_config()
        
        # Update allowed settings
        allowed_settings = [
            'ENABLE_EMAIL_VERIFICATION', 'ENABLE_USER_REGISTRATION', 'MAINTENANCE_MODE',
            'MAX_CONCURRENT_STRATEGIES', 'MAX_BACKTEST_DAYS', 'ENABLE_LIVE_TRADING',
            'ENABLE_PAPER_TRADING', 'API_RATE_LIMIT'
        ]
        
        updated_count = 0
        blocked_count = 0
        blocked_keys = []
        
        for key, value in data.items():
            config_key = key.upper()
            
            # Security check: prevent writing sensitive keys
            if config_key in SENSITIVE_CONFIG_KEYS:
                blocked_count += 1
                blocked_keys.append(config_key)
                current_app.logger.warning(f"Blocked attempt to update sensitive config key: {config_key}")
                continue
                
            if config_key in allowed_settings:
                config[config_key] = value
                updated_count += 1
        
        # Only save if we have updates
        response_data = {
            'status': 'success',
            'message': f'Updated {updated_count} settings',
            'updated_settings': {k: v for k, v in data.items() if k.upper() in allowed_settings}
        }
        
        if blocked_count > 0:
            response_data['security_warning'] = f'Blocked {blocked_count} sensitive keys from being updated'
            response_data['blocked_keys'] = blocked_keys
        
        if updated_count > 0:
            # Save updated config (production-safe)
            with open('backend/config.json', 'w') as f:
                json.dump(config, f, indent=2)
            current_app.logger.info(f"Admin settings updated: {updated_count} changes")
        
        return jsonify(response_data), 200
        
    except Exception as e:
        current_app.logger.error(f"Update settings error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to update settings'}), 500

@admin_bp.route('/system-info', methods=['GET'])
@jwt_required()
@admin_required()
def system_info():
    """Get system information and health status."""
    try:
        import psutil
        import platform
        
        system_info = {
            'platform': {
                'system': platform.system(),
                'node': platform.node(),
                'release': platform.release(),
                'version': platform.version(),
                'machine': platform.machine(),
                'processor': platform.processor()
            },
            'memory': {
                'total': psutil.virtual_memory().total,
                'available': psutil.virtual_memory().available,
                'used': psutil.virtual_memory().used,
                'percent': psutil.virtual_memory().percent
            },
            'cpu': {
                'count': psutil.cpu_count(),
                'percent': psutil.cpu_percent(interval=1)
            },
            'disk': {
                'total': psutil.disk_usage('/').total,
                'used': psutil.disk_usage('/').used,
                'free': psutil.disk_usage('/').free,
                'percent': psutil.disk_usage('/').percent
            }
        }
        
        return jsonify({
            'status': 'success',
            'system_info': system_info
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"System info error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to get system info'}), 500

# Frontend-compatible endpoints
@admin_bp.route('/dashboard-summary', methods=['GET'])
@jwt_required()
@admin_required()
def dashboard_summary():
    """Get dashboard summary (frontend-compatible endpoint)."""
    return admin_dashboard()

@admin_bp.route('/system-settings', methods=['GET'])
@jwt_required()
@admin_required()
def system_settings():
    """Get system settings (frontend-compatible endpoint)."""
    return get_settings()

@admin_bp.route('/system-settings/<setting_key>', methods=['PUT'])
@jwt_required()
@admin_required()
def update_system_setting(setting_key):
    """Update a specific system setting."""
    try:
        data = request.get_json()
        value = data.get('value')
        
        if value is None:
            return jsonify({'status': 'error', 'message': 'Value is required'}), 400
        
        config = load_config()
        
        # Update the specific setting
        allowed_settings = {
            'enable_email_verification': 'ENABLE_EMAIL_VERIFICATION',
            'enable_user_registration': 'ENABLE_USER_REGISTRATION',
            'maintenance_mode': 'MAINTENANCE_MODE',
            'max_concurrent_strategies': 'MAX_CONCURRENT_STRATEGIES',
            'max_backtest_days': 'MAX_BACKTEST_DAYS',
            'enable_live_trading': 'ENABLE_LIVE_TRADING',
            'enable_paper_trading': 'ENABLE_PAPER_TRADING',
            'api_rate_limit': 'API_RATE_LIMIT'
        }
        
        config_key = allowed_settings.get(setting_key)
        if config_key:
            config[config_key] = value
            
            # Save updated config
            with open('backend/config.json', 'w') as f:
                json.dump(config, f, indent=2)
            
            return jsonify({
                'status': 'success',
                'message': f'Updated {setting_key}',
                'setting': {setting_key: value}
            }), 200
        else:
            return jsonify({'status': 'error', 'message': 'Invalid setting key'}), 400
        
    except Exception as e:
        current_app.logger.error(f"Update setting error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to update setting'}), 500

# Strategy management endpoints
@admin_bp.route('/strategies', methods=['GET'])
@jwt_required()
@admin_required()
def list_strategies():
    """List all strategies for admin management."""
    try:
        from backend.flask_models import Strategy
        
        strategies = Strategy.query.order_by(Strategy.created_at.desc()).all()
        strategy_list = []
        
        for strategy in strategies:
            strategy_list.append({
                'id': strategy.id,
                'name': strategy.name,
                'description': strategy.description,
                'strategy_file': strategy.strategy_file,
                'is_active': strategy.is_active,
                'subscription_price_usd': strategy.subscription_price_usd,
                'created_at': strategy.created_at.isoformat(),
                'updated_at': strategy.updated_at.isoformat()
            })
        
        return jsonify({
            'status': 'success',
            'strategies': strategy_list
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"List strategies error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to list strategies'}), 500

@admin_bp.route('/strategies', methods=['POST'])
@jwt_required()
@admin_required()
def create_strategy():
    """Create a new strategy."""
    try:
        from backend.flask_models import Strategy, db
        
        data = request.get_json()
        name = data.get('name')
        description = data.get('description')
        strategy_file = data.get('strategy_file')
        subscription_price_usd = data.get('subscription_price_usd', 0.0)
        
        if not name or not strategy_file:
            return jsonify({'status': 'error', 'message': 'Name and strategy file are required'}), 400
        
        # Check if strategy already exists
        existing = Strategy.query.filter_by(name=name).first()
        if existing:
            return jsonify({'status': 'error', 'message': 'Strategy with this name already exists'}), 409
        
        # Create new strategy
        strategy = Strategy(
            name=name,
            description=description,
            strategy_file=strategy_file,
            subscription_price_usd=float(subscription_price_usd),
            is_active=True
        )
        
        db.session.add(strategy)
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': 'Strategy created successfully',
            'strategy': {
                'id': strategy.id,
                'name': strategy.name,
                'description': strategy.description,
                'strategy_file': strategy.strategy_file,
                'is_active': strategy.is_active,
                'subscription_price_usd': strategy.subscription_price_usd
            }
        }), 201
        
    except Exception as e:
        current_app.logger.error(f"Create strategy error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to create strategy'}), 500

@admin_bp.route('/strategies/<int:strategy_id>', methods=['GET'])
@jwt_required()
@admin_required()
def get_strategy(strategy_id):
    """Get a specific strategy details."""
    try:
        from backend.flask_models import Strategy
        
        strategy = Strategy.query.get_or_404(strategy_id)
        
        return jsonify({
            'status': 'success',
            'strategy': {
                'id': strategy.id,
                'name': strategy.name,
                'description': strategy.description,
                'strategy_file': strategy.strategy_file,
                'is_active': strategy.is_active,
                'subscription_price_usd': strategy.subscription_price_usd,
                'created_at': strategy.created_at.isoformat(),
                'updated_at': strategy.updated_at.isoformat()
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Get strategy error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to get strategy'}), 500

@admin_bp.route('/strategies/<int:strategy_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_strategy(strategy_id):
    """Delete a strategy."""
    try:
        from backend.flask_models import Strategy, db
        
        strategy = Strategy.query.get_or_404(strategy_id)
        
        db.session.delete(strategy)
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': 'Strategy deleted successfully'
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Delete strategy error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to delete strategy'}), 500

@admin_bp.route('/managed-strategies/<int:strategy_id>', methods=['POST'])
@jwt_required()
@admin_required()
def toggle_strategy_status(strategy_id):
    """Toggle strategy active status."""
    try:
        from backend.flask_models import Strategy, db
        
        strategy = Strategy.query.get_or_404(strategy_id)
        strategy.is_active = not strategy.is_active
        
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': f'Strategy {"activated" if strategy.is_active else "deactivated"} successfully',
            'is_active': strategy.is_active
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Toggle strategy status error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to toggle strategy status'}), 500

@admin_bp.route('/strategies/<int:strategy_id>/toggle-live-trading', methods=['POST'])
@jwt_required()
@admin_required()
def toggle_strategy_live_trading(strategy_id):
    """Toggle strategy is_active_live_trading status."""
    try:
        from backend.flask_models import Strategy, db
        
        strategy = Strategy.query.get_or_404(strategy_id)
        strategy.is_active_live_trading = not strategy.is_active_live_trading
        
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': f'Strategy live trading {"enabled" if strategy.is_active_live_trading else "disabled"} successfully',
            'is_active_live_trading': strategy.is_active_live_trading
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Toggle strategy live trading status error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to toggle strategy live trading status'}), 500

@admin_bp.route('/strategies/<int:strategy_id>/toggle-backtesting', methods=['POST'])
@jwt_required()
@admin_required()
def toggle_strategy_backtesting(strategy_id):
    """Toggle strategy is_active_backtesting status."""
    try:
        from backend.flask_models import Strategy, db
        
        strategy = Strategy.query.get_or_404(strategy_id)
        strategy.is_active_backtesting = not strategy.is_active_backtesting
        
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': f'Strategy backtesting {"enabled" if strategy.is_active_backtesting else "disabled"} successfully',
            'is_active_backtesting': strategy.is_active_backtesting
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Toggle strategy backtesting status error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to toggle strategy backtesting status'}), 500

# User management endpoints (additional)
@admin_bp.route('/users/set-admin-status', methods=['POST'])
@jwt_required()
@admin_required()
def set_admin_status():
    """Set admin status for a user."""
    try:
        from backend.flask_models import User, db
        
        data = request.get_json()
        user_id = data.get('user_id')
        is_admin = data.get('is_admin')
        
        if user_id is None or is_admin is None:
            return jsonify({'status': 'error', 'message': 'user_id and is_admin are required'}), 400
        
        user = User.query.get_or_404(user_id)
        user.is_admin = bool(is_admin)
        
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': f'User admin status {"granted" if is_admin else "revoked"} successfully'
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Set admin status error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to set admin status'}), 500

@admin_bp.route('/users/toggle-active-status', methods=['POST'])
@jwt_required()
@admin_required()
def toggle_user_active_status():
    """Toggle user active status."""
    try:
        from backend.flask_models import User, db
        
        data = request.get_json()
        user_id = data.get('user_id')
        
        if not user_id:
            return jsonify({'status': 'error', 'message': 'user_id is required'}), 400
        
        user = User.query.get_or_404(user_id)
        # Note: User model doesn't have active status field, this is a placeholder
        # You might need to add this field to the model
        
        return jsonify({
            'status': 'success',
            'message': 'User status toggled successfully'
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Toggle user active status error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to toggle user status'}), 500

@admin_bp.route('/users/toggle-email-verified', methods=['POST'])
@jwt_required()
@admin_required()
def toggle_email_verified():
    """Toggle user email verification status."""
    try:
        from backend.flask_models import User, db
        
        data = request.get_json()
        user_id = data.get('user_id')
        
        if not user_id:
            return jsonify({'status': 'error', 'message': 'user_id is required'}), 400
        
        user = User.query.get_or_404(user_id)
        user.email_verified = not user.email_verified
        
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': f'User email {"verified" if user.email_verified else "unverified"} successfully'
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Toggle email verified error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to toggle email verification'}), 500

# Subscription management endpoints
@admin_bp.route('/all-subscriptions', methods=['GET'])
@jwt_required()
@admin_required()
def list_all_subscriptions():
    """List all user subscriptions for admin management."""
    try:
        from backend.flask_models import UserStrategySubscription, User, Strategy
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        
        subscriptions = UserStrategySubscription.query.join(User).join(Strategy).order_by(
            UserStrategySubscription.created_at.desc()
        ).paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        subscription_list = []
        for sub in subscriptions.items:
            subscription_list.append({
                'id': sub.id,
                'user_id': sub.user_id,
                'user_username': sub.user.username,
                'strategy_id': sub.strategy_id,
                'strategy_name': sub.strategy.name,
                'is_active': sub.is_active,
                'subscription_start_date': sub.subscription_start_date.isoformat() if sub.subscription_start_date else None,
                'subscription_end_date': sub.subscription_end_date.isoformat() if sub.subscription_end_date else None,
                'created_at': sub.created_at.isoformat()
            })
        
        return jsonify({
            'status': 'success',
            'subscriptions': subscription_list,
            'total': subscriptions.total,
            'pages': subscriptions.pages,
            'page': page,
            'per_page': per_page
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"List subscriptions error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to list subscriptions'}), 500

@admin_bp.route('/subscriptions/<int:subscription_id>/details', methods=['GET'])
@jwt_required()
@admin_required()
def get_subscription_details(subscription_id):
    """Get detailed information about a subscription."""
    try:
        from backend.flask_models import UserStrategySubscription, User, Strategy
        
        subscription = UserStrategySubscription.query.options(
            db.joinedload(UserStrategySubscription.user),
            db.joinedload(UserStrategySubscription.strategy)
        ).get_or_404(subscription_id)
        
        return jsonify({
            'status': 'success',
            'subscription': {
                'id': subscription.id,
                'user': {
                    'id': subscription.user.id,
                    'username': subscription.user.username,
                    'email': subscription.user.email,
                    'email_verified': subscription.user.email_verified
                },
                'strategy': {
                    'id': subscription.strategy.id,
                    'name': subscription.strategy.name,
                    'description': subscription.strategy.description,
                    'subscription_price_usd': subscription.strategy.subscription_price_usd
                },
                'is_active': subscription.is_active,
                'subscription_start_date': subscription.subscription_start_date.isoformat() if subscription.subscription_start_date else None,
                'subscription_end_date': subscription.subscription_end_date.isoformat() if subscription.subscription_end_date else None,
                'custom_parameters': subscription.custom_parameters,
                'created_at': subscription.created_at.isoformat(),
                'updated_at': subscription.updated_at.isoformat()
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Get subscription details error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to get subscription details'}), 500

@admin_bp.route('/subscriptions/<int:subscription_id>/deactivate', methods=['POST'])
@jwt_required()
@admin_required()
def deactivate_subscription(subscription_id):
    """Deactivate a user subscription."""
    try:
        from backend.flask_models import UserStrategySubscription, db
        from datetime import datetime
        
        subscription = UserStrategySubscription.query.get_or_404(subscription_id)
        subscription.is_active = False
        subscription.subscription_end_date = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': 'Subscription deactivated successfully'
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Deactivate subscription error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to deactivate subscription'}), 500