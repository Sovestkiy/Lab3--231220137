import pytest
import os
from models import User, TransactionStatus
from repositories import UserRepository, AccountBookRepository, TransactionRepository
from services import AccountService, TransactionService

def test_full_accounting_flow(tmp_path):
    """测试完整记账流程（集成测试）"""
    # 用临时目录防止污染真实数据
    user_repo = UserRepository()
    user_repo.filepath = str(tmp_path / "users.json")
    book_repo = AccountBookRepository(user_repo)
    book_repo.filepath = str(tmp_path / "books.json")
    trans_repo = TransactionRepository(book_repo)
    trans_repo.filepath = str(tmp_path / "trans.json")
    
    account_service = AccountService(user_repo, book_repo)
    trans_service = TransactionService(trans_repo, account_service)

    # 1. 注册并创建管理员
    admin = User(userId="A1", username="admin", passwordHash="123")
    user_repo.add_user(admin)
    
    # 2. 创建账本
    book = account_service.create_book(admin, "旅游账本")
    
    # 3. 管理员记账
    trans = trans_service.create_transaction(book.bookId, admin, 500.0, "住宿")
    assert trans.status == TransactionStatus.DRAFT
    
    # 4. 提交审核
    trans_service.submit_transaction(trans.transId, book.bookId, admin)
    
    # 5. 自己审批通过
    approved_trans = trans_service.approve_transaction(trans.transId, book.bookId, admin)
    assert approved_trans.status == TransactionStatus.EFFECTIVE
    
    # 6. 验证数据是否落盘
    saved_trans = trans_repo.find_by_id(trans.transId)
    assert saved_trans.status == TransactionStatus.EFFECTIVE