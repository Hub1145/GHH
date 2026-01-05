"""
Strategies API routes for Flask application.
"""

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import Schema, fields, ValidationError

# Create blueprint
strategies_bp = Blueprint('strategies', __name__)

@strategies_bp.route('/public', methods=['GET'])
def list_public_strategies():
    """List available strategies for public viewing (no authentication required)."""
    try:
        import os
        import importlib.util
        
        strategies_dir = 'strategies'
        strategy_files = []
        
        # Get all strategy files from the strategies directory
        if os.path.exists(strategies_dir):
            for filename in os.listdir(strategies_dir):
                if filename.endswith('_strategy.py'):
                    strategy_name = filename.replace('_strategy.py', '').replace('_', ' ').title()
                    strategy_files.append({
                        'id': filename.replace('.py', ''),
                        'name': strategy_name,
                        'description': f'{strategy_name} trading strategy for automated trading',
                        'file': filename,
                        'subscription_price_usd': 29.99
                    })
        
        # Add some sample strategies if none found in database
        if not strategy_files:
            strategy_files = [
                {
                    'id': 'ema_crossover',
                    'name': 'EMA Crossover Strategy',
                    'description': 'Uses exponential moving averages to identify trend changes',
                    'subscription_price_usd': 29.99
                },
                {
                    'id': 'dca_strategy',
                    'name': 'Dollar Cost Averaging',
                    'description': 'Systematic investment strategy for long-term growth',
                    'subscription_price_usd': 19.99
                },
                {
                    'id': 'rsi_divergence',
                    'name': 'RSI Divergence Strategy',
                    'description': 'Identifies overbought and oversold conditions using RSI',
                    'subscription_price_usd': 39.99
                }
            ]
        
        return jsonify({
            'status': 'success',
            'strategies': strategy_files
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Public strategies error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to load strategies'}), 500

@strategies_bp.route('/', methods=['GET'])
@jwt_required()
def list_strategies():
    """List available strategies."""
    try:
        from backend.flask_models import Strategy
        
        strategies = Strategy.query.filter_by(is_active=True).all()
        strategy_list = []
        
        for strategy in strategies:
            strategy_list.append({
                'id': strategy.id,
                'name': strategy.name,
                'description': strategy.description,
                'subscription_price_usd': strategy.subscription_price_usd,
                'created_at': strategy.created_at.isoformat()
            })
        
        return jsonify({
            'status': 'success',
            'strategies': strategy_list
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"List strategies error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to list strategies'}), 500

@strategies_bp.route('/my-subscriptions', methods=['GET'])
@jwt_required()
def my_subscriptions():
    """Get user's strategy subscriptions."""
    try:
        user_id = get_jwt_identity()
        from backend.flask_models import UserStrategySubscription, Strategy
        
        subscriptions = UserStrategySubscription.query.filter_by(
            user_id=user_id,
            is_active=True
        ).join(Strategy).all()
        
        subscription_list = []
        for sub in subscriptions:
            subscription_list.append({
                'id': sub.id,
                'strategy_name': sub.strategy.name,
                'strategy_description': sub.strategy.description,
                'subscription_start_date': sub.subscription_start_date.isoformat(),
                'subscription_end_date': sub.subscription_end_date.isoformat() if sub.subscription_end_date else None,
                'custom_parameters': sub.custom_parameters
            })
        
        return jsonify({
            'status': 'success',
            'subscriptions': subscription_list
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"My subscriptions error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to get subscriptions'}), 500