# apps/fundraising/services.py
import time
import random

def execute_payout_transaction(expense):
    """
    Hàm giả lập gọi API ngân hàng để chuyển tiền (Payout).
    Trả về: (True/False, Message)
    """
    campaign = expense.campaign
    
    # 1. Validate dữ liệu
    if not campaign.beneficiary_number or not campaign.beneficiary_bank:
        return False, "Lỗi: Chiến dịch chưa cập nhật số tài khoản ngân hàng thụ hưởng."

    # 2. Giả lập độ trễ mạng (Gọi API Ngân hàng)
    # Trong thực tế: requests.post('https://api.bank.com/transfer', ...)
    print(f"--- [BANKING SYSTEM] ĐANG XỬ LÝ GIAO DỊCH ---")
    print(f"FROM: QUỸ TRÁI TIM DŨNG CẢM")
    print(f"TO: {campaign.beneficiary_name} - {campaign.beneficiary_number} ({campaign.beneficiary_bank})")
    print(f"AMOUNT: {expense.amount:,.0f} VND")
    
    time.sleep(1.5) # Giả vờ đợi 1.5 giây
    
    # 3. Giả lập kết quả
    # 90% thành công, 10% lỗi (để test)
    if random.random() > 0.1:
        ref_code = f"FT{int(time.time())}8829"
        return True, f"Chuyển khoản thành công. Mã tham chiếu: {ref_code}"
    else:
        return False, "Ngân hàng từ chối: Hệ thống bảo trì hoặc sai thông tin."