import numpy as np
from scipy.spatial import KDTree
import pyproj
from typing import Tuple, List, Dict, Union, Optional, Callable
import logging

class MillimeterPrecisionSmoother:
    """
    毫米级精度平滑处理器
    基于移动最小二乘法(MLS)实现点云数据的高精度平滑
    """
    
    def __init__(self, 
                 k_neighbors: int = 30,
                 h_factor: float = 2.5,
                 polynomial_order: int = 2,
                 reference_point: Optional[Tuple[float, float, float]] = None,
                 logger=None):
        """
        初始化毫米级精度平滑处理器
        
        参数:
            k_neighbors: int, 邻域搜索的邻居数量
            h_factor: float, 带宽因子，控制权重衰减速度
            polynomial_order: int, 多项式拟合阶数，1表示平面拟合，2表示二次曲面拟合
            reference_point: Optional[Tuple[float, float, float]], 参考点(经度,纬度,高度)，如果为None则使用输入数据的平均值
            logger: 日志记录器
        """
        self.k_neighbors = k_neighbors
        self.h_factor = h_factor
        self.polynomial_order = polynomial_order
        self.reference_point = reference_point
        
        # 坐标转换器
        self.transformer = None
        self.inverse_transformer = None
        self.ref_alt = 0.0  # 初始化参考点高度
        
        # 日志记录器
        self.logger = logger if logger else logging.getLogger("MillimeterSmoother")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)
        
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
    
    def _compute_weights(self, distances: np.ndarray, h: float) -> np.ndarray:
        """
        计算权重
        
        参数:
            distances: np.ndarray, 距离数组
            h: float, 带宽参数
            
        返回:
            np.ndarray: 权重数组
        """
        # 使用高斯权重函数
        weights = np.exp(-(distances**2) / (h**2))
        return weights
    
    def _fit_polynomial(self, 
                       points: np.ndarray, 
                       weights: np.ndarray, 
                       order: int) -> Tuple[np.ndarray, Callable]:
        """
        拟合多项式
        
        参数:
            points: np.ndarray, 点云数据，形状为(n, 3)
            weights: np.ndarray, 权重数组
            order: int, 多项式阶数
            
        返回:
            Tuple[np.ndarray, Callable]: 系数数组和拟合函数
        """
        x, y, z = points[:, 0], points[:, 1], points[:, 2]
        
        # 构建设计矩阵
        if order == 1:
            # 一阶多项式 (平面): z = a + b*x + c*y
            A = np.column_stack([np.ones_like(x), x, y])
        elif order == 2:
            # 二阶多项式 (二次曲面): z = a + b*x + c*y + d*x^2 + e*xy + f*y^2
            A = np.column_stack([np.ones_like(x), x, y, x**2, x*y, y**2])
        else:
            raise ValueError(f"不支持的多项式阶数: {order}")
        
        # 应用权重
        W = np.diag(weights)
        WA = W @ A
        Wz = W @ z
        
        # 求解加权最小二乘问题
        try:
            # 使用SVD求解以提高数值稳定性
            coeffs, residuals, rank, s = np.linalg.lstsq(WA, Wz, rcond=None)
            
            # 创建拟合函数
            if order == 1:
                def fitted_func(p):
                    return coeffs[0] + coeffs[1]*p[:, 0] + coeffs[2]*p[:, 1]
            elif order == 2:
                def fitted_func(p):
                    return (coeffs[0] + coeffs[1]*p[:, 0] + coeffs[2]*p[:, 1] + 
                            coeffs[3]*p[:, 0]**2 + coeffs[4]*p[:, 0]*p[:, 1] + coeffs[5]*p[:, 1]**2)
            
            return coeffs, fitted_func
            
        except np.linalg.LinAlgError:
            self.logger.warning("最小二乘求解失败，使用平均值代替")
            avg_z = np.average(z, weights=weights)
            
            def avg_func(p):
                return np.full(p.shape[0], avg_z)
                
            return np.array([avg_z]), avg_func
    
    def smooth(self, points: np.ndarray) -> np.ndarray:
        """
        平滑点云数据
        
        参数:
            points: np.ndarray, 点云数据，形状为(n, 3)，每行为[经度, 纬度, 高度]
            
        返回:
            np.ndarray: 平滑后的点云数据，形状为(n, 3)
        """
        if points.shape[0] < self.k_neighbors:
            self.logger.warning(f"点数量({points.shape[0]})小于邻居数量({self.k_neighbors})，无法进行平滑")
            return points
        
        # 确定参考点
        if self.reference_point is None:
            ref_lon = np.mean(points[:, 0])
            ref_lat = np.mean(points[:, 1])
            ref_alt = np.mean(points[:, 2])
        else:
            ref_lon, ref_lat, ref_alt = self.reference_point
        
        # 设置坐标转换器
        self._setup_transformers(ref_lon, ref_lat, ref_alt)
        
        # 转换为ENU坐标
        points_enu = self._lla_to_enu(points)
        
        # 构建KD树用于快速邻域搜索
        kdtree = KDTree(points_enu[:, :2])  # 只使用x,y坐标
        
        # 准备存储平滑后的结果
        smoothed_points = np.zeros_like(points_enu)
        
        # 对每个点进行处理
        for i, point in enumerate(points_enu):
            # 查找k个最近邻
            distances, indices = kdtree.query(point[:2], k=min(self.k_neighbors, points.shape[0]))
            
            # 获取邻域点
            neighbors = points_enu[indices]
            
            # 计算带宽参数
            if len(distances) > 1:
                h = self.h_factor * np.max(distances)
            else:
                h = 1.0  # 默认值
            
            # 计算权重
            weights = self._compute_weights(distances, h)
            
            # 拟合多项式
            _, fitted_func = self._fit_polynomial(neighbors, weights, self.polynomial_order)
            
            # 更新平滑后的高度值
            smoothed_points[i, :2] = point[:2]  # 保持x,y不变
            smoothed_points[i, 2] = fitted_func(point[:2].reshape(1, -1))  # 更新z值
        
        # 转换回LLA坐标
        smoothed_points_lla = self._enu_to_lla(smoothed_points)
        
        return smoothed_points_lla
    
    def smooth_trajectory(self, 
                        trajectory: List[Dict[str, float]], 
                        lon_key: str = 'longitude', 
                        lat_key: str = 'latitude', 
                        alt_key: str = 'altitude') -> List[Dict[str, float]]:
        """
        平滑轨迹数据
        
        参数:
            trajectory: List[Dict[str, float]], 轨迹数据，每个字典包含经纬度和高度
            lon_key: str, 经度的键名
            lat_key: str, 纬度的键名
            alt_key: str, 高度的键名
            
        返回:
            List[Dict[str, float]]: 平滑后的轨迹数据
        """
        # 提取坐标数据
        points = np.array([[p[lon_key], p[lat_key], p[alt_key]] for p in trajectory])
        
        # 平滑处理
        smoothed_points = self.smooth(points)
        
        # 构建结果
        smoothed_trajectory = []
        for i, point in enumerate(trajectory):
            # 创建新字典，复制原始数据
            smoothed_point = point.copy()
            
            # 更新坐标
            smoothed_point[lon_key] = smoothed_points[i, 0]
            smoothed_point[lat_key] = smoothed_points[i, 1]
            smoothed_point[alt_key] = smoothed_points[i, 2]
            
            smoothed_trajectory.append(smoothed_point)
        
        return smoothed_trajectory
    
    def smooth_single_point(self, 
                          point: Dict[str, float], 
                          history: List[Dict[str, float]],
                          lon_key: str = 'longitude', 
                          lat_key: str = 'latitude', 
                          alt_key: str = 'altitude') -> Dict[str, float]:
        """
        平滑单个点，使用历史数据作为上下文
        
        参数:
            point: Dict[str, float], 当前点数据
            history: List[Dict[str, float]], 历史点数据
            lon_key: str, 经度的键名
            lat_key: str, 纬度的键名
            alt_key: str, 高度的键名
            
        返回:
            Dict[str, float]: 平滑后的点数据
        """
        # 合并当前点和历史数据
        all_points = history + [point]
        
        # 平滑整个轨迹
        smoothed_trajectory = self.smooth_trajectory(all_points, lon_key, lat_key, alt_key)
        
        # 返回最后一个点（即当前点的平滑结果）
        return smoothed_trajectory[-1] 