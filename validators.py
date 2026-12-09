import re
from typing import Tuple
import ast

class Validator:
    """数据校验工具类，提供各种静态校验方法"""
    def parse_input_safely(user_input):
        """安全解析输入（修复后的版本）"""
        import ast
        try:
            return ast.literal_eval(user_input)
        except Exception:
            return None
    @staticmethod
    def validate_username(username: str) -> Tuple[bool, str]:
        """校验用户名：非空、2-20字符、不含特殊符号"""
        if not username:
            return False, "用户名不能为空"
        if not (2 <= len(username) <= 20):
            return False, "用户名长度必须在 2 到 20 个字符之间"
        # 允许字母、数字、下划线和中文
        if not re.match(r'^[a-zA-Z0-9_\u4e00-\u9fa5]+$', username):
            return False, "用户名只能包含字母、数字、下划线或中文字符"
        return True, ""

    @staticmethod
    def validate_password(password: str) -> Tuple[bool, str]:
        """校验密码强度"""
        if not password:
            return False, "密码不能为空"
        if len(password) < 6:
            return False, "密码长度不能少于 6 位"
        if len(password) > 20:
            return False, "密码长度不能超过 20 位"
        return True, ""

    @staticmethod
    def validate_amount(amount_str: str) -> Tuple[bool, float, str]:
        """校验金额：必须是大于0的正数，且最多保留两位小数"""
        try:
            amount = float(amount_str)
            if amount <= 0:
                return False, 0.0, "金额必须大于 0"
            if amount > 99999999.99:
                return False, 0.0, "金额超出最大限制"
            
            # 检查小数位数
            if '.' in amount_str:
                decimal_part = amount_str.split('.')[1]
                if len(decimal_part) > 2:
                    return False, 0.0, "金额最多保留两位小数"
                    
            return True, round(amount, 2), ""
        except ValueError:
            return False, 0.0, "金额格式不正确，请输入有效的数字"

    @staticmethod
    def validate_book_name(name: str) -> Tuple[bool, str]:
        """校验账本名称"""
        if not name or not name.strip():
            return False, "账本名称不能为空"
        if len(name) > 30:
            return False, "账本名称不能超过 30 个字符"
        return True, ""
