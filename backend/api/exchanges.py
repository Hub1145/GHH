"""
Exchanges API routes for Flask application.
"""

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity

# Create blueprint
exchanges_bp = Blueprint('exchanges', __name__)

@exchanges_bp.route('/', methods=['GET'])
@jwt_required()
def list_exchanges():
    """List supported exchanges."""
    supported_exchanges = [
        {'name': 'binance', 'display_name': 'Binance'},
        {'name': 'kucoin', 'display_name': 'KuCoin'},
        {'name': 'bybit', 'display_name': 'Bybit'},
        {'name': 'coinbase', 'display_name': 'Coinbase'}, # Using generic coinbase
        {'name': 'binanceus', 'display_name': 'Binance US'},
        {'name': 'phemex', 'display_name': 'Phemex'},
        {'name': 'bitget', 'display_name': 'Bitget'},
        {'name': 'okx', 'display_name': 'OKX'},
        {'name': 'huobi', 'display_name': 'Huobi'},
        {'name': 'kraken', 'display_name': 'Kraken'}
    ]
    
    return jsonify({
        'status': 'success',
        'exchanges': supported_exchanges
    }), 200