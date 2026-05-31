"""AI Chatbot - Thông minh thật sự, dùng context thật từ DB"""
from flask import Blueprint, request, jsonify, session, current_app
from database.db import get_db
from functools import wraps
import json, uuid, urllib.request
from datetime import date

chatbot_bp = Blueprint('chatbot', __name__)

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'): return jsonify({'error':'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated

def any_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id') and not session.get('customer_id'):
            return jsonify({'error':'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated

def get_spa_context(db, customer=None):
    services = db.execute("""
        SELECT s.name, s.description, s.duration, s.price, s.discount_price, sc.name as cat, sc.icon
        FROM services s JOIN service_categories sc ON s.category_id=sc.id
        WHERE s.is_active=1 ORDER BY sc.id, s.price
    """).fetchall()
    staff = db.execute("SELECT full_name, specialization, experience_years, rating, bio FROM staff WHERE is_available=1 ORDER BY rating DESC").fetchall()
    rv = db.execute("SELECT COUNT(*) as cnt, AVG(rating) as avg FROM reviews WHERE is_public=1").fetchone() or {}
    today = date.today().isoformat()

    def fmt(n):
        n = float(n or 0)
        if n >= 1000000:
            tr = int(n//1000000); ng = int((n%1000000)//1000)
            return f"{tr} Triệu{f' {ng} Nghìn' if ng else ''} đồng"
        if n >= 1000: return f"{int(n//1000)} Nghìn đồng"
        return f"{int(n):,} đồng"

    svc_text = "\n".join([
        f"  • {s['name']} [{s['cat']}] — {s['duration']}p — {fmt(s['discount_price'] or s['price'])}"
        + (f" (giảm từ {fmt(s['price'])})" if s['discount_price'] else "")
        + (f"\n    Mô tả: {s['description']}" if s['description'] else "")
        for s in services
    ])
    staff_text = "\n".join([
        f"  • {s['full_name']} | {s['specialization']} | {s['experience_years']} năm | ⭐{float(s['rating']):.1f}"
        + (f"\n    {s['bio']}" if s['bio'] else "")
        for s in staff
    ])
    cust_ctx = ""
    if customer:
        c = dict(customer)
        cust_ctx = f"""
THÔNG TIN KHÁCH HÀNG:
  Tên: {c.get('full_name','')} | Hạng: {c.get('membership_level','').upper()}
  Điểm: {c.get('loyalty_points',0):,} | Chi tiêu: {fmt(c.get('total_spent',0))} | Lần đến: {c.get('visit_count',0)}
  Loại da: {c.get('skin_type') or 'Chưa cập nhật'} | Dị ứng: {c.get('allergies') or 'Không có'}"""

    return f"""Bạn là LILY — trợ lý AI của LOTUS SPA & WELLNESS. Trả lời TỰ NHIÊN, THÂN THIỆN như chuyên gia tư vấn thật sự.

THÔNG TIN SPA:
  • Địa chỉ: 123 Nguyễn Huệ, Q1, TP.HCM | Hotline: 0901 234 567
  • Giờ mở: 8:00–21:00 mỗi ngày kể cả T7, CN
  • Đánh giá: ⭐{float(rv.get('avg') or 5):.1f}/5 từ {rv.get('cnt',0)} khách | Ngày hôm nay: {today}

DỊCH VỤ:
{svc_text}

CHUYÊN VIÊN:
{staff_text}

CHÍNH SÁCH:
  • Standard: tích điểm | Silver(≥2tr): -5%, 1 facial/năm | Gold(≥5tr): -10%, quà SN
  • Diamond(≥10tr): -20%, dịch vụ tận nhà | Tích điểm: 10.000đ=1đ | Nhóm 3+: -5% thêm
  • Hủy lịch: miễn phí nếu báo trước 2 tiếng
  • Thanh toán: Tiền mặt, Chuyển khoản, Thẻ, MoMo, VNPay
{cust_ctx}

QUY TẮC:
- Xưng là LILY, emoji phù hợp 🌸
- Tư vấn cá nhân hóa dựa vào thông tin khách (loại da, hạng, lịch sử)
- Báo giá CHÍNH XÁC từ danh sách trên, viết đầy đủ Triệu/Nghìn đồng
- Trả lời tự nhiên, KHÔNG phải robot, KHÔNG bịa thông tin
- Tiếng Việt, dùng markdown được"""

def call_claude(system_prompt, messages, app):
    api_key = app.config.get('ANTHROPIC_API_KEY','')
    if not api_key or 'YOUR_' in api_key or len(api_key) < 20: return None
    try:
        payload = {'model': app.config.get('AI_MODEL','claude-sonnet-4-20250514'),
                   'max_tokens': 1024, 'system': system_prompt, 'messages': messages}
        req = urllib.request.Request('https://api.anthropic.com/v1/messages',
            data=json.dumps(payload).encode(),
            headers={'Content-Type':'application/json','x-api-key':api_key,'anthropic-version':'2023-06-01'},
            method='POST')
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read())['content'][0]['text']
    except Exception as e:
        print(f'[Claude] {e}'); return None

def smart_fallback(msg, db, customer=None):
    m = msg.lower().strip()
    name = (customer.get('full_name','').split()[0] if customer else 'bạn')
    c = dict(customer) if customer else {}

    svcs = db.execute("""SELECT s.name,s.duration,s.price,s.discount_price,s.description,sc.name as cat,sc.icon
        FROM services s JOIN service_categories sc ON s.category_id=sc.id WHERE s.is_active=1 ORDER BY s.price""").fetchall()
    staff = db.execute("SELECT full_name,specialization,rating,experience_years FROM staff WHERE is_available=1 ORDER BY rating DESC").fetchall()

    def fmt(n):
        n=float(n or 0)
        if n>=1000000:
            tr=int(n//1000000); ng=int((n%1000000)//1000)
            return f"{tr} Triệu{f' {ng} Nghìn' if ng else ''} đồng"
        if n>=1000: return f"{int(n//1000)} Nghìn đồng"
        return f"{int(n):,} đồng"

    def svc_line(s): return f"• **{s['name']}** — {s['duration']}p — **{fmt(s['discount_price'] or s['price'])}**" + (f"\n  _{s['description']}_" if s['description'] else "")

    disc = {'silver':'5%','gold':'10%','diamond':'20%'}.get(c.get('membership_level',''),'')
    disc_note = f"\n\n💎 Hạng **{c.get('membership_level','').upper()}** của {name} được giảm thêm **{disc}**!" if disc else ""

    if any(w in m for w in ['chào','hello','hi','xin chào','alo']):
        return f"🌸 Xin chào **{name}**! Mình là **Lily** — trợ lý AI của Lotus Spa.\nMình có thể tư vấn dịch vụ, báo giá, hỗ trợ đặt lịch và chăm sóc da cá nhân hóa cho bạn!\n\nBạn cần hỗ trợ gì ạ? 😊"

    if any(w in m for w in ['massage','thư giãn','đau lưng','mỏi','relax']):
        items = [s for s in svcs if 'massage' in s['cat'].lower() or 'massage' in s['name'].lower()]
        lines = "\n".join([svc_line(s) for s in items])
        return f"💆 **Dịch vụ Massage tại Lotus Spa:**\n\n{lines}\n\nChuyên viên 5–8 năm kinh nghiệm, tinh dầu thiên nhiên nhập khẩu 🌿{disc_note}\n\nBạn muốn đặt lịch không? 📅"

    if any(w in m for w in ['da','mặt','facial','mụn','dưỡng','nâng cơ','nhăn','rf']):
        items = [s for s in svcs if 'da' in s['cat'].lower() or any(k in s['name'].lower() for k in ['facial','mụn','rf','nâng'])]
        lines = "\n".join([svc_line(s) for s in items])
        skin_tip = ""
        skin_map = {'da dầu':f"Da dầu của {name} rất hợp với **Trị liệu mụn** để kiểm soát nhờn!",
                    'da khô':f"Da khô cần **Facial cơ bản** để cấp ẩm chuyên sâu ngay!",
                    'da hỗn hợp':f"Da hỗn hợp làm **Facial cơ bản** để cân bằng da nhé!",
                    'da nhạy cảm':f"Da nhạy cảm sẽ được kiểm tra kỹ trước — {name} yên tâm nhé!"}
        for key, tip in skin_map.items():
            if key in (c.get('skin_type') or '').lower(): skin_tip = f"\n\n✨ **Tư vấn cho {name}:** {tip}"; break
        return f"✨ **Chăm sóc da tại Lotus Spa:**\n\n{lines}{skin_tip}{disc_note}"

    if any(w in m for w in ['nail','móng','sơn','foot','wax','tẩy lông']):
        items = [s for s in svcs if any(k in (s['cat']+s['name']).lower() for k in ['nail','foot','wax','sơn','tẩy'])]
        lines = "\n".join([svc_line(s) for s in items])
        return f"💅 **Nail & Foot tại Lotus Spa:**\n\n{lines}{disc_note}\n\nNail artist nhiều giải thưởng, đặt trước để có giờ đẹp nhé! 😊"

    if any(w in m for w in ['combo','gói vip','cô dâu','detox','trọn gói']):
        items = [s for s in svcs if 'vip' in s['cat'].lower() or 'combo' in s['name'].lower() or 'gói' in s['name'].lower()]
        lines = "\n".join([svc_line(s) for s in items])
        return f"👑 **Gói VIP Combo tại Lotus Spa:**\n\n{lines}\n\nTiết kiệm **15–25%** so với đặt lẻ! Rất phù hợp ngày đặc biệt 🌸{disc_note}"

    if any(w in m for w in ['giá','bao nhiêu','tiền','chi phí','bảng giá']):
        lines = "\n".join([f"• **{s['name']}** ({s['cat']}): {fmt(s['discount_price'] or s['price'])}" + (f" ~~{fmt(s['price'])}~~" if s['discount_price'] else "") for s in svcs])
        return f"💰 **Bảng giá Lotus Spa:**\n\n{lines}{disc_note}\n\n📞 Đặt lịch: 0901 234 567"

    if any(w in m for w in ['dịch vụ','có gì','menu','liệu trình']):
        cats = {}
        for s in svcs:
            cats.setdefault(s['cat'], []).append(s['name'])
        lines = "\n".join([f"{svcs[[s['cat'] for s in svcs].index(cat)]['icon']} **{cat}**: {', '.join(names)}" for cat, names in cats.items()])
        return f"🌿 **Lotus Spa cung cấp:**\n\n{lines}\n\nBạn quan tâm loại nào để mình tư vấn chi tiết? 😊"

    if any(w in m for w in ['chuyên viên','nhân viên','therapist','ai làm']):
        lines = "\n".join([f"• **{s['full_name']}** — {s['specialization']} — {s['experience_years']} năm — ⭐{float(s['rating']):.1f}" for s in staff])
        return f"👩‍⚕️ **Đội ngũ chuyên viên:**\n\n{lines}\n\nĐào tạo bài bản, chứng chỉ quốc tế 🌸"

    if any(w in m for w in ['đặt','book','hẹn','lịch']):
        tip = ""
        if c.get('membership_level') in ('gold','diamond'): tip = f"\n\n⭐ Hạng **{c.get('membership_level','').upper()}** của {name} được ưu tiên đặt lịch!"
        return f"📅 **Đặt lịch Lotus Spa:**\n\n✅ **Online**: Vào mục Đặt lịch → chọn dịch vụ → ngày giờ → chuyên viên → xác nhận\n✅ **Hotline**: 📞 0901 234 567 (8:00–21:00)\n\nNên đặt trước 1–2 ngày để có giờ ưng ý!{tip}"

    if any(w in m for w in ['điểm','tích lũy','thành viên','hạng','member','loyalty']):
        pts = c.get('loyalty_points',0)
        tier = c.get('membership_level','standard')
        my_pts = f"\n\n⭐ **{name}** đang có **{pts:,} điểm** — hạng **{tier.upper()}**!" if pts else ""
        return f"👑 **Chương trình thành viên:**\n\n🌸 Standard: tích điểm\n🥈 Silver(≥2tr): -5%, 1 facial/năm\n🥇 Gold(≥5tr): -10%, quản lý riêng\n💎 Diamond(≥10tr): -20%, VIP tận nhà\n\n🪙 10,000đ = 1 điểm → đổi dịch vụ miễn phí!{my_pts}"

    if any(w in m for w in ['thanh toán','payment','momo','vnpay','chuyển khoản']):
        return "💳 **Thanh toán:**\n✅ Tiền mặt · Chuyển khoản · Thẻ Visa/Master · MoMo · VNPay\n\nThanh toán online ngay sau đặt lịch!"

    if any(w in m for w in ['địa chỉ','ở đâu','đường','quận']):
        return "📍 **Lotus Spa**: 123 Nguyễn Huệ, Q1, TP.HCM\n⏰ 8:00–21:00 mỗi ngày\n📞 0901 234 567"

    if any(w in m for w in ['hủy','cancel','đổi lịch']):
        return f"📋 Hủy/đổi lịch:\n✅ **Miễn phí** nếu báo trước 2 tiếng\n🔄 Đổi tối đa 2 lần/lịch\n📞 Gọi ngay 0901 234 567 nếu hủy gấp!"

    return f"🌸 Mình là **Lily** của Lotus Spa! Mình tư vấn về:\n\n💆 Dịch vụ massage, da, nail\n💰 Giá cả & ưu đãi\n📅 Đặt lịch\n👩‍⚕️ Chuyên viên\n📍 Địa chỉ & giờ mở cửa{disc_note}\n\nBạn cần gì ạ? 😊"

def save_chat(db, session_id, history, user_msg, ai_resp, cid=None):
    all_msgs = history + [{'role':'user','content':user_msg},{'role':'assistant','content':ai_resp}]
    try:
        ex = db.execute("SELECT id FROM chat_sessions WHERE session_id=%s",(session_id,)).fetchone()
        if ex:
            db.execute("UPDATE chat_sessions SET messages=%s,updated_at=CURRENT_TIMESTAMP WHERE session_id=%s",(json.dumps(all_msgs[-20:]),session_id))
        else:
            db.execute("INSERT INTO chat_sessions(session_id,customer_id,messages) VALUES(%s,%s,%s)",(session_id,cid,json.dumps(all_msgs[-20:])))
        db.commit()
    except Exception as e:
        print(f'[Chat save] {e}')

@chatbot_bp.route('/chat', methods=['POST'])
@login_required
def chat():
    db = get_db(); data = request.get_json() or {}
    msg = data.get('message','').strip()
    sid = data.get('session_id') or str(uuid.uuid4())
    history = data.get('history',[])
    if not msg: return jsonify({'error':'Tin nhắn trống'}), 400
    system = get_spa_context(db)
    msgs = [{'role':m['role'],'content':m['content']} for m in history[-10:]]
    msgs.append({'role':'user','content':msg})
    resp = call_claude(system, msgs, current_app) or smart_fallback(msg, db)
    save_chat(db, sid, history, msg, resp)
    return jsonify({'success':True,'response':resp,'session_id':sid})

@chatbot_bp.route('/customer-chat', methods=['POST'])
@any_auth
def customer_chat():
    db = get_db(); data = request.get_json() or {}
    msg = data.get('message','').strip()
    sid = data.get('session_id') or str(uuid.uuid4())
    history = data.get('history',[])
    if not msg: return jsonify({'error':'Tin nhắn trống'}), 400
    cid = session.get('customer_id')
    customer = None
    if cid:
        row = db.execute("SELECT * FROM customers WHERE id=%s",(cid,)).fetchone()
        if row: customer = dict(row)
    system = get_spa_context(db, customer)
    msgs = [{'role':m['role'],'content':m['content']} for m in history[-10:]]
    msgs.append({'role':'user','content':msg})
    resp = call_claude(system, msgs, current_app) or smart_fallback(msg, db, customer)
    save_chat(db, sid, history, msg, resp, cid)
    return jsonify({'success':True,'response':resp,'session_id':sid})

@chatbot_bp.route('/history/<session_id>', methods=['GET'])
@login_required
def get_history(session_id):
    db = get_db()
    chat = db.execute("SELECT * FROM chat_sessions WHERE session_id=%s",(session_id,)).fetchone()
    if not chat: return jsonify({'messages':[]})
    return jsonify({'messages':json.loads(chat['messages']),'created_at':str(chat['created_at'])})
