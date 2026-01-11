"""
Flask-SQLAlchemy models for the AlgoBridge trading platform.
Converted from the original SQLAlchemy models to work with Flask-SQLAlchemy.
"""

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import secrets
import string

# Initialize SQLAlchemy instance
db = SQLAlchemy()

def init_models(app):
    """Initialize models with Flask app."""
    db.init_app(app)

class User(db.Model):
    """User model for authentication and profile management."""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    salt = db.Column(db.String(16), nullable=False)
    email_verified = db.Column(db.Boolean, default=False)
    is_admin = db.Column(db.Boolean, default=False)
    referral_code = db.Column(db.String(20), unique=True, nullable=True)
    referred_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Backtest Rate Limiting fields
    daily_backtest_calls = db.Column(db.Integer, default=0)
    last_backtest_reset = db.Column(db.DateTime, default=datetime.utcnow)

    # Email verification fields
    email_verification_token = db.Column(db.String(255), nullable=True)
    email_verification_token_expires = db.Column(db.DateTime, nullable=True)
    password_reset_token = db.Column(db.String(255), nullable=True)
    password_reset_token_expires = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    profile = relationship("UserProfile", uselist=False, back_populates="user")
    strategies = relationship("UserStrategySubscription", back_populates="user")
    exchange_keys = relationship("UserExchangeAPIKey", back_populates="user")
    payments = relationship("PaymentTransaction", back_populates="user")
    referrals = relationship("ReferralTracking", foreign_keys="ReferralTracking.referrer_user_id", back_populates="referrer")
    
    def set_password(self, password):
        """Set password hash."""
        self.salt = secrets.token_hex(8)
        self.password_hash = generate_password_hash(password + self.salt)
    
    def check_password(self, password):
        """Check password against hash."""
        return check_password_hash(self.password_hash, password + self.salt)
    
    def generate_referral_code(self):
        """Generate a unique referral code."""
        if not self.referral_code:
            while True:
                code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(8))
                if not User.query.filter_by(referral_code=code).first():
                    self.referral_code = code
                    break

class UserProfile(db.Model):
    """User profile information."""
    __tablename__ = 'user_profiles'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True)
    full_name = db.Column(db.String(100), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship
    user = relationship("User", back_populates="profile")

class Strategy(db.Model):
    """Trading strategy definitions."""
    __tablename__ = 'strategies'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=True)
    strategy_file = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    is_active_live_trading = db.Column(db.Boolean, default=True) # New field
    is_active_backtesting = db.Column(db.Boolean, default=True) # New field
    subscription_price_usd = db.Column(db.Float, nullable=False, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    subscriptions = relationship("UserStrategySubscription", back_populates="strategy")

class UserStrategySubscription(db.Model):
    """User strategy subscriptions."""
    __tablename__ = 'user_strategy_subscriptions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    strategy_id = db.Column(db.Integer, db.ForeignKey('strategies.id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    subscription_start_date = db.Column(db.DateTime, default=datetime.utcnow)
    subscription_end_date = db.Column(db.DateTime, nullable=True)
    custom_parameters = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="strategies")
    strategy = relationship("Strategy", back_populates="subscriptions")

class UserExchangeAPIKey(db.Model):
    """User exchange API keys (encrypted)."""
    __tablename__ = 'user_exchange_api_keys'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    exchange_name = db.Column(db.String(50), nullable=False)
    api_key_encrypted = db.Column(db.Text, nullable=False)
    api_secret_encrypted = db.Column(db.Text, nullable=False)
    passphrase_encrypted = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship
    user = relationship("User", back_populates="exchange_keys")

class PaymentTransaction(db.Model):
    """Payment transaction records."""
    __tablename__ = 'payment_transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    internal_reference = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    amount_crypto = db.Column(db.Float, nullable=False)
    crypto_currency = db.Column(db.String(10), nullable=False)
    usd_equivalent = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(20), default='pending')
    status_message = db.Column(db.Text, nullable=True)
    payment_gateway = db.Column(db.String(50), nullable=False)
    gateway_transaction_id = db.Column(db.String(255), nullable=True)
    gateway_metadata_json = db.Column(db.Text, nullable=True)
    user_strategy_subscription_id = db.Column(db.Integer, db.ForeignKey('user_strategy_subscriptions.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship
    user = relationship("User", back_populates="payments")

class ReferralTracking(db.Model):
    """Referral tracking and commission management."""
    __tablename__ = 'referral_tracking'
    
    id = db.Column(db.Integer, primary_key=True)
    referrer_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    referred_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    commission_rate = db.Column(db.Float, nullable=False, default=0.10)
    total_commission_earned = db.Column(db.Float, default=0.0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    referrer = relationship("User", foreign_keys=[referrer_user_id], back_populates="referrals")
    referred = relationship("User", foreign_keys=[referred_user_id])

class BacktestResult(db.Model):
    """Backtest results storage."""
    __tablename__ = 'backtest_results'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    strategy_id = db.Column(db.Integer, db.ForeignKey('strategies.id'), nullable=False)
    exchange = db.Column(db.String(50))
    pair = db.Column(db.String(20))
    timeframe = db.Column(db.String(10))
    start_date = db.Column(db.DateTime, nullable=False)
    end_date = db.Column(db.DateTime, nullable=False)
    parameters = db.Column(db.JSON)

    # Store complete trade history
    trades = db.Column(db.JSON)  # Array of all trades
    daily_balances = db.Column(db.JSON)  # Daily portfolio snapshots

    # Cached metrics
    metrics = db.Column(db.JSON)  # Overall metrics
    metrics_1m = db.Column(db.JSON)  # Last 1 month metrics
    metrics_3m = db.Column(db.JSON)  # Last 3 months metrics
    metrics_6m = db.Column(db.JSON)  # Last 6 months metrics
    chart_data = db.Column(db.JSON)  # Chart data

    status = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    cache_expires_at = db.Column(db.DateTime)

class LiveTradingSession(db.Model):
    """Live trading session management."""
    __tablename__ = 'live_trading_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    strategy_id = db.Column(db.Integer, db.ForeignKey('strategies.id'), nullable=False)
    exchange_api_key_id = db.Column(db.Integer, db.ForeignKey('user_exchange_api_keys.id'), nullable=False)
    status = db.Column(db.String(20), default='inactive')
    capital_allocated = db.Column(db.Float, nullable=False)
    current_pnl = db.Column(db.Float, default=0.0)
    session_config = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Position(db.Model):
    """Trading position records for live trading strategies."""
    __tablename__ = 'positions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_strategy_subscription_id = db.Column(db.Integer, db.ForeignKey('user_strategy_subscriptions.id'), nullable=False)
    symbol = db.Column(db.String(20), nullable=False)
    side = db.Column(db.String(10), nullable=False)  # 'long' or 'short'
    amount = db.Column(db.Float, nullable=False)
    entry_price = db.Column(db.Float, nullable=False)
    exit_price = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(20), default='open')  # 'open', 'closed'
    filled_amount = db.Column(db.Float, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    close_reason = db.Column(db.String(100), nullable=True)
    closed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Order(db.Model):
    """Trading order records for live trading strategies."""
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    user_strategy_subscription_id = db.Column(db.Integer, db.ForeignKey('user_strategy_subscriptions.id'), nullable=False)
    symbol = db.Column(db.String(20), nullable=False)
    type = db.Column(db.String(20), nullable=False)  # 'market', 'limit', 'stop_market', etc.
    side = db.Column(db.String(10), nullable=False)  # 'buy', 'sell'
    amount = db.Column(db.Float, nullable=False)
    price = db.Column(db.Float, nullable=True)
    filled = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(20), default='pending')  # 'pending', 'open', 'closed', 'canceled'
    order_id = db.Column(db.String(100), nullable=True)  # Exchange order ID
    notes = db.Column(db.Text, nullable=True)
    raw_order_data = db.Column(db.Text, nullable=True)
    closed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)