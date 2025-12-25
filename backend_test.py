#!/usr/bin/env python3

import requests
import sys
import json
from datetime import datetime, timedelta
import uuid

class TaskManagementAPITester:
    def __init__(self, base_url="https://taskflow-mern-5.preview.emergentagent.com"):
        self.base_url = base_url
        self.token = None
        self.user_id = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name}")
        else:
            print(f"❌ {name} - {details}")
        
        self.test_results.append({
            "test": name,
            "success": success,
            "details": details
        })

    def make_request(self, method, endpoint, data=None, expected_status=200):
        """Make API request with proper headers"""
        url = f"{self.base_url}/api/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'

        try:
            if method == 'GET':
                response = requests.get(url, headers=headers)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers)

            success = response.status_code == expected_status
            return success, response.json() if success else {}, response.status_code

        except Exception as e:
            return False, {}, str(e)

    def test_health_check(self):
        """Test API health endpoints"""
        success, data, status = self.make_request('GET', '', expected_status=200)
        self.log_test("Health Check - Root", success, f"Status: {status}")
        
        success, data, status = self.make_request('GET', 'health', expected_status=200)
        self.log_test("Health Check - Health endpoint", success, f"Status: {status}")

    def test_user_registration(self):
        """Test user registration"""
        timestamp = datetime.now().strftime('%H%M%S')
        test_user = {
            "name": f"Test User {timestamp}",
            "email": f"test{timestamp}@example.com",
            "password": "testpass123"
        }
        
        success, data, status = self.make_request('POST', 'auth/register', test_user, expected_status=200)
        
        if success and 'token' in data and 'user' in data:
            self.token = data['token']
            self.user_id = data['user']['id']
            self.test_user_email = test_user['email']
            self.log_test("User Registration", True, f"User ID: {self.user_id}")
        else:
            self.log_test("User Registration", False, f"Status: {status}, Response: {data}")

    def test_user_login(self):
        """Test user login with registered credentials"""
        if not hasattr(self, 'test_user_email'):
            self.log_test("User Login", False, "No test user email available")
            return
            
        login_data = {
            "email": self.test_user_email,
            "password": "testpass123"
        }
        
        success, data, status = self.make_request('POST', 'auth/login', login_data, expected_status=200)
        
        if success and 'token' in data:
            self.token = data['token']  # Update token
            self.log_test("User Login", True, f"Token received")
        else:
            self.log_test("User Login", False, f"Status: {status}, Response: {data}")

    def test_get_current_user(self):
        """Test getting current user info"""
        success, data, status = self.make_request('GET', 'auth/me', expected_status=200)
        
        if success and 'id' in data and 'email' in data:
            self.log_test("Get Current User", True, f"User: {data.get('name')}")
        else:
            self.log_test("Get Current User", False, f"Status: {status}")

    def test_get_users(self):
        """Test getting all users (team endpoint)"""
        success, data, status = self.make_request('GET', 'users', expected_status=200)
        
        if success and isinstance(data, list):
            self.log_test("Get All Users", True, f"Found {len(data)} users")
        else:
            self.log_test("Get All Users", False, f"Status: {status}")

    def test_task_crud(self):
        """Test complete task CRUD operations"""
        # Create task
        task_data = {
            "title": "Test Task",
            "description": "This is a test task",
            "priority": "high",
            "status": "todo",
            "category": "Development",
            "due_date": (datetime.now() + timedelta(days=7)).isoformat(),
            "assignee_id": self.user_id
        }
        
        success, data, status = self.make_request('POST', 'tasks', task_data, expected_status=200)
        
        if success and 'id' in data:
            task_id = data['id']
            self.log_test("Create Task", True, f"Task ID: {task_id}")
            
            # Get single task
            success, data, status = self.make_request('GET', f'tasks/{task_id}', expected_status=200)
            self.log_test("Get Single Task", success, f"Status: {status}")
            
            # Update task
            update_data = {
                "title": "Updated Test Task",
                "status": "in_progress"
            }
            success, data, status = self.make_request('PUT', f'tasks/{task_id}', update_data, expected_status=200)
            self.log_test("Update Task", success, f"Status: {status}")
            
            # Get all tasks
            success, data, status = self.make_request('GET', 'tasks', expected_status=200)
            if success and isinstance(data, list):
                self.log_test("Get All Tasks", True, f"Found {len(data)} tasks")
            else:
                self.log_test("Get All Tasks", False, f"Status: {status}")
            
            # Test task filtering
            success, data, status = self.make_request('GET', 'tasks?status=in_progress', expected_status=200)
            self.log_test("Filter Tasks by Status", success, f"Status: {status}")
            
            success, data, status = self.make_request('GET', 'tasks?priority=high', expected_status=200)
            self.log_test("Filter Tasks by Priority", success, f"Status: {status}")
            
            success, data, status = self.make_request('GET', 'tasks?search=Test', expected_status=200)
            self.log_test("Search Tasks", success, f"Status: {status}")
            
            # Test comments
            comment_data = {"content": "This is a test comment"}
            success, data, status = self.make_request('POST', f'tasks/{task_id}/comments', comment_data, expected_status=200)
            self.log_test("Create Comment", success, f"Status: {status}")
            
            success, data, status = self.make_request('GET', f'tasks/{task_id}/comments', expected_status=200)
            self.log_test("Get Comments", success, f"Status: {status}")
            
            # Delete task
            success, data, status = self.make_request('DELETE', f'tasks/{task_id}', expected_status=200)
            self.log_test("Delete Task", success, f"Status: {status}")
            
        else:
            self.log_test("Create Task", False, f"Status: {status}, Response: {data}")

    def test_analytics(self):
        """Test analytics endpoint"""
        success, data, status = self.make_request('GET', 'analytics', expected_status=200)
        
        if success and 'total_tasks' in data:
            self.log_test("Get Analytics", True, f"Total tasks: {data.get('total_tasks')}")
        else:
            self.log_test("Get Analytics", False, f"Status: {status}")

    def test_categories(self):
        """Test categories endpoint"""
        success, data, status = self.make_request('GET', 'categories', expected_status=200)
        
        if success and isinstance(data, list):
            self.log_test("Get Categories", True, f"Found {len(data)} categories")
        else:
            self.log_test("Get Categories", False, f"Status: {status}")

    def test_notifications(self):
        """Test notifications endpoints"""
        success, data, status = self.make_request('GET', 'notifications', expected_status=200)
        
        if success and isinstance(data, list):
            self.log_test("Get Notifications", True, f"Found {len(data)} notifications")
            
            # Test mark all as read
            success, data, status = self.make_request('PUT', 'notifications/read-all', expected_status=200)
            self.log_test("Mark All Notifications Read", success, f"Status: {status}")
        else:
            self.log_test("Get Notifications", False, f"Status: {status}")

    def test_profile_update(self):
        """Test profile update"""
        update_data = {"name": "Updated Test User"}
        success, data, status = self.make_request('PUT', 'users/profile', update_data, expected_status=200)
        
        if success and 'name' in data:
            self.log_test("Update Profile", True, f"New name: {data.get('name')}")
        else:
            self.log_test("Update Profile", False, f"Status: {status}")

    def run_all_tests(self):
        """Run all API tests"""
        print("🚀 Starting Task Management API Tests...")
        print(f"Testing against: {self.base_url}")
        print("=" * 50)
        
        # Test sequence
        self.test_health_check()
        self.test_user_registration()
        self.test_user_login()
        self.test_get_current_user()
        self.test_get_users()
        self.test_task_crud()
        self.test_analytics()
        self.test_categories()
        self.test_notifications()
        self.test_profile_update()
        
        # Summary
        print("\n" + "=" * 50)
        print(f"📊 Test Results: {self.tests_passed}/{self.tests_run} passed")
        success_rate = (self.tests_passed / self.tests_run * 100) if self.tests_run > 0 else 0
        print(f"📈 Success Rate: {success_rate:.1f}%")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return 0
        else:
            print("⚠️  Some tests failed. Check the details above.")
            return 1

def main():
    tester = TaskManagementAPITester()
    return tester.run_all_tests()

if __name__ == "__main__":
    sys.exit(main())