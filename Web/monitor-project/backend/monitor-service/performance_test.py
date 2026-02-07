"""
性能测试脚本

测试数据库优化、缓存、批量上报等性能改进效果
"""
import time
import requests
import statistics
from datetime import datetime, timedelta
from typing import List, Dict, Any
import concurrent.futures
import threading
import json

BASE_URL = "http://localhost:8000"


class PerformanceTest:
    """性能测试类"""

    def __init__(self):
        self.results = {}
        self.token = None

    def get_token(self) -> str:
        """获取JWT Token"""
        if not self.token:
            response = requests.post(
                f"{BASE_URL}/api/v1/auth/login",
                json={"username": "admin", "password": "admin123"}
            )
            if response.status_code == 200:
                self.token = response.json()["access_token"]
            else:
                raise Exception("无法获取Token")
        return self.token

    def get_headers(self) -> dict:
        """获取请求头"""
        return {
            "Authorization": f"Bearer {self.get_token()}",
            "Content-Type": "application/json"
        }

    def test_api_response_time(self, endpoint: str, method: str = "GET",
                               data: dict = None, iterations: int = 10) -> Dict[str, Any]:
        """
        测试API响应时间

        Args:
            endpoint: API端点
            method: HTTP方法
            data: 请求体
            iterations: 测试次数

        Returns:
            性能统计结果
        """
        url = f"{BASE_URL}{endpoint}"
        headers = self.get_headers()

        times = []
        errors = 0

        print(f"\n{'='*60}")
        print(f"  测试: {method} {endpoint}")
        print(f"{'='*60}")
        print(f"迭代次数: {iterations}")

        for i in range(iterations):
            try:
                start = time.perf_counter()
                if method == "GET":
                    response = requests.get(url, headers=headers, timeout=30)
                elif method == "POST":
                    response = requests.post(url, headers=headers, json=data, timeout=30)
                elif method == "PUT":
                    response = requests.put(url, headers=headers, json=data, timeout=30)
                end = time.perf_counter()

                elapsed_ms = (end - start) * 1000
                times.append(elapsed_ms)

                status = "OK" if response.status_code < 400 else "X"
                print(f"  [{i+1}/{iterations}] {status} {elapsed_ms:.2f}ms")

                if response.status_code >= 400:
                    errors += 1

            except Exception as e:
                errors += 1
                print(f"  [{i+1}/{iterations}] X 错误: {e}")

        if times:
            result = {
                "endpoint": endpoint,
                "method": method,
                "iterations": iterations,
                "successful": iterations - errors,
                "errors": errors,
                "min_ms": round(min(times), 2),
                "max_ms": round(max(times), 2),
                "avg_ms": round(statistics.mean(times), 2),
                "median_ms": round(statistics.median(times), 2),
                "p95_ms": round(statistics.quantiles(times, n=20)[18] if len(times) >= 20 else max(times), 2),
                "p99_ms": round(statistics.quantiles(times, n=100)[98] if len(times) >= 100 else max(times), 2)
            }

            print(f"\n  结果统计:")
            print(f"    成功: {result['successful']}/{iterations}")
            print(f"    最小: {result['min_ms']}ms")
            print(f"    最大: {result['max_ms']}ms")
            print(f"    平均: {result['avg_ms']}ms")
            print(f"    中位数: {result['median_ms']}ms")
            print(f"    P95: {result['p95_ms']}ms")
            print(f"    P99: {result['p99_ms']}ms")

            return result
        else:
            print("\n  [ERROR] 所有请求都失败了")
            return None

    def test_cache_effectiveness(self, endpoint: str, iterations: int = 20) -> Dict[str, Any]:
        """
        测试缓存效果

        Args:
            endpoint: API端点
            iterations: 测试次数

        Returns:
            缓存效果统计
        """
        url = f"{BASE_URL}{endpoint}"
        headers = self.get_headers()

        cold_cache_times = []  # 冷缓存时间
        warm_cache_times = []  # 热缓存时间

        print(f"\n{'='*60}")
        print(f"  缓存效果测试: {endpoint}")
        print(f"{'='*60}")

        # 清除缓存后的第一次请求（冷缓存）
        print("\n  冷缓存测试（第一次请求）:")
        start = time.perf_counter()
        response = requests.get(url, headers=headers, timeout=30)
        end = time.perf_counter()
        cold_time = (end - start) * 1000
        cold_cache_times.append(cold_time)
        print(f"    响应时间: {cold_time:.2f}ms")

        # 后续请求（热缓存）
        print("\n  热缓存测试（后续请求）:")
        for i in range(iterations - 1):
            start = time.perf_counter()
            response = requests.get(url, headers=headers, timeout=30)
            end = time.perf_counter()
            elapsed_ms = (end - start) * 1000
            warm_cache_times.append(elapsed_ms)

        if warm_cache_times:
            result = {
                "endpoint": endpoint,
                "cold_cache_avg_ms": round(cold_time, 2),
                "warm_cache_min_ms": round(min(warm_cache_times), 2),
                "warm_cache_max_ms": round(max(warm_cache_times), 2),
                "warm_cache_avg_ms": round(statistics.mean(warm_cache_times), 2),
                "warm_cache_median_ms": round(statistics.median(warm_cache_times), 2),
                "speedup_percent": round((1 - statistics.mean(warm_cache_times) / cold_time) * 100, 2)
            }

            print(f"\n  缓存效果:")
            print(f"    冷缓存平均: {result['cold_cache_avg_ms']}ms")
            print(f"    热缓存平均: {result['warm_cache_avg_ms']}ms")
            print(f"    性能提升: {result['speedup_percent']}%")

            return result
        return None

    def test_batch_performance(self, batch_sizes: List[int] = [1, 10, 50, 100, 500]) -> Dict[str, Any]:
        """
        测试批量操作性能

        Args:
            batch_sizes: 批量大小列表

        Returns:
            批量操作性能统计
        """
        print(f"\n{'='*60}")
        print(f"  批量上报性能测试")
        print(f"{'='*60}")

        results = []

        # 获取测试设备
        headers = self.get_headers()
        devices_response = requests.get(f"{BASE_URL}/api/v1/devices", headers=headers)
        if devices_response.status_code != 200:
            print("  [ERROR] 无法获取设备列表")
            return None

        devices = devices_response.json()
        if not devices:
            print("  [ERROR] 没有可用的设备")
            return None

        device_id = devices[0]["device_id"]

        for batch_size in batch_sizes:
            # 构建批量进程状态数据
            from datetime import datetime
            states_data = []
            for i in range(batch_size):
                states_data.append({
                    "device_id": device_id,
                    "process_name": f"test_process_{i}",
                    "is_running": True,
                    "collected_at": datetime.now().isoformat()
                })

            batch_request = {
                "device_id": device_id,
                "states": states_data
            }

            # 测试批量上报
            print(f"\n  批量大小: {batch_size}")
            start = time.perf_counter()
            response = requests.post(
                f"{BASE_URL}/api/v1/processes/state/batch",
                headers=headers,
                json=batch_request,
                timeout=60
            )
            end = time.perf_counter()

            elapsed_ms = (end - start) * 1000

            if response.status_code == 200:
                result_data = response.json()
                avg_per_item = elapsed_ms / batch_size

                print(f"    总时间: {elapsed_ms:.2f}ms")
                print(f"    平均每条: {avg_per_item:.2f}ms")
                print(f"    吞吐量: {batch_size / (elapsed_ms / 1000):.0f} 条/秒")

                results.append({
                    "batch_size": batch_size,
                    "total_time_ms": round(elapsed_ms, 2),
                    "avg_per_item_ms": round(avg_per_item, 3),
                    "throughput_per_sec": round(batch_size / (elapsed_ms / 1000), 0)
                })
            else:
                print(f"    [ERROR] 批量上报失败: {response.status_code}")

        return {
            "test_name": "batch_performance",
            "results": results
        }

    def test_concurrent_requests(self, endpoint: str, concurrent_users: int = 10,
                                 requests_per_user: int = 10) -> Dict[str, Any]:
        """
        测试并发请求性能

        Args:
            endpoint: API端点
            concurrent_users: 并发用户数
            requests_per_user: 每个用户的请求数

        Returns:
            并发性能统计
        """
        print(f"\n{'='*60}")
        print(f"  并发性能测试: {endpoint}")
        print(f"{'='*60}")
        print(f"  并发用户: {concurrent_users}")
        print(f"  每用户请求数: {requests_per_user}")

        results = []
        errors = 0
        lock = threading.Lock()

        def make_request(user_id: int) -> List[float]:
            """执行请求"""
            nonlocal errors
            headers = self.get_headers()
            user_times = []

            for i in range(requests_per_user):
                try:
                    start = time.perf_counter()
                    response = requests.get(f"{BASE_URL}{endpoint}", headers=headers, timeout=30)
                    end = time.perf_counter()

                    elapsed_ms = (end - start) * 1000
                    user_times.append(elapsed_ms)

                    if response.status_code >= 400:
                        errors += 1

                except Exception as e:
                    errors += 1

            return user_times

        # 使用线程池模拟并发用户
        start_time = time.perf_counter()

        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrent_users) as executor:
            futures = [executor.submit(make_request, i) for i in range(concurrent_users)]
            for future in concurrent.futures.as_completed(futures):
                user_times = future.result()
                results.extend(user_times)

        end_time = time.perf_counter()
        total_duration = end_time - start_time
        total_requests = concurrent_users * requests_per_user

        if results:
            result = {
                "endpoint": endpoint,
                "concurrent_users": concurrent_users,
                "requests_per_user": requests_per_user,
                "total_requests": total_requests,
                "successful_requests": len(results),
                "failed_requests": total_requests - len(results),
                "total_duration_sec": round(total_duration, 2),
                "avg_response_time_ms": round(statistics.mean(results), 2),
                "min_response_time_ms": round(min(results), 2),
                "max_response_time_ms": round(max(results), 2),
                "median_response_time_ms": round(statistics.median(results), 2),
                "requests_per_sec": round(total_requests / total_duration, 2)
            }

            print(f"\n  并发测试结果:")
            print(f"    总请求数: {result['total_requests']}")
            print(f"    成功请求: {result['successful_requests']}")
            print(f"    失败请求: {result['failed_requests']}")
            print(f"    总耗时: {result['total_duration_sec']}s")
            print(f"    平均响应时间: {result['avg_response_time_ms']}ms")
            print(f"    吞吐量: {result['requests_per_sec']} 请求/秒")

            return result
        else:
            print("\n  [ERROR] 所有请求都失败了")
            return None

    def test_database_query_performance(self) -> Dict[str, Any]:
        """测试数据库查询性能"""
        print(f"\n{'='*60}")
        print(f"  数据库查询性能测试")
        print(f"{'='*60}")

        headers = self.get_headers()
        results = {}

        # 测试设备列表查询
        print("\n  测试: 设备列表查询")
        start = time.perf_counter()
        response = requests.get(
            f"{BASE_URL}/api/v1/devices",
            headers=headers,
            params={"limit": 100}
        )
        end = time.perf_counter()
        elapsed_ms = (end - start) * 1000
        print(f"    响应时间: {elapsed_ms:.2f}ms")
        results["device_list"] = elapsed_ms

        # 测试进程状态查询
        print("\n  测试: 进程状态查询")
        devices_response = requests.get(f"{BASE_URL}/api/v1/devices", headers=headers)
        if devices_response.status_code == 200:
            devices = devices_response.json()
            if devices:
                device_id = devices[0]["device_id"]
                start = time.perf_counter()
                response = requests.get(
                    f"{BASE_URL}/api/v1/processes/state/{device_id}",
                    headers=headers,
                    params={"limit": 100}
                )
                end = time.perf_counter()
                elapsed_ms = (end - start) * 1000
                print(f"    响应时间: {elapsed_ms:.2f}ms")
                results["process_states"] = elapsed_ms

        # 测试告警记录查询
        print("\n  测试: 告警记录查询")
        start = time.perf_counter()
        response = requests.get(
            f"{BASE_URL}/api/v1/alerts/records",
            headers=headers,
            params={"limit": 100}
        )
        end = time.perf_counter()
        elapsed_ms = (end - start) * 1000
        print(f"    响应时间: {elapsed_ms:.2f}ms")
        results["alert_records"] = elapsed_ms

        return results

    def run_all_tests(self):
        """运行所有性能测试"""
        print("\n" + "="*60)
        print("  性能测试套件")
        print("="*60)
        print(f"  开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"  目标服务器: {BASE_URL}")

        all_results = {
            "test_start_time": datetime.now().isoformat(),
            "tests": {}
        }

        # 1. API响应时间测试
        print("\n\n" + ">" * 30)
        print("  第一部分: API响应时间测试")
        print(">" * 30)

        endpoints_to_test = [
            ("/api/v1/devices", "GET"),
            ("/api/v1/users", "GET"),
            ("/api/v1/processes/configs", "GET"),
            ("/api/v1/alerts/rules", "GET"),
            ("/api/v1/operation-logs/stats", "GET"),
        ]

        api_results = []
        for endpoint, method in endpoints_to_test:
            result = self.test_api_response_time(endpoint, method, iterations=10)
            if result:
                api_results.append(result)

        all_results["tests"]["api_response_times"] = api_results

        # 2. 缓存效果测试
        print("\n\n" + ">" * 30)
        print("  第二部分: 缓存效果测试")
        print(">" * 30)

        cache_results = []
        cache_endpoints = [
            "/api/v1/devices",
            "/api/v1/users/roles/list"
        ]

        for endpoint in cache_endpoints:
            result = self.test_cache_effectiveness(endpoint, iterations=20)
            if result:
                cache_results.append(result)

        all_results["tests"]["cache_effectiveness"] = cache_results

        # 3. 批量操作性能测试
        print("\n\n" + ">" * 30)
        print("  第三部分: 批量操作性能测试")
        print(">" * 30)

        batch_result = self.test_batch_performance(batch_sizes=[1, 10, 50, 100])
        if batch_result:
            all_results["tests"]["batch_performance"] = batch_result

        # 4. 并发性能测试
        print("\n\n" + ">" * 30)
        print("  第四部分: 并发性能测试")
        print(">" * 30)

        concurrent_result = self.test_concurrent_requests(
            "/api/v1/devices",
            concurrent_users=20,
            requests_per_user=5
        )
        if concurrent_result:
            all_results["tests"]["concurrent_performance"] = concurrent_result

        # 5. 数据库查询性能测试
        print("\n\n" + ">" * 30)
        print("  第五部分: 数据库查询性能测试")
        print(">" * 30)

        db_result = self.test_database_query_performance()
        if db_result:
            all_results["tests"]["database_performance"] = db_result

        # 生成测试报告
        all_results["test_end_time"] = datetime.now().isoformat()
        self.generate_report(all_results)

        return all_results

    def generate_report(self, results: dict):
        """生成测试报告"""
        print("\n\n" + "="*60)
        print("  性能测试报告")
        print("="*60)

        print(f"\n测试时间:")
        print(f"  开始: {results['test_start_time']}")
        print(f"  结束: {results['test_end_time']}")

        # API响应时间汇总
        if "api_response_times" in results["tests"]:
            print(f"\nAPI响应时间汇总:")
            for test in results["tests"]["api_response_times"]:
                print(f"  {test['method']} {test['endpoint']}")
                print(f"    平均: {test['avg_ms']}ms, P95: {test['p95_ms']}ms, P99: {test['p99_ms']}ms")

        # 缓存效果汇总
        if "cache_effectiveness" in results["tests"]:
            print(f"\n缓存效果汇总:")
            for test in results["tests"]["cache_effectiveness"]:
                print(f"  {test['endpoint']}")
                print(f"    性能提升: {test['speedup_percent']}%")

        # 批量操作汇总
        if "batch_performance" in results["tests"]:
            print(f"\n批量操作性能汇总:")
            for test in results["tests"]["batch_performance"]["results"]:
                print(f"  批量大小: {test['batch_size']}")
                print(f"    吞吐量: {test['throughput_per_sec']} 条/秒")

        # 并发性能汇总
        if "concurrent_performance" in results["tests"]:
            print(f"\n并发性能汇总:")
            test = results["tests"]["concurrent_performance"]
            print(f"  吞吐量: {test['requests_per_sec']} 请求/秒")
            print(f"  平均响应时间: {test['avg_response_time_ms']}ms")

        # 保存JSON报告
        report_file = f"performance_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False, default=str)

        print(f"\n详细报告已保存到: {report_file}")
        print("\n" + "="*60)
        print("  测试完成!")
        print("="*60)


def main():
    """主测试函数"""
    tester = PerformanceTest()

    try:
        # 检查后端是否运行
        print("\n检查后端服务...")
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        if response.status_code != 200:
            print("\n[ERROR] 后端服务未运行或health检查失败")
            return

        print("[OK] 后端服务运行正常")

        # 运行所有测试
        results = tester.run_all_tests()

    except requests.exceptions.ConnectionError:
        print("\n[ERROR] 无法连接到后端服务")
        print(f"请确保后端服务运行在 {BASE_URL}")
    except KeyboardInterrupt:
        print("\n\n[INFO] 测试被用户中断")
    except Exception as e:
        print(f"\n[ERROR] 测试异常: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
