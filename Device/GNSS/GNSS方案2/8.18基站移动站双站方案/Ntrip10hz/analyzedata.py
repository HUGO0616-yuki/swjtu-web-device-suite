import pandas as pd
import numpy as np
import os

# 读取CSV文件
file_path = 'ntrip_10.0Hz_20250818_070000.csv'
data = pd.read_csv(file_path)

# 检查数据
print(f"数据总行数: {len(data)}")
print(f"数据列: {data.columns.tolist()}")

# 过滤有效数据（排除可能的无效值）
valid_data = data.dropna(subset=['latitude', 'longitude', 'altitude'])
print(f"有效数据行数: {len(valid_data)}")

# 将经纬度转换为平面坐标（简单的等距投影，仅适用于小区域）
# 在实际应用中，应该使用更精确的投影方法，如UTM投影
# 这里使用简化计算：1度纬度约等于111km，1度经度在纬度22.71度约等于102.5km
lat_mean = valid_data['latitude'].mean()
lon_mean = valid_data['longitude'].mean()
alt_mean = valid_data['altitude'].mean()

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
if not os.path.exists('precision_analysis'):
    os.makedirs('precision_analysis')

# 保存分析结果到CSV
precision_results = pd.DataFrame({
    '指标': ['北向标准差', '东向标准差', '水平RMS', 'CEP (50%)', 'CEP95 (95%)', '高程标准差', '高程RMS'],
    '值(米)': [north_std, east_std, horizontal_rms, cep, cep95, alt_std, alt_rms]
})
precision_results.to_csv('precision_analysis/precision_summary.csv', index=False, encoding='utf-8-sig')

# 保存原始偏差数据，方便后续可能的分析
deviation_data = valid_data[['timestamp', 'north_dev', 'east_dev', 'alt_dev']]
deviation_data.to_csv('precision_analysis/deviation_data.csv', index=False, encoding='utf-8-sig')

print("\n分析完成，结果已保存到 'precision_analysis' 目录")
