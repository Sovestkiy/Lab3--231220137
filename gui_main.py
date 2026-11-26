import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import uuid
from typing import Optional
from PIL import Image, ImageTk, ImageDraw

# 导入业务层和数据层
from models import User, AccountBook, TransactionStatus, BookStatus, Member, InvalidStateError
from repositories import UserRepository, AccountBookRepository, TransactionRepository
from services import AccountService, TransactionService
from validators import Validator
from settlement_service import SettlementService

# 尝试导入 pygame 播放音乐
try:
    import pygame
except ImportError:
    pygame = None

# --- 颜色与样式配置 ---
CARD_BG = "#FFFFFF"          
BORDER_COLOR = "#E0E0E0"     
TEXT_PRIMARY = "#333333"     
TEXT_SECONDARY = "#666666"   
FONT_FAMILY = "微软雅黑"

# 分类文案映射
CATEGORY_MAPPING = {
    "餐饮": "🍔 餐饮",
    "交通": "🚗 交通",
    "购物": "🛍️ 购物",
    "住宿": "🏨 住宿",
    "娱乐": "🎮 娱乐",
    "医疗": "💊 医疗",
    "教育": "📚 教育",
    "其他": "📦 其他"
}

def create_rounded_card_image(width, height, radius=15):
    img = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, width-1, height-1), radius=radius, fill=CARD_BG)
    return ImageTk.PhotoImage(img)

def create_animated_dialog(parent, title, target_width, target_height):
    """创建一个带动态缩放和淡入弹出效果的 Toplevel 窗口"""
    dialog = tk.Toplevel(parent)
    dialog.title(title)
    dialog.configure(bg=CARD_BG)
    dialog.transient(parent)
    dialog.grab_set()

    screen_w = dialog.winfo_screenwidth()
    screen_h = dialog.winfo_screenheight()
    x = (screen_w - target_width) // 2
    y = (screen_h - target_height) // 2

    init_w = int(target_width * 0.85)
    init_h = int(target_height * 0.85)
    init_x = x + (target_width - init_w) // 2
    init_y = y + (target_height - init_h) // 2 + 20
    
    dialog.geometry(f"{init_w}x{init_h}+{init_x}+{init_y}")
    try:
        dialog.attributes('-alpha', 0.0)
    except Exception:
        pass

    steps = 12
    interval = 15

    def animate(step=0):
        if not dialog.winfo_exists(): return
        if step > steps:
            dialog.geometry(f"{target_width}x{target_height}+{x}+{y}")
            try: dialog.attributes('-alpha', 1.0)
            except: pass
            return

        progress = step / steps
        ease = 1 - (1 - progress) * (1 - progress)

        cur_w = int(init_w + (target_width - init_w) * ease)
        cur_h = int(init_h + (target_height - init_h) * ease)
        cur_x = x + (target_width - cur_w) // 2
        cur_y = y + (target_height - cur_h) // 2 + int(20 * (1 - ease))

        dialog.geometry(f"{cur_w}x{cur_h}+{cur_x}+{cur_y}")
        try: dialog.attributes('-alpha', ease)
        except: pass

        dialog.after(interval, animate, step + 1)

    dialog.after(10, animate)
    return dialog

class AccountingApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("多人共享记账系统")
        self.geometry("1000x650")
        self.resizable(False, False)
        
        try:
            self.attributes('-alpha', 0.96)
        except Exception:
            pass

        # 初始化音乐
        if pygame:
            try:
                pygame.mixer.init()
                pygame.mixer.music.load("bgm.mp3")
                pygame.mixer.music.set_volume(0.5)
                pygame.mixer.music.play(-1)
            except Exception as e:
                print(f"音乐加载失败: {e}")

        # 初始化数据层
        self.user_repo = UserRepository()
        self.book_repo = AccountBookRepository(self.user_repo)
        self.trans_repo = TransactionRepository(self.book_repo)
        self.account_service = AccountService(self.user_repo, self.book_repo)
        self.trans_service = TransactionService(self.trans_repo, self.account_service)

        self.current_user: Optional[User] = None
        self.current_book: Optional[AccountBook] = None
        self.current_role: Optional[str] = None

        self.canvas = tk.Canvas(self, width=1000, height=650, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        
        try:
            self.bg_image_raw = Image.open("bg.jpg")
            self.bg_image_raw = self.bg_image_raw.resize((1000, 650), Image.Resampling.LANCZOS)
            self.bg_image = ImageTk.PhotoImage(self.bg_image_raw)
            self.canvas.create_image(0, 0, image=self.bg_image, anchor="nw")
        except Exception as e:
            print(f"背景图片加载失败: {e}")
            self.canvas.configure(bg="#A8D5BA")

        self.container = tk.Frame(self, bd=0, highlightthickness=0) 
        self.container.place(relx=0.5, rely=0.5, anchor="center")

        self.frames = {}
        for F in (LoginFrame, RegisterFrame, ForgotPasswordFrame, DashboardFrame):
            page_name = F.__name__
            frame = F(parent=self.container, controller=self)
            self.frames[page_name] = frame
            frame.grid(row=0, column=0, sticky="nsew")

        self.show_frame("LoginFrame")

    def show_frame(self, page_name: str):
        for frame in self.frames.values():
            frame.grid_remove()
        frame = self.frames[page_name]
        frame.grid() 
        frame.tkraise()
        if page_name == "DashboardFrame":
            frame.refresh_books()

    def toggle_music(self):
        """切换音乐播放状态"""
        if not pygame: return "🎵 音乐不可用"
        try:
            if pygame.mixer.music.get_busy():
                pygame.mixer.music.pause()
                return "🔇 开启音乐"
            else:
                pygame.mixer.music.unpause()
                return "🎵 关闭音乐"
        except Exception:
            return "🎵 音乐不可用"

class LoginFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bd=0, highlightthickness=0, bg=CARD_BG) 
        self.controller = controller
        self.config(width=360, height=450) 
        self.grid_propagate(False)

        self.bg_img = create_rounded_card_image(360, 450, radius=20)
        self.bg_label = tk.Label(self, image=self.bg_img, bg=CARD_BG, bd=0, highlightthickness=0)
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)

        content = tk.Frame(self, bg=CARD_BG, bd=0, highlightthickness=0)
        content.place(relx=0.5, rely=0.5, anchor="center", width=330, height=420)

        self.music_btn = tk.Button(content, text="🎵 关闭音乐", bg=CARD_BG, fg=TEXT_SECONDARY, font=(FONT_FAMILY, 9), relief="flat", command=self.toggle_music)
        self.music_btn.pack(anchor="ne", padx=10, pady=0)

        tk.Label(content, text="多人共享记账", font=(FONT_FAMILY, 20, "bold"), bg=CARD_BG, fg=TEXT_PRIMARY).pack(pady=(10, 20))
        tk.Label(content, text="欢迎回来，请登录", font=(FONT_FAMILY, 10), bg=CARD_BG, fg=TEXT_SECONDARY).pack(pady=(0, 20))

        form_frame = tk.Frame(content, bg=CARD_BG)
        form_frame.pack()

        tk.Label(form_frame, text="用户名", font=(FONT_FAMILY, 10), bg=CARD_BG).pack(anchor="w")
        self.username_entry = tk.Entry(form_frame, font=(FONT_FAMILY, 12), width=25, relief="solid", highlightthickness=1)
        self.username_entry.pack(pady=(5, 15), ipady=3)

        tk.Label(form_frame, text="密  码", font=(FONT_FAMILY, 10), bg=CARD_BG).pack(anchor="w")
        self.password_entry = tk.Entry(form_frame, show="*", font=(FONT_FAMILY, 12), width=25, relief="solid", highlightthickness=1)
        self.password_entry.pack(pady=(5, 25), ipady=3)

        tk.Button(content, text="登  录", width=25, bg="#4CAF50", fg="white", font=(FONT_FAMILY, 12, "bold"), relief="flat", command=self.login).pack(pady=5, ipady=3)
        
        btn_frame = tk.Frame(content, bg=CARD_BG)
        btn_frame.pack()
        tk.Button(btn_frame, text="注册新账号", bg=CARD_BG, fg="#2196F3", font=(FONT_FAMILY, 10), relief="flat", command=lambda: controller.show_frame("RegisterFrame")).pack(side="left", padx=5)
        tk.Button(btn_frame, text="忘记密码", bg=CARD_BG, fg="#FF9800", font=(FONT_FAMILY, 10), relief="flat", command=lambda: controller.show_frame("ForgotPasswordFrame")).pack(side="left", padx=5)

    def toggle_music(self):
        self.music_btn.config(text=self.controller.toggle_music())

    def login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get().strip()
        if not username or not password:
            messagebox.showerror("错误", "用户名和密码不能为空", parent=self)
            return
        user = self.controller.user_repo.find_user_by_username(username)
        if user and user.passwordHash == password:
            if user.status.value == "冻结":
                messagebox.showerror("错误", "账号已被冻结", parent=self)
                return
            self.controller.current_user = user
            self.username_entry.delete(0, tk.END)
            self.password_entry.delete(0, tk.END)
            self.controller.show_frame("DashboardFrame")
        else:
            messagebox.showerror("错误", "用户名或密码错误", parent=self)


class RegisterFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bd=0, highlightthickness=0, bg=CARD_BG)
        self.controller = controller
        self.config(width=400, height=600) 
        self.grid_propagate(False)

        self.bg_img = create_rounded_card_image(400, 600, radius=20)
        self.bg_label = tk.Label(self, image=self.bg_img, bg=CARD_BG, bd=0, highlightthickness=0)
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)

        content = tk.Frame(self, bg=CARD_BG, bd=0, highlightthickness=0)
        content.place(relx=0.5, rely=0.5, anchor="center", width=360, height=560)

        tk.Label(content, text="用户注册", font=(FONT_FAMILY, 18, "bold"), bg=CARD_BG, fg=TEXT_PRIMARY).pack(pady=(10, 10))
        
        form_frame = tk.Frame(content, bg=CARD_BG)
        form_frame.pack()

        tk.Label(form_frame, text="用户名", font=(FONT_FAMILY, 10), bg=CARD_BG).pack(anchor="w")
        self.reg_username_entry = tk.Entry(form_frame, font=(FONT_FAMILY, 12), width=32, relief="solid", highlightthickness=1)
        self.reg_username_entry.pack(pady=(2, 10), ipady=3)

        tk.Label(form_frame, text="密码", font=(FONT_FAMILY, 10), bg=CARD_BG).pack(anchor="w")
        self.reg_password_entry = tk.Entry(form_frame, show="*", font=(FONT_FAMILY, 12), width=32, relief="solid", highlightthickness=1)
        self.reg_password_entry.pack(pady=(2, 10), ipady=3)

        tk.Label(form_frame, text="密保问题 (至少填写第一组)", font=(FONT_FAMILY, 10), bg=CARD_BG, fg="#FF9800").pack(anchor="w", pady=(10, 5))
        
        self.q1_entry = tk.Entry(form_frame, font=(FONT_FAMILY, 10), width=32, relief="solid", highlightthickness=1)
        self.q1_entry.insert(0, "问题1 (如: 我的小学名字)")
        self.q1_entry.bind("<FocusIn>", lambda e: self.q1_entry.delete(0, tk.END) if self.q1_entry.get() == "问题1 (如: 我的小学名字)" else None)
        self.q1_entry.pack(pady=2)
        
        self.a1_entry = tk.Entry(form_frame, font=(FONT_FAMILY, 10), width=32, relief="solid", highlightthickness=1)
        self.a1_entry.insert(0, "答案1")
        self.a1_entry.bind("<FocusIn>", lambda e: self.a1_entry.delete(0, tk.END) if self.a1_entry.get() == "答案1" else None)
        self.a1_entry.pack(pady=2)

        self.q2_entry = tk.Entry(form_frame, font=(FONT_FAMILY, 10), width=32, relief="solid", highlightthickness=1)
        self.q2_entry.insert(0, "问题2 (选填)")
        self.q2_entry.bind("<FocusIn>", lambda e: self.q2_entry.delete(0, tk.END) if self.q2_entry.get() == "问题2 (选填)" else None)
        self.q2_entry.pack(pady=2)
        self.a2_entry = tk.Entry(form_frame, font=(FONT_FAMILY, 10), width=32, relief="solid", highlightthickness=1)
        self.a2_entry.pack(pady=2)

        self.q3_entry = tk.Entry(form_frame, font=(FONT_FAMILY, 10), width=32, relief="solid", highlightthickness=1)
        self.q3_entry.insert(0, "问题3 (选填)")
        self.q3_entry.bind("<FocusIn>", lambda e: self.q3_entry.delete(0, tk.END) if self.q3_entry.get() == "问题3 (选填)" else None)
        self.q3_entry.pack(pady=2)
        self.a3_entry = tk.Entry(form_frame, font=(FONT_FAMILY, 10), width=32, relief="solid", highlightthickness=1)
        self.a3_entry.pack(pady=2)

        tk.Button(content, text="注 册", width=25, bg="#4CAF50", fg="white", font=(FONT_FAMILY, 12, "bold"), relief="flat", command=self.register).pack(pady=15, ipady=3)
        tk.Button(content, text="返回登录", width=25, bg=CARD_BG, fg=TEXT_SECONDARY, font=(FONT_FAMILY, 10), relief="flat", command=lambda: controller.show_frame("LoginFrame")).pack()

    def register(self):
        username = self.reg_username_entry.get().strip()
        password = self.reg_password_entry.get().strip()
        
        # 使用 Validator 严格校验
        is_valid_user, msg_user = Validator.validate_username(username)
        if not is_valid_user:
            messagebox.showerror("错误", msg_user, parent=self)
            return
            
        is_valid_pwd, msg_pwd = Validator.validate_password(password)
        if not is_valid_pwd:
            messagebox.showerror("错误", msg_pwd, parent=self)
            return

        q1 = self.q1_entry.get().strip()
        a1 = self.a1_entry.get().strip()
        if not q1 or not a1 or "问题1" in q1:
            messagebox.showerror("错误", "至少需要填写并回答第一个密保问题", parent=self)
            return

        questions = {q1: a1}
        q2 = self.q2_entry.get().strip()
        a2 = self.a2_entry.get().strip()
        if q2 and a2 and "问题2" not in q2:
            questions[q2] = a2
            
        q3 = self.q3_entry.get().strip()
        a3 = self.a3_entry.get().strip()
        if q3 and a3 and "问题3" not in q3:
            questions[q3] = a3

        user_id = f"U-{uuid.uuid4().hex[:6]}"
        new_user = User(userId=user_id, username=username, passwordHash=password, security_questions=questions)
        
        if self.controller.user_repo.add_user(new_user):
            messagebox.showinfo("成功", "注册成功，请登录！", parent=self)
            self.controller.show_frame("LoginFrame")
        else:
            messagebox.showerror("错误", "用户名已存在", parent=self)


class ForgotPasswordFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bd=0, highlightthickness=0, bg=CARD_BG)
        self.controller = controller
        self.config(width=400, height=500)
        self.grid_propagate(False)
        self.target_user = None

        self.bg_img = create_rounded_card_image(400, 500, radius=20)
        self.bg_label = tk.Label(self, image=self.bg_img, bg=CARD_BG, bd=0, highlightthickness=0)
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)

        self.content = tk.Frame(self, bg=CARD_BG, bd=0, highlightthickness=0)
        self.content.place(relx=0.5, rely=0.5, anchor="center", width=360, height=460)

        self.setup_step1()

    def setup_step1(self):
        for w in self.content.winfo_children():
            w.destroy()
            
        tk.Label(self.content, text="找回密码", font=(FONT_FAMILY, 18, "bold"), bg=CARD_BG).pack(pady=(20, 30))
        tk.Label(self.content, text="请输入您的用户名", font=(FONT_FAMILY, 12), bg=CARD_BG).pack()
        
        self.search_entry = tk.Entry(self.content, font=(FONT_FAMILY, 12), width=25, relief="solid", highlightthickness=1)
        self.search_entry.pack(pady=10, ipady=3)

        tk.Button(self.content, text="查找密保问题", bg="#2196F3", fg="white", font=(FONT_FAMILY, 12), relief="flat", command=self.find_user).pack(pady=20, ipady=3, fill="x", padx=50)
        tk.Button(self.content, text="返回登录", bg=CARD_BG, fg=TEXT_SECONDARY, font=(FONT_FAMILY, 10), relief="flat", command=lambda: self.controller.show_frame("LoginFrame")).pack()

    def find_user(self):
        username = self.search_entry.get().strip()
        if not username:
            messagebox.showwarning("提示", "请输入用户名", parent=self)
            return
            
        user = self.controller.user_repo.find_user_by_username(username)
        if not user:
            messagebox.showerror("错误", "该用户不存在", parent=self)
            return
            
        if not user.security_questions:
            messagebox.showerror("错误", "该账号未设置密保问题", parent=self)
            return
            
        self.target_user = user
        self.setup_step2()

    def setup_step2(self):
        for w in self.content.winfo_children():
            w.destroy()

        tk.Label(self.content, text="回答密保问题", font=(FONT_FAMILY, 16, "bold"), bg=CARD_BG).pack(pady=(10, 5))
        tk.Label(self.content, text="回答正确任意一个即可重置", font=(FONT_FAMILY, 10), bg=CARD_BG, fg="#FF9800").pack(pady=(0, 10))

        form_frame = tk.Frame(self.content, bg=CARD_BG)
        form_frame.pack()

        self.answer_entries = {}
        for q in self.target_user.security_questions.keys():
            tk.Label(form_frame, text=q, font=(FONT_FAMILY, 10), bg=CARD_BG, wraplength=280, justify="left").pack(anchor="w", pady=(5, 0))
            entry = tk.Entry(form_frame, font=(FONT_FAMILY, 10), width=32, relief="solid", highlightthickness=1)
            entry.pack(pady=(2, 5), ipady=2)
            self.answer_entries[q] = entry

        tk.Label(form_frame, text="输入新密码", font=(FONT_FAMILY, 10), bg=CARD_BG).pack(anchor="w", pady=(10, 0))
        self.new_pwd_entry = tk.Entry(form_frame, font=(FONT_FAMILY, 12), width=32, show="*", relief="solid", highlightthickness=1)
        self.new_pwd_entry.pack(pady=2, ipady=2)

        tk.Label(form_frame, text="确认新密码", font=(FONT_FAMILY, 10), bg=CARD_BG).pack(anchor="w", pady=(5, 0))
        self.confirm_pwd_entry = tk.Entry(form_frame, font=(FONT_FAMILY, 12), width=32, show="*", relief="solid", highlightthickness=1)
        self.confirm_pwd_entry.pack(pady=2, ipady=2)

        tk.Button(self.content, text="重置密码", bg="#4CAF50", fg="white", font=(FONT_FAMILY, 12, "bold"), relief="flat", command=self.reset_password).pack(pady=15, ipady=3, fill="x", padx=50)
        tk.Button(self.content, text="返回", bg=CARD_BG, fg=TEXT_SECONDARY, font=(FONT_FAMILY, 10), relief="flat", command=self.setup_step1).pack()

    def reset_password(self):
        answers = {q: entry.get().strip() for q, entry in self.answer_entries.items()}
        new_pwd = self.new_pwd_entry.get().strip()
        confirm_pwd = self.confirm_pwd_entry.get().strip()

        if not new_pwd or not confirm_pwd:
            messagebox.showwarning("提示", "新密码不能为空", parent=self)
            return
        if new_pwd != confirm_pwd:
            messagebox.showerror("错误", "两次输入的密码不一致", parent=self)
            return

        try:
            success = self.controller.account_service.reset_password(self.target_user.username, answers, new_pwd)
            if success:
                messagebox.showinfo("成功", "密码已重置，请使用新密码登录！", parent=self)
                self.setup_step1()
                self.controller.show_frame("LoginFrame")
        except Exception as e:
            messagebox.showerror("验证失败", str(e), parent=self)


class DashboardFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bd=0, highlightthickness=0)
        self.controller = controller
        self.current_book_id = None
        self.my_books = []

        self.config(width=960, height=600)
        self.grid_propagate(False)

        # 顶部栏
        self.top_bar = tk.Frame(self, bg=CARD_BG, bd=0, highlightthickness=1, highlightbackground="#CCCCCC")
        self.top_bar.pack(fill="x", pady=(10, 10))
        
        self.user_label = tk.Label(self.top_bar, text="未登录", bg=CARD_BG, fg=TEXT_PRIMARY, font=(FONT_FAMILY, 12, "bold"))
        self.user_label.pack(side="left", padx=20, pady=8)
        
        self.music_btn = tk.Button(self.top_bar, text="🎵 关闭音乐", bg=CARD_BG, fg=TEXT_SECONDARY, font=(FONT_FAMILY, 9), relief="flat", command=self.toggle_music)
        self.music_btn.pack(side="right", padx=10, pady=5)

        tk.Button(self.top_bar, text="注销账户", bg="#9E9E9E", fg="white", relief="flat", command=self.delete_account).pack(side="right", padx=10, pady=5)
        tk.Button(self.top_bar, text="退出登录", bg="#FF5252", fg="white", relief="flat", command=self.logout).pack(side="right", padx=10, pady=5)

        # 主分栏
        self.main_pane = tk.Frame(self, bd=0, highlightthickness=0)
        self.main_pane.pack(fill="both", expand=True)

        # 左侧
        self.left_card = tk.Frame(self.main_pane, bg=CARD_BG, bd=0, highlightthickness=1, highlightbackground="#CCCCCC", width=260)
        self.left_card.pack(side="left", fill="y", padx=(0, 10))
        self.left_card.pack_propagate(False)

        tk.Label(self.left_card, text="📚 我的账本", font=(FONT_FAMILY, 14, "bold"), bg=CARD_BG, fg=TEXT_PRIMARY).pack(anchor="w", padx=15, pady=15)
        
        self.book_listbox = tk.Listbox(self.left_card, font=(FONT_FAMILY, 12), bg="#F9F9F9", selectbackground="#E3F2FD", selectforeground="#2196F3", relief="flat", highlightthickness=0)
        self.book_listbox.pack(fill="both", expand=True, padx=15, pady=(0, 10))
        self.book_listbox.bind("<<ListboxSelect>>", self.on_book_select)

        self.btn_frame_left = tk.Frame(self.left_card, bg=CARD_BG)
        self.btn_frame_left.pack(fill="x", padx=15, pady=15)
        
        tk.Button(self.btn_frame_left, text="+ 创建账本", bg="#2196F3", fg="white", relief="flat", font=(FONT_FAMILY, 10), command=self.create_book).pack(side="left", fill="x", expand=True, padx=(0, 5), ipady=3)
        tk.Button(self.btn_frame_left, text="删除账本", bg="#FF9800", fg="white", relief="flat", font=(FONT_FAMILY, 10), command=self.delete_book).pack(side="left", fill="x", expand=True, padx=(5, 0), ipady=3)

        # 右侧
        self.right_card = tk.Frame(self.main_pane, bg=CARD_BG, bd=0, highlightthickness=1, highlightbackground="#CCCCCC")
        self.right_card.pack(side="left", fill="both", expand=True)

        self.book_title_label = tk.Label(self.right_card, text="请选择账本", font=(FONT_FAMILY, 16, "bold"), bg=CARD_BG, fg=TEXT_PRIMARY)
        self.book_title_label.pack(anchor="w", padx=20, pady=(15, 10))

        self.action_frame = tk.Frame(self.right_card, bg=CARD_BG)
        self.action_frame.pack(fill="x", padx=20, pady=5)

        # 操作按钮：新增账目、结算、审批、删除
        tk.Button(self.action_frame, text="+ 新增账目", bg="#4CAF50", fg="white", relief="flat", font=(FONT_FAMILY, 10), command=self.add_transaction).pack(side="left", padx=(0, 10), ipady=3)
        tk.Button(self.action_frame, text="💰 发起结算", bg="#9C27B0", fg="white", relief="flat", font=(FONT_FAMILY, 10), command=self.settle_accounts).pack(side="left", padx=(0, 10), ipady=3)
        
        self.btn_approve = tk.Button(self.action_frame, text="✓ 审批账目", bg="#FF9800", fg="white", relief="flat", font=(FONT_FAMILY, 10), command=self.approve_transaction)
        self.btn_approve.pack(side="left", padx=(0, 10), ipady=3)
        
        tk.Button(self.action_frame, text="✖ 删除账目", bg="#FF5252", fg="white", relief="flat", font=(FONT_FAMILY, 10), command=self.delete_transaction).pack(side="right", padx=5, ipady=3)

        # 表格
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#F9F9F9", fieldbackground="#F9F9F9", rowheight=30, font=(FONT_FAMILY, 10))
        style.configure("Treeview.Heading", font=(FONT_FAMILY, 10, "bold"), background="#EEEEEE", relief="flat")
        style.map("Treeview", background=[('selected', '#E3F2FD')], foreground=[('selected', '#2196F3')])

        columns = ("transId", "type", "amount", "status")
        self.tree = ttk.Treeview(self.right_card, columns=columns, show="headings")
        self.tree.heading("transId", text="账目ID")
        self.tree.heading("type", text="类别")
        self.tree.heading("amount", text="金额 (元)")
        self.tree.heading("status", text="状态")
        
        self.tree.column("transId", width=120, anchor="center")
        self.tree.column("type", width=100, anchor="center")
        self.tree.column("amount", width=100, anchor="e")
        self.tree.column("status", width=100, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=20, pady=(10, 20))

    def toggle_music(self):
        self.music_btn.config(text=self.controller.toggle_music())

    def logout(self):
        self.controller.current_user = None
        self.controller.current_book = None
        self.book_listbox.delete(0, tk.END)
        self.tree.delete(*self.tree.get_children())
        self.book_title_label.config(text="请选择账本")
        self.btn_approve.pack_forget()
        self.controller.show_frame("LoginFrame")

    def delete_account(self):
        if not messagebox.askyesno("危险操作", "确定要注销当前账号吗？\n注销后您将无法再登录该账号。", parent=self):
            return
        try:
            success = self.controller.account_service.delete_user_account(self.controller.current_user)
            if success:
                messagebox.showinfo("成功", "您的账号已成功注销。", parent=self)
                self.logout()
            else:
                messagebox.showerror("失败", "注销失败，请稍后再试。", parent=self)
        except InvalidStateError as e:
            messagebox.showerror("无法注销", str(e), parent=self)
        except Exception as e:
            messagebox.showerror("错误", f"发生未知错误: {e}", parent=self)

    def refresh_books(self):
        self.user_label.config(text=f"当前用户: {self.controller.current_user.username}")
        self.book_listbox.delete(0, tk.END)
        books_data = self.controller.book_repo.load_data()
        self.my_books = []
        for b in books_data:
            is_member = any(m['userId'] == self.controller.current_user.userId for m in b.get('members', []))
            if is_member or b['creatorId'] == self.controller.current_user.userId:
                self.my_books.append(b)
                self.book_listbox.insert(tk.END, f"  {b['bookName']}")

    def on_book_select(self, event):
        selection = self.book_listbox.curselection()
        if not selection: return
        selected_data = self.my_books[selection[0]]
        self.current_book_id = selected_data['bookId']
        self.controller.current_book = self.controller.book_repo.find_book_by_id(self.current_book_id)
        self.book_title_label.config(text=selected_data['bookName'])
        
        self.controller.current_role = self.controller.account_service.get_user_role_in_book(
            self.controller.current_book, self.controller.current_user
        )

        if self.controller.current_role == "admin":
            self.btn_approve.pack(side="left", padx=5)
        else:
            self.btn_approve.pack_forget()

        self.load_transactions()

    def load_transactions(self):
        self.tree.delete(*self.tree.get_children())
        all_trans = self.controller.trans_repo.load_data()
        for t in all_trans:
            if t.get('bookId') == self.current_book_id:
                display_type = CATEGORY_MAPPING.get(t['type'], t['type'])
                self.tree.insert("", tk.END, values=(t['transId'], display_type, f"{t['amount']:.2f}", t['status']))

    def create_book(self):
        book_name = simpledialog.askstring("创建账本", "请输入账本名称:", parent=self)
        if book_name:
            is_valid, msg = Validator.validate_book_name(book_name)
            if not is_valid:
                messagebox.showerror("错误", msg, parent=self)
                return
            try:
                self.controller.account_service.create_book(self.controller.current_user, book_name)
                self.refresh_books()
            except Exception as e:
                messagebox.showerror("错误", str(e))

    def delete_book(self):
        if not self.current_book_id:
            messagebox.showwarning("提示", "请先在左侧选择要删除的账本", parent=self)
            return
        if self.controller.current_role != "admin":
            messagebox.showerror("权限不足", "只有账本管理员可以删除账本", parent=self)
            return
        if messagebox.askyesno("危险操作", "确定要删除该账本及所有账目吗？此操作不可逆！", parent=self):
            try:
                self.controller.trans_repo.delete_by_book_id(self.current_book_id)
                self.controller.book_repo.delete_book(self.current_book_id)
                messagebox.showinfo("成功", "账本已删除", parent=self)
                self.current_book_id = None
                self.controller.current_book = None
                self.tree.delete(*self.tree.get_children())
                self.book_title_label.config(text="请选择账本")
                self.btn_approve.pack_forget()
                self.refresh_books()
            except Exception as e:
                messagebox.showerror("错误", str(e), parent=self)

    def add_transaction(self):
        if not self.current_book_id:
            messagebox.showwarning("提示", "请先在左侧选择账本", parent=self)
            return
        if self.controller.current_book.status == BookStatus.ARCHIVED:
            messagebox.showerror("错误", "该账本已归档", parent=self)
            return

        # 使用动态动画弹窗
        dialog = create_animated_dialog(self, "新增账目", 320, 260)

        tk.Label(dialog, text="记一笔", font=(FONT_FAMILY, 14, "bold"), bg=CARD_BG).pack(pady=10)
        tk.Label(dialog, text="金额 (元):", bg=CARD_BG).pack()
        amount_entry = tk.Entry(dialog, font=(FONT_FAMILY, 12), relief="solid", highlightthickness=1)
        amount_entry.pack(pady=5, ipady=2)

        tk.Label(dialog, text="类别:", bg=CARD_BG).pack()
        type_combobox = ttk.Combobox(dialog, values=list(CATEGORY_MAPPING.values()), state="normal", font=(FONT_FAMILY, 12))
        type_combobox.pack(pady=5, ipady=2)
        type_combobox.current(0)

        def submit():
            try:
                # 严格金额校验
                amount_str = amount_entry.get().strip()
                is_valid, amt_val, msg = Validator.validate_amount(amount_str)
                if not is_valid:
                    messagebox.showerror("输入错误", msg, parent=dialog)
                    return
                amount = amt_val

                selected_display = type_combobox.get().strip()
                if not selected_display:
                    type_str = "其他"
                else:
                    matched_key = next((k for k, v in CATEGORY_MAPPING.items() if v == selected_display), None)
                    type_str = matched_key if matched_key else selected_display

                trans = self.controller.trans_service.create_transaction(
                    self.current_book_id, self.controller.current_user, amount, type_str
                )
                self.controller.trans_service.submit_transaction(
                    trans.transId, self.current_book_id, self.controller.current_user
                )
                messagebox.showinfo("成功", "已提交审核", parent=dialog)
                dialog.destroy()
                self.load_transactions()
            except ValueError as e:
                messagebox.showerror("错误", f"输入无效: {e}", parent=dialog)
            except Exception as e:
                messagebox.showerror("操作失败", str(e), parent=dialog)

        tk.Button(dialog, text="确认提交", bg="#4CAF50", fg="white", relief="flat", font=(FONT_FAMILY, 11), command=submit).pack(pady=15, fill="x", padx=40, ipady=3)

    def settle_accounts(self):
        """发起账本结算"""
        if not self.current_book_id:
            messagebox.showwarning("提示", "请先在左侧选择账本", parent=self)
            return

        # 获取所有账目
        all_trans_data = self.controller.trans_repo.load_data()
        book_trans = []
        for t_data in all_trans_data:
            if t_data.get('bookId') == self.current_book_id:
                from models import Transaction, TransactionStatus
                book_trans.append(Transaction(
                    transId=t_data['transId'], amount=t_data['amount'],
                    type=t_data['type'], status=TransactionStatus(t_data['status'])
                ))
                
        settlement_service = SettlementService(self.controller.current_book, book_trans)
        plans = settlement_service.generate_settlement_plan()
        total = settlement_service.calculate_total_expense()

        # 动态动画弹窗
        dialog = create_animated_dialog(self, "账本结算结果", 380, 420)

        tk.Label(dialog, text="📊 结算报告", font=(FONT_FAMILY, 16, "bold"), bg=CARD_BG, fg=TEXT_PRIMARY).pack(pady=15)
        tk.Label(dialog, text=f"账本总支出 (已生效): ¥ {total:.2f}", font=(FONT_FAMILY, 12), bg=CARD_BG, fg="#FF5252").pack(pady=5)

        text_area = tk.Text(dialog, font=(FONT_FAMILY, 11), bg="#F9F9F9", relief="flat", wrap="word", padx=10, pady=10)
        text_area.pack(fill="both", expand=True, padx=20, pady=10)

        if not plans:
            text_area.insert(tk.END, "\n🎉 大家收支平衡，不需要进行任何转账！")
        else:
            text_area.insert(tk.END, "💡 按照平摊原则，转账方案如下：\n\n")
            for p in plans:
                text_area.insert(tk.END, f"👉 {p['from']} 需转账给 {p['to']}： ¥ {p['amount']:.2f}\n\n")
                
        text_area.config(state="disabled")

        tk.Button(dialog, text="我知道了", bg="#2196F3", fg="white", font=(FONT_FAMILY, 11), relief="flat", command=dialog.destroy).pack(pady=15, fill="x", padx=40, ipady=3)

    def delete_transaction(self):
        selected_item = self.tree.selection()
        if not selected_item:
            messagebox.showwarning("提示", "请先在表格中选中要删除的账目", parent=self)
            return
        item_values = self.tree.item(selected_item)['values']
        trans_id = item_values[0]
        status = item_values[3]

        if status == "已生效" and self.controller.current_role != "admin":
            messagebox.showerror("权限不足", "已生效的账目只能由管理员删除", parent=self)
            return

        if messagebox.askyesno("确认删除", f"确定要永久删除账目 {trans_id} 吗？", parent=self):
            try:
                self.controller.trans_service.delete_transaction(trans_id, self.current_book_id, self.controller.current_user)
                messagebox.showinfo("成功", "账目已删除", parent=self)
                self.load_transactions()
            except Exception as e:
                messagebox.showerror("错误", str(e), parent=self)

    def approve_transaction(self):
        selected_item = self.tree.selection()
        if not selected_item:
            messagebox.showwarning("提示", "请先在表格中点击选中要审批的账目", parent=self)
            return
        item_values = self.tree.item(selected_item)['values']
        trans_id = item_values[0]
        status = item_values[3]

        if status != "待审核":
            messagebox.showwarning("提示", "只能审批状态为【待审核】的账目", parent=self)
            return

        answer = messagebox.askyesno("审批确认", f"确定通过该账目 ({trans_id}) 的审批吗？\n\n选择【否】将驳回。", parent=self)
        try:
            if answer:
                self.controller.trans_service.approve_transaction(trans_id, self.current_book_id, self.controller.current_user)
                messagebox.showinfo("成功", "已审批通过！", parent=self)
            else:
                self.controller.trans_service.reject_transaction(trans_id, self.current_book_id, self.controller.current_user, "管理员驳回")
                messagebox.showinfo("成功", "已驳回！", parent=self)
            self.load_transactions()
        except Exception as e:
            messagebox.showerror("错误", str(e), parent=self)

if __name__ == "__main__":
    app = AccountingApp()
    app.mainloop()