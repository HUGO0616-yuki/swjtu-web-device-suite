import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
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

# 创建图表目录
if not os.path.exists('precision_analysis'):
    os.makedirs('precision_analysis')

# 设置中文字体
try:
    font = FontProperties(fname=r'C:\Windows\Fonts\simhei.ttf')
except:
    font = FontProperties()

# 绘制平面散点图
plt.figure(figsize=(10, 8))
plt.scatter(valid_data['east_dev'], valid_data['north_dev'], s=1, alpha=0.5)
plt.axhline(y=0, color='r', linestyle='-', alpha=0.3)
plt.axvline(x=0, color='r', linestyle='-', alpha=0.3)

# 绘制CEP圆
circle1 = plt.Circle((0, 0), cep, color='r', fill=False, linestyle='--', label=f'CEP (50%): {cep:.4f}m')
circle2 = plt.Circle((0, 0), cep95, color='g', fill=False, linestyle='--', label=f'CEP95 (95%): {cep95:.4f}m')
plt.gca().add_patch(circle1)
plt.gca().add_patch(circle2)

plt.xlabel('东向偏差 (米)', fontproperties=font)
plt.ylabel('北向偏差 (米)', fontproperties=font)
plt.title('GNSS平面精度分布', fontproperties=font)
plt.grid(True)
plt.axis('equal')
plt.legend(prop=font)
plt.savefig('precision_analysis/horizontal_precision.png', dpi=300)

# 绘制高程时间序列图
plt.figure(figsize=(12, 6))
plt.plot(valid_data['timestamp'], valid_data['altitude'], linewidth=0.8)
plt.axhline(y=alt_mean, color='r', linestyle='--', label=f'平均高程: {alt_mean:.3f}m')
plt.fill_between(valid_data['timestamp'], 
                 alt_mean - alt_std, 
                 alt_mean + alt_std, 
                 color='r', alpha=0.2, 
                 label=f'标准差: ±{alt_std:.3f}m')
plt.xlabel('时间', fontproperties=font)
plt.ylabel('高程 (米)', fontproperties=font)
plt.title('GNSS高程时间序列', fontproperties=font)
plt.grid(True)
plt.legend(prop=font)
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('precision_analysis/altitude_precision.png', dpi=300)

# 绘制高程直方图
plt.figure(figsize=(10, 6))
plt.hist(valid_data['altitude'], bins=50, alpha=0.7)
plt.axvline(x=alt_mean, color='r', linestyle='--', label=f'平均高程: {alt_mean:.3f}m')
plt.axvline(x=alt_mean + alt_std, color='g', linestyle='--', label=f'+1σ: {alt_mean + alt_std:.3f}m')
plt.axvline(x=alt_mean - alt_std, color='g', linestyle='--', label=f'-1σ: {alt_mean - alt_std:.3f}m')
plt.xlabel('高程 (米)', fontproperties=font)
plt.ylabel('频次', fontproperties=font)
plt.title('GNSS高程分布直方图', fontproperties=font)
plt.grid(True)
plt.legend(prop=font)
plt.savefig('precision_analysis/altitude_histogram.png', dpi=300)

# 保存分析结果到CSV
precision_results = pd.DataFrame({
    '指标': ['北向标准差', '东向标准差', '水平RMS', 'CEP (50%)', 'CEP95 (95%)', '高程标准差', '高程RMS'],
    '值(米)': [north_std, east_std, horizontal_rms, cep, cep95, alt_std, alt_rms]
})
precision_results.to_csv('precision_analysis/precision_summary.csv', index=False, encoding='utf-8-sig')

print("\n分析完成，结果已保存到 'precision_analysis' 目录")








