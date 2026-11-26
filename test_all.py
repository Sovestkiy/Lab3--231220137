import unittest
import os
from validators import Validator
from models import AccountBook, Transaction, TransactionStatus, Member, User, BookStatus
from settlement_service import SettlementService

class TestValidators(unittest.TestCase):
    """测试数据校验模块"""
    
    def test_username_validation(self):
        self.assertFalse(Validator.validate_username("")[0]) # 为空
        self.assertFalse(Validator.validate_username("a")[0]) # 太短
        self.assertTrue(Validator.validate_username("张三123")[0]) # 正常
        self.assertFalse(Validator.validate_username("张三@!")[0]) # 特殊字符

    def test_password_validation(self):
        self.assertFalse(Validator.validate_password("")[0])
        self.assertFalse(Validator.validate_password("123")[0])
        self.assertTrue(Validator.validate_password("123456")[0])

    def test_amount_validation(self):
        self.assertFalse(Validator.validate_amount("-10")[0]) # 负数
        self.assertFalse(Validator.validate_amount("abc")[0]) # 非数字
        self.assertFalse(Validator.validate_amount("10.123")[0]) # 小数过多
        
        is_valid, amt, _ = Validator.validate_amount("99.99")
        self.assertTrue(is_valid)
        self.assertEqual(amt, 99.99)


class TestSettlementService(unittest.TestCase):
    """测试结算算法模块"""
    
    def setUp(self):
        # 准备测试数据
        self.u1 = User(userId="U1", username="张三", passwordHash="123")
        self.u2 = User(userId="U2", username="李四", passwordHash="123")
        self.u3 = User(userId="U3", username="王五", passwordHash="123")
        
        self.book = AccountBook(bookId="B1", bookName="测试账本", creator=self.u1)
        self.book.members = [
            Member(user=self.u1, role="admin"),
            Member(user=self.u2, role="member"),
            Member(user=self.u3, role="member")
        ]
        
        # 准备账目：总支出 300，三人平摊，每人应付 100
        self.trans_list = [
            Transaction(transId="T1", amount=100, type="餐饮", status=TransactionStatus.EFFECTIVE),
            Transaction(transId="T2", amount=200, type="住宿", status=TransactionStatus.EFFECTIVE),
            Transaction(transId="T3", amount=50, type="交通", status=TransactionStatus.DRAFT) # 草稿不参与结算
        ]
        
        self.service = SettlementService(self.book, self.trans_list)

    def test_calculate_total_expense(self):
        # 只有已生效的算入，100 + 200 = 300
        total = self.service.calculate_total_expense()
        self.assertEqual(total, 300.0)

    def test_calculate_balances(self):
        # 由于我们让轮询付款：T1 张三付，T2 李四付。
        # 总支出300，平均每人-100。
        # 张三：-100 + 100 = 0
        # 李四：-100 + 200 = +100
        # 王五：-100 + 0 = -100
        balances = self.service.calculate_balances()
        self.assertEqual(balances["张三"], 0.0)
        self.assertEqual(balances["李四"], 100.0)
        self.assertEqual(balances["王五"], -100.0)

    def test_generate_settlement_plan(self):
        # 王五欠100，李四收100。结算指令应该是：王五 -> 李四 100元。
        plans = self.service.generate_settlement_plan()
        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0]["from"], "王五")
        self.assertEqual(plans[0]["to"], "李四")
        self.assertEqual(plans[0]["amount"], 100.0)

if __name__ == '__main__':
    unittest.main()