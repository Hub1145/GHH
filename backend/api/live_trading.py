"""
Live Trading API routes for Flask application.
"""

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity

# Create blueprint
live_trading_bp = Blueprint('live_trading', __name__)

@live_trading_bp.route('/sessions', methods=['GET'])
@jwt_required()
def list_trading_sessions():
    """List user's trading sessions."""
    try:
        user_id = get_jwt_identity()
        from backend.flask_models import LiveTradingSession, Strategy
        
        sessions = LiveTradingSession.query.filter_by(user_id=user_id).join(Strategy).all()
        
        session_list = []
        for session in sessions:
            session_list.append({
                'id': session.id,
                'strategy_id': session.strategy_id,
                'status': session.status,
                'capital_allocated': session.capital_allocated,
                'current_pnl': session.current_pnl,
                'created_at': session.created_at.isoformat()
            })
        
        return jsonify({
            'status': 'success',
            'sessions': session_list
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"List trading sessions error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to list trading sessions'}), 500