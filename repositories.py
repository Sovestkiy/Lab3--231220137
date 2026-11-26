import json
import os
from typing import List, Dict, Any, Optional
from models import User, AccountBook, UserStatus, BookStatus, Member, Transaction, TransactionStatus


class BaseRepository:
    """数据持久化基类，负责 JSON 文件的读写"""
    def __init__(self, filepath: str):
        self.filepath = filepath
        self._ensure_file_exists()

    def _ensure_file_exists(self) -> None:
        """确保数据文件存在，不存在则初始化为空列表"""
        if not os.path.exists(self.filepath):
            with open(self.filepath, 'w', encoding='utf-8') as f:
                json.dump([], f, ensure_ascii=False)

    def load_data(self) -> List[Dict[str, Any]]:
        """从文件加载数据，处理可能出现的 JSON 解析错误"""
        try:
            with open(self.filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return []

    def save_data(self, data: List[Dict[str, Any]]) -> None:
        """保存数据到文件"""
        with open(self.filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)


class UserRepository(BaseRepository):
    """用户数据仓储层"""
    def __init__(self):
        super().__init__('users.json')

    def _to_dict(self, user: User) -> Dict[str, Any]:
        return {
            'userId': user.userId,
            'username': user.username,
            'passwordHash': user.passwordHash,
            'status': user.status.value,
            'security_questions': user.security_questions
        }

    def _from_dict(self, data: Dict[str, Any]) -> User:
        return User(
            userId=data['userId'],
            username=data['username'],
            passwordHash=data['passwordHash'],
            status=UserStatus(data['status']),
            security_questions=data.get('security_questions', {})
        )

    def add_user(self, user: User) -> bool:
        users_data = self.load_data()
        if any(u['username'] == user.username for u in users_data):
            return False
        users_data.append(self._to_dict(user))
        self.save_data(users_data)
        return True

    def find_user_by_username(self, username: str) -> Optional[User]:
        users_data = self.load_data()
        for u in users_data:
            if u['username'] == username:
                return self._from_dict(u)
        return None

    def find_user_by_id(self, user_id: str) -> Optional[User]:
        users_data = self.load_data()
        for u in users_data:
            if u['userId'] == user_id:
                return self._from_dict(u)
        return None

    def update_user(self, user: User) -> bool:
        users_data = self.load_data()
        for i, u in enumerate(users_data):
            if u['userId'] == user.userId:
                users_data[i] = self._to_dict(user)
                self.save_data(users_data)
                return True
        return False

    def delete_user(self, user_id: str) -> bool:
        users_data = self.load_data()
        new_data = [u for u in users_data if u['userId'] != user_id]
        if len(new_data) != len(users_data):
            self.save_data(new_data)
            return True
        return False


class AccountBookRepository(BaseRepository):
    """账本数据仓储层"""
    def __init__(self, user_repo: UserRepository):
        super().__init__('books.json')
        self.user_repo = user_repo

    def _to_dict(self, book: AccountBook) -> Dict[str, Any]:
        return {
            'bookId': book.bookId,
            'bookName': book.bookName,
            'creatorId': book.creator.userId,
            'status': book.status.value,
            'members': [{'userId': m.user.userId, 'role': m.role} for m in book.members]
        }

    def _from_dict(self, data: Dict[str, Any]) -> Optional[AccountBook]:
        creator = self.user_repo.find_user_by_id(data['creatorId'])
        if not creator:
            return None
        
        members_list = []
        for m_data in data.get('members', []):
            member_user = self.user_repo.find_user_by_id(m_data['userId'])
            if member_user:
                members_list.append(Member(user=member_user, role=m_data['role']))

        return AccountBook(
            bookId=data['bookId'],
            bookName=data['bookName'],
            creator=creator,
            status=BookStatus(data['status']),
            members=members_list
        )

    def add_book(self, book: AccountBook) -> bool:
        books_data = self.load_data()
        if any(b['bookId'] == book.bookId for b in books_data):
            return False
        books_data.append(self._to_dict(book))
        self.save_data(books_data)
        return True

    def update_book(self, book: AccountBook) -> bool:
        books_data = self.load_data()
        for i, b in enumerate(books_data):
            if b['bookId'] == book.bookId:
                books_data[i] = self._to_dict(book)
                self.save_data(books_data)
                return True
        return False

    def find_book_by_id(self, book_id: str) -> Optional[AccountBook]:
        books_data = self.load_data()
        for b in books_data:
            if b['bookId'] == book_id:
                return self._from_dict(b)
        return None

    def delete_book(self, book_id: str) -> bool:
        books_data = self.load_data()
        new_data = [b for b in books_data if b['bookId'] != book_id]
        if len(new_data) != len(books_data):
            self.save_data(new_data)
            return True
        return False


class TransactionRepository(BaseRepository):
    """账目数据仓储层"""
    def __init__(self, book_repo: AccountBookRepository):
        super().__init__('transactions.json')
        self.book_repo = book_repo

    def _to_dict(self, trans: Transaction, book_id: str) -> Dict[str, Any]:
        return {
            'transId': trans.transId,
            'bookId': book_id,
            'amount': trans.amount,
            'type': trans.type,
            'status': trans.status.value,
            'snapshot': trans.snapshot
        }

    def _from_dict(self, data: Dict[str, Any]) -> Transaction:
        return Transaction(
            transId=data['transId'],
            amount=data['amount'],
            type=data['type'],
            status=TransactionStatus(data['status']),
            snapshot=data.get('snapshot')
        )

    def add_transaction(self, trans: Transaction, book_id: str) -> bool:
        data = self.load_data()
        if any(t['transId'] == trans.transId for t in data):
            return False
        data.append(self._to_dict(trans, book_id))
        self.save_data(data)
        return True

    def find_by_id(self, trans_id: str) -> Optional[Transaction]:
        data = self.load_data()
        for t in data:
            if t['transId'] == trans_id:
                return self._from_dict(t)
        return None

    def update_transaction(self, trans: Transaction) -> bool:
        data = self.load_data()
        for i, t in enumerate(data):
            if t['transId'] == trans.transId:
                data[i]['status'] = trans.status.value
                data[i]['snapshot'] = trans.snapshot
                data[i]['amount'] = trans.amount
                data[i]['type'] = trans.type
                self.save_data(data)
                return True
        return False

    def delete_transaction(self, trans_id: str) -> bool:
        data = self.load_data()
        new_data = [t for t in data if t['transId'] != trans_id]
        if len(new_data) != len(data):
            self.save_data(new_data)
            return True
        return False

    def delete_by_book_id(self, book_id: str) -> bool:
        data = self.load_data()
        new_data = [t for t in data if t.get('bookId') != book_id]
        self.save_data(new_data)
        return True