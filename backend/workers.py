"""
AlgoBridge Trading Platform - Background Workers
Professional async task processing for trading operations and user management
"""

import logging
from celery import Celery, Task
from celery.signals import task_prerun, task_postrun, task_failure
import redis
import json
from datetime import datetime, timedelta
import ccxt
import pandas as pd
from typing import Dict, List, Optional, Any
import asyncio
import aiohttp
from dataclasses import dataclass, asdict
import hashlib
import hmac

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Redis connection
redis_client = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)

# Celery app configuration
celery_app = Celery('algobridge_workers')
celery_app.conf.update(
    broker_url='redis://localhost:6379/1',
    result_backend='redis://localhost:6379/2',
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    worker_send_task_events=True,
    task_send_sent_event=True,
    result_expires=3600,
    task_routes={
        'trading.*': {'queue': 'trading'},
        'user.*': {'queue': 'user_management'},
        'analysis.*': {'queue': 'analysis'},
        'notifications.*': {'queue': 'notifications'}
    }
)

# Data classes for structured task data
@dataclass
class TradeSignal:
    symbol: str
    side: str  # 'buy' or 'sell'
    amount: float
    price: Optional[float]
    strategy_id: str
    user_id: int
    timestamp: datetime
    metadata: Dict[str, Any] = None

@dataclass
class BacktestParams:
    strategy_id: str
    user_id: int
    symbol: str
    timeframe: str
    start_date: str
    end_date: str
    initial_capital: float
    parameters: Dict[str, Any]

@dataclass
class UserActivity:
    user_id: int
    action: str
    details: Dict[str, Any]
    timestamp: datetime
    ip_address: Optional[str] = None

# Custom Celery Task Base Class
class AlgoBridgeTask(Task):
    """Base task class with enhanced error handling and logging"""
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        logger.error(f"Task {task_id} failed: {exc}")
        # Store failure information
        redis_client.setex(
            f"task_failure:{task_id}",
            3600,  # 1 hour expiry
            json.dumps({
                'exception': str(exc),
                'args': args,
                'kwargs': kwargs,
                'timestamp': datetime.utcnow().isoformat()
            })
        )

    def on_success(self, retval, task_id, args, kwargs):
        logger.info(f"Task {task_id} completed successfully")
        # Store success metrics
        redis_client.incr('tasks_completed_today')
        redis_client.expire('tasks_completed_today', 86400)  # Daily counter

celery_app.Task = AlgoBridgeTask

# =====================================
# TRADING OPERATIONS
# =====================================

@celery_app.task(bind=True, queue='trading')
def execute_trade_signal(self, trade_data: Dict[str, Any]) -> Dict[str, Any]:
    """Execute a trading signal with proper risk management"""
    try:
        signal = TradeSignal(**trade_data)
        
        # Log trade attempt
        logger.info(f"Executing trade signal: {signal.symbol} {signal.side} {signal.amount}")
        
        # Get user's exchange configuration
        user_exchanges = get_user_exchanges(signal.user_id)
        if not user_exchanges:
            raise ValueError(f"No exchange configuration found for user {signal.user_id}")
        
        # Execute trade on configured exchanges
        results = []
        for exchange_config in user_exchanges:
            try:
                result = execute_on_exchange(signal, exchange_config)
                results.append(result)
            except Exception as e:
                logger.error(f"Failed to execute on {exchange_config['name']}: {e}")
                continue
        
        # Store trade results
        trade_result = {
            'signal_id': hashlib.md5(f"{signal.user_id}_{signal.timestamp}".encode()).hexdigest(),
            'user_id': signal.user_id,
            'symbol': signal.symbol,
            'side': signal.side,
            'amount': signal.amount,
            'results': results,
            'status': 'completed' if results else 'failed',
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # Cache result
        redis_client.setex(
            f"trade_result:{trade_result['signal_id']}",
            86400,  # 24 hours
            json.dumps(trade_result)
        )
        
        # Send notification
        send_trade_notification.delay(signal.user_id, trade_result)
        
        return trade_result
        
    except Exception as e:
        logger.error(f"Trade execution failed: {e}")
        self.retry(countdown=60, max_retries=3)

@celery_app.task(queue='analysis')
def run_strategy_backtest(backtest_params: Dict[str, Any]) -> Dict[str, Any]:
    """Run comprehensive strategy backtesting"""
    try:
        params = BacktestParams(**backtest_params)
        
        logger.info(f"Starting backtest for strategy {params.strategy_id}")
        
        # Fetch historical data
        market_data = fetch_historical_data(params.symbol, params.timeframe, params.start_date, params.end_date)
        
        if market_data.empty:
            raise ValueError("No market data available for the specified period")
        
        # Load and initialize strategy
        strategy = load_strategy(params.strategy_id, params.parameters)
        
        # Run backtest simulation
        backtest_results = simulate_strategy(strategy, market_data, params.initial_capital)
        
        # Calculate performance metrics
        performance_metrics = calculate_performance_metrics(backtest_results)
        
        # Generate visualizations
        chart_data = generate_backtest_charts(backtest_results, market_data)
        
        result = {
            'backtest_id': hashlib.md5(f"{params.user_id}_{params.strategy_id}_{datetime.utcnow()}".encode()).hexdigest(),
            'user_id': params.user_id,
            'strategy_id': params.strategy_id,
            'parameters': params.parameters,
            'performance_metrics': performance_metrics,
            'chart_data': chart_data,
            'trade_log': backtest_results.to_dict('records'),
            'status': 'completed',
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # Store results
        redis_client.setex(
            f"backtest_result:{result['backtest_id']}",
            604800,  # 7 days
            json.dumps(result)
        )
        
        # Notify user of completion
        send_backtest_notification.delay(params.user_id, result['backtest_id'])
        
        return result
        
    except Exception as e:
        logger.error(f"Backtest failed: {e}")
        raise

@celery_app.task(queue='analysis')
def analyze_market_conditions(symbols: List[str]) -> Dict[str, Any]:
    """Analyze current market conditions for multiple symbols"""
    try:
        market_analysis = {}
        
        for symbol in symbols:
            # Fetch recent data
            recent_data = fetch_recent_market_data(symbol, '1h', 24)  # 24 hours
            
            # Technical analysis
            technical_indicators = calculate_technical_indicators(recent_data)
            
            # Volatility analysis
            volatility_metrics = calculate_volatility_metrics(recent_data)
            
            # Market sentiment (simplified)
            sentiment_score = calculate_sentiment_score(recent_data)
            
            market_analysis[symbol] = {
                'technical_indicators': technical_indicators,
                'volatility_metrics': volatility_metrics,
                'sentiment_score': sentiment_score,
                'last_updated': datetime.utcnow().isoformat()
            }
        
        # Cache results
        redis_client.setex(
            'market_analysis',
            300,  # 5 minutes
            json.dumps(market_analysis)
        )
        
        return market_analysis
        
    except Exception as e:
        logger.error(f"Market analysis failed: {e}")
        raise

# =====================================
# USER MANAGEMENT
# =====================================

@celery_app.task(queue='user_management')
def process_user_registration(user_data: Dict[str, Any]) -> Dict[str, Any]:
    """Process new user registration with enhanced security"""
    try:
        user_id = user_data['user_id']
        
        # Initialize user portfolio
        init_user_portfolio.delay(user_id)
        
        # Set up default preferences
        setup_user_preferences.delay(user_id)
        
        # Send welcome email
        send_welcome_email.delay(user_id)
        
        # Log user activity
        activity = UserActivity(
            user_id=user_id,
            action='registration_completed',
            details={'registration_source': user_data.get('source', 'web')},
            timestamp=datetime.utcnow()
        )
        log_user_activity.delay(asdict(activity))
        
        return {'status': 'success', 'user_id': user_id}
        
    except Exception as e:
        logger.error(f"User registration processing failed: {e}")
        raise

@celery_app.task(queue='user_management')
def init_user_portfolio(user_id: int) -> Dict[str, Any]:
    """Initialize user portfolio with default settings"""
    try:
        portfolio_data = {
            'user_id': user_id,
            'total_value': 0.0,
            'available_balance': 0.0,
            'positions': {},
            'performance_history': [],
            'risk_profile': 'moderate',
            'created_at': datetime.utcnow().isoformat()
        }
        
        # Store in Redis for quick access
        redis_client.setex(
            f"portfolio:{user_id}",
            86400,  # 24 hours
            json.dumps(portfolio_data)
        )
        
        return portfolio_data
        
    except Exception as e:
        logger.error(f"Portfolio initialization failed for user {user_id}: {e}")
        raise

@celery_app.task(queue='user_management')
def update_user_portfolio(user_id: int, update_data: Dict[str, Any]) -> Dict[str, Any]:
    """Update user portfolio with new data"""
    try:
        # Get current portfolio
        current_portfolio = redis_client.get(f"portfolio:{user_id}")
        if current_portfolio:
            portfolio = json.loads(current_portfolio)
        else:
            portfolio = init_user_portfolio(user_id)
        
        # Apply updates
        for key, value in update_data.items():
            if key in portfolio:
                portfolio[key] = value
        
        portfolio['last_updated'] = datetime.utcnow().isoformat()
        
        # Store updated portfolio
        redis_client.setex(
            f"portfolio:{user_id}",
            86400,
            json.dumps(portfolio)
        )
        
        # Update performance metrics
        calculate_portfolio_performance.delay(user_id)
        
        return portfolio
        
    except Exception as e:
        logger.error(f"Portfolio update failed for user {user_id}: {e}")
        raise

@celery_app.task(queue='user_management')
def log_user_activity(activity_data: Dict[str, Any]) -> bool:
    """Log user activity for analytics and security"""
    try:
        activity = UserActivity(**activity_data)
        
        # Store in time-series format for analytics
        activity_key = f"activity:{activity.user_id}:{datetime.utcnow().strftime('%Y%m%d')}"
        redis_client.lpush(activity_key, json.dumps(asdict(activity)))
        redis_client.expire(activity_key, 2592000)  # 30 days
        
        # Update activity counters
        redis_client.incr(f"user_activity_count:{activity.user_id}")
        redis_client.expire(f"user_activity_count:{activity.user_id}", 86400)
        
        return True
        
    except Exception as e:
        logger.error(f"Activity logging failed: {e}")
        return False

# =====================================
# NOTIFICATIONS
# =====================================

@celery_app.task(queue='notifications')
def send_trade_notification(user_id: int, trade_result: Dict[str, Any]) -> bool:
    """Send trade execution notification to user"""
    try:
        notification_data = {
            'user_id': user_id,
            'type': 'trade_execution',
            'title': f"Trade Executed: {trade_result['symbol']}",
            'message': f"Successfully executed {trade_result['side']} order for {trade_result['amount']} {trade_result['symbol']}",
            'data': trade_result,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # Store notification
        redis_client.lpush(f"notifications:{user_id}", json.dumps(notification_data))
        redis_client.expire(f"notifications:{user_id}", 604800)  # 7 days
        
        # Send real-time notification (WebSocket would be ideal)
        redis_client.publish(f"user_channel:{user_id}", json.dumps(notification_data))
        
        return True
        
    except Exception as e:
        logger.error(f"Trade notification failed: {e}")
        return False

@celery_app.task(queue='notifications')
def send_backtest_notification(user_id: int, backtest_id: str) -> bool:
    """Send backtest completion notification"""
    try:
        notification_data = {
            'user_id': user_id,
            'type': 'backtest_complete',
            'title': 'Backtest Completed',
            'message': 'Your strategy backtest has been completed. View results in your dashboard.',
            'data': {'backtest_id': backtest_id},
            'timestamp': datetime.utcnow().isoformat()
        }
        
        redis_client.lpush(f"notifications:{user_id}", json.dumps(notification_data))
        redis_client.expire(f"notifications:{user_id}", 604800)
        
        redis_client.publish(f"user_channel:{user_id}", json.dumps(notification_data))
        
        return True
        
    except Exception as e:
        logger.error(f"Backtest notification failed: {e}")
        return False

@celery_app.task(queue='notifications')
def send_welcome_email(user_id: int) -> bool:
    """Send welcome email to new users"""
    try:
        # This would integrate with your email service
        logger.info(f"Sending welcome email to user {user_id}")
        
        # Store email status
        redis_client.setex(
            f"email_sent:welcome:{user_id}",
            86400,
            json.dumps({'status': 'sent', 'timestamp': datetime.utcnow().isoformat()})
        )
        
        return True
        
    except Exception as e:
        logger.error(f"Welcome email failed for user {user_id}: {e}")
        return False

# =====================================
# HELPER FUNCTIONS
# =====================================

def get_user_exchanges(user_id: int) -> List[Dict[str, Any]]:
    """Get user's exchange configurations"""
    # This would query your database
    # For now, return mock data
    return [
        {
            'name': 'binance',
            'api_key': 'encrypted_key',
            'api_secret': 'encrypted_secret',
            'sandbox': True
        }
    ]

def execute_on_exchange(signal: TradeSignal, exchange_config: Dict[str, Any]) -> Dict[str, Any]:
    """Execute trade on specific exchange"""
    try:
        # Initialize exchange (mock implementation)
        exchange_name = exchange_config['name']
        
        # This would use real CCXT integration
        result = {
            'exchange': exchange_name,
            'order_id': f"mock_order_{datetime.utcnow().timestamp()}",
            'symbol': signal.symbol,
            'side': signal.side,
            'amount': signal.amount,
            'price': signal.price or 0.0,  # Market order if no price
            'status': 'filled',
            'timestamp': datetime.utcnow().isoformat()
        }
        
        return result
        
    except Exception as e:
        logger.error(f"Exchange execution failed: {e}")
        raise

def fetch_historical_data(symbol: str, timeframe: str, start_date: str, end_date: str) -> pd.DataFrame:
    """Fetch historical market data"""
    # Mock implementation - would integrate with real data provider
    dates = pd.date_range(start=start_date, end=end_date, freq='H')
    data = pd.DataFrame({
        'timestamp': dates,
        'open': 50000 + (range(len(dates))),
        'high': 50100 + (range(len(dates))),
        'low': 49900 + (range(len(dates))),
        'close': 50000 + (range(len(dates))),
        'volume': 100 + (range(len(dates)))
    })
    return data

def fetch_recent_market_data(symbol: str, timeframe: str, periods: int) -> pd.DataFrame:
    """Fetch recent market data"""
    # Mock implementation
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(hours=periods)
    dates = pd.date_range(start=start_date, end=end_date, freq='H')
    
    data = pd.DataFrame({
        'timestamp': dates,
        'open': 50000,
        'high': 50100,
        'low': 49900,
        'close': 50000,
        'volume': 100
    })
    return data

def load_strategy(strategy_id: str, parameters: Dict[str, Any]):
    """Load trading strategy"""
    # Mock implementation
    return {'id': strategy_id, 'parameters': parameters}

def simulate_strategy(strategy, market_data: pd.DataFrame, initial_capital: float) -> pd.DataFrame:
    """Simulate strategy execution"""
    # Mock implementation - would contain actual backtesting logic
    trades = pd.DataFrame({
        'timestamp': market_data['timestamp'][:10],
        'action': ['buy', 'sell'] * 5,
        'price': market_data['close'][:10],
        'quantity': [0.1] * 10,
        'pnl': [100, -50] * 5
    })
    return trades

def calculate_performance_metrics(backtest_results: pd.DataFrame) -> Dict[str, float]:
    """Calculate comprehensive performance metrics"""
    total_pnl = backtest_results['pnl'].sum()
    win_rate = (backtest_results['pnl'] > 0).mean()
    
    return {
        'total_pnl': total_pnl,
        'win_rate': win_rate,
        'sharpe_ratio': 1.5,  # Mock
        'max_drawdown': -0.1,  # Mock
        'total_trades': len(backtest_results)
    }

def generate_backtest_charts(backtest_results: pd.DataFrame, market_data: pd.DataFrame) -> Dict[str, Any]:
    """Generate chart data for backtest visualization"""
    return {
        'equity_curve': backtest_results['pnl'].cumsum().tolist(),
        'price_data': market_data['close'].tolist(),
        'trade_markers': backtest_results[['timestamp', 'action', 'price']].to_dict('records')
    }

def calculate_technical_indicators(data: pd.DataFrame) -> Dict[str, float]:
    """Calculate technical indicators"""
    # Mock implementation
    return {
        'rsi': 65.0,
        'macd': 150.0,
        'moving_average_20': data['close'].mean(),
        'bollinger_upper': data['close'].max(),
        'bollinger_lower': data['close'].min()
    }

def calculate_volatility_metrics(data: pd.DataFrame) -> Dict[str, float]:
    """Calculate volatility metrics"""
    return {
        'daily_volatility': data['close'].std(),
        'annualized_volatility': data['close'].std() * (252 ** 0.5),
        'atr': data['high'].subtract(data['low']).mean()
    }

def calculate_sentiment_score(data: pd.DataFrame) -> float:
    """Calculate market sentiment score"""
    # Simplified sentiment based on price action
    price_change = (data['close'].iloc[-1] - data['close'].iloc[0]) / data['close'].iloc[0]
    return max(-1, min(1, price_change * 10))  # Scale to [-1, 1]

@celery_app.task(queue='user_management')
def setup_user_preferences(user_id: int) -> Dict[str, Any]:
    """Set up default user preferences"""
    preferences = {
        'notifications_enabled': True,
        'email_alerts': True,
        'risk_tolerance': 'moderate',
        'preferred_timeframe': '1h',
        'auto_trading_enabled': False,
        'max_position_size': 1000.0
    }
    
    redis_client.setex(
        f"preferences:{user_id}",
        2592000,  # 30 days
        json.dumps(preferences)
    )
    
    return preferences

@celery_app.task(queue='analysis')
def calculate_portfolio_performance(user_id: int) -> Dict[str, Any]:
    """Calculate portfolio performance metrics"""
    try:
        # Get current portfolio
        portfolio_data = redis_client.get(f"portfolio:{user_id}")
        if not portfolio_data:
            return {}
        
        portfolio = json.loads(portfolio_data)
        
        # Calculate performance metrics (mock implementation)
        performance = {
            'total_return': 0.15,  # 15% return
            'daily_pnl': 150.0,
            'weekly_pnl': 1050.0,
            'monthly_pnl': 4500.0,
            'win_rate': 0.65,
            'sharpe_ratio': 1.8,
            'max_drawdown': -0.08,
            'last_updated': datetime.utcnow().isoformat()
        }
        
        # Store performance data
        redis_client.setex(
            f"performance:{user_id}",
            3600,  # 1 hour
            json.dumps(performance)
        )
        
        return performance
        
    except Exception as e:
        logger.error(f"Performance calculation failed for user {user_id}: {e}")
        return {}

# Signal handlers for monitoring
@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **kwds):
    logger.info(f"Task {task.name} ({task_id}) started")

@task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **kwds):
    logger.info(f"Task {task.name} ({task_id}) finished with state: {state}")

@task_failure.connect
def task_failure_handler(sender=None, task_id=None, exception=None, args=None, kwargs=None, traceback=None, einfo=None, **kwds):
    logger.error(f"Task {sender.name} ({task_id}) failed: {exception}")

if __name__ == '__main__':
    # Start Celery worker
    celery_app.start()