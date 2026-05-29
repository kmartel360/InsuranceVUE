"""
Test suite for User Management API
Tests all endpoints: GET, POST, PUT, DELETE, password reset
"""
import os
import sys
import unittest
from datetime import datetime, timedelta
import jwt

# Add parent directory to path so we can import app modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from models import db, User, Role


class TestUserManagementAPI(unittest.TestCase):
    """Test cases for user management endpoints."""
    
    @classmethod
    def setUpClass(cls):
        """Set up test Flask application once for all tests."""
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        cls.app.config['JWT_SECRET_KEY'] = 'test-secret-key'
        cls.client = cls.app.test_client()
        cls.app_context = cls.app.app_context()
        cls.app_context.push()
        
        # Create tables
        db.create_all()
        
        # Create test roles
        cls.admin_role = Role(name='admin', description='Administrator')
        cls.user_role = Role(name='user', description='Regular User')
        db.session.add_all([cls.admin_role, cls.user_role])
        db.session.commit()
        
        # Create admin user for authentication
        cls.admin_user = User(
            email='admin@test.com',
            username='admin_test',
            password='hashed_password',
            is_admin=True,
            active=True
        )
        cls.admin_user.roles = [cls.admin_role]
        db.session.add(cls.admin_user)
        db.session.commit()
        
        # Create regular user for testing
        cls.regular_user = User(
            email='user@test.com',
            username='testuser',
            password='hashed_password',
            is_admin=False,
            active=True
        )
        cls.regular_user.roles = [cls.user_role]
        db.session.add(cls.regular_user)
        db.session.commit()
        
        # Generate JWT tokens
        secret_key = cls.app.config.get('JWT_SECRET_KEY', 'test-secret-key')
        
        cls.admin_token = jwt.encode(
            {
                'user_id': cls.admin_user.id,
                'exp': datetime.utcnow() + timedelta(hours=1)
            },
            secret_key,
            algorithm='HS256'
        )
        
        cls.regular_token = jwt.encode(
            {
                'user_id': cls.regular_user.id,
                'exp': datetime.utcnow() + timedelta(hours=1)
            },
            secret_key,
            algorithm='HS256'
        )
        
        cls.headers = {
            'Authorization': f'Bearer {cls.admin_token}',
            'Content-Type': 'application/json'
        }
        cls.regular_headers = {
            'Authorization': f'Bearer {cls.regular_token}',
            'Content-Type': 'application/json'
        }
    
    @classmethod
    def tearDownClass(cls):
        """Clean up after all tests."""
        db.session.remove()
        db.drop_all()
        cls.app_context.pop()
    
    def setUp(self):
        """Set up before each test."""
        # Clear any test users created during tests (keep setup users)
        User.query.filter(
            ~User.email.in_(['admin@test.com', 'user@test.com'])
        ).delete()
        db.session.commit()
    
    def test_01_get_all_users(self):
        """Test GET /api/users - List all users."""
        with self.app.test_request_context(headers=self.headers):
            from flask import g
            g.current_user_id = self.admin_user.id
            
            response = self.client.get('/api/users', headers=self.headers)
            self.assertEqual(response.status_code, 200)
            
            data = response.get_json()
            self.assertIn('data', data)
            self.assertIn('total', data)
            self.assertGreaterEqual(data['total'], 2)  # At least admin and regular user
            
            # Check user structure
            if data['data']:
                user = data['data'][0]
                self.assertIn('id', user)
                self.assertIn('email', user)
                self.assertIn('username', user)
                self.assertIn('active', user)
                self.assertIn('is_admin', user)
                self.assertIn('roles', user)
    
    def test_02_get_users_with_search(self):
        """Test GET /api/users with search parameter."""
        response = self.client.get(
            '/api/users?search=admin',
            headers=self.headers
        )
        self.assertEqual(response.status_code, 200)
        
        data = response.get_json()
        self.assertGreaterEqual(data['total'], 1)
        # Should find admin@test.com
        emails = [u['email'] for u in data['data']]
        self.assertIn('admin@test.com', emails)
    
    def test_03_get_users_with_role_filter(self):
        """Test GET /api/users with role filter."""
        response = self.client.get(
            '/api/users?role=admin',
            headers=self.headers
        )
        self.assertEqual(response.status_code, 200)
        
        data = response.get_json()
        self.assertGreaterEqual(data['total'], 1)
        # All users should have admin role
        for user in data['data']:
            role_names = [r['name'] for r in user['roles']]
            self.assertIn('admin', role_names)
    
    def test_04_get_single_user(self):
        """Test GET /api/users/<id> - Get single user."""
        response = self.client.get(
            f'/api/users/{self.admin_user.id}',
            headers=self.headers
        )
        self.assertEqual(response.status_code, 200)
        
        data = response.get_json()
        self.assertIn('data', data)
        self.assertEqual(data['data']['email'], 'admin@test.com')
        self.assertEqual(data['data']['username'], 'admin')
    
    def test_05_get_nonexistent_user(self):
        """Test GET /api/users/<id> with invalid ID."""
        response = self.client.get('/api/users/99999', headers=self.headers)
        self.assertEqual(response.status_code, 404)
        
        data = response.get_json()
        self.assertIn('error', data)
    
    def test_06_create_user(self):
        """Test POST /api/users - Create new user."""
        new_user_data = {
            'email': 'newuser@test.com',
            'username': 'newuser',
            'password': 'password123',
            'active': True,
            'is_admin': False,
            'role_ids': [2]  # User role
        }
        
        response = self.client.post(
            '/api/users',
            json=new_user_data,
            headers=self.headers
        )
        self.assertEqual(response.status_code, 201)
        
        data = response.get_json()
        self.assertIn('data', data)
        self.assertEqual(data['data']['email'], 'newuser@test.com')
        
        # Verify user was created in database
        user = User.query.filter_by(email='newuser@test.com').first()
        self.assertIsNotNone(user)
        self.assertEqual(user.username, 'newuser')
        self.assertFalse(user.is_admin)
    
    def test_07_create_user_duplicate_email(self):
        """Test POST /api/users with duplicate email."""
        duplicate_user_data = {
            'email': 'admin@test.com',  # Already exists
            'password': 'password123'
        }
        
        response = self.client.post(
            '/api/users',
            json=duplicate_user_data,
            headers=self.headers
        )
        self.assertEqual(response.status_code, 409)
        
        data = response.get_json()
        self.assertIn('error', data)
        self.assertIn('Email already exists', data['error'])
    
    def test_08_create_user_missing_email(self):
        """Test POST /api/users without email."""
        invalid_user_data = {
            'password': 'password123'
        }
        
        response = self.client.post(
            '/api/users',
            json=invalid_user_data,
            headers=self.headers
        )
        self.assertEqual(response.status_code, 400)
        
        data = response.get_json()
        self.assertIn('error', data)
    
    def test_09_update_user(self):
        """Test PUT /api/users/<id> - Update user."""
        # Create a user to update
        test_user = User(
            email='updateme@test.com',
            username='updateme',
            password='hashed',
            active=True
        )
        db.session.add(test_user)
        db.session.commit()
        
        update_data = {
            'email': 'updated@test.com',
            'username': 'updated_username',
            'is_admin': True,
            'active': True,
            'role_ids': [1]  # Admin role
        }
        
        response = self.client.put(
            f'/api/users/{test_user.id}',
            json=update_data,
            headers=self.headers
        )
        self.assertEqual(response.status_code, 200)
        
        data = response.get_json()
        self.assertEqual(data['data']['email'], 'updated@test.com')
        self.assertEqual(data['data']['username'], 'updated_username')
        self.assertTrue(data['data']['is_admin'])
        
        # Verify in database
        updated_user = User.query.get(test_user.id)
        self.assertEqual(updated_user.email, 'updated@test.com')
        self.assertTrue(updated_user.is_admin)
    
    def test_10_update_user_duplicate_email(self):
        """Test PUT /api/users/<id> with duplicate email."""
        update_data = {
            'email': 'admin@test.com'  # Already exists
        }
        
        response = self.client.put(
            f'/api/users/{self.regular_user.id}',
            json=update_data,
            headers=self.headers
        )
        self.assertEqual(response.status_code, 409)
        
        data = response.get_json()
        self.assertIn('error', data)
    
    def test_11_delete_user(self):
        """Test DELETE /api/users/<id> - Soft delete user."""
        # Create a user to delete
        test_user = User(
            email='deleteme@test.com',
            username='deleteme',
            password='hashed',
            active=True
        )
        db.session.add(test_user)
        db.session.commit()
        
        response = self.client.delete(
            f'/api/users/{test_user.id}',
            headers=self.headers
        )
        self.assertEqual(response.status_code, 200)
        
        # Verify user is deactivated, not deleted
        deleted_user = User.query.get(test_user.id)
        self.assertIsNotNone(deleted_user)
        self.assertFalse(deleted_user.active)
    
    def test_12_delete_self_forbidden(self):
        """Test DELETE /api/users/<id> - Cannot delete own account."""
        response = self.client.delete(
            f'/api/users/{self.admin_user.id}',
            headers=self.headers
        )
        self.assertEqual(response.status_code, 400)
        
        data = response.get_json()
        self.assertIn('error', data)
        self.assertIn('Cannot delete your own account', data['error'])
    
    def test_13_reset_password(self):
        """Test POST /api/users/<id>/reset-password."""
        password_data = {
            'new_password': 'newpassword123'
        }
        
        response = self.client.post(
            f'/api/users/{self.regular_user.id}/reset-password',
            json=password_data,
            headers=self.headers
        )
        self.assertEqual(response.status_code, 200)
        
        data = response.get_json()
        self.assertIn('message', data)
        
        # Verify password was changed (check it's different from before)
        updated_user = User.query.get(self.regular_user.id)
        self.assertNotEqual(updated_user.password, 'hashed_password')
    
    def test_14_reset_password_missing_password(self):
        """Test POST /api/users/<id>/reset-password without password."""
        response = self.client.post(
            f'/api/users/{self.regular_user.id}/reset-password',
            json={},
            headers=self.headers
        )
        self.assertEqual(response.status_code, 400)
        
        data = response.get_json()
        self.assertIn('error', data)
    
    def test_15_get_roles(self):
        """Test GET /api/users/roles - List all roles."""
        response = self.client.get('/api/users/roles', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        
        data = response.get_json()
        self.assertIn('data', data)
        self.assertGreaterEqual(len(data['data']), 2)  # At least admin and user roles
        
        # Check role structure
        role = data['data'][0]
        self.assertIn('id', role)
        self.assertIn('name', role)
        self.assertIn('description', role)
    
    def test_16_unauthorized_access_no_token(self):
        """Test API access without authentication token."""
        response = self.client.get('/api/users')
        self.assertEqual(response.status_code, 401)
    
    def test_17_forbidden_access_non_admin(self):
        """Test API access with non-admin user."""
        response = self.client.get('/api/users', headers=self.regular_headers)
        self.assertEqual(response.status_code, 403)
        
        data = response.get_json()
        self.assertIn('error', data)
        self.assertIn('Admin permission required', data['error'])
    
    def test_18_pagination(self):
        """Test pagination parameters."""
        response = self.client.get(
            '/api/users?page=1&per_page=1',
            headers=self.headers
        )
        self.assertEqual(response.status_code, 200)
        
        data = response.get_json()
        self.assertEqual(data['page'], 1)
        self.assertEqual(data['per_page'], 1)
        self.assertLessEqual(len(data['data']), 1)
        self.assertIn('total_pages', data)


if __name__ == '__main__':
    # Run tests with verbose output
    unittest.main(verbosity=2)
