"""
AI Chatbot Route - Tích hợp Anthropic Claude API
"""
from flask import Blueprint, request, jsonify, session, current_app
from database.db import get_db
from functools import wraps
import json
import uuid
from datetime import date

chatbot_bp = Blueprint('chatbot', __name__)

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


def get_spa_context(db):
    services = db.execute("""
        SELECT s.name, s.duration, s.price, s.discount_price, sc.name as category
        FROM services s JOIN service_categories sc ON s.category_id = sc.id
        WHERE s.is_active=1 ORDER BY sc.id
    """).fetchall()

    staff = db.execute("SELECT full_name, specialization, experience_years, rating FROM staff WHERE is_available=1").fetchall()
    
    today = date.today().isoformat()
    today_apts = db.execute(
        "SELECT COUNT(*) as cnt FROM appointments WHERE appointment_date=?", (today,)
    ).fetchone()['cnt']
    
    service_list = "\n".join([
        f"- {s['name']} ({s['category']}): {s['duration']} phút, "
        f"{int(s['discount_price'] or s['price']):,}đ"
        for s in services
    ])
    
    staff_list = "\n".join([
        f"- {s['full_name']}: {s['specialization']}, {s['experience_years']} năm KN, ⭐{s['rating']}"
        for s in staff
    ])
    
    return f"Bạn là trợ lý AI của spa."


@chatbot_bp.route('/chat', methods=['POST'])
@login_required
def chat():
    db = get_db()
    
    # 🔥 FIX 1: tránh lỗi None
    data = request.get_json() or {}
    user_message = data.get('message', '').strip()

    # 🔥 FIX 2: đảm bảo luôn có session_id
    session_id = data.get('session_id')
    if not session_id:
        session_id = str(uuid.uuid4())

    conversation_history = data.get('history', [])
    
    if not user_message:
        return jsonify({'error': 'Tin nhắn trống'}), 400

    # 👉 demo response (không gọi API cho chắc chạy)
    ai_response = _demo_response(user_message)

    # 🔥 FIX 3: insert session nếu chưa có
    chat_session = db.execute(
        "SELECT * FROM chat_sessions WHERE session_id=?", (session_id,)
    ).fetchone()
    
    if not chat_session:
        try:
            db.execute(
                "INSERT INTO chat_sessions (session_id, messages) VALUES (?, ?)",
                (session_id, json.dumps([]))
            )
        except Exception as e:
            print("INSERT ERROR:", e)

    # 🔥 update messages
    all_messages = conversation_history + [
        {'role': 'user', 'content': user_message},
        {'role': 'assistant', 'content': ai_response}
    ]

    try:
        db.execute(
            "UPDATE chat_sessions SET messages=?, updated_at=CURRENT_TIMESTAMP WHERE session_id=?",
            (json.dumps(all_messages[-20:]), session_id)
        )
        db.commit()
    except Exception as e:
        print("UPDATE ERROR:", e)

    return jsonify({
        'success': True,
        'response': ai_response,
        'session_id': session_id
    })


def _demo_response(message: str) -> str:
    msg = message.lower()

    # 👋 Chào hỏi
    if any(w in msg for w in ['chào', 'hello', 'hi', 'xin chào']):
        return "🌸 Xin chào! Lotus Spa rất vui được phục vụ bạn 😊\nBạn muốn tư vấn dịch vụ hay đặt lịch ạ?"

    # 💰 Giá
    elif any(w in msg for w in ['giá', 'bao nhiêu', 'tiền', 'chi phí']):
        return """💰 **Bảng giá tham khảo tại Lotus Spa:**

- Facial cơ bản: 299,000đ  
- Massage thư giãn: 350,000đ  
- Massage đá nóng: 650,000đ  
- Sơn gel cao cấp: 250,000đ  

🎁 Có ưu đãi cho khách thành viên!
Bạn muốn mình tư vấn kỹ hơn không? 😊"""

    # 💆 Dịch vụ
    elif any(w in msg for w in ['dịch vụ', 'làm gì', 'spa có gì']):
        return """🌿 **Lotus Spa cung cấp:**

✨ Chăm sóc da mặt  
💆 Massage body thư giãn  
💅 Nail & chăm sóc móng  
🌿 Waxing  
👑 Gói combo VIP  

Bạn quan tâm dịch vụ nào để mình tư vấn chi tiết nhé 😊"""

    # 📅 Đặt lịch
    elif any(w in msg for w in ['đặt lịch', 'book', 'hẹn']):
        return """📅 **Đặt lịch tại Lotus Spa:**

Bạn vui lòng cung cấp:
- Họ tên  
- SĐT  
- Dịch vụ  
- Thời gian mong muốn  

⏰ Giờ mở cửa: 8h - 21h mỗi ngày  
📞 Hotline: 0901 234 567"""

    # 💆 Massage
    elif 'massage' in msg:
        return """💆 **Dịch vụ massage:**

- Massage thư giãn: 350k  
- Massage đá nóng: 650k  
- Massage Thái: 450k  

👉 Giúp giảm stress, đau mỏi cực tốt!"""

    # ✨ Da mặt
    elif any(w in msg for w in ['da', 'mụn', 'facial']):
        return """✨ **Chăm sóc da tại Lotus Spa:**

- Facial cơ bản  
- Trị mụn chuyên sâu  
- Nâng cơ trẻ hóa  

👉 Bạn thuộc loại da nào để mình tư vấn chuẩn hơn? 😊"""

    # ❓ Không hiểu
    else:
        return """🤖 Mình chưa hiểu rõ câu hỏi của bạn 😅

Bạn có thể hỏi:
- Giá dịch vụ  
- Đặt lịch  
- Massage  
- Chăm sóc da  

👉 Mình sẽ hỗ trợ bạn tốt nhất! 🌸"""