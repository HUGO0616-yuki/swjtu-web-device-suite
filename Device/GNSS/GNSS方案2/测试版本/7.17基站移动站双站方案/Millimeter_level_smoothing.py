import numpy as np
from scipy.spatial import KDTree
import pyproj
from typing import Tuple, List, Dict, Union, Optional, Callable

class MillimeterPrecisionSmoother:
    """
    毫米级精度平滑处理器
    基于移动最小二乘法(MLS)实现点云数据的高精度平滑
    """
    
    def __init__(self, 
                 k_neighbors: int = 30,
                 h_factor: float = 2.5,
                 polynomial_order: int = 2,
                 reference_point: Optional[Tuple[float, float, float]] = None):
        """
        初始化毫米级精度平滑处理器
        
        参数:
            k_neighbors: int, 邻域搜索的邻居数量
            h_factor: float, 带宽因子，控制权重衰减速度
            polynomial_order: int, 多项式拟合阶数，1表示平面拟合，2表示二次曲面拟合
            reference_point: Optional[Tuple[float, float, float]], 参考点(经度,纬度,高度)，如果为None则使用输入数据的平均值
        """
        self.k_neighbors = k_neighbors
        self.h_factor = h_factor
        self.polynomial_order = polynomial_order
        self.reference_point = reference_point
        
        # 坐标转换器
        self.transformer = None
        self.inverse_transformer = None
        self.ref_alt = 0.0  # 初始化参考点高度
        
    def _setup_transformers(self, ref_lon: float, ref_lat: float, ref_alt: float):
        """设置坐标转换器"""
        # 使用EPSG:4326 (WGS84)作为地理坐标系
        wgs84 = pyproj.CRS.from_epsg(4326)
        
        # 创建本地ENU坐标系
        # 使用+proj=tmerc (横轴墨卡托投影)作为基础投影，然后在转换时进行旋转
        local_enu = pyproj.CRS.from_string(
            f"+proj=tmerc +lat_0={ref_lat} +lon_0={ref_lon} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m +no_defs"
        )
        
        # 创建从WGS84到本地ENU的转换器
        self.transformer = pyproj.Transformer.from_crs(
            wgs84,
            local_enu,
            always_xy=True
        )
        
        # 创建从本地ENU到WGS84的逆转换器
        self.inverse_transformer = pyproj.Transformer.from_crs(
            local_enu,
            wgs84,
            always_xy=True
        )
        
        # 存储参考点高度，用于高度转换
        self.ref_alt = ref_alt
    
    def _lla_to_enu(self, points_lla: np.ndarray) -> np.ndarray:
        """将LLA坐标转换为ENU坐标"""
        if self.transformer is None:
            raise ValueError("坐标转换器未初始化，请先调用_setup_transformers方法")
        
        # 分离经度、纬度、高度
        lon, lat, alt = points_lla[:, 0], points_lla[:, 1], points_lla[:, 2]
        
        # 执行投影转换
        east, north = self.transformer.transform(lon, lat)
        
        # 计算相对高度
        up = alt - self.ref_alt
        
        # 组合结果
        return np.column_stack([east, north, up])
    
    def _enu_to_lla(self, points_enu: np.ndarray) -> np.ndarray:
        """将ENU坐标转换回LLA坐标"""
        if self.inverse_transformer is None:
            raise ValueError("坐标转换器未初始化，请先调用_setup_transformers方法")
        
        # 分离东、北、上
        east, north, up = points_enu[:, 0], points_enu[:, 1], points_enu[:, 2]
        
        # 执行投影转换
        lon, lat = self.inverse_transformer.transform(east, north)
        
        # 计算绝对高度
        alt = up + self.ref_alt
        
        # 组合结果
        return np.column_stack([lon, lat, alt])
    
    def _compute_weights(self, distances: np.ndarray, bandwidth: float) -> np.ndarray:
        """计算权重"""
        # 使用高斯权重函数
        return np.exp(-(distances ** 2) / (bandwidth ** 2))
    
    def _fit_local_surface(self, points: np.ndarray, query_point: np.ndarray, 
                          indices: np.ndarray, distances: np.ndarray) -> Tuple[np.ndarray, float]:
        """拟合局部曲面"""
        # 获取邻域点
        neighbors = points[indices]
        
        # 计算带宽参数
        bandwidth = self.h_factor * np.max(distances)
        
        # 计算权重
        weights = self._compute_weights(distances, bandwidth)
        
        # 构建设计矩阵
        if self.polynomial_order == 1:
            # 平面拟合: z = a*x + b*y + c
            X = np.column_stack([
                neighbors[:, 0],  # x
                neighbors[:, 1],  # y
                np.ones(len(neighbors))  # 常数项
            ])
        else:
            # 二次曲面拟合: z = a*x^2 + b*y^2 + c*x*y + d*x + e*y + f
            X = np.column_stack([
                neighbors[:, 0] ** 2,  # x^2
                neighbors[:, 1] ** 2,  # y^2
                neighbors[:, 0] * neighbors[:, 1],  # x*y
                neighbors[:, 0],  # x
                neighbors[:, 1],  # y
                np.ones(len(neighbors))  # 常数项
            ])
        
        # 目标值：z坐标
        y = neighbors[:, 2]
        
        # 加权最小二乘求解
        W = np.diag(weights)
        try:
            # 求解正规方程: (X^T * W * X) * coeffs = X^T * W * y
            XTW = X.T @ W
            coeffs = np.linalg.solve(XTW @ X, XTW @ y)
        except np.linalg.LinAlgError:
            # 如果矩阵奇异，使用伪逆求解
            coeffs = np.linalg.lstsq(np.sqrt(W) @ X, np.sqrt(W) @ y, rcond=None)[0]
        
        return coeffs, bandwidth
    
    def _project_point(self, point: np.ndarray, coeffs: np.ndarray, polynomial_order: int) -> np.ndarray:
        """将点投影到拟合的曲面上"""
        x, y, _ = point
        
        if polynomial_order == 1:
            # 平面: z = a*x + b*y + c
            a, b, c = coeffs
            
            # 计算法向量
            normal = np.array([a, b, -1])
            normal = normal / np.linalg.norm(normal)
            
            # 计算平面方程: a*x + b*y - z + c = 0
            z_surface = a * x + b * y + c
            
            # 计算点到平面的有向距离
            distance = point[2] - z_surface
            
            # 沿法向量投影
            projected_point = point - distance * normal
            
        else:
            # 二次曲面: z = a*x^2 + b*y^2 + c*x*y + d*x + e*y + f
            a, b, c, d, e, f = coeffs
            
            # 简化投影：保持x和y不变，更新z
            z_surface = a * (x ** 2) + b * (y ** 2) + c * (x * y) + d * x + e * y + f
            projected_point = np.array([x, y, z_surface])
            
        return projected_point
    
    # 这是一个方法定义，表示定义了一个名为process的成员函数，接收一个np.ndarray类型的points_lla参数，并返回一个np.ndarray类型的结果
    def process(self, points_lla: np.ndarray) -> np.ndarray:
        """
        处理LLA格式的点云数据，执行毫米级平滑
        
        参数:
            points_lla: np.ndarray, 形状为(n, 3)的数组，每行为[经度, 纬度, 高度]
            
        返回:
            np.ndarray, 形状为(n, 3)的数组，平滑后的[经度, 纬度, 高度]
        """
        if len(points_lla) == 0:
            return np.array([])
        
        try:
            # 设置参考点
            if self.reference_point is None:
                # 使用输入数据的平均值作为参考点
                ref_lon, ref_lat, ref_alt = np.mean(points_lla, axis=0)
            else:
                ref_lon, ref_lat, ref_alt = self.reference_point
            
            # 设置坐标转换器
            self._setup_transformers(ref_lon, ref_lat, ref_alt)
            
            # 转换为ENU坐标
            points_enu = self._lla_to_enu(points_lla)
            
            # 构建KD树用于快速邻域搜索
            kdtree = KDTree(points_enu)
            
            # 为每个点执行MLS平滑
            smoothed_points_enu = np.zeros_like(points_enu)
            
            for i, point in enumerate(points_enu):
                # 查找k个最近邻
                distances, indices = kdtree.query(point, k=min(self.k_neighbors, len(points_enu)))
                
                # 拟合局部曲面
                coeffs, bandwidth = self._fit_local_surface(points_enu, point, indices, distances)
                
                # 投影点到拟合曲面
                smoothed_points_enu[i] = self._project_point(point, coeffs, self.polynomial_order)
            
            # 转换回LLA坐标
            smoothed_points_lla = self._enu_to_lla(smoothed_points_enu)
            
            return smoothed_points_lla
            
        except Exception as e:
            import logging
            logger = logging.getLogger("MillimeterPrecisionSmoother")
            logger.error(f"平滑处理时出错: {str(e)}")
            # 如果发生错误，返回原始数据
            return points_lla
    
    def process_stream(self, input_stream: Callable[[], np.ndarray], 
                      batch_size: int = 1000,
                      callback: Optional[Callable[[np.ndarray], None]] = None) -> List[np.ndarray]:
        """
        处理数据流，适用于大规模数据
        
        参数:
            input_stream: Callable[[], np.ndarray], 输入数据流函数，每次调用返回一批数据
            batch_size: int, 批处理大小
            callback: Optional[Callable[[np.ndarray], None]], 处理完每批数据后的回调函数
            
        返回:
            List[np.ndarray], 平滑后的数据批次列表
        """
        results = []
        batch_count = 0
        
        while True:
            # 获取下一批数据
            batch = input_stream()
            
            # 如果没有更多数据，退出循环
            if len(batch) == 0:
                break
                
            batch_count += 1
            print(f"处理第 {batch_count} 批数据，包含 {len(batch)} 个点...")
            
            # 处理这批数据
            smoothed_batch = self.process(batch)
            results.append(smoothed_batch)
            
            # 如果提供了回调函数，调用它
            if callback is not None:
                callback(smoothed_batch)
        
        return results


# 使用示例
def example_usage():
    """简单使用示例"""
    # 创建一些模拟数据
    np.random.seed(42)
    n_points = 1000
    
    # 基础平面
    lon_base = np.linspace(116.3, 116.4, n_points)
    lat_base = np.linspace(39.9, 40.0, n_points)
    
    # 添加一些曲率
    alt_base = 50 + 10 * np.sin(np.linspace(0, 2*np.pi, n_points))
    
    # 添加噪声（厘米级）
    lon_noise = np.random.normal(0, 0.00001, n_points)  # 约1米
    lat_noise = np.random.normal(0, 0.00001, n_points)  # 约1米
    alt_noise = np.random.normal(0, 0.05, n_points)     # 5厘米
    
    # 生成带噪声的数据
    points_lla = np.column_stack([
        lon_base + lon_noise,
        lat_base + lat_noise,
        alt_base + alt_noise
    ])
    
    # 创建毫米级平滑处理器
    smoother = MillimeterPrecisionSmoother(
        k_neighbors=30,
        h_factor=2.5,
        polynomial_order=2
    )
    
    # 处理数据
    smoothed_points_lla = smoother.process(points_lla)
    
    # 计算原始数据和平滑后数据的高度差异
    original_heights = points_lla[:, 2]
    smoothed_heights = smoothed_points_lla[:, 2]
    height_diff = original_heights - smoothed_heights
    
    print(f"高度差异统计:")
    print(f"  最大差异: {np.max(np.abs(height_diff)):.4f} 米")
    print(f"  平均差异: {np.mean(np.abs(height_diff)):.4f} 米")
    print(f"  标准差: {np.std(height_diff):.4f} 米")
    
    # 计算相邻点高度变化的标准差（衡量平滑度）
    original_height_changes = np.diff(original_heights)
    smoothed_height_changes = np.diff(smoothed_heights)
    
    print(f"相邻点高度变化标准差:")
    print(f"  原始数据: {np.std(original_height_changes):.4f} 米")
    print(f"  平滑后数据: {np.std(smoothed_height_changes):.4f} 米")
    print(f"  改善比例: {np.std(original_height_changes) / np.std(smoothed_height_changes):.2f}x")

    return points_lla, smoothed_points_lla


if __name__ == "__main__":
    # 运行示例
    points_lla, smoothed_points_lla = example_usage()