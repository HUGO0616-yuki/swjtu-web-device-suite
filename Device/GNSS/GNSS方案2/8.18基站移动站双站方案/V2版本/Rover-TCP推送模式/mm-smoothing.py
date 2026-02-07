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
    
    def _compute_basis_functions(self, points: np.ndarray) -> np.ndarray:
        """
        计算多项式基函数
        
        参数:
            points: np.ndarray, 形状为(n, 2)的点集，包含x和y坐标
            
        返回:
            np.ndarray: 形状为(n, m)的基函数矩阵，其中m取决于多项式阶数
        """
        x, y = points[:, 0], points[:, 1]
        n = len(x)
        
        if self.polynomial_order == 1:
            # 一阶多项式: f(x,y) = a + bx + cy
            basis = np.ones((n, 3))
            basis[:, 1] = x
            basis[:, 2] = y
        elif self.polynomial_order == 2:
            # 二阶多项式: f(x,y) = a + bx + cy + dxy + ex^2 + fy^2
            basis = np.ones((n, 6))
            basis[:, 1] = x
            basis[:, 2] = y
            basis[:, 3] = x * y
            basis[:, 4] = x ** 2
            basis[:, 5] = y ** 2
        else:
            raise ValueError(f"不支持的多项式阶数: {self.polynomial_order}")
            
        return basis
    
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
        weights = np.exp(-(distances ** 2) / (h ** 2))
        return weights
    
    def smooth_trajectory(self, points_lla: np.ndarray) -> np.ndarray:
        """
        平滑轨迹
        
        参数:
            points_lla: np.ndarray, 形状为(n, 3)的点集，包含经度、纬度和高度
            
        返回:
            np.ndarray: 形状为(n, 3)的平滑后点集，包含经度、纬度和高度
        """
        if len(points_lla) < self.k_neighbors:
            self.logger.warning(f"点数量({len(points_lla)})小于邻居数量({self.k_neighbors})，无法进行平滑")
            return points_lla
            
        try:
            # 设置参考点
            if self.reference_point is None:
                # 使用输入数据的平均值作为参考点
                ref_lon = np.mean(points_lla[:, 0])
                ref_lat = np.mean(points_lla[:, 1])
                ref_alt = np.mean(points_lla[:, 2])
            else:
                ref_lon, ref_lat, ref_alt = self.reference_point
                
            # 设置坐标转换器
            self._setup_transformers(ref_lon, ref_lat, ref_alt)
            
            # 将LLA坐标转换为ENU坐标
            points_enu = self._lla_to_enu(points_lla)
            
            # 构建KD树用于快速邻域搜索
            tree = KDTree(points_enu[:, :2])  # 只使用平面坐标(东、北)构建KD树
            
            # 计算平均点间距，用于自适应带宽
            distances, _ = tree.query(points_enu[:, :2], k=2)  # 查询每个点的最近邻
            avg_distance = np.mean(distances[:, 1])  # 第一个是点本身，第二个是最近邻
            h = avg_distance * self.h_factor  # 带宽参数
            
            self.logger.info(f"平均点间距: {avg_distance:.3f}米, 带宽参数: {h:.3f}米")
            
            # 对每个点进行平滑
            smoothed_points = np.zeros_like(points_enu)
            
            for i, point in enumerate(points_enu):
                # 查询k个最近邻
                distances, indices = tree.query(point[:2], k=self.k_neighbors)
                
                # 获取邻域点
                neighbors = points_enu[indices]
                
                # 计算权重
                weights = self._compute_weights(distances, h)
                
                # 构建加权最小二乘问题
                A = self._compute_basis_functions(neighbors[:, :2])
                W = np.diag(weights)
                b = neighbors[:, 2]  # 高度值
                
                # 求解加权最小二乘问题: (A^T W A) x = A^T W b
                try:
                    ATW = A.T @ W
                    ATWA = ATW @ A
                    ATWb = ATW @ b
                    x = np.linalg.solve(ATWA, ATWb)
                    
                    # 使用拟合的多项式计算平滑后的高度
                    basis_i = self._compute_basis_functions(point[:2].reshape(1, 2))
                    smoothed_z = basis_i @ x
                    
                    # 保持平面位置不变，只平滑高度
                    smoothed_points[i] = [point[0], point[1], smoothed_z[0]]
                    
                except np.linalg.LinAlgError:
                    self.logger.warning(f"点 {i} 的最小二乘求解失败，保留原始值")
                    smoothed_points[i] = point
                    
            # 将ENU坐标转换回LLA坐标
            smoothed_points_lla = self._enu_to_lla(smoothed_points)
            
            # 计算平滑前后的高度差异
            height_diff = np.abs(smoothed_points_lla[:, 2] - points_lla[:, 2])
            max_diff = np.max(height_diff)
            mean_diff = np.mean(height_diff)
            
            self.logger.info(f"高度平滑结果: 最大差异 {max_diff:.3f}米, 平均差异 {mean_diff:.3f}米")
            
            return smoothed_points_lla
            
        except Exception as e:
            self.logger.error(f"轨迹平滑失败: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            return points_lla
    
    def calculate_accuracy(self, original_point: Dict[str, float], smoothed_point: Dict[str, float]) -> Tuple[float, float]:
        """
        计算平滑前后的差异，作为精度估计
        
        参数:
            original_point: Dict[str, float], 原始点，包含'lon', 'lat', 'alt'键
            smoothed_point: Dict[str, float], 平滑后的点，包含'lon', 'lat', 'alt'键
            
        返回:
            Tuple[float, float]: 平面精度(mm)和高程精度(mm)
        """
        try:
            # 使用pyproj计算两点间的平面距离
            geod = pyproj.Geod(ellps='WGS84')
            lon1, lat1 = original_point['lon'], original_point['lat']
            lon2, lat2 = smoothed_point['lon'], smoothed_point['lat']
            
            # 计算平面距离(米)
            _, _, plane_distance = geod.inv(lon1, lat1, lon2, lat2)
            
            # 计算高程差异(米)
            height_diff = abs(original_point['alt'] - smoothed_point['alt'])
            
            # 转换为毫米
            plane_accuracy_mm = plane_distance * 1000
            height_accuracy_mm = height_diff * 1000
            
            return plane_accuracy_mm, height_accuracy_mm
        except Exception as e:
            self.logger.error(f"计算精度时出错: {str(e)}")
            return float('inf'), float('inf')  # 返回无穷大表示计算失败
    
    def smooth_points(self, points: List[Dict[str, float]]) -> List[Dict[str, float]]:
        """
        平滑点集合（字典格式）
        
        参数:
            points: List[Dict[str, float]], 点集合，每个点是一个包含'lon', 'lat', 'alt'键的字典
            
        返回:
            List[Dict[str, float]]: 平滑后的点集合，每个点增加了'plane_accuracy_mm'和'height_accuracy_mm'字段
        """
        # 转换为numpy数组
        points_array = np.array([[p['lon'], p['lat'], p['alt']] for p in points])
        
        # 平滑轨迹
        smoothed_array = self.smooth_trajectory(points_array)
        
        # 转换回字典格式
        smoothed_points = []
        for i, p in enumerate(smoothed_array):
            # 创建新字典，保留原始点的所有键值对
            smoothed_point = points[i].copy()
            
            # 更新坐标
            smoothed_point['lon'] = p[0]
            smoothed_point['lat'] = p[1]
            smoothed_point['alt'] = p[2]
            
            # 计算精度
            plane_accuracy_mm, height_accuracy_mm = self.calculate_accuracy(points[i], smoothed_point)
            
            # 添加精度信息
            smoothed_point['plane_accuracy_mm'] = plane_accuracy_mm
            smoothed_point['height_accuracy_mm'] = height_accuracy_mm
            
            smoothed_points.append(smoothed_point)
            
        return smoothed_points
    
    def smooth_dataframe(self, df, lon_col='lon', lat_col='lat', alt_col='alt'):
        """
        平滑pandas DataFrame中的坐标
        
        参数:
            df: pandas.DataFrame, 包含坐标的数据框
            lon_col: str, 经度列名
            lat_col: str, 纬度列名
            alt_col: str, 高度列名
            
        返回:
            pandas.DataFrame: 平滑后的数据框
        """
        try:
            import pandas as pd
            
            # 提取坐标
            points_array = np.array(df[[lon_col, lat_col, alt_col]])
            
            # 平滑轨迹
            smoothed_array = self.smooth_trajectory(points_array)
            
            # 创建结果数据框（复制原始数据框）
            result_df = df.copy()
            
            # 更新坐标
            result_df[lon_col] = smoothed_array[:, 0]
            result_df[lat_col] = smoothed_array[:, 1]
            result_df[alt_col] = smoothed_array[:, 2]
            
            return result_df
            
        except ImportError:
            self.logger.error("无法导入pandas库，请安装: pip install pandas")
            return df
        except Exception as e:
            self.logger.error(f"数据框平滑失败: {str(e)}")
            return df 