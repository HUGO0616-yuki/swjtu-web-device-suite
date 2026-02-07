"""
调试路由路径
"""
import requests
import json

BASE_URL = "http://localhost:8000"

# 测试不同的路径组合
paths_to_test = [
    "/api/v1/documents/categories/permissions/my",
    "/v1/documents/categories/permissions/my",
    "/api/v1/documents/categories/tree",  # 这个应该工作
    "/v1/documents/categories/tree"
]

# 首先登录获取token
login_response = requests.post(
    f"{BASE_URL}/api/v1/auth/login",
    json={"username": "admin", "password": "admin123"}
)

if login_response.status_code == 200:
    token = login_response.json().get('access_token')
    headers = {'Authorization': f'Bearer {token}'}

    print("=" * 70)
    print("Testing different path combinations")
    print("=" * 70)

    for path in paths_to_test:
        url = f"{BASE_URL}{path}"
        try:
            response = requests.get(url, headers=headers, timeout=5)
            status = "[OK]" if response.status_code == 200 else f"[{response.status_code}]"
            print(f"{status} {url}")
            if response.status_code != 200:
                print(f"      Error: {response.text[:100]}")
        except Exception as e:
            print(f"[ERROR] {url}: {str(e)}")

    print("\n" + "=" * 70)
    print("Test completed")
    print("=" * 70)
else:
    print(f"Login failed: {login_response.status_code}")
    print(login_response.text)
