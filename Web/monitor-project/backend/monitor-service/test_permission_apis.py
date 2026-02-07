"""
测试权限系统API
"""
import sys
sys.path.insert(0, '.')

import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

def test_permission_apis():
    """测试权限相关API"""
    print("=" * 70)
    print("Permission API Tests")
    print("=" * 70)

    # 1. 登录获取token
    print("\n[1/6] Testing Login...")
    login_data = {
        'username': 'admin',  # 使用默认管理员账号
        'password': 'admin123'
    }

    try:
        response = requests.post(
            f"{BASE_URL}/auth/login",
            json=login_data,
            headers={'Content-Type': 'application/json'}
        )
        if response.status_code == 200:
            result = response.json()
            token = result.get('access_token')
            print(f"[OK] Login successful")
            print(f"Token: {token[:50]}...")

            headers = {
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json'
            }
        else:
            print(f"[FAILED] Login failed: {response.status_code}")
            print(response.text)
            return
    except Exception as e:
        print(f"[ERROR] {str(e)}")
        return

    # 2. 测试获取我的权限
    print("\n[2/6] Testing Get My Permissions...")
    try:
        response = requests.get(f"{BASE_URL}/documents/categories/permissions/my", headers=headers)
        if response.status_code == 200:
            permissions = response.json()
            print(f"[OK] Got {len(permissions)} permissions")
            for perm in permissions[:3]:
                print(f"  - Category: {perm.get('category_name')} (View: {perm.get('can_view')}, Upload: {perm.get('can_upload')}, Download: {perm.get('can_download')})")
        else:
            print(f"[FAILED] {response.status_code}: {response.text}")
    except Exception as e:
        print(f"[ERROR] {str(e)}")

    # 3. 测试获取可访问的分类
    print("\n[3/6] Testing Get Accessible Categories...")
    try:
        response = requests.get(f"{BASE_URL}/documents/categories/accessible", headers=headers)
        if response.status_code == 200:
            categories = response.json()
            print(f"[OK] Got {len(categories)} accessible categories")
            for cat in categories[:3]:
                print(f"  - {cat.get('name')} ({cat.get('code')})")
        else:
            print(f"[FAILED] {response.status_code}: {response.text}")
    except Exception as e:
        print(f"[ERROR] {str(e)}")

    # 4. 测试获取分类的权限详情
    print("\n[4/6] Testing Get Category Permissions Detail...")
    try:
        # 假设第一个分类ID为1
        response = requests.get(f"{BASE_URL}/documents/categories/permissions/1", headers=headers)
        if response.status_code == 200:
            permissions = response.json()
            print(f"[OK] Got {len(permissions)} permissions for category 1")
            for perm in permissions[:3]:
                print(f"  - {perm.get('permission_type')}: {perm.get('target_name')} (View: {perm.get('can_view')})")
        else:
            print(f"[FAILED] {response.status_code}: {response.text}")
    except Exception as e:
        print(f"[ERROR] {str(e)}")

    # 5. 测试检查权限
    print("\n[5/6] Testing Check Permission...")
    try:
        response = requests.get(
            f"{BASE_URL}/documents/categories/permissions/check",
            headers=headers,
            params={'category_id': 1, 'permission': 'view'}
        )
        if response.status_code == 200:
            result = response.json()
            has_permission = result.get('has_permission')
            status = "[OK]" if has_permission else "[INFO]"
            print(f"{status} Admin has view permission for category 1: {has_permission}")
        else:
            print(f"[FAILED] {response.status_code}: {response.text}")
    except Exception as e:
        print(f"[ERROR] {str(e)}")

    # 6. 测试创建权限
    print("\n[6/6] Testing Create Permission...")
    try:
        # 获取第一个用户ID（非管理员）
        users_response = requests.get(f"{BASE_URL}/users/", headers=headers)
        if users_response.status_code == 200:
            users = users_response.json()
            # 找一个非管理员用户
            test_user = None
            for user in users:
                if user.get('username') == 'testuser':
                    test_user = user
                    break

            if test_user:
                permission_data = {
                    "category_id": 1,
                    "permission_type": "user",
                    "target_id": test_user['id'],
                    "can_view": True,
                    "can_upload": False,
                    "can_download": True
                }

                response = requests.post(
                    f"{BASE_URL}/documents/categories/permissions/",
                    headers=headers,
                    json=permission_data
                )

                if response.status_code == 200:
                    print(f"[OK] Created permission for user {test_user['username']}")
                    print(f"  Category: 1")
                    print(f"  Permissions: View=Y, Upload=N, Download=Y")
                else:
                    print(f"[FAILED] {response.status_code}: {response.text}")
            else:
                print("[INFO] No test user found to create permission")
        else:
            print("[FAILED] Could not fetch users")
    except Exception as e:
        print(f"[ERROR] {str(e)}")

    print("\n" + "=" * 70)
    print("API Tests Completed!")
    print("=" * 70)

if __name__ == '__main__':
    try:
        test_permission_apis()
    except Exception as e:
        print(f"\nFatal Error: {str(e)}")
        import traceback
        traceback.print_exc()
