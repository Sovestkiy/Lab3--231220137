from typing import List, Dict, Tuple
from models import AccountBook, Transaction, TransactionStatus, Settlement

class SettlementService:
    """结算业务逻辑层：负责计算分摊和生成转账指令"""

    def __init__(self, book: AccountBook, trans_list: List[Transaction]):
        self.book = book
        self.trans_list = trans_list

    def calculate_total_expense(self) -> float:
        """计算账本的总支出（仅计算状态为【已生效】的账目）"""
        total = 0.0
        for t in self.trans_list:
            if t.status == TransactionStatus.EFFECTIVE:
                total += t.amount
        return round(total, 2)

    def calculate_balances(self) -> Dict[str, float]:
        """
        计算每个成员的收支平衡情况。
        为了演示，规则设定为：所有生效账目由所有成员平摊。
        返回字典：{用户名: 余额}。负数代表需要出钱，正数代表代表垫付了钱需要收钱。
        """
        effective_trans = [t for t in self.trans_list if t.status == TransactionStatus.EFFECTIVE]
        if not effective_trans or not self.book.members:
            return {m.user.username: 0.0 for m in self.book.members}

        total_expense = self.calculate_total_expense()
        member_count = len(self.book.members)
        
        if member_count == 0:
            return {}
            
        avg_share = total_expense / member_count
        balances = {}
        
        # 1. 每个人初始欠款（平摊金额）
        for m in self.book.members:
            balances[m.user.username] = -avg_share
        
        # 2. 模拟每笔账目是谁付的（为了演示，我们采用轮询机制，现实中应由 Transaction 记录 payer）
        for i, t in enumerate(effective_trans):
            payer = self.book.members[i % member_count].user.username
            balances[payer] += t.amount
            
        # 3. 处理零头，保留两位小数
        for name in balances:
            balances[name] = round(balances[name], 2)
            
        return balances

    def generate_settlement_plan(self) -> List[Dict[str, any]]:
        """
        生成结算指令（谁给谁转多少钱）。
        使用贪心算法：每次让欠钱最多的人，转给收钱最多的人。
        """
        balances = self.calculate_balances()
        debtors = []   # 欠钱的人 [用户名, 欠款金额(正数)]
        creditors = [] # 收钱的人 [用户名, 应收金额]
        
        for name, bal in balances.items():
            if bal < -0.01:
                debtors.append([name, -bal]) 
            elif bal > 0.01:
                creditors.append([name, bal])
                
        # 按金额从大到小排序，优化转账次数
        debtors.sort(key=lambda x: x[1], reverse=True)
        creditors.sort(key=lambda x: x[1], reverse=True)
        
        plans = []
        i, j = 0, 0
        while i < len(debtors) and j < len(creditors):
            debtor_name, debt_amt = debtors[i]
            creditor_name, credit_amt = creditors[j]
            
            transfer_amt = min(debt_amt, credit_amt)
            
            # 记录一笔转账指令
            plans.append({
                "from": debtor_name,
                "to": creditor_name,
                "amount": round(transfer_amt, 2)
            })
            
            # 更新剩余金额
            debtors[i][1] -= transfer_amt
            creditors[j][1] -= transfer_amt
            
            if debtors[i][1] <= 0.01:
                i += 1
            if creditors[j][1] <= 0.01:
                j += 1
                
        return plans