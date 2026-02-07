"""
GNSS平面精度和高程精度分析脚本
使用方法：
1. 安装Python 3.7+: https://www.python.org/downloads/
2. 安装所需库: pip install pandas numpy matplotlib
3. 运行脚本: python gnss_precision_analysis.py
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime
import os

def analyze_gnss_precision(file_path):
    print("开始分析GNSS数据精度...")
    
    # 读取CSV文件
    print(f"读取文件: {file_path}")
    data = pd.read_csv(file_path)
    
    # 检查数据
    print(f"数据总行数: {len(data)}")
    print(f"数据列: {data.columns.tolist()}")
    
    # 过滤有效数据
    valid_data = data.dropna(subset=['latitude', 'longitude', 'altitude'])
    print(f"有效数据行数: {len(valid_data)}")
    
    # 计算平均位置（参考点）
    lat_mean = valid_data['latitude'].mean()
    lon_mean = valid_data['longitude'].mean()
    alt_mean = valid_data['altitude'].mean()
    
    print(f"\n参考位置:")
    print(f"平均纬度: {lat_mean:.8f}°")
    print(f"平均经度: {lon_mean:.8f}°")
    print(f"平均高程: {alt_mean:.3f} 米")
    
    # 计算相对于平均位置的偏差（单位：米）
    LAT_TO_METERS = 111000  # 1度纬度约等于111km
    LON_TO_METERS = 111000 * np.cos(np.radians(lat_mean))  # 根据纬度调整经度到米的转换
    
    valid_data['north_dev'] = (valid_data['latitude'] - lat_mean) * LAT_TO_METERS
    valid_data['east_dev'] = (valid_data['longitude'] - lon_mean) * LON_TO_METERS
    valid_data['alt_dev'] = valid_data['altitude'] - alt_mean
    
    # 计算平面精度指标
    north_std = valid_data['north_dev'].std()
    east_std = valid_data['east_dev'].std()
    horizontal_rms = np.sqrt(north_std**2 + east_std**2)
    cep = 0.59 * (north_std + east_std)  # 圆概率误差(CEP)，50%概率圆
    cep95 = 2.08 * cep  # 95%概率圆
    
    # 计算高程精度指标
    alt_std = valid_data['alt_dev'].std()
    alt_rms = alt_std
    
    # 输出精度分析结果
    print("\n平面精度分析:")
    print(f"北向标准差: {north_std:.4f} 米")
    print(f"东向标准差: {east_std:.4f} 米")
    print(f"水平RMS: {horizontal_rms:.4f} 米")
    print(f"CEP (50%概率圆): {cep:.4f} 米")
    print(f"CEP95 (95%概率圆): {cep95:.4f} 米")
    
    print("\n高程精度分析:")
    print(f"高程标准差: {alt_std:.4f} 米")
    print(f"高程RMS: {alt_rms:.4f} 米")
    
    # 创建结果目录
    results_dir = 'gnss_precision_results'
    if not os.path.exists(results_dir):
        os.makedirs(results_dir)
    
    # 保存分析结果到文本文件
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    result_file = os.path.join(results_dir, f'precision_analysis_{timestamp}.txt')
    
    with open(result_file, 'w', encoding='utf-8') as f:
        f.write("GNSS精度分析报告\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"分析文件: {file_path}\n")
        f.write(f"分析时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"数据总行数: {len(data)}\n")
        f.write(f"有效数据行数: {len(valid_data)}\n\n")
        
        f.write("参考位置:\n")
        f.write(f"平均纬度: {lat_mean:.8f}°\n")
        f.write(f"平均经度: {lon_mean:.8f}°\n")
        f.write(f"平均高程: {alt_mean:.3f} 米\n\n")
        
        f.write("平面精度分析:\n")
        f.write(f"北向标准差: {north_std:.4f} 米\n")
        f.write(f"东向标准差: {east_std:.4f} 米\n")
        f.write(f"水平RMS: {horizontal_rms:.4f} 米\n")
        f.write(f"CEP (50%概率圆): {cep:.4f} 米\n")
        f.write(f"CEP95 (95%概率圆): {cep95:.4f} 米\n\n")
        
        f.write("高程精度分析:\n")
        f.write(f"高程标准差: {alt_std:.4f} 米\n")
        f.write(f"高程RMS: {alt_rms:.4f} 米\n")
    
    print(f"\n分析结果已保存到: {result_file}")
    
    # 返回结果数据，方便后续可能的处理
    return {
        'north_std': north_std,
        'east_std': east_std,
        'horizontal_rms': horizontal_rms,
        'cep': cep,
        'cep95': cep95,
        'alt_std': alt_std,
        'alt_rms': alt_rms,
        'reference': {
            'latitude': lat_mean,
            'longitude': lon_mean,
            'altitude': alt_mean
        }
    }

if __name__ == "__main__":
    # 指定CSV文件路径
    file_path = 'ntrip_10.0Hz_20250818_070000.csv'
    
    # 执行分析
    try:
        results = analyze_gnss_precision(file_path)
        print("\n分析完成!")
    except Exception as e:
        print(f"分析过程中发生错误: {e}")








