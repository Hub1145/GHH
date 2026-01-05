"""
Strategy utilities for position and order management.
Provides common functions for live trading strategies.
"""

from sqlalchemy.orm import Session
from backend.flask_models import Position, Order, UserStrategySubscription
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

def get_open_strategy_position(db_session: Session, subscription_id: int, symbol: str):
    """Get open position for strategy subscription and symbol."""
    try:
        return db_session.query(Position).filter(
            Position.user_strategy_subscription_id == subscription_id,
            Position.symbol == symbol,
            Position.status == 'open'
        ).first()
    except Exception as e:
        logger.error(f"Error getting open position: {e}")
        return None

def get_open_orders_for_subscription(db_session: Session, subscription_id: int, symbol: str, order_type: str = None):
    """Get open orders for strategy subscription and symbol."""
    try:
        query = db_session.query(Order).filter(
            Order.user_strategy_subscription_id == subscription_id,
            Order.symbol == symbol,
            Order.status == 'open'
        )
        if order_type:
            query = query.filter(Order.type == order_type)
        return query.all()
    except Exception as e:
        logger.error(f"Error getting open orders: {e}")
        return []

def create_strategy_order_in_db(db_session: Session, subscription_id: int, symbol: str, 
                              order_type: str, side: str, amount: float, 
                              price: float = None, notes: str = None):
    """Create a new order record in database."""
    try:
        order = Order(
            user_strategy_subscription_id=subscription_id,
            symbol=symbol,
            type=order_type,
            side=side,
            amount=amount,
            price=price,
            status='pending',
            notes=notes,
            created_at=datetime.utcnow()
        )
        db_session.add(order)
        db_session.commit()
        return order
    except Exception as e:
        logger.error(f"Error creating order in db: {e}")
        db_session.rollback()
        return None

def update_strategy_order_in_db(db_session: Session, order_db_id: int, updates: dict):
    """Update order record in database."""
    try:
        order = db_session.query(Order).filter(Order.id == order_db_id).first()
        if order:
            for key, value in updates.items():
                if hasattr(order, key):
                    setattr(order, key, value)
            order.updated_at = datetime.utcnow()
            db_session.commit()
            return order
    except Exception as e:
        logger.error(f"Error updating order in db: {e}")
        db_session.rollback()
    return None

def create_strategy_position_in_db(db_session: Session, subscription_id: int, symbol: str, 
                                 side: str, amount: float, entry_price: float, 
                                 notes: str = None):
    """Create a new position record in database."""
    try:
        position = Position(
            user_strategy_subscription_id=subscription_id,
            symbol=symbol,
            side=side,
            amount=amount,
            entry_price=entry_price,
            status='open',
            notes=notes,
            created_at=datetime.utcnow()
        )
        db_session.add(position)
        db_session.commit()
        return position
    except Exception as e:
        logger.error(f"Error creating position in db: {e}")
        db_session.rollback()
        return None

def close_strategy_position_in_db(db_session: Session, position_id: int, 
                                close_price: float, filled_amount_at_close: float = None,
                                reason: str = None):
    """Close position record in database."""
    try:
        position = db_session.query(Position).filter(Position.id == position_id).first()
        if position:
            position.exit_price = close_price
            position.status = 'closed'
            position.closed_at = datetime.utcnow()
            if filled_amount_at_close:
                position.filled_amount = filled_amount_at_close
            if reason:
                position.close_reason = reason
            position.updated_at = datetime.utcnow()
            db_session.commit()
            return position
    except Exception as e:
        logger.error(f"Error closing position in db: {e}")
        db_session.rollback()
    return None