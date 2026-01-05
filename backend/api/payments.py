"""
Payments API routes for Flask application.
"""

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import Schema, fields, ValidationError

# Create blueprint
payments_bp = Blueprint('payments', __name__)

@payments_bp.route('/history', methods=['GET'])
@jwt_required()
def payment_history():
    """Get user payment history."""
    try:
        user_id = get_jwt_identity()
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        
        from backend.flask_models import PaymentTransaction
        
        payments = PaymentTransaction.query.filter_by(user_id=user_id).order_by(
            PaymentTransaction.created_at.desc()
        ).paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        payment_list = []
        for payment in payments.items:
            payment_list.append({
                'id': payment.id,
                'internal_reference': payment.internal_reference,
                'description': payment.description,
                'amount_crypto': payment.amount_crypto,
                'crypto_currency': payment.crypto_currency,
                'usd_equivalent': payment.usd_equivalent,
                'status': payment.status,
                'payment_gateway': payment.payment_gateway,
                'created_at': payment.created_at.isoformat()
            })
        
        return jsonify({
            'status': 'success',
            'payments': payment_list,
            'total': payments.total,
            'pages': payments.pages,
            'page': page,
            'per_page': per_page
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Payment history error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to get payment history'}), 500

@payments_bp.route('/webhook/coinbase', methods=['POST'])
def coinbase_webhook():
    """Handle Coinbase Commerce webhook."""
    try:
        # Webhook handling logic here
        return jsonify({'status': 'success'}), 200
        
    except Exception as e:
        current_app.logger.error(f"Coinbase webhook error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Webhook processing failed'}), 500