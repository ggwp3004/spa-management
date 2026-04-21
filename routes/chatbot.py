"""
AI Chatbot - Tích hợp Claude API thật, context đầy đủ về spa
"""
from flask import Blueprint, request, jsonify, session, current_app
from database.db import get_db
from functools import wraps
import json, uuid
from datetime import date

chatbot_bp = Blueprint('chatbot', __name__)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


# ─── Build full spa system prompt ────────────────────────────
def build_system_prompt(db, customer=None):
    services = db.execute("""
        SELECT s.id, s.name, s.description, s.duration, s.price, s.discount_price,
               sc.name as category
        FROM services s JOIN service_categories sc ON s.category_id=sc.id
        WHERE s.is_active=1 ORDER BY sc.id, s.price
    """).fetchall()

    staff = db.execute("""
        SELECT full_name, specialization, experience_years, rating, bio
        FROM staff WHERE is_available=1 ORDER BY rating DESC
    """).fetchall()

    # Recent reviews summary
    avg_r = db.execute("SELECT ROUND(AVG(rating),1) as avg, COUNT(*) as cnt FROM reviews").fetchone()

    # Today's schedule
    today = date.today().isoformat()
    today_slots = db.execute("""
        SELECT start_time, end_time FROM appointments
        WHERE appointment_date=? AND status NOT IN ('cancelled')
        ORDER BY start_time
    """, (today,)).fetchall()
    busy = ", ".join([f"{s['start_time']}–{s['end_time']}" for s in today_slots]) or "Còn trống toàn bộ"

    svc_text = "\n".join([
        f"  • [{s['id']}] {s['name']} ({s['category']}) — {s['duration']} phút — "
        f"{int(s['discount_price'] or s['price']):,}đ"
        + (f" (giảm từ {int(s['price']):,}đ)" if s['discount_price'] else "")
        + (f"\n    Mô tả: {s['description']}" if s['description'] else "")
        for s in services
    ])

    staff_text = "\n".join([
        f"  • {s['full_name']} — {s['specialization']} — {s['experience_years']} năm KN — ⭐{s['rating']}"
        + (f"\n    {s['bio']}" if s['bio'] else "")
        for s in staff
    ])

    customer_ctx = ""
    if customer:
        customer_ctx = f"""
THÔNG TIN KHÁCH HÀNG ĐANG CHAT:
  • Tên: {customer['full_name']}
  • Hạng thành viên: {customer['membership_level'].upper()}
  • Điểm tích lũy: {customer['loyalty_points']} điểm
  • Tổng chi tiêu: {int(customer['total_spent'] or 0):,}đ
  • Số lần thăm: {customer['visit_count']}
  • Loại da: {customer['skin_type'] or 'Chưa cập nhật'}
  • Dị ứng/lưu ý: {customer['allergies'] or 'Không có'}
"""

    return f"""Bạn là **Lily** — trợ lý AI thân thiện, chuyên nghiệp của **Lotus Spa & Wellness**.

=== THÔNG TIN SPA ===
  • Tên: Lotus Spa & Wellness
  • Địa chỉ: 123 Nguyễn Huệ, Quận 1, TP.HCM
  • Hotline: 0901 234 567
  • Email: info@lotusspa.vn
  • Giờ mở cửa: 8:00 – 21:00 (tất cả các ngày trong tuần)
  • Đánh giá trung bình: ⭐ {avg_r['avg'] or 'N/A'}/5 ({avg_r['cnt']} đánh giá)
  • Lịch hôm nay ({today}) đang bận: {busy}

=== BẢNG GIÁ & DỊCH VỤ ===
{svc_text}

=== ĐỘI NGŨ CHUYÊN VIÊN ===
{staff_text}

=== CHÍNH SÁCH & ƯU ĐÃI ===
  • Thành viên Standard: tích điểm, đặt lịch online
  • Thành viên Silver (≥2tr): giảm 5%, tặng 1 facial/năm
  • Thành viên Gold (≥5tr): giảm 10%, quản lý chăm sóc riêng, quà sinh nhật
  • Thành viên Diamond (≥10tr): giảm 20%, dịch vụ tận nhà, VIP priority
  • Tích điểm: 10,000đ = 1 điểm, đổi dịch vụ miễn phí
  • Thanh toán: Tiền mặt, chuyển khoản, thẻ, MoMo, VNPay
  • Hủy lịch: Thông báo trước 2 tiếng, không tính phí
  • Nhóm 3+ người: giảm thêm 5%
  • Sinh nhật trong tháng: giảm 15%
{customer_ctx}
=== CÁCH BẠN TRẢ LỜI ===
1. Luôn xưng là **Lily**, thân thiện, ấm áp, dùng emoji phù hợp 🌸
2. Tư vấn **cá nhân hóa** — dựa trên loại da, lịch sử, hạng thành viên của khách
3. Trả lời **đầy đủ nhưng súc tích** — không quá dài, không quá ngắn
4. Nếu khách hỏi về **đặt lịch**: hỏi rõ ngày/giờ/dịch vụ, hướng dẫn cụ thể
5. Nếu khách hỏi về **giá**: báo giá chính xác từ bảng trên, đề xuất ưu đãi phù hợp
6. Nếu khách hỏi về **da, sức khỏe**: tư vấn dựa trên loại da của khách (nếu có)
7. Nếu **không chắc**: không bịa, đề nghị khách liên hệ trực tiếp 0901 234 567
8. Trả lời bằng **tiếng Việt** trừ khi khách dùng tiếng khác
9. Có thể dùng **Markdown** (bold, bullet) để trình bày rõ ràng"""


# ─── Gọi Claude API thật ────────────────────────────────────
def call_claude_api(system_prompt, messages, app):
    import urllib.request, urllib.error
    api_key = app.config.get('ANTHROPIC_API_KEY', '')
    if not api_key or 'YOUR_' in api_key or len(api_key) < 20:
        return None   # fallback to demo

    payload = {
        'model':      app.config.get('AI_MODEL', 'claude-sonnet-4-20250514'),
        'max_tokens': app.config.get('MAX_TOKENS', 1024),
        'system':     system_prompt,
        'messages':   messages,
    }
    try:
        req = urllib.request.Request(
            'https://api.anthropic.com/v1/messages',
            data=json.dumps(payload).encode('utf-8'),
            headers={
                'Content-Type':      'application/json',
                'x-api-key':         api_key,
                'anthropic-version': '2023-06-01',
            },
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            return result['content'][0]['text']
    except Exception as e:
        print(f"[Chatbot] Claude API error: {e}")
        return None


# ─── Demo thông minh khi chưa có API key ────────────────────
def smart_demo(msg: str, db, customer=None) -> str:
    if customer and not isinstance(customer, dict):
        customer = dict(customer)
    m = msg.lower()
    name = (customer['full_name'].split()[0] if customer else 'bạn')

    # Lấy dữ liệu thật từ DB
    services = db.execute("""
        SELECT s.name, s.duration, s.price, s.discount_price, sc.name as cat
        FROM services s JOIN service_categories sc ON s.category_id=sc.id
        WHERE s.is_active=1 ORDER BY s.price
    """).fetchall()

    staff = db.execute("SELECT full_name, specialization, rating FROM staff WHERE is_available=1").fetchall()

    # ── Chào hỏi
    if any(w in m for w in ['chào', 'hello', 'hi', 'alo', 'xin chào']):
        greeting = f"Chào {name}!" if customer else "Xin chào!"
        return f"🌸 {greeting} Mình là **Lily**, trợ lý AI của Lotus Spa.\n\nMình có thể giúp bạn:\n• 💆 Tư vấn dịch vụ phù hợp\n• 📅 Hướng dẫn đặt lịch\n• 💰 Thông tin giá & ưu đãi\n• ✨ Tư vấn chăm sóc da\n• 👑 Quyền lợi thành viên\n\nBạn cần hỗ trợ gì ạ? 😊"

    # ── Giá / bảng giá
    if any(w in m for w in ['giá', 'bao nhiêu', 'chi phí', 'tiền', 'bảng giá', 'phí']):
        lines = "\n".join([
            f"• **{s['name']}** ({s['cat']}) — {s['duration']}p — **{int(s['discount_price'] or s['price']):,}đ**"
            + (f" ~~{int(s['price']):,}đ~~" if s['discount_price'] else "")
            for s in services
        ])
        discount = ""
        if customer:
            tier_disc = {'silver':'5%','gold':'10%','diamond':'20%'}.get(customer['membership_level'],'')
            if tier_disc:
                discount = f"\n\n🎁 Với hạng **{customer['membership_level'].upper()}** của {name}, bạn được giảm thêm **{tier_disc}** nhé!"
        return f"💰 **Bảng giá dịch vụ Lotus Spa:**\n\n{lines}{discount}\n\n📞 Đặt lịch: 0901 234 567"

    # ── Dịch vụ
    if any(w in m for w in ['dịch vụ', 'có gì', 'menu', 'loại nào', 'gì vậy']):
        cats = {}
        for s in services:
            cats.setdefault(s['cat'], []).append(s['name'])
        lines = "\n".join([f"• **{cat}**: {', '.join(names)}" for cat, names in cats.items()])
        return f"🌿 **Các dịch vụ tại Lotus Spa:**\n\n{lines}\n\nBạn muốn tư vấn chi tiết dịch vụ nào ạ? 😊"

    # ── Massage
    if any(w in m for w in ['massage', 'đau lưng', 'mỏi vai', 'căng thẳng', 'stress', 'thư giãn']):
        massage_svcs = [s for s in services if 'massage' in s['name'].lower() or 'massage' in s['cat'].lower()]
        lines = "\n".join([f"• **{s['name']}** — {s['duration']}p — {int(s['discount_price'] or s['price']):,}đ" for s in massage_svcs])
        return f"💆 **Dịch vụ Massage tại Lotus Spa:**\n\n{lines}\n\nTất cả đều dùng tinh dầu thiên nhiên, giúp giảm đau mỏi và thư giãn sâu. Chuyên viên có 5–8 năm kinh nghiệm ⭐\n\nBạn muốn đặt lịch không? 📅"

    # ── Da mặt / facial
    if any(w in m for w in ['da', 'mụn', 'facial', 'dưỡng da', 'chăm sóc da', 'nhăn', 'trẻ hóa', 'nâng cơ']):
        facial_svcs = [s for s in services if 'facial' in s['name'].lower() or 'da' in s['cat'].lower() or 'mặt' in s['name'].lower() or 'mụn' in s['name'].lower() or 'rf' in s['name'].lower()]
        lines = "\n".join([f"• **{s['name']}** — {s['duration']}p — {int(s['discount_price'] or s['price']):,}đ" for s in facial_svcs])
        skin_tip = ""
        if customer and customer.get('skin_type'):
            tips = {
                'da dầu': "Da dầu nên ưu tiên **Trị liệu mụn** và **Facial cơ bản** để kiểm soát nhờn.",
                'da khô': "Da khô cần **Facial dưỡng ẩm chuyên sâu** — liệu trình cơ bản rất phù hợp!",
                'da hỗn hợp': "Da hỗn hợp thích hợp với **Facial cơ bản** hoặc liệu trình cân bằng da.",
                'da nhạy cảm': "Da nhạy cảm cần chú ý — chuyên viên sẽ kiểm tra trước khi thực hiện.",
            }
            for key, tip in tips.items():
                if key in (customer['skin_type'] or '').lower():
                    skin_tip = f"\n\n💡 Với loại da **{customer['skin_type']}** của {name}: {tip}"
                    break
        return f"✨ **Dịch vụ chăm sóc da tại Lotus Spa:**\n\n{lines}{skin_tip}\n\nBạn muốn tư vấn chi tiết hơn không? 😊"

    # ── Nail
    if any(w in m for w in ['nail', 'móng', 'sơn', 'foot', 'chân']):
        nail_svcs = [s for s in services if any(w in s['name'].lower() for w in ['nail','móng','sơn','foot','chân'])]
        lines = "\n".join([f"• **{s['name']}** — {s['duration']}p — {int(s['discount_price'] or s['price']):,}đ" for s in nail_svcs])
        return f"💅 **Dịch vụ Nail & Foot tại Lotus Spa:**\n\n{lines}\n\nNail artist của chúng mình đạt nhiều giải thưởng thiết kế móng ✨\nBạn muốn đặt lịch không? 📅"

    # ── Đặt lịch
    if any(w in m for w in ['đặt lịch', 'book', 'hẹn', 'đặt chỗ', 'lịch']):
        return f"📅 **Đặt lịch tại Lotus Spa** rất đơn giản!\n\n**Online:** Dùng tính năng Đặt lịch trên app/web — chọn dịch vụ → ngày giờ → chuyên viên → xác nhận ✅\n\n**Hotline:** 📞 0901 234 567\n\n⏰ Nhận lịch từ 8:00 đến 21:00 mỗi ngày\n💡 Nên đặt trước 1–2 ngày để có giờ đẹp {name} nhé!"

    # ── Chuyên viên / nhân viên
    if any(w in m for w in ['chuyên viên', 'nhân viên', 'ai làm', 'therapist', 'kỹ thuật viên', 'thợ']):
        lines = "\n".join([f"• **{s['full_name']}** — {s['specialization']} — ⭐{s['rating']}" for s in staff])
        return f"👩‍⚕️ **Đội ngũ chuyên viên Lotus Spa:**\n\n{lines}\n\nTất cả đều được đào tạo bài bản, có 3–8 năm kinh nghiệm 🌸"

    # ── Thành viên / điểm
    if any(w in m for w in ['thành viên', 'membership', 'điểm', 'tích lũy', 'hạng', 'vip', 'ưu đãi']):
        points_info = ""
        if customer:
            points_info = f"\n\n💎 {name} hiện có **{customer['loyalty_points']} điểm** — hạng **{customer['membership_level'].upper()}**"
        return f"👑 **Chương trình thành viên Lotus Spa:**\n\n• 🌸 **Standard**: Tích điểm, đặt lịch online\n• 🥈 **Silver** (≥2tr): Giảm 5%, tặng 1 facial/năm\n• 🥇 **Gold** (≥5tr): Giảm 10%, quản lý riêng, quà sinh nhật\n• 💎 **Diamond** (≥10tr): Giảm 20%, dịch vụ tận nhà, VIP\n\n🪙 Tích điểm: **10,000đ = 1 điểm** → đổi dịch vụ miễn phí!{points_info}"

    # ── Thanh toán
    if any(w in m for w in ['thanh toán', 'payment', 'trả tiền', 'momo', 'vnpay', 'chuyển khoản', 'thẻ']):
        return "💳 **Phương thức thanh toán tại Lotus Spa:**\n\n• 💵 Tiền mặt tại quầy\n• 🏦 Chuyển khoản ngân hàng\n• 💳 Thẻ tín dụng/ghi nợ (Visa, Mastercard)\n• 🌸 Ví MoMo\n• 💜 VNPay QR\n\nBạn có thể thanh toán online ngay sau khi đặt lịch!"

    # ── Hủy lịch
    if any(w in m for w in ['hủy', 'đổi lịch', 'cancel', 'dời', 'thay đổi']):
        return "📋 **Chính sách hủy/đổi lịch:**\n\n• ✅ **Miễn phí** nếu thông báo trước **2 tiếng**\n• ⚠️ Hủy gấp: Vui lòng gọi 0901 234 567 để được hỗ trợ\n• 🔄 Đổi lịch: Có thể đổi tối đa **2 lần/lịch hẹn**\n\nBạn cần hủy/đổi lịch hẹn nào không? Mình sẽ hỗ trợ ngay! 😊"

    # ── Giờ mở cửa / địa chỉ
    if any(w in m for w in ['giờ', 'mở cửa', 'địa chỉ', 'ở đâu', 'location', 'đường', 'quận']):
        return "📍 **Thông tin Lotus Spa:**\n\n• 📌 Địa chỉ: **123 Nguyễn Huệ, Quận 1, TP.HCM**\n• ⏰ Giờ mở cửa: **8:00 – 21:00** (Tất cả các ngày)\n• 📞 Hotline: **0901 234 567**\n• 📧 Email: info@lotusspa.vn\n\nChúng mình có chỗ đỗ xe tiện lợi 🚗"

    # ── Combo / gói
    if any(w in m for w in ['combo', 'gói', 'vip', 'cô dâu', 'detox', 'trọn gói']):
        combo_svcs = [s for s in services if 'combo' in s['name'].lower() or 'gói' in s['name'].lower() or 'vip' in s['cat'].lower()]
        lines = "\n".join([f"• **{s['name']}** — {s['duration']}p — {int(s['discount_price'] or s['price']):,}đ" for s in combo_svcs])
        return f"🌟 **Gói dịch vụ đặc biệt tại Lotus Spa:**\n\n{lines}\n\nCác gói combo giúp tiết kiệm 15–25% so với đặt lẻ! Rất phù hợp cho ngày đặc biệt hoặc cuối tuần thư giãn 🌸"

    # ── Mặc định
    return f"🌸 Chào {name}! Mình là **Lily** của Lotus Spa.\n\nBạn muốn hỏi về:\n• 💰 Giá dịch vụ\n• 📅 Đặt lịch hẹn\n• 💆 Massage, chăm sóc da\n• 💅 Nail & Foot spa\n• 👑 Ưu đãi thành viên\n• 📍 Địa chỉ & giờ mở cửa\n\nCứ hỏi mình nhé! 😊"


# ─── Route: Admin chatbot ────────────────────────────────────
@chatbot_bp.route('/chat', methods=['POST'])
@login_required
def chat():
    db   = get_db()
    data = request.get_json() or {}
    user_message  = data.get('message', '').strip()
    session_id    = data.get('session_id') or str(uuid.uuid4())
    history       = data.get('history', [])

    if not user_message:
        return jsonify({'error': 'Tin nhắn trống'}), 400

    system_prompt = build_system_prompt(db)
    messages = [{'role': m['role'], 'content': m['content']} for m in history[-10:]]
    messages.append({'role': 'user', 'content': user_message})

    ai_response = call_claude_api(system_prompt, messages, current_app)
    if ai_response is None:
        ai_response = smart_demo(user_message, db)

    _save_chat(db, session_id, history, user_message, ai_response)
    return jsonify({'success': True, 'response': ai_response, 'session_id': session_id})


@chatbot_bp.route('/history/<session_id>', methods=['GET'])
@login_required
def get_history(session_id):
    db   = get_db()
    chat = db.execute("SELECT * FROM chat_sessions WHERE session_id=?", (session_id,)).fetchone()
    if not chat:
        return jsonify({'messages': []})
    return jsonify({'messages': json.loads(chat['messages']), 'created_at': chat['created_at']})


# ─── Route: Customer chatbot ─────────────────────────────────
@chatbot_bp.route('/customer-chat', methods=['POST'])
def customer_chat():
    from flask import session as s
    if not s.get('customer_id'):
        return jsonify({'error': 'Vui lòng đăng nhập'}), 401

    db   = get_db()
    data = request.get_json() or {}
    user_message  = data.get('message', '').strip()
    session_id    = data.get('session_id') or str(uuid.uuid4())
    history       = data.get('history', [])

    if not user_message:
        return jsonify({'error': 'Tin nhắn trống'}), 400

    _c = db.execute("SELECT * FROM customers WHERE id=?", (s['customer_id'],)).fetchone()
    customer = dict(_c) if _c else None
    system_prompt = build_system_prompt(db, customer)

    messages = [{'role': m['role'], 'content': m['content']} for m in history[-10:]]
    messages.append({'role': 'user', 'content': user_message})

    ai_response = call_claude_api(system_prompt, messages, current_app)
    if ai_response is None:
        ai_response = smart_demo(user_message, db, customer)

    _save_chat(db, session_id, history, user_message, ai_response, customer_id=s['customer_id'])
    return jsonify({'success': True, 'response': ai_response, 'session_id': session_id})


# ─── Helper ─────────────────────────────────────────────────
def _save_chat(db, session_id, history, user_msg, ai_resp, customer_id=None):
    all_msgs = history + [
        {'role': 'user',      'content': user_msg},
        {'role': 'assistant', 'content': ai_resp},
    ]
    try:
        existing = db.execute("SELECT id FROM chat_sessions WHERE session_id=?", (session_id,)).fetchone()
        if existing:
            db.execute("UPDATE chat_sessions SET messages=?,updated_at=CURRENT_TIMESTAMP WHERE session_id=?",
                       (json.dumps(all_msgs[-20:]), session_id))
        else:
            db.execute("INSERT INTO chat_sessions(session_id,customer_id,messages) VALUES(?,?,?)",
                       (session_id, customer_id, json.dumps(all_msgs[-20:])))
        db.commit()
    except Exception as e:
        print(f"[Chatbot] Save error: {e}")
