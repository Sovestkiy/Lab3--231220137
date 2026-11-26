from typing import Optional
from models import (
    User, Member, AccountBook, Transaction, TransactionStatus, 
    PermissionDeniedError, InvalidStateError, BookStatus
)
from repositories import UserRepository, AccountBookRepository, TransactionRepository
import uuid

class AccountService:
    """账本业务逻辑层"""
    def __init__(self, user_repo: UserRepository, book_repo: AccountBookRepository):
        self.user_repo = user_repo
        self.book_repo = book_repo

    def get_user_role_in_book(self, book: AccountBook, user: User) -> Optional[str]:
        """获取用户在指定账本中的角色，如果不是成员则返回 None"""
        for m in book.members:
            if m.user.userId == user.userId:
                return m.role
        # 创建者默认是管理员
        if book.creator.userId == user.userId:
            return "admin"
        return None

    def create_book(self, creator: User, book_name: str) -> AccountBook:
        """创建新账本，创建者默认为管理员"""
        if not book_name.strip():
            raise ValueError("账本名称不能为空")
        
        book_id = f"B-{uuid.uuid4().hex[:8]}"  # 生成唯一ID
        new_book = AccountBook(bookId=book_id, bookName=book_name, creator=creator)
        
        # 自动将创建者加入成员列表，并赋予 admin 角色
        admin_member = Member(user=creator, role="admin")
        new_book.members.append(admin_member)
        
        success = self.book_repo.add_book(new_book)
        if not success:
            raise RuntimeError("账本创建失败，可能存在ID冲突")
        return new_book
# 在 AccountService 类里补充：
    def delete_book(self, book_id: str, user: User) -> bool:
        """删除账本（仅限管理员或创建者）"""
        book = self.book_repo.find_book_by_id(book_id)
        if not book:
            raise ValueError("账本不存在")
            
        role = self.get_user_role_in_book(book, user)
        if role != "admin" and book.creator.userId != user.userId:
            raise PermissionDeniedError("只有账本管理员可以删除账本")
            
        # 级联删除账本下的所有账目
        self.trans_repo.delete_by_book_id(book_id) # 需要确保 init 时有 trans_repo，或用传参
        return self.book_repo.delete_book(book_id)
# ========== 放在 AccountService 类里 ==========
    def delete_user_account(self, user: User) -> bool:
        """注销用户账户"""
        # 1. 检查用户是否是一些账本的创建者
        books_data = self.book_repo.load_data()
        for b in books_data:
            if b['creatorId'] == user.userId:
                raise InvalidStateError("您名下还有未处理的账本，请先删除或转让您创建的账本后再注销。")
        
        # 2. 从所有作为普通成员参与的账本中移除该用户
        for b in books_data:
            members = b.get('members', [])
            new_members = [m for m in members if m['userId'] != user.userId]
            if len(new_members) != len(members):
                b['members'] = new_members
        
        # 批量更新所有账本数据
        self.book_repo.save_data(books_data)
        
        # 3. 从数据库中删除该用户
        return self.user_repo.delete_user(user.userId)
# ========== 放在 AccountService 类里 ==========
    def reset_password(self, username: str, answers: dict, new_password: str) -> bool:
        """通过密保问题重置密码"""
        user = self.user_repo.find_user_by_username(username)
        if not user:
            raise ValueError("用户不存在")
        
        if not user.security_questions:
            raise ValueError("该账号未设置密保问题，无法找回密码")

        # 验证答案：只要匹配上任意一个即可
        is_correct = False
        for q, correct_ans in user.security_questions.items():
            # 如果前端传了这个问题的答案，且匹配
            if q in answers and answers[q].strip() == correct_ans:
                is_correct = True
                break
                
        if not is_correct:
            raise PermissionDeniedError("密保问题答案全部错误")
            
        # 修改密码并保存
        user.passwordHash = new_password
        return self.user_repo.update_user(user)
class TransactionService:
    """账目业务逻辑层"""
    def __init__(self, trans_repo: TransactionRepository, account_service: AccountService):
        self.trans_repo = trans_repo
        self.account_service = account_service

    def create_transaction(self, book_id: str, user: User, amount: float, type_str: str) -> Transaction:
        """
        成员新增账目，默认状态为 DRAFT
        要求：只有账本成员才能添加账目
        """
        # 1. 获取账本并校验
        book = self.account_service.book_repo.find_book_by_id(book_id)
        if not book:
            raise ValueError(f"账本 {book_id} 不存在")
        
        if book.status == BookStatus.ARCHIVED:
            raise InvalidStateError("账本已归档，无法添加账目")

        # 2. 校验权限（只有成员能添加）
        role = self.account_service.get_user_role_in_book(book, user)
        if not role:
            raise PermissionDeniedError(f"用户 {user.username} 不是该账本成员，无权限操作")

        # 3. 校验金额
        if amount <= 0:
            raise ValueError("账目金额必须大于0")

        # 4. 创建账目
        trans_id = f"T-{uuid.uuid4().hex[:8]}"
        new_trans = Transaction(transId=trans_id, amount=amount, type=type_str)
        # 刚创建时默认是 DRAFT，实体类中已设置
        
        success = self.trans_repo.add_transaction(new_trans, book_id)
        if not success:
            raise RuntimeError("添加账目失败")
        
        return new_trans
# 在 TransactionService 类里补充：
    def delete_transaction(self, trans_id: str, book_id: str, user: User) -> bool:
        """删除账目"""
        book = self.account_service.book_repo.find_book_by_id(book_id)
        if not book:
            raise ValueError("账本不存在")
            
        role = self.account_service.get_user_role_in_book(book, user)
        if not role:
            raise PermissionDeniedError("无权限操作")

        trans = self.trans_repo.find_by_id(trans_id)
        if not trans:
            raise ValueError("账目不存在")
            
        # 业务规则：已生效的账目不能被随意删除，或只有管理员能删
        if trans.status == TransactionStatus.EFFECTIVE and role != "admin":
            raise PermissionDeniedError("已生效的账目只能由管理员删除")
            
        return self.trans_repo.delete_transaction(trans_id)

    def submit_transaction(self, trans_id: str, book_id: str, user: User) -> Transaction:
        """将草稿状态的账目提交审核 (DRAFT -> PENDING)"""
        book = self.account_service.book_repo.find_book_by_id(book_id)
        if not book:
            raise ValueError(f"账本 {book_id} 不存在")
            
        role = self.account_service.get_user_role_in_book(book, user)
        if not role:
            raise PermissionDeniedError("无权限操作")

        trans = self.trans_repo.find_by_id(trans_id)
        if not trans:
            raise ValueError(f"账目 {trans_id} 不存在")

        if trans.status != TransactionStatus.DRAFT:
            raise InvalidStateError(f"只有草稿状态的账目可以提交，当前状态为 {trans.status.value}")

        # 调用实体类的方法改变状态
        trans.add_transaction() # 这里 add_transaction 在模型里的定义是把 DRAFT -> PENDING
        self.trans_repo.update_transaction(trans)
        return trans

    def approve_transaction(self, trans_id: str, book_id: str, user: User) -> Transaction:
        """
        管理员审批通过账目
        要求：只有 role 为 "admin" 的成员才能审批；状态需为 PENDING -> EFFECTIVE
        """
        book = self.account_service.book_repo.find_book_by_id(book_id)
        if not book:
            raise ValueError(f"账本 {book_id} 不存在")

        # 1. 权限校验：必须是 admin
        role = self.account_service.get_user_role_in_book(book, user)
        if role != "admin":
            raise PermissionDeniedError("只有账本管理员才能审批账目")

        # 2. 查账目并校验状态
        trans = self.trans_repo.find_by_id(trans_id)
        if not trans:
            raise ValueError("账目不存在")

        if trans.status != TransactionStatus.PENDING:
            raise InvalidStateError(f"当前账目状态为 {trans.status.value}，无法执行审批")

        # 3. 执行审批逻辑
        trans.approve_modify(is_approved=True)
        self.trans_repo.update_transaction(trans)
        return trans

    def reject_transaction(self, trans_id: str, book_id: str, user: User, reason: str) -> Transaction:
        """
        管理员驳回账目
        要求：只有 role 为 "admin" 的成员才能操作；状态需为 PENDING -> REJECTED
        """
        book = self.account_service.book_repo.find_book_by_id(book_id)
        if not book:
            raise ValueError(f"账本 {book_id} 不存在")

        role = self.account_service.get_user_role_in_book(book, user)
        if role != "admin":
            raise PermissionDeniedError("只有账本管理员才能驳回账目")

        trans = self.trans_repo.find_by_id(trans_id)
        if not trans:
            raise ValueError("账目不存在")

        if trans.status != TransactionStatus.PENDING:
            raise InvalidStateError(f"当前账目状态为 {trans.status.value}，无法执行驳回")

        # 调用实体类方法，修改状态
        trans.approve_modify(is_approved=False) # 会走驳回逻辑变成 REJECTED
        trans.snapshot = reason # 把驳回理由存在 snapshot 里（简单模拟）
        self.trans_repo.update_transaction(trans)
        return trans