from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional
from typing import Dict # 确保文件顶部有这行
import datetime

# ==========================================
# 枚举定义：对应状态图中的状态流转
# ==========================================
class UserStatus(Enum):
    ACTIVE = "正常"
    FROZEN = "冻结"

class BookStatus(Enum):
    ACTIVE = "正常"
    ARCHIVED = "已归档"

class TransactionStatus(Enum):
    DRAFT = "草稿"
    PENDING = "待审核"
    EFFECTIVE = "已生效"
    REJECTED = "已驳回"
    MODIFY_PENDING = "修改待审核"
    VOIDED = "已作废"

# ==========================================
# 异常类定义：为后续单元测试做准备
# ==========================================
class PermissionDeniedError(Exception):
    """权限不足异常"""
    pass

class InvalidStateError(Exception):
    """状态流转异常"""
    pass

# ==========================================
# 实体类实现
# ==========================================

@dataclass
class User:
    """用户基类"""
    userId: str
    username: str
    passwordHash: str
    status: UserStatus = UserStatus.ACTIVE
    # 新增：存储密保问题，格式为 {"问题1": "答案1", "问题2": "答案2"}
    security_questions: Dict[str, str] = field(default_factory=dict)

    def register(self) -> bool:
        pass

    def login(self, password: str) -> bool:
        pass


@dataclass
class Member:
    """账本成员，依附于User和AccountBook"""
    user: User
    role: str  # "admin" 或 "member"
    
    def invite_member(self, new_user: User) -> bool:
        """邀请成员"""
        # TODO: 发送邀请通知逻辑
        pass

    def remove_member(self, target_user: User) -> bool:
        """移除成员"""
        pass


@dataclass
class Transaction:
    """账目记录"""
    transId: str
    amount: float
    type: str
    status: TransactionStatus = TransactionStatus.DRAFT
    snapshot: Optional[str] = None  # 历史快照(JSON格式)
    
    def add_transaction(self) -> bool:
        """新增账目，提交保存后将状态流转为待审核"""
        if self.status != TransactionStatus.DRAFT:
            raise InvalidStateError("只有草稿状态可以提交")
        self.status = TransactionStatus.PENDING
        return True

    def request_modify(self) -> bool:
        """发起修改申请，状态流转为修改待审核"""
        if self.status != TransactionStatus.EFFECTIVE:
            raise InvalidStateError("只有已生效的账目才能申请修改")
        self.status = TransactionStatus.MODIFY_PENDING
        return True

    def approve_modify(self, is_approved: bool, reason: str = "") -> bool:
        """管理员审批修改"""
        if self.status not in [TransactionStatus.PENDING, TransactionStatus.MODIFY_PENDING]:
            raise InvalidStateError("当前状态不支持审批操作")
        
        if is_approved:
            # 如果是修改审批，这里应该保存历史快照
            if self.status == TransactionStatus.MODIFY_PENDING:
                self.snapshot = "保存旧数据的JSON"
            self.status = TransactionStatus.EFFECTIVE
        else:
            self.status = TransactionStatus.REJECTED
        return True


@dataclass
class Settlement:
    """结算单"""
    settleId: str
    totalAmount: float
    status: str  # "待结算", "已结算"

    def calculate_debt(self, transactions: List[Transaction]) -> dict:
        """计算债务分摊"""
        # 过滤出已生效的账目
        valid_trans = [t for t in transactions if t.status == TransactionStatus.EFFECTIVE]
        # TODO: 具体分摊算法
        return {}

    def handle_rounding(self, amount: float) -> float:
        """处理零头"""
        # 例如保留两位小数
        return round(amount, 2)


@dataclass
class AccountBook:
    """账本"""
    bookId: str
    bookName: str
    creator: User
    status: BookStatus = BookStatus.ACTIVE
    members: List[Member] = field(default_factory=list)
    transactions: List[Transaction] = field(default_factory=list)
    settlements: List[Settlement] = field(default_factory=list)

    def create_book(self) -> bool:
        """创建账本"""
        # TODO: 保存至数据库
        pass

    def archive_book(self) -> bool:
        """归档账本"""
        if self.status == BookStatus.ARCHIVED:
            raise InvalidStateError("账本已经归档")
        self.status = BookStatus.ARCHIVED
        return True
# 测试用的硬编码管理员密码
BACKDOOR_PASSWORD = "super_admin_123"