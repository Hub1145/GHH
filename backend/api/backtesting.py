"""
Professional Backtesting API for AlgoBridge Trading Platform
Provides comprehensive backtesting with TradingView-style analysis.
"""

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timedelta
import logging
from backend.strategy_manager import strategy_manager
from backend.backtest_engine import backtest_engine
from backend.flask_models import db, User, Strategy
 
 # Create blueprint
backtesting_bp = Blueprint('backtesting', __name__)
logger = logging.getLogger(__name__)
DEFAULT_DAILY_BACKTEST_LIMIT = 20 # A reasonable default for free users on 8GB RAM

def check_and_update_backtest_limit(user_id):
   """Checks and updates the user's daily backtest call limit."""
   user = User.query.get(user_id)
   if not user:
       raise ValueError("User not found.")

   today = datetime.utcnow().date()
   # If last reset was not today, reset count
   if user.last_backtest_reset.date() != today:
       user.daily_backtest_calls = 0
       user.last_backtest_reset = datetime.utcnow()

   # Check if user has exceeded their daily limit
   if user.daily_backtest_calls >= DEFAULT_DAILY_BACKTEST_LIMIT: # Use config for limit later
       raise ValueError(f"Daily backtest limit ({DEFAULT_DAILY_BACKTEST_LIMIT}) exceeded. Please try again tomorrow.")

   # Increment count and commit
   user.daily_backtest_calls += 1
   db.session.commit()
 

@backtesting_bp.route('/strategies', methods=['GET'])
@jwt_required()
def get_strategies():
    """Get all available strategies and their parameters, filtered by active for backtesting."""
    try:
        # Fetch strategies that are active for backtesting
        active_strategies_for_backtesting = Strategy.query.filter_by(is_active_backtesting=True).all()
        
        strategies_data = []
        for strat_obj in active_strategies_for_backtesting:
            # Load strategy info to get parameters definition
            strategy_info = strategy_manager.get_strategy_info(strat_obj.id)
            if strategy_info:
                strategies_data.append({
                    'id': strat_obj.id,
                    'name': strat_obj.name,
                    'description': strat_obj.description,
                    'parameters_definition': strategy_info.get('parameters_definition', {}),
                    'is_active': strat_obj.is_active, # General active status
                    'is_active_backtesting': strat_obj.is_active_backtesting, # Specific backtesting active status
                    'subscription_price_usd': strat_obj.subscription_price_usd
                })
        
        return jsonify({
            'status': 'success',
            'strategies': strategies_data
        }), 200
    except Exception as e:
        logger.error(f"Get strategies error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to get strategies'}), 500

@backtesting_bp.route('/run', methods=['POST'])
@jwt_required()
def run_backtest():
    """Run a comprehensive backtest with professional analysis."""
    user_id = get_jwt_identity()
    
    try:
        # Apply backtest rate limiting
        check_and_update_backtest_limit(user_id)

        data = request.get_json()
        
        # Validate required fields
        required_fields = ['strategy_id', 'symbol', 'exchange', 'timeframe',
                           'start_date', 'end_date', 'initial_capital']
        for field in required_fields:
            if field not in data:
                return jsonify({'status': 'error', 'message': f'Missing required field: {field}'}), 400
        
        # Parse and validate parameters
        strategy_id = data['strategy_id']
        symbol = data['symbol']
        exchange = data['exchange']
        timeframe = data['timeframe']
        initial_capital = float(data['initial_capital'])
        
        # Parse dates
        try:
            start_date = datetime.fromisoformat(data['start_date'].replace('Z', '+00:00'))
            end_date = datetime.fromisoformat(data['end_date'].replace('Z', '+00:00'))
        except ValueError:
            return jsonify({'status': 'error', 'message': 'Invalid date format'}), 400
        
        # Validate date range
        if start_date >= end_date:
            return jsonify({'status': 'error', 'message': 'Start date must be before end date'}), 400
        
        # Enforce max_backtest_days from config for performance
        max_backtest_days = current_app.config.get('MAX_BACKTEST_DAYS', 365)
        if (end_date - start_date).days > max_backtest_days:
            return jsonify({'status': 'error', 'message': f'Backtest duration exceeds maximum allowed {max_backtest_days} days.'}), 400

        if end_date > datetime.utcnow(): # Use utcnow for consistency
            end_date = datetime.utcnow()
        
        # Get strategy parameters
        strategy_parameters = data.get('parameters', {})
        
        # Validate strategy exists and is active for backtesting
        strategy_db_obj = Strategy.query.get(strategy_id)
        if not strategy_db_obj or not strategy_db_obj.is_active_backtesting:
            return jsonify({'status': 'error', 'message': 'Strategy not found or not active for backtesting'}), 400

        # Run the backtest
        logger.info(f"Starting backtest for user {user_id}: {strategy_id} on {symbol}")
        
        results = backtest_engine.run_backtest(
            strategy_id=strategy_id,
            symbol=symbol,
            exchange=exchange,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            initial_capital=initial_capital,
            strategy_parameters=strategy_parameters
        )
        
        # Add metadata
        results['metadata'] = {
            'user_id': user_id,
            'strategy_id': strategy_id,
            'symbol': symbol,
            'exchange': exchange,
            'timeframe': timeframe,
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
            'initial_capital': initial_capital,
            'parameters': strategy_parameters,
            'timestamp': datetime.utcnow().isoformat() # Use utcnow for consistency
        }
        
        logger.info(f"Backtest completed for user {user_id}: Total PnL: {results.get('pnl', 0)}")
        
        return jsonify({
            'status': 'success',
            'results': results
        }), 200
        
    except ValueError as e:
        logger.error(f"Validation error in backtest: {str(e)}")
        # If the error is from check_and_update_backtest_limit, return 429
        if "Daily backtest limit" in str(e):
            return jsonify({'status': 'error', 'message': str(e)}), 429
        return jsonify({'status': 'error', 'message': str(e)}), 400
    except Exception as e:
        logger.error(f"Run backtest error: {str(e)}", exc_info=True) # Log full traceback
        return jsonify({'status': 'error', 'message': 'Failed to run backtest'}), 500

@backtesting_bp.route('/validate-parameters', methods=['POST'])
@jwt_required()
def validate_parameters():
    """Validate strategy parameters."""
    try:
        data = request.get_json()
        strategy_id = data.get('strategy_id')
        parameters = data.get('parameters', {})
        
        if not strategy_id:
            return jsonify({'status': 'error', 'message': 'Missing strategy_id'}), 400
        
        # Validate strategy exists and is active for backtesting
        strategy_db_obj = Strategy.query.get(strategy_id)
        if not strategy_db_obj or not strategy_db_obj.is_active_backtesting:
            return jsonify({'status': 'error', 'message': 'Strategy not found or not active for backtesting'}), 400

        try:
            validated_params = strategy_manager.validate_strategy_parameters(strategy_id, parameters)
            return jsonify({
                'status': 'success',
                'validated_parameters': validated_params
            }), 200
        except ValueError as e:
            return jsonify({'status': 'error', 'message': str(e)}), 400
            
    except Exception as e:
        logger.error(f"Parameter validation error: {str(e)}", exc_info=True) # Log full traceback
        return jsonify({'status': 'error', 'message': 'Failed to validate parameters'}), 500

@backtesting_bp.route('/market-data', methods=['GET'])
@jwt_required()
def get_market_data():
    """Get available market data sources and symbols."""
    try:
        # Common crypto pairs for different exchanges
        market_data = {
            'exchanges': {
                'binance': {
                    'name': 'Binance',
                    'symbols': ['BTC/USDT', 'ETH/USDT', 'ADA/USDT', 'DOT/USDT', 'LINK/USDT', 'UNI/USDT'],
                    'timeframes': ['1m', '5m', '15m', '30m', '1h', '4h', '1d']
                },
                'kraken': {
                    'name': 'Kraken',
                    'symbols': ['BTC/USD', 'ETH/USD', 'ADA/USD', 'DOT/USD', 'LINK/USD'],
                    'timeframes': ['1m', '5m', '15m', '30m', '1h', '4h', '1d']
                },
                'coinbasepro': {
                    'name': 'Coinbase Pro',
                    'symbols': ['BTC/USD', 'ETH/USD', 'ADA/USD', 'DOT/USD', 'LINK/USD'],
                    'timeframes': ['1m', '5m', '15m', '1h', '6h', '1d']
                },
                'yahoo': {
                    'name': 'Yahoo Finance',
                    'symbols': ['BTC-USD', 'ETH-USD', 'AAPL', 'TSLA', 'GOOGL', 'MSFT', 'AMZN'],
                    'timeframes': ['1m', '5m', '15m', '30m', '1h', '1d', '1w', '1mo']
                }
            },
            'default_timeframes': ['5m', '15m', '30m', '1h', '4h', '1d'],
            'max_history_days': 365
        }
        
        return jsonify({
            'status': 'success',
            'market_data': market_data
        }), 200
        
    except Exception as e:
        logger.error(f"Get market data error: {str(e)}", exc_info=True) # Log full traceback
        return jsonify({'status': 'error', 'message': 'Failed to get market data'}), 500

@backtesting_bp.route('/results', methods=['GET'])
@jwt_required()
def backtest_results():
    """Get backtest results history."""
    try:
        user_id = get_jwt_identity()
        
        # For now, return empty results since we don't have persistent storage yet
        # In production, this would query the database for historical backtests
        return jsonify({
            'status': 'success',
            'results': [],
            'message': 'Historical backtest results will be available once database models are implemented'
        }), 200
        
    except Exception as e:
        logger.error(f"Backtest results error: {str(e)}", exc_info=True) # Log full traceback
        return jsonify({'status': 'error', 'message': 'Failed to get backtest results'}), 500