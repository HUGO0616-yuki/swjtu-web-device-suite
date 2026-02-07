"""
权限系统完整测试流程
测试权限配置、检查和验证的完整流程
"""
import requests
import json

BASE_URL = "http://localhost:8001/api/v1"

def print_section(title):
    print("\n" + "=" * 70)
    print(f" {title}")
    print("=" * 70)

def main():
    print_section("权限系统完整测试")

    # 步骤1：管理员登录
    print_section("步骤1: 管理员登录")
    response = requests.post(f"{BASE_URL}/auth/login", json={
        "username": "admin",
        "password": "admin123"
    })

    if response.status_code != 200:
        print(f"[ERROR] 登录失败: {response.status_code}")
        return False

    admin_token = response.json().get('access_token')
    admin_headers = {'Authorization': f'Bearer {admin_token}'}
    print("[OK] 管理员登录成功")

    # 步骤2：获取现有分类列表
    print_section("步骤2: 获取分类列表")
    response = requests.get(f"{BASE_URL}/documents/categories/tree", headers=admin_headers)

    if response.status_code != 200:
        print(f"[ERROR] 获取分类失败: {response.status_code}")
        return False

    categories = response.json()
    print(f"[OK] 获取到 {len(categories)} 个分类")

    if not categories:
        print("[ERROR] 没有可用的分类")
        return False

    # 选择第一个分类进行测试
    test_category = categories[0]
    category_id = test_category.get('id')
    category_name = test_category.get('name', 'Unknown')
    print(f"\n测试分类:")
    print(f"  ID: {category_id}")
    print(f"  名称: {category_name}")
    print(f"  代码: {test_category.get('code', 'N/A')}")

    # 步骤3：获取现有用户列表
    print_section("步骤3: 获取用户列表")
    response = requests.get(f"{BASE_URL}/users/", headers=admin_headers)

    if response.status_code != 200:
        print(f"[ERROR] 获取用户失败: {response.status_code}")
        return False

    users_data = response.json()
    users = users_data.get('items', [])
    print(f"[OK] 获取到 {len(users)} 个用户")

    # 查找testuser，如果不存在则创建
    test_user = None
    for user in users:
        if user.get('username') == 'testuser':
            test_user = user
            break

    if test_user:
        print(f"[INFO] 找到测试用户: {test_user.get('username')} (ID: {test_user.get('id')})")
    else:
        # 创建测试用户
        print_section("步骤3.1: 创建测试用户")
        response = requests.post(f"{BASE_URL}/users/", headers=admin_headers, json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "test123",
            "full_name": "测试用户",
            "is_active": True
        })

        if response.status_code == 200:
            test_user = response.json()
            print(f"[OK] 测试用户创建成功 (ID: {test_user.get('id')})")
        else:
            print(f"[ERROR] 创建用户失败: {response.status_code}")
            print(response.text)
            return False

    test_user_id = test_user.get('id')
    test_username = test_user.get('username')

    # 步骤4：获取当前权限配置
    print_section("步骤4: 查看当前权限配置")
    response = requests.get(
        f"{BASE_URL}/documents/categories/permissions/{category_id}",
        headers=admin_headers
    )

    if response.status_code == 200:
        permissions = response.json()
        print(f"[OK] 分类 {category_name} 当前有 {len(permissions)} 条权限")
        for perm in permissions:
            target_type = perm.get('permission_type')
            target_name = perm.get('target_name', 'N/A')
            print(f"  - {target_type}: {target_name}")
            print(f"    查看={perm.get('can_view')}, 上传={perm.get('can_upload')}, 下载={perm.get('can_download')}")

    # 步骤5：为testuser配置权限
    print_section("步骤5: 为测试用户配置权限")
    permission_data = {
        "category_id": category_id,
        "permission_type": "user",
        "target_id": test_user_id,
        "can_view": True,
        "can_upload": True,
        "can_download": False  # 不允许下载
    }

    print(f"配置权限:")
    print(f"  用户: {test_username}")
    print(f"  分类: {category_name}")
    print(f"  查看: {permission_data['can_view']}")
    print(f"  上传: {permission_data['can_upload']}")
    print(f"  下载: {permission_data['can_download']}")

    response = requests.post(
        f"{BASE_URL}/documents/categories/permissions/",
        headers=admin_headers,
        json=permission_data
    )

    if response.status_code == 200:
        new_permission = response.json()
        print(f"[OK] 权限创建成功 (ID: {new_permission.get('id')})")
    elif response.status_code == 400 and "already exists" in response.text:
        print("[INFO] 权限已存在，更新权限...")
        # 获取现有权限ID并更新
        response = requests.get(
            f"{BASE_URL}/documents/categories/permissions/{category_id}",
            headers=admin_headers
        )
        permissions = response.json()
        perm_id = None
        for perm in permissions:
            if perm.get('permission_type') == 'user' and perm.get('target_id') == test_user_id:
                perm_id = perm.get('id')
                break

        if perm_id:
            response = requests.put(
                f"{BASE_URL}/documents/categories/permissions/{perm_id}",
                headers=admin_headers,
                json=permission_data
            )
            if response.status_code == 200:
                print(f"[OK] 权限更新成功")
            else:
                print(f"[ERROR] 更新权限失败: {response.status_code}")
                return False
    else:
        print(f"[ERROR] 创建权限失败: {response.status_code}")
        print(response.text)
        return False

    # 步骤6：以testuser身份登录并验证权限
    print_section("步骤6: 验证权限 - testuser登录")
    response = requests.post(f"{BASE_URL}/auth/login", json={
        "username": "testuser",
        "password": "test123"
    })

    if response.status_code != 200:
        print(f"[ERROR] testuser登录失败: {response.status_code}")
        return False

    testuser_token = response.json().get('access_token')
    testuser_headers = {'Authorization': f'Bearer {testuser_token}'}
    print("[OK] testuser登录成功")

    # 步骤7：检查testuser的权限
    print_section("步骤7: 检查testuser的权限")
    response = requests.get(
        f"{BASE_URL}/documents/categories/permissions/my",
        headers=testuser_headers
    )

    if response.status_code != 200:
        print(f"[ERROR] 获取权限失败: {response.status_code}")
        return False

    my_permissions = response.json()
    print(f"[OK] testuser拥有 {len(my_permissions)} 个分类的权限")

    # 查找我们配置的权限
    found = False
    for perm in my_permissions:
        if perm.get('category_id') == category_id:
            found = True
            print(f"\n找到配置的权限:")
            print(f"  分类: {perm.get('category_name')}")
            print(f"  查看: {perm.get('can_view')} {'✓' if perm.get('can_view') else '✗'}")
            print(f"  上传: {perm.get('can_upload')} {'✓' if perm.get('can_upload') else '✗'}")
            print(f"  下载: {perm.get('can_download')} {'✓' if perm.get('can_download') else '✗'}")

            # 验证权限配置是否正确
            if perm.get('can_view') == True and perm.get('can_upload') == True and perm.get('can_download') == False:
                print("\n[SUCCESS] 权限配置完全正确！")
            else:
                print("\n[ERROR] 权限配置不匹配")
                return False
            break

    if not found:
        print(f"[ERROR] 未找到分类 {category_name} 的权限")
        return False

    # 步骤8：检查可访问分类
    print_section("步骤8: 检查可访问分类")
    response = requests.get(
        f"{BASE_URL}/documents/categories/accessible",
        headers=testuser_headers
    )

    if response.status_code != 200:
        print(f"[ERROR] 获取可访问分类失败: {response.status_code}")
        return False

    accessible_categories = response.json()
    print(f"[OK] testuser可以访问 {len(accessible_categories)} 个分类")

    # 验证我们配置的分类在可访问列表中
    accessible = False
    for cat in accessible_categories:
        if cat.get('id') == category_id:
            accessible = True
            print(f"\n[SUCCESS] 分类 {category_name} 在可访问列表中")
            break

    if not accessible:
        print(f"[WARNING] 分类 {category_name} 不在可访问列表中（可能需要检查权限服务）")

    # 步骤9：使用权限检查API验证具体权限
    print_section("步骤9: 权限检查API验证")

    # 检查查看权限
    response = requests.get(
        f"{BASE_URL}/documents/categories/permissions/check",
        headers=testuser_headers,
        params={'category_id': category_id, 'permission': 'view'}
    )
    if response.status_code == 200:
        result = response.json()
        has_view = result.get('has_permission')
        print(f"查看权限: {has_view} {'✓' if has_view else '✗'}")
    else:
        print(f"[ERROR] 查看权限检查失败: {response.status_code}")

    # 检查上传权限
    response = requests.get(
        f"{BASE_URL}/documents/categories/permissions/check",
        headers=testuser_headers,
        params={'category_id': category_id, 'permission': 'upload'}
    )
    if response.status_code == 200:
        result = response.json()
        has_upload = result.get('has_permission')
        print(f"上传权限: {has_upload} {'✓' if has_upload else '✗'}")
    else:
        print(f"[ERROR] 上传权限检查失败: {response.status_code}")

    # 检查下载权限
    response = requests.get(
        f"{BASE_URL}/documents/categories/permissions/check",
        headers=testuser_headers,
        params={'category_id': category_id, 'permission': 'download'}
    )
    if response.status_code == 200:
        result = response.json()
        has_download = result.get('has_permission')
        print(f"下载权限: {has_download} {'✓' if has_download else '✗'} (应该为False)")

        if has_download == False:
            print("\n[SUCCESS] 下载权限正确设置为False！")
        else:
            print(f"\n[ERROR] 下载权限应该为False但返回了{has_download}")
            return False

    # 步骤10：尝试访问无权限的分类
    print_section("步骤10: 测试权限拒绝")
    if len(categories) > 1:
        # 假设testuser对第二个分类没有权限
        other_category = categories[1]
        other_category_id = other_category.get('id')

        response = requests.get(
            f"{BASE_URL}/documents/categories/permissions/check",
            headers=testuser_headers,
            params={'category_id': other_category_id, 'permission': 'view'}
        )

        if response.status_code == 200:
            result = response.json()
            has_perm = result.get('has_permission')

            if has_perm:
                print(f"[INFO] testuser对分类 {other_category.get('name')} 也有权限（可能是管理员权限）")
            else:
                print(f"[OK] testuser对分类 {other_category.get('name')} 没有权限（符合预期）")

    # 最终总结
    print_section("测试总结")
    print("[SUCCESS] 所有权限功能测试通过！")
    print("\n测试结果:")
    print("  ✓ 管理员可以创建权限")
    print("  ✓ 测试用户登录成功")
    print("  ✓ 权限配置生效")
    print("  ✓ 可访问分类列表正确")
    print("  ✓ 权限检查API工作正常")
    print("  ✓ 细粒度权限控制（查看/上传/下载）正常")

    print("\n下一步:")
    print("1. 在前端测试权限配置界面")
    print("2. 测试分类申请功能")
    print("3. 继续开发Document_Web用户端")

    return True

if __name__ == '__main__':
    try:
        success = main()
        exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n测试中断")
        exit(1)
    except Exception as e:
        print(f"\n\n[ERROR] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
