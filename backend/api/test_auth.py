import unittest
import json
import sys
import os

# Add the project root to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, project_root)

from app import create_app, db
from backend.flask_models import User

class AuthTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app('testing')
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self.client = self.app.test_client()
        self.user_data = {
            'username': 'testuser',
            'email': 'test@example.com',
            'password': 'testpassword123'
        }

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def test_user_registration(self):
        """Test user registration and that salt is created."""
        response = self.client.post('/api/v1/auth/register',
                                    data=json.dumps(self.user_data),
                                    content_type='application/json')
        self.assertEqual(response.status_code, 201)
        data = json.loads(response.data)
        self.assertEqual(data['status'], 'success')

        # Verify user is in the database
        user = User.query.filter_by(email=self.user_data['email']).first()
        self.assertIsNotNone(user)
        self.assertEqual(user.username, self.user_data['username'])
        # Check that salt and password hash are not empty and are different from the plain password
        self.assertIsNotNone(user.salt)
        self.assertNotEqual(user.password_hash, self.user_data['password'])
        # Check that the password is correct
        self.assertTrue(user.check_password(self.user_data['password']))

    def test_user_login(self):
        """Test user login with correct content type."""
        # First, register a user
        self.test_user_registration()

        # Now, attempt to log in
        login_data = {
            'username_or_email': self.user_data['email'],
            'password': self.user_data['password']
        }
        response = self.client.post('/api/v1/auth/login',
                                    data=json.dumps(login_data),
                                    content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['status'], 'success')
        self.assertIn('access_token', data)

    def test_login_with_wrong_content_type(self):
        """Test that login fails with incorrect content type."""
        login_data = {
            'username_or_email': self.user_data['email'],
            'password': self.user_data['password']
        }
        response = self.client.post('/api/v1/auth/login',
                                    data=login_data,
                                    content_type='application/x-www-form-urlencoded')
        self.assertEqual(response.status_code, 400) # Expecting bad request due to missing JSON data
        data = json.loads(response.data)
        self.assertEqual(data['status'], 'error')
        self.assertEqual(data['message'], 'No data provided')

if __name__ == '__main__':
    unittest.main()
