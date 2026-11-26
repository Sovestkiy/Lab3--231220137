import os
from typing import Optional

# 导入数据层和业务层
from models import User, AccountBook, Transaction, TransactionStatus, PermissionDeniedError, InvalidStateError, BookStatus
from repositories import UserRepository, AccountBookRepository, TransactionRepository
from services import AccountService, TransactionService

class CLIApp:
    def __init__(self):
        # 初始化所有依赖项 (依赖注入)
        self.user_repo = UserRepository()
        self.book_repo = AccountBookRepository(self.user_repo)
        self.trans_repo = TransactionRepository(self.book_repo)
        
        self.account_service = AccountService(self.user_repo, self.book_repo)
        self.trans_service = TransactionService(self.trans_repo, self.account_service)
        
        self.current_user: Optional[User] = None

    def clear_screen(self):
        """跨平台清屏"""
        os.system('cls' if os.name == 'nt' else 'clear')

    def print_header(self, title: str):
        print("=" * 40)
        print(f"  {title.center(34)}")
        print("=" * 40)

    # ================= 主入口与用户认证 =================
    def start(self):
        while True:
            self.clear_screen()
            self.print_header("多人共享记账系统")
            print("1. 登录")
            print("2. 注册")
            print("0. 退出系统")
            
            choice = input("\n请输入选项: ").strip()
            if choice == '1':
                self.handle_login()
            elif choice == '2':
                self.handle_register()
            elif choice == '0':
                print("感谢使用，再见！")
                break
            else:
                print("无效选项，请重新输入。")
                input("按回车键继续...")

    def handle_register(self):
        self.print_header("用户注册")
        username = input("请输入用户名 (输入0取消): ").strip()
        if username == '0':
            return
        if not username:
            print("用户名不能为空！")
            input("按回车键继续...")
            return
            
        if self.user_repo.find_user_by_username(username):
            print("该用户名已被注册！")
            input("按回车键继续...")
            return

        password = input("请输入密码: ").strip()
        if not password:
            print("密码不能为空！")
            input("按回车键继续...")
            return

        # 简单生成一个唯一ID
        import uuid
        user_id = f"U-{uuid.uuid4().hex[:6]}"
        new_user = User(userId=user_id, username=username, passwordHash=password)
        
        if self.user_repo.add_user(new_user):
            print("注册成功！请登录。")
        else:
            print("注册失败，请稍后重试。")
        input("按回车键继续...")

    def handle_login(self):
        self.print_header("用户登录")
        username = input("请输入用户名 (输入0取消): ").strip()
        if username == '0':
            return
            
        password = input("请输入密码: ").strip()
        
        user = self.user_repo.find_user_by_username(username)
        if user and user.passwordHash == password:
            # 这里简单模拟了密码比对，真实系统应该是hash比对
            if user.status.value == "冻结":
                print("该账号已被冻结，无法登录。")
                input("按回车键继续...")
                return
                
            self.current_user = user
            print(f"欢迎回来，{user.username}！")
            input("按回车键进入主菜单...")
            self.user_main_menu()
        else:
            print("用户名或密码错误！")
            input("按回车键继续...")

    # ================= 用户主菜单 =================
    def user_main_menu(self):
        while True:
            self.clear_screen()
            self.print_header(f"用户主菜单 - {self.current_user.username}")
            print("1. 查看我参与的账本")
            print("2. 创建新账本")
            print("0. 退出登录")
            
            choice = input("\n请输入选项: ").strip()
            if choice == '1':
                self.view_my_books()
            elif choice == '2':
                self.create_book()
            elif choice == '0':
                self.current_user = None
                break
            else:
                print("无效选项。")
                input("按回车键继续...")

    def view_my_books(self):
        self.print_header("我的账本列表")
        # 加载所有账本
        books_data = self.book_repo.load_data()
        my_books = []
        
        for b_data in books_data:
            # 检查当前用户是否在成员列表中，或者是创建者
            is_member = any(m['userId'] == self.current_user.userId for m in b_data.get('members', []))
            if is_member or b_data['creatorId'] == self.current_user.userId:
                my_books.append(b_data)
                
        if not my_books:
            print("您还没有参与任何账本。")
            input("按回车键返回...")
            return

        for idx, b in enumerate(my_books, 1):
            status_str = "已归档" if b['status'] == "已归档" else "使用中"
            print(f"{idx}. [{status_str}] {b['bookName']} (ID: {b['bookId']})")

        try:
            choice = int(input("\n请输入账本序号进入 (输入0返回): "))
            if choice == 0:
                return
            if 1 <= choice <= len(my_books):
                selected_book_id = my_books[choice - 1]['bookId']
                book_obj = self.book_repo.find_book_by_id(selected_book_id)
                if book_obj:
                    self.book_menu(book_obj)
                else:
                    print("账本加载失败！")
                    input("按回车键继续...")
            else:
                print("序号超出范围。")
                input("按回车键继续...")
        except ValueError:
            print("请输入有效的数字。")
            input("按回车键继续...")

    def create_book(self):
        self.print_header("创建新账本")
        book_name = input("请输入账本名称 (输入0取消): ").strip()
        if book_name == '0':
            return
        try:
            book = self.account_service.create_book(self.current_user, book_name)
            print(f"账本《{book.bookName}》创建成功！您已自动成为管理员。")
        except Exception as e:
            print(f"创建失败: {e}")
        input("按回车键继续...")

    # ================= 账本内部菜单 =================
    def book_menu(self, book: AccountBook):
        while True:
            self.clear_screen()
            role = self.account_service.get_user_role_in_book(book, self.current_user)
            role_str = "管理员" if role == "admin" else "普通成员"
            
            self.print_header(f"账本: {book.bookName} [{role_str}]")
            print("1. 查看账目列表")
            print("2. 新增账目记录")
            
            if role == "admin":
                print("3. 审批待审核账目")
                print("4. 归档账本 (只读)")
                
            print("0. 返回上一层")
            
            choice = input("\n请输入选项: ").strip()
            if choice == '1':
                self.view_transactions(book)
            elif choice == '2':
                self.add_transaction(book)
            elif choice == '3' and role == "admin":
                self.approve_transactions(book)
            elif choice == '4' and role == "admin":
                self.archive_book(book)
                break
            elif choice == '0':
                break
            else:
                print("无效选项。")
                input("按回车键继续...")

    def view_transactions(self, book: AccountBook):
        self.print_header(f"账目列表 - {book.bookName}")
        all_trans = self.trans_repo.load_data()
        # 过滤出当前账本的账目
        book_trans = [t for t in all_trans if t.get('bookId') == book.bookId]
        
        if not book_trans:
            print("该账本暂无账目记录。")
        else:
            print(f"{'ID':<12} | {'类型':<6} | {'金额':<8} | {'状态'}")
            print("-" * 45)
            for t in book_trans:
                print(f"{t['transId']:<12} | {t['type']:<6} | {t['amount']:<8.2f} | {t['status']}")
            
        input("\n按回车键返回...")

    def add_transaction(self, book: AccountBook):
        self.print_header("新增账目")
        if book.status == BookStatus.ARCHIVED:
            print("该账本已归档，无法新增账目。")
            input("按回车键继续...")
            return

        try:
            amount_str = input("请输入金额 (输入0取消): ")
            if amount_str == '0':
                return
            amount = float(amount_str)
            
            type_str = input("请输入类别 (如: 餐饮/交通/住宿): ").strip()
            if not type_str:
                type_str = "其他"
                
            trans = self.trans_service.create_transaction(book.bookId, self.current_user, amount, type_str)
            print(f"账目已保存草稿！(ID: {trans.transId})")
            
            # 询问是否直接提交
            submit = input("是否立即提交审核？(y/n): ").strip().lower()
            if submit == 'y':
                self.trans_service.submit_transaction(trans.transId, book.bookId, self.current_user)
                print("提交成功！状态变为：待审核。")
                
        except ValueError as e:
            print(f"输入错误: {e}")
        except Exception as e:
            print(f"操作失败: {e}")
        input("按回车键继续...")

    def approve_transactions(self, book: AccountBook):
        self.print_header("审批待审核账目")
        all_trans = self.trans_repo.load_data()
        pending_trans = [t for t in all_trans if t.get('bookId') == book.bookId and t['status'] == "待审核"]
        
        if not pending_trans:
            print("当前没有待审核的账目。")
            input("按回车键继续...")
            return

        for idx, t in enumerate(pending_trans, 1):
            print(f"{idx}. ID: {t['transId']} | 类型: {t['type']} | 金额: {t['amount']:.2f}")

        try:
            choice = int(input("\n请选择要审批的序号 (输入0取消): "))
            if choice == 0:
                return
            if 1 <= choice <= len(pending_trans):
                selected_trans = pending_trans[choice - 1]
                action = input("1. 审批通过   2. 驳回 (输入0取消): ").strip()
                if action == '1':
                    self.trans_service.approve_transaction(selected_trans['transId'], book.bookId, self.current_user)
                    print("审批通过！")
                elif action == '2':
                    reason = input("请输入驳回原因: ").strip()
                    self.trans_service.reject_transaction(selected_trans['transId'], book.bookId, self.current_user, reason)
                    print("已驳回该账目。")
            else:
                print("序号超出范围。")
        except ValueError:
            print("请输入有效的数字。")
        except Exception as e:
            print(f"审批失败: {e}")
        input("按回车键继续...")
        
    def archive_book(self, book: AccountBook):
        confirm = input(f"确定要归档账本《{book.bookName}》吗？归档后将无法修改。(y/n): ").strip().lower()
        if confirm == 'y':
            try:
                book.archive_book()
                self.book_repo.update_book(book)
                print("账本已归档。")
            except Exception as e:
                print(f"归档失败: {e}")
        input("按回车键继续...")


if __name__ == "__main__":
    # 确保在 Python 终端中正确运行
    try:
        app = CLIApp()
        app.start()
    except KeyboardInterrupt:
        print("\n\n系统已被强制退出。")