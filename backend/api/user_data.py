from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from backend.flask_models import db, User, UserProfile, UserStrategySubscription, PaymentTransaction, Strategy
from sqlalchemy import func, case, and_
from datetime import datetime, timedelta

user_data_bp = Blueprint('user_data', __name__)

@user_data_bp.route('/users/<int:user_id>/performance-summary', methods=['GET'])
@jwt_required()
def get_performance_summary(user_id):
    current_user_id = get_jwt_identity()
    if current_user_id != user_id:
        return jsonify({'status': 'error', 'message': 'Unauthorized access'}), 403

    try:
        # Placeholder for actual performance summary logic
        # This would typically involve querying historical trade data, PnL, etc.
        # For now, return dummy data or simple aggregates.
        
        # Example: Count active strategies
        active_strategies_count = UserStrategySubscription.query.filter(
            UserStrategySubscription.user_id == user_id,
            UserStrategySubscription.is_active == True,
            UserStrategySubscription.subscription_end_date > datetime.utcnow()
        ).count()

        # Dummy PnL for demonstration
        overall_pnl_30d = 1234.56 # Replace with actual calculation

        return jsonify({
            'status': 'success',
            'overall_pnl_30d': overall_pnl_30d,
            'active_bots_count': active_strategies_count,
            'summary': { # For compatibility with frontend expecting summary object
                'totalUsers': 0, # Not relevant here
                'activeSubscriptions': active_strategies_count,
                'totalStrategies': 0, # Not relevant here
                'totalRevenueLast30d': 0 # Not relevant here
            },
            'recentActivities': [] # Placeholder
        }), 200
    except Exception as e:
        current_app.logger.error(f"Error fetching performance summary for user {user_id}: {e}")
        return jsonify({'status': 'error', 'message': 'Failed to fetch performance summary'}), 500

@user_data_bp.route('/users/<int:user_id>/strategy_subscriptions', methods=['GET'])
@jwt_required()
def get_user_strategy_subscriptions(user_id):
    current_user_id = get_jwt_identity()
    if current_user_id != user_id:
        return jsonify({'status': 'error', 'message': 'Unauthorized access'}), 403

    try:
        subscriptions = UserStrategySubscription.query.filter_by(user_id=user_id).all()
        subs_list = []
        for sub in subscriptions:
            # Calculate time remaining
            time_remaining_seconds = 0
            if sub.is_active and sub.subscription_end_date:
                time_diff = sub.subscription_end_date - datetime.utcnow()
                if time_diff.total_seconds() > 0:
                    time_remaining_seconds = int(time_diff.total_seconds())

            subs_list.append({
                'id': sub.id,
                'strategy_id': sub.strategy_id,
                'strategy_name': sub.strategy.name if sub.strategy else 'Unknown Strategy',
                'api_key_id': sub.api_key_id,
                'is_active': sub.is_active,
                'status_message': sub.status_message,
                'subscription_start_date': sub.subscription_start_date.isoformat() if sub.subscription_start_date else None,
                'subscription_end_date': sub.subscription_end_date.isoformat() if sub.subscription_end_date else None,
                'time_remaining_seconds': time_remaining_seconds
            })
        return jsonify({'status': 'success', 'subscriptions': subs_list}), 200
    except Exception as e:
        current_app.logger.error(f"Error fetching strategy subscriptions for user {user_id}: {e}")
        return jsonify({'status': 'error', 'message': 'Failed to fetch strategy subscriptions'}), 500

@user_data_bp.route('/users/<int:user_id>/referral-stats', methods=['GET'])
@jwt_required()
def get_user_referral_stats(user_id):
    current_user_id = get_jwt_identity()
    if current_user_id != user_id:
        return jsonify({'status': 'error', 'message': 'Unauthorized access'}), 403

    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404

        # Count total referrals
        total_referrals = User.query.filter_by(referred_by_user_id=user_id).count()

        # Count active referrals (e.g., those who have active subscriptions)
        active_referrals = User.query.join(UserStrategySubscription, User.id == UserStrategySubscription.user_id).filter(
            User.referred_by_user_id == user_id,
            UserStrategySubscription.is_active == True,
            UserStrategySubscription.subscription_end_date > datetime.utcnow()
        ).distinct(User.id).count()

        # Placeholder for commission calculations
        pending_commission_payout = 0.00
        total_commission_earned = 0.00 # Replace with actual calculations from PaymentTransaction or ReferralTracking

        return jsonify({
            'status': 'success',
            'referral_code': user.referral_code,
            'total_referrals': total_referrals,
            'active_referrals': active_referrals,
            'pending_commission_payout': pending_commission_payout,
            'total_commission_earned': total_commission_earned
        }), 200
    except Exception as e:
        current_app.logger.error(f"Error fetching referral stats for user {user_id}: {e}")
        return jsonify({'status': 'error', 'message': 'Failed to fetch referral statistics'}), 500

@user_data_bp.route('/users/<int:user_id>/platform_subscription', methods=['GET'])
@jwt_required()
def get_user_platform_subscription(user_id):
    current_user_id = get_jwt_identity()
    if current_user_id != user_id:
        return jsonify({'status': 'error', 'message': 'Unauthorized access'}), 403

    try:
        # This assumes a 'platform_subscription' concept is integrated into User model or a separate table.
        # For simplicity, we'll return a dummy active subscription or 'Free Tier'.
        user = User.query.get(user_id)
        if not user:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404

        # Placeholder: Assume a user might have a `platform_plan` and `platform_subscription_end_date`
        # in their UserProfile or a dedicated PlatformSubscription model.
        # For now, we'll simulate a basic plan.
        
        # Check if user is admin as a proxy for a "premium" platform subscription
        if user.is_admin:
            subscription_data = {
                'plan_name': 'Admin Premium',
                'is_active': True,
                'expires_at': (datetime.utcnow() + timedelta(days=365)).isoformat(), # Example expiry
                'plan_id': 'admin_premium'
            }
        else:
            subscription_data = {
                'plan_name': 'Free Tier',
                'is_active': True, # Free tier is always active
                'expires_at': None,
                'plan_id': 'free_tier'
            }

        # NOTE: For a real platform, this would query a PlatformSubscription model
        # linked to the user, with details like plan_name, start_date, end_date, etc.

        return jsonify({
            'status': 'success',
            'subscription': subscription_data
        }), 200
    except Exception as e:
        current_app.logger.error(f"Error fetching platform subscription for user {user_id}: {e}")
        return jsonify({'status': 'error', 'message': 'Failed to fetch platform subscription'}), 500

@user_data_bp.route('/users/<int:user_id>/backtest-limits', methods=['GET'])
@jwt_required()
def get_user_backtest_limits(user_id):
    current_user_id = get_jwt_identity()
    if current_user_id != user_id:
        return jsonify({'status': 'error', 'message': 'Unauthorized access'}), 403

    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404

        # Import DEFAULT_DAILY_BACKTEST_LIMIT from backtesting API
        from backend.api.backtesting import DEFAULT_DAILY_BACKTEST_LIMIT

        return jsonify({
            'status': 'success',
            'daily_backtest_calls': user.daily_backtest_calls,
            'daily_backtest_limit': DEFAULT_DAILY_BACKTEST_LIMIT,
            'last_backtest_reset': user.last_backtest_reset.isoformat()
        }), 200
    except Exception as e:
        current_app.logger.error(f"Error fetching backtest limits for user {user_id}: {e}")
        return jsonify({'status': 'error', 'message': 'Failed to fetch backtest limits'}), 500

@user_data_bp.route('/dashboard', methods=['GET'])
@jwt_required()
def get_user_dashboard():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user:
        return jsonify({'status': 'error', 'message': 'User not found'}), 404

    active_subscriptions = UserStrategySubscription.query.filter_by(user_id=user_id, is_active=True).count()
    connected_exchanges = 0 # Placeholder

    return jsonify({
        'status': 'success',
        'dashboard': {
            'username': user.username,
            'email': user.email,
            'joined_date': user.created_at.isoformat(),
            'account_status': 'Verified' if user.email_verified else 'Unverified',
            'subscription_summary': f'{active_subscriptions} Active',
            'connected_exchanges': connected_exchanges,
            'two_factor_status': 'Disabled', # Placeholder
            'last_login': '2024-01-01T12:00:00Z', # Placeholder
        }
    }), 200

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
import os
import ccxt

def get_encryption_key(user_password, salt):
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(user_password.encode()))
    return key

def encrypt_data(data, user_password, salt):
    key = get_encryption_key(user_password, salt)
    f = Fernet(key)
    return f.encrypt(data.encode()).decode()

def decrypt_data(encrypted_data, user_password, salt):
    key = get_encryption_key(user_password, salt)
    f = Fernet(key)
    return f.decrypt(encrypted_data.encode()).decode()

@user_data_bp.route('/exchanges', methods=['GET', 'POST'])
@jwt_required()
def manage_exchanges():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user:
        return jsonify({'status': 'error', 'message': 'User not found'}), 404

    if request.method == 'GET':
        # For security, require password to decrypt and view keys
        password = request.args.get('password')
        if not password or not user.check_password(password):
            return jsonify({'status': 'error', 'message': 'Invalid password'}), 401

        exchanges = UserExchangeAPIKey.query.filter_by(user_id=user_id).all()
        decrypted_exchanges = []
        for ex in exchanges:
            try:
                decrypted_exchanges.append({
                    'id': ex.id,
                    'exchange_name': ex.exchange_name,
                    'api_key': decrypt_data(ex.api_key_encrypted, password, user.salt.encode()),
                    'status': 'Connected' # Placeholder
                })
            except Exception as e:
                current_app.logger.error(f"Failed to decrypt API key for user {user_id}: {e}")
                # Skip adding problematic keys

        return jsonify({
            'status': 'success',
            'exchanges': decrypted_exchanges
        })

    if request.method == 'POST':
        data = request.get_json()
        exchange_name = data.get('exchangeName')
        api_key = data.get('apiKey')
        secret_key = data.get('secretKey')
        password = data.get('password')

        if not all([exchange_name, api_key, secret_key, password]):
            return jsonify({'status': 'error', 'message': 'Missing required fields'}), 400

        if not user.check_password(password):
            return jsonify({'status': 'error', 'message': 'Invalid password'}), 401

        # Test connection
        try:
            exchange_class = getattr(ccxt, exchange_name)
            exchange = exchange_class({
                'apiKey': api_key,
                'secret': secret_key,
            })
            exchange.fetch_balance()
        except Exception as e:
            return jsonify({'status': 'error', 'message': f"Connection test failed: {str(e)}"}), 400

        # Encrypt and save
        new_key = UserExchangeAPIKey(
            user_id=user_id,
            exchange_name=exchange_name,
            api_key_encrypted=encrypt_data(api_key, password, user.salt.encode()),
            api_secret_encrypted=encrypt_data(secret_key, password, user.salt.encode())
        )
        db.session.add(new_key)
        db.session.commit()

        return jsonify({'status': 'success', 'message': 'Exchange connected successfully'})