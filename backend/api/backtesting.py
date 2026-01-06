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
from backend.flask_models import db, User, Strategy, BacktestResult
from backend.flask_celery import celery

# Create blueprint
backtesting_bp = Blueprint('backtesting', __name__)
logger = logging.getLogger(__name__)
DEFAULT_DAILY_BACKTEST_LIMIT = 20 # A reasonable default for free users on 8GB RAM

def _calculate_metrics_for_period(trades, period_days):
    """Helper to calculate metrics for a specific period."""
    if not trades:
        return {}

    cutoff_date = datetime.utcnow() - timedelta(days=period_days)
    period_trades = [t for t in trades if datetime.fromisoformat(t['timestamp']) >= cutoff_date]

    if not period_trades:
        return {
            'total_trades': 0,
            'win_rate': 0,
            'profit_factor': 0,
            'net_profit': 0
        }

    winning_trades = [t for t in period_trades if t.get('pnl_realized', 0) > 0]
    gross_profit = sum(t['pnl_realized'] for t in winning_trades)
    gross_loss = abs(sum(t['pnl_realized'] for t in period_trades if t.get('pnl_realized', 0) < 0))

    return {
        'total_trades': len(period_trades),
        'win_rate': (len(winning_trades) / len(period_trades) * 100) if period_trades else 0,
        'profit_factor': (gross_profit / gross_loss) if gross_loss > 0 else 0,
        'net_profit': sum(t.get('pnl_realized', 0) for t in period_trades)
    }

@celery.task(bind=True)
def run_backtest_task(self, user_id, backtest_params):
    """Celery task to run a backtest in the background."""
    try:
        results = backtest_engine.run_backtest(**backtest_params)

        new_backtest = BacktestResult(
            user_id=user_id,
            strategy_id=backtest_params['strategy_id'],
            exchange=backtest_params['exchange'],
            pair=backtest_params['symbol'],
            timeframe=backtest_params['timeframe'],
            start_date=backtest_params['start_date'],
            end_date=backtest_params['end_date'],
            parameters=backtest_params['strategy_parameters'],
            trades=results['trades'],
            daily_balances=results['daily_balances'],
            metrics=results['metrics'],
            metrics_1m=_calculate_metrics_for_period(results['trades'], 30),
            metrics_3m=_calculate_metrics_for_period(results['trades'], 90),
            metrics_6m=_calculate_metrics_for_period(results['trades'], 180),
            chart_data=results['chart_data'],
            status='completed',
            cache_expires_at=datetime.utcnow() + timedelta(days=1)
        )
        db.session.add(new_backtest)
        db.session.commit()

        return {
            'metrics': new_backtest.metrics,
            'metrics_1m': new_backtest.metrics_1m,
            'metrics_3m': new_backtest.metrics_3m,
            'metrics_6m': new_backtest.metrics_6m,
            'trades': new_backtest.trades,
            'chart_data': new_backtest.chart_data
        }
    except Exception as e:
        logger.error(f"Backtest task failed: {e}", exc_info=True)
        self.update_state(state='FAILURE', meta={'exc_type': type(e).__name__, 'exc_message': str(e)})
        raise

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

@backtesting_bp.route('/run', methods=['POST'])
@jwt_required()
def run_backtest():
    """Run a backtest, using cached results if available or queuing if not."""
    user_id = get_jwt_identity()
    
    try:
        check_and_update_backtest_limit(user_id)
        data = request.get_json()
        
        required_fields = ['strategy_id', 'symbol', 'exchange', 'timeframe',
                           'start_date', 'end_date', 'initial_capital']
        for field in required_fields:
            if field not in data:
                return jsonify({'status': 'error', 'message': f'Missing required field: {field}'}), 400

        strategy_id = data['strategy_id']
        symbol = data['symbol']
        exchange = data['exchange']
        timeframe = data['timeframe']
        initial_capital = float(data['initial_capital'])
        start_date = datetime.fromisoformat(data['start_date'].replace('Z', '+00:00'))
        end_date = datetime.fromisoformat(data['end_date'].replace('Z', '+00:00'))
        strategy_parameters = data.get('parameters', {})

        if start_date >= end_date:
            return jsonify({'status': 'error', 'message': 'Start date must be before end date'}), 400
        
        max_backtest_days = current_app.config.get('MAX_BACKTEST_DAYS', 365)
        if (end_date - start_date).days > max_backtest_days:
            return jsonify({'status': 'error', 'message': f'Backtest duration exceeds maximum allowed {max_backtest_days} days.'}), 400

        if end_date > datetime.utcnow():
            end_date = datetime.utcnow()

        strategy_db_obj = Strategy.query.get(strategy_id)
        if not strategy_db_obj or not strategy_db_obj.is_active_backtesting:
            return jsonify({'status': 'error', 'message': 'Strategy not found or not active for backtesting'}), 400

        cached_result = BacktestResult.query.filter_by(
            user_id=user_id,
            strategy_id=strategy_id,
            exchange=exchange,
            pair=symbol,
            timeframe=timeframe,
            parameters=strategy_parameters
        ).order_by(BacktestResult.created_at.desc()).first()
        
        if cached_result and cached_result.cache_expires_at > datetime.utcnow():
            return jsonify({'status': 'success', 'results': 'cached', 'data': {
                'metrics': cached_result.metrics,
                'metrics_1m': cached_result.metrics_1m,
                'metrics_3m': cached_result.metrics_3m,
                'metrics_6m': cached_result.metrics_6m,
                'trades': cached_result.trades,
                'chart_data': cached_result.chart_data
            }})

        backtest_params = {
            'strategy_id': strategy_id,
            'symbol': symbol,
            'exchange': exchange,
            'timeframe': timeframe,
            'start_date': start_date,
            'end_date': end_date,
            'initial_capital': initial_capital,
            'strategy_parameters': strategy_parameters
        }
        
        task = run_backtest_task.delay(user_id=user_id, backtest_params=backtest_params)
        
        return jsonify({'status': 'success', 'results': 'new', 'task_id': task.id}), 202

    except ValueError as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400
    except Exception as e:
        logger.error(f"Run backtest error: {str(e)}", exc_info=True)
        return jsonify({'status': 'error', 'message': 'Failed to run backtest'}), 500

@backtesting_bp.route('/status/<task_id>', methods=['GET'])
@jwt_required()
def get_backtest_status(task_id):
    """Get the status of a backtest task."""
    task = run_backtest_task.AsyncResult(task_id)

    if task.state == 'PENDING':
        response = {
            'status': 'pending',
            'message': 'Task is waiting to be executed.'
        }
    elif task.state == 'STARTED':
        response = {
            'status': 'pending',
            'message': 'Task is currently being executed.'
        }
    elif task.state == 'SUCCESS':
        response = {
            'status': 'completed',
            'data': task.info
        }
    else: # FAILURE or other states
        response = {
            'status': 'failed',
            'message': str(task.info)
        }
    return jsonify(response)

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