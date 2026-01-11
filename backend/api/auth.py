"""
Authentication API routes for Flask application.
Converted from FastAPI auth_router.py to Flask blueprint.
"""

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from marshmallow import Schema, fields, ValidationError
from email_validator import validate_email, EmailNotValidError
import re
from datetime import datetime, timedelta

# Create blueprint
auth_bp = Blueprint('auth', __name__)

# Import models (will be properly initialized when app starts)
from backend.flask_models import User, UserProfile

# Validation schemas using Marshmallow
class UserRegistrationSchema(Schema):
    email = fields.Email(required=True)
    username = fields.Str(required=True, validate=lambda x: len(x) >= 3 and len(x) <= 50)
    password = fields.Str(required=True, validate=lambda x: len(x) >= 8)
    referral_code_used = fields.Str(required=False, allow_none=True)

class UserLoginSchema(Schema):
    username_or_email = fields.Str(required=True)
    password = fields.Str(required=True)

class PasswordChangeSchema(Schema):
    old_password = fields.Str(required=True)
    new_password = fields.Str(required=True, validate=lambda x: len(x) >= 8)

# Initialize schemas
user_registration_schema = UserRegistrationSchema()
user_login_schema = UserLoginSchema()
password_change_schema = PasswordChangeSchema()

@auth_bp.route('/register', methods=['POST'])
def register():
    """User registration endpoint."""
    try:
        data = request.get_json(silent=True)
        if not data:
            return jsonify({'status': 'error', 'message': 'No data provided'}), 400
        
        # Validate input data
        try:
            validated_data = user_registration_schema.load(data)
        except ValidationError as err:
            return jsonify({'status': 'error', 'message': 'Validation error', 'errors': err.messages}), 400
        
        # Import db from current app context
        from app import db
        
        # Check if user already exists
        existing_user = User.query.filter(
            (User.email == validated_data['email']) | 
            (User.username == validated_data['username'])
        ).first()
        
        if existing_user:
            if existing_user.email == validated_data['email']:
                return jsonify({'status': 'error', 'message': 'Email already registered'}), 400
            else:
                return jsonify({'status': 'error', 'message': 'Username already taken'}), 400
        
        # Create new user
        new_user = User(
            username=validated_data['username'],
            email=validated_data['email']
        )
        new_user.set_password(validated_data['password'])
        new_user.generate_referral_code()
        
        # Handle referral code if provided
        if validated_data.get('referral_code_used'):
            referrer = User.query.filter_by(referral_code=validated_data['referral_code_used']).first()
            if referrer:
                new_user.referred_by_user_id = referrer.id
        
        db.session.add(new_user)
        db.session.commit()
        
        # Create user profile
        profile = UserProfile(user_id=new_user.id)
        db.session.add(profile)
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': 'User registered successfully',
            'user_id': new_user.id
        }), 201
        
    except Exception as e:
        current_app.logger.error(f"Registration error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Registration failed'}), 500

@auth_bp.route('/login', methods=['POST'])
def login():
    """User login endpoint."""
    try:
        data = request.get_json(silent=True)
        if not data:
            return jsonify({'status': 'error', 'message': 'No data provided'}), 400
        
        # Validate input data
        try:
            validated_data = user_login_schema.load(data)
        except ValidationError as err:
            return jsonify({'status': 'error', 'message': 'Validation error', 'errors': err.messages}), 400
        
        username_or_email = validated_data['username_or_email']
        password = validated_data['password']
        
        # Find user by username or email
        user = User.query.filter(
            (User.username == username_or_email) | 
            (User.email == username_or_email)
        ).first()
        
        if not user or not user.check_password(password):
            return jsonify({
                'status': 'error',
                'message': 'Invalid username/email or password'
            }), 401
        
        # Create access token
        access_token = create_access_token(
            identity=user.id,
            additional_claims={
                'username': user.username,
                'is_admin': user.is_admin
            }
        )
        
        return jsonify({
            'status': 'success',
            'access_token': access_token,
            'token_type': 'bearer',
            'user_id': user.id,
            'username': user.username,
            'is_admin': user.is_admin
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Login error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Login failed'}), 500

@auth_bp.route('/users/me', methods=['GET'])
@jwt_required()
def get_current_user():
    """Get current user profile."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404
        
        profile = UserProfile.query.filter_by(user_id=user.id).first()
        
        return jsonify({
            'status': 'success',
            'user_id': user.id,
            'username': user.username,
            'email': user.email,
            'is_admin': user.is_admin,
            'email_verified': user.email_verified,
            'created_at': user.created_at.isoformat(),
            'full_name': profile.full_name if profile else None,
            'bio': profile.bio if profile else None,
            'referral_code': user.referral_code
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Get user error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to get user info'}), 500

@auth_bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    """Change user password."""
    try:
        data = request.get_json(silent=True)
        if not data:
            return jsonify({'status': 'error', 'message': 'No data provided'}), 400
        
        # Validate input data
        try:
            validated_data = password_change_schema.load(data)
        except ValidationError as err:
            return jsonify({'status': 'error', 'message': 'Validation error', 'errors': err.messages}), 400
        
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'status': 'error', 'message': 'User not found'}), 404
        
        # Verify old password
        if not user.check_password(validated_data['old_password']):
            return jsonify({'status': 'error', 'message': 'Invalid current password'}), 400
        
        # Set new password
        user.set_password(validated_data['new_password'])
        user.updated_at = datetime.utcnow()
        
        from app import db
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': 'Password changed successfully'
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Change password error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to change password'}), 500

@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """User logout endpoint (token invalidation handled client-side for stateless JWT)."""
    return jsonify({
        'status': 'success',
        'message': 'Logged out successfully'
    }), 200