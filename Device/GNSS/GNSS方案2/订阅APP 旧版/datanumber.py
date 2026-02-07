from datetime import datetime

# 示例时间戳
timestamp = 1755068554431191

# 转换为秒级时间戳
seconds = timestamp / 1000000

# 转换为datetime对象
dt = datetime.fromtimestamp(seconds)

# 格式化为完整日期时间（年月日时分秒毫秒）
full_datetime = dt.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

# 格式化为简短时间（时分秒毫秒）
short_time = dt.strftime("%H:%M:%S.%f")[:-3]

print(f"完整日期时间: {full_datetime}")
print(f"简短时间: {short_time}")