import unittest
import json
import sys
import os

# Add the project root to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, project_root)

from app import create_app, db

class AdminTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app('testing')
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self.client = self.app.test_client()

        # Create a test admin user and get a token
        # This part is simplified. A real implementation would need a proper user creation and login process
        self.admin_token = self.get_admin_token()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def get_admin_token(self):
        # In a real app, you'd call the login endpoint with admin credentials
        # For this test, we'll assume a method to generate a token directly
        from flask_jwt_extended import create_access_token
        return create_access_token(identity='test_admin', additional_claims={'is_admin': True})

    def test_dashboard_summary(self):
        response = self.client.get('/api/v1/admin/dashboard', headers={
            'Authorization': f'Bearer {self.admin_token}'
        })
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['status'], 'success')
        self.assertIn('summary', data)
        self.assertIn('totalUsers', data['summary'])
        self.assertIn('systemHealth', data['summary'])

if __name__ == '__main__':
    unittest.main()
