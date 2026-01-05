"""
Referrals API routes for Flask application.
"""

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity

# Create blueprint
referrals_bp = Blueprint('referrals', __name__)

@referrals_bp.route('/stats', methods=['GET'])
@jwt_required()
def referral_stats():
    """Get user referral statistics."""
    try:
        user_id = get_jwt_identity()
        from backend.flask_models import ReferralTracking, User
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404
        
        total_referrals = User.query.filter_by(referred_by_user_id=user_id).count()
        
        return jsonify({
            'status': 'success',
            'referral_code': user.referral_code,
            'total_referrals': total_referrals,
            'total_commission_earned': 0.0  # Calculate from tracking table
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Referral stats error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to get referral stats'}), 500