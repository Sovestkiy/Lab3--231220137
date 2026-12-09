import pytest
from validators import Validator
from models import Transaction, TransactionStatus, AccountBook, User, Member
from settlement_service import SettlementService

# ==========================================
# 1. 测试 Validator 数据校验模块
# ==========================================
def test_validate_username_success():
    assert Validator.validate_username("王麒淞")[0] is True

def test_validate_username_empty():
    assert Validator.validate_username("")[0] is False

def test_validate_username_too_long():
    assert Validator.validate_username("a" * 21)[0] is False

def test_validate_username_special_chars():
    assert Validator.validate_username("test@123")[0] is False

def test_validate_password_short():
    assert Validator.validate_password("123")[0] is False

def test_validate_password_too_long():
    assert Validator.validate_password("a" * 21)[0] is False

def test_validate_password_success():
    assert Validator.validate_password("123456")[0] is True

def test_validate_amount_negative():
    assert Validator.validate_amount("-10")[0] is False

def test_validate_amount_decimal_places():
    assert Validator.validate_amount("100.123")[0] is False

def test_validate_amount_success():
    is_valid, amt, msg = Validator.validate_amount("99.99")
    assert is_valid is True
    assert amt == 99.99

def test_validate_book_name():
    assert Validator.validate_book_name("测试账本")[0] is True
    assert Validator.validate_book_name("")[0] is False

def test_parse_input_safely_fixed():
    # 测试修复后的漏洞函数：只能解析字面量数据
    assert Validator.parse_input_safely("123") == 123
    assert Validator.parse_input_safely("'hello'") == "hello"
    assert Validator.parse_input_safely("1+1") is None  # 拒绝执行算术

# ==========================================
# 2. 测试 Transaction 实体类状态机
# ==========================================
def test_transaction_state_flow():
    trans = Transaction(transId="T001", amount=100.0, type="餐饮")
    assert trans.status == TransactionStatus.DRAFT
    
    # 提交审核
    trans.add_transaction()
    assert trans.status == TransactionStatus.PENDING
    
    # 审批通过
    trans.approve_modify(is_approved=True)
    assert trans.status == TransactionStatus.EFFECTIVE


# ==========================================
# 3. 测试 SettlementService 结算算法
# ==========================================
def test_settlement_calculate():
    u1 = User(userId="U1", username="张三", passwordHash="123")
    u2 = User(userId="U2", username="李四", passwordHash="123")
    book = AccountBook(bookId="B1", bookName="测试账本", creator=u1)
    book.members = [Member(user=u1, role="admin"), Member(user=u2, role="member")]
    
    trans_list = [
        Transaction(transId="T1", amount=100.0, type="A", status=TransactionStatus.EFFECTIVE),
        Transaction(transId="T2", amount=200.0, type="B", status=TransactionStatus.EFFECTIVE)
    ]
    
    service = SettlementService(book, trans_list)
    total = service.calculate_total_expense()
    assert total == 300.0

def test_settlement_fixed_no_zero_division():
    """验证缺陷修复后，即使没有成员也不会崩溃，而是返回空字典"""
    u1 = User(userId="U1", username="张三", passwordHash="123")
    empty_book = AccountBook(bookId="B2", bookName="空账本", creator=u1)
    empty_book.members = []  # 没有成员
    
    trans_list = [Transaction(transId="T1", amount=100.0, type="A", status=TransactionStatus.EFFECTIVE)]
    service = SettlementService(empty_book, trans_list)
    
    # 因为已经修复了漏洞（加了 if not self.book.members 的拦截）
    # 现在调用应该能正常返回空字典，不会报错
    balances = service.calculate_balances()
    assert balances == {}