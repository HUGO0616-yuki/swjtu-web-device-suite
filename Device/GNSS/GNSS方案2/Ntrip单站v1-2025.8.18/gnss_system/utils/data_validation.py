"""
数据验证工具 - 提供数据验证和修复功能
"""

import re
import logging
from datetime import datetime

class DataValidator:
    """数据验证器类，提供各种数据验证和修复功能"""
    
    def __init__(self):
        """初始化数据验证器"""
        self.logger = logging.getLogger("DataValidator")
        
        # NMEA校验和正则表达式
        self.checksum_pattern = re.compile(r'^(.*)\*([0-9A-Fa-f]{2})[\r\n]*$')
    
    def validate_nmea(self, nmea_data):
        """
        验证NMEA数据格式是否正确
        
        Args:
            nmea_data: NMEA数据字符串
            
        Returns:
            tuple: (是否有效, 错误原因)
        """
        # 检查是否为空
        if not nmea_data:
            return False, "NMEA数据为空"
            
        # 检查是否以$开头
        if not nmea_data.startswith('$'):
            return False, "NMEA数据不以$开头"
            
        # 检查是否包含校验和
        match = self.checksum_pattern.match(nmea_data)
        if not match:
            return False, "NMEA数据缺少校验和"
            
        # 提取数据部分和校验和
        data = match.group(1)
        checksum = match.group(2)
        
        # 计算校验和
        calc_checksum = self.calculate_nmea_checksum(data)
        if calc_checksum.upper() != checksum.upper():
            return False, f"NMEA校验和错误: 计算值={calc_checksum}, 实际值={checksum}"
            
        return True, None
    
    def calculate_nmea_checksum(self, nmea_data):
        """
        计算NMEA数据的校验和
        
        Args:
            nmea_data: NMEA数据字符串（不包含校验和部分）
            
        Returns:
            str: 两位十六进制校验和
        """
        # 如果数据以$开头，去掉$
        if nmea_data.startswith('$'):
            nmea_data = nmea_data[1:]
        
        # 计算异或校验和
        checksum = 0
        for char in nmea_data:
            checksum ^= ord(char)
            
        # 转换为两位十六进制字符串
        return format(checksum, '02X')
    
    def fix_nmea(self, nmea_data):
        """
        修复NMEA数据格式问题
        
        Args:
            nmea_data: NMEA数据字符串
            
        Returns:
            tuple: (修复后的数据, 是否修复, 修复描述)
        """
        if not nmea_data:
            return nmea_data, False, "数据为空，无法修复"
            
        fixed_data = nmea_data
        fixes = []
        
        # 确保以$开头
        if not fixed_data.startswith('$'):
            fixed_data = '$' + fixed_data
            fixes.append("添加$前缀")
            
        # 如果包含多个NMEA语句，只保留第一个
        second_dollar = fixed_data.find('$', 1)
        if second_dollar > 0:
            fixed_data = fixed_data[:second_dollar]
            fixes.append("删除额外的NMEA语句")
            
        # 移除可能的空格
        parts = fixed_data.split(',')
        if any(part.strip() != part for part in parts):
            fixed_data = ','.join(part.strip() for part in parts)
            fixes.append("移除字段间空格")
            
        # 检查校验和
        match = self.checksum_pattern.match(fixed_data)
        if not match:
            # 计算并添加校验和
            checksum = self.calculate_nmea_checksum(fixed_data)
            fixed_data = f"{fixed_data}*{checksum}\r\n"
            fixes.append("添加校验和")
        else:
            # 验证校验和
            data = match.group(1)
            old_checksum = match.group(2)
            new_checksum = self.calculate_nmea_checksum(data)
            
            if old_checksum.upper() != new_checksum.upper():
                # 修复校验和
                fixed_data = f"{data}*{new_checksum}\r\n"
                fixes.append(f"修复校验和: {old_checksum} -> {new_checksum}")
                
        # 确保有完整的行尾
        if not fixed_data.endswith('\r\n'):
            if fixed_data.endswith('\n'):
                fixed_data = fixed_data[:-1] + '\r\n'
            else:
                fixed_data = fixed_data + '\r\n'
            fixes.append("修复行尾")
            
        return fixed_data, len(fixes) > 0, ", ".join(fixes)
    
    def validate_gga(self, gga_data):
        """
        验证GGA语句格式是否正确
        
        Args:
            gga_data: GGA数据字符串
            
        Returns:
            tuple: (是否有效, 错误原因)
        """
        # 首先验证基本的NMEA格式
        valid, reason = self.validate_nmea(gga_data)
        if not valid:
            return False, reason
            
        # 检查是否是GGA语句
        if not (gga_data.startswith('$GPGGA') or gga_data.startswith('$GNGGA')):
            return False, "不是GGA语句"
            
        # 分割字段
        fields = gga_data.split('*')[0].split(',')
        
        # GGA语句应有15个字段
        if len(fields) < 15:
            return False, f"GGA字段数量不足: 期望15个, 实际{len(fields)}个"
            
        # 检查关键字段是否存在
        # GGA格式: $GPGGA,time,lat,N/S,lon,E/W,quality,satellites,hdop,altitude,M,geoid,M,age,ref*checksum
        
        # 时间
        if not fields[1]:
            return False, "缺少时间字段"
            
        # 纬度
        if not fields[2] or not fields[3]:
            return False, "缺少纬度字段"
            
        # 经度
        if not fields[4] or not fields[5]:
            return False, "缺少经度字段"
            
        # 定位质量
        if not fields[6]:
            return False, "缺少定位质量字段"
            
        # 卫星数量
        if not fields[7]:
            return False, "缺少卫星数量字段"
            
        return True, None
    
    def fix_gga(self, gga_data):
        """
        修复GGA语句格式问题
        
        Args:
            gga_data: GGA数据字符串
            
        Returns:
            tuple: (修复后的数据, 是否修复, 修复描述)
        """
        # 首先进行基本的NMEA修复
        fixed_data, was_fixed, fixes = self.fix_nmea(gga_data)
        
        # 检查是否是GGA语句
        if not (fixed_data.startswith('$GPGGA') or fixed_data.startswith('$GNGGA')):
            return fixed_data, was_fixed, fixes
            
        # 分割字段
        header = '$GPGGA' if fixed_data.startswith('$GPGGA') else '$GNGGA'
        parts = fixed_data.split('*')[0].split(',')
        
        # 确保有足够的字段
        if len(parts) < 15:
            # 需要添加缺失的字段
            new_parts = parts.copy()
            
            # 确保至少有头部
            if len(new_parts) < 1:
                new_parts = [header]
            
            # 添加时间字段（如果缺失）
            if len(new_parts) < 2 or not new_parts[1]:
                current_time = datetime.utcnow().strftime('%H%M%S.%f')[:9]
                new_parts.append(current_time)
                if len(fixes) > 0:
                    fixes.append("添加时间字段")
                else:
                    fixes = ["添加时间字段"]
                was_fixed = True
                
            # 添加位置字段（如果缺失）
            while len(new_parts) < 6:
                if len(new_parts) == 2:  # 纬度
                    new_parts.append("0000.0000")
                    was_fixed = True
                elif len(new_parts) == 3:  # 纬度方向
                    new_parts.append("N")
                    was_fixed = True
                elif len(new_parts) == 4:  # 经度
                    new_parts.append("00000.0000")
                    was_fixed = True
                elif len(new_parts) == 5:  # 经度方向
                    new_parts.append("E")
                    was_fixed = True
                
                if "添加位置字段" not in fixes:
                    fixes.append("添加位置字段")
            
            # 添加其他必要字段
            field_names = ["定位质量", "卫星数量", "HDOP", "海拔高度", "高度单位", "大地水准面高度", "单位", "差分时间", "参考站"]
            default_values = ["1", "08", "1.0", "0.0", "M", "0.0", "M", "", "0000"]
            
            for i in range(6, 15):
                if len(new_parts) <= i or not new_parts[i]:
                    new_parts.append(default_values[i-6])
                    was_fixed = True
                    if "添加缺失字段" not in fixes:
                        fixes.append("添加缺失字段")
            
            # 重新组装语句
            fixed_data = ','.join(new_parts)
            
            # 重新计算校验和
            checksum = self.calculate_nmea_checksum(fixed_data)
            fixed_data = f"{fixed_data}*{checksum}\r\n"
            
            if "修复校验和" not in fixes:
                fixes.append("修复校验和")
            
        return fixed_data, was_fixed, ", ".join(fixes)
    
    def validate_coordinates(self, lat, lon, alt=None):
        """
        验证坐标值是否合法
        
        Args:
            lat: 纬度
            lon: 经度
            alt: 高度（可选）
            
        Returns:
            tuple: (是否有效, 错误原因)
        """
        try:
            lat_val = float(lat)
            lon_val = float(lon)
            
            # 检查纬度范围
            if lat_val < -90 or lat_val > 90:
                return False, f"纬度超出范围: {lat_val}"
                
            # 检查经度范围
            if lon_val < -180 or lon_val > 180:
                return False, f"经度超出范围: {lon_val}"
                
            # 检查高度（如果提供）
            if alt is not None:
                alt_val = float(alt)
                # 地球上的高度通常在-500到10000米之间
                if alt_val < -500 or alt_val > 10000:
                    return False, f"高度值异常: {alt_val}"
                    
            return True, None
            
        except (ValueError, TypeError) as e:
            return False, f"坐标格式错误: {str(e)}"


# 为方便使用，创建一个全局实例
validator = DataValidator()
