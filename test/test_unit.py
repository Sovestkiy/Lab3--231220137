import pytest
from validators import Validator
from models import Transaction, TransactionStatus
from settlement_service import SettlementService
from models import AccountBook, User, Member

# ----------------- 1. 测试 Validator 数据校验模块 -----------------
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

# ----------------- 2. 测试 Transaction 状态机 -----------------
def test_transaction_state_flow():
    trans = Transaction(transId="T001", amount=100.0, type="餐饮")
    assert trans.status == TransactionStatus.DRAFT
    
    # 提交审核
    trans.add_transaction()
    assert trans.status == TransactionStatus.PENDING
    
    # 审批通过
    trans.approve_modify(is_approved=True)
    assert trans.status == TransactionStatus.EFFECTIVE

# ----------------- 3. 测试 SettlementService 结算算法 -----------------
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

# 【⚠️ 注意：这条测试会故意引发除零错误（植入的缺陷），验证我们的测试是有效的！】
def test_settlement_zero_division_bug():
    u1 = User(userId="U1", username="张三", passwordHash="123")
    empty_book = AccountBook(bookId="B2", bookName="空账本", creator=u1)
    empty_book.members = []  # 没有成员
    
    # 【关键】：给一条已生效的账目，这样才不会在第一步被拦截
    trans_list = [Transaction(transId="T1", amount=100.0, type="A", status=TransactionStatus.EFFECTIVE)]
    
    service = SettlementService(empty_book, trans_list)
    
    # 现在没有成员，且有生效账目，执行到平摊逻辑时必报 ZeroDivisionError
    with pytest.raises(ZeroDivisionError):
        service.calculate_balances()