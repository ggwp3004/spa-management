"""
Customer Portal Routes - Đăng ký, đăng nhập, xem lịch, đặt lịch, đánh giá, thanh toán
"""
from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from database.db import get_db, hash_pw
from functools import wraps
from datetime import datetime, date, timedelta
import uuid, json

customer_bp = Blueprint('customer', __name__)


def customer_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('customer_id'):
            if request.is_json:
                return jsonify({'error': 'Vui lòng đăng nhập'}), 401
            return redirect('/auth/login')
        return f(*args, **kwargs)
    return decorated


# ─────────────────────────── PAGES ───────────────────────────

@customer_bp.route('/')
def home():
    if session.get('customer_id'):
        return redirect(url_for('customer.dashboard'))
    return redirect('/auth/login')

@customer_bp.route('/login')
def login_page():
    if session.get('customer_id'):
        return redirect(url_for('customer.dashboard'))
    return redirect('/auth/login')

@customer_bp.route('/register')
def register_page():
    if session.get('customer_id'):
        return redirect(url_for('customer.dashboard'))
    return redirect('/auth/login')

@customer_bp.route('/dashboard')
@customer_required
def dashboard():
    return render_template('customer/dashboard.html')

@customer_bp.route('/booking')
@customer_required
def booking_page():
    return render_template('customer/booking.html')

@customer_bp.route('/appointments')
@customer_required
def appointments_page():
    return render_template('customer/appointments.html')

@customer_bp.route('/reviews')
@customer_required
def reviews_page():
    return render_template('customer/reviews.html')

@customer_bp.route('/payment/<int:apt_id>')
@customer_required
def payment_page(apt_id):
    return render_template('customer/payment.html', apt_id=apt_id)

@customer_bp.route('/profile')
@customer_required
def profile_page():
    return render_template('customer/profile.html')


# ─────────────────────────── AUTH API ───────────────────────────

@customer_bp.route('/api/register', methods=['POST'])
def register():
    db = get_db()
    d = request.get_json()
    name     = d.get('full_name', '').strip()
    phone    = d.get('phone', '').strip()
    email    = d.get('email', '').strip()
    password = d.get('password', '')

    if not name or not phone or not password:
        return jsonify({'success': False, 'message': 'Vui lòng nhập đầy đủ thông tin'}), 400
    if len(password) < 6:
        return jsonify({'success': False, 'message': 'Mật khẩu tối thiểu 6 ký tự'}), 400
    if db.execute("SELECT id FROM customers WHERE phone=%s", (phone,)).fetchone():
        return jsonify({'success': False, 'message': 'Số điện thoại đã được đăng ký'}), 409
    if email and db.execute("SELECT id FROM customers WHERE email=%s", (email,)).fetchone():
        return jsonify({'success': False, 'message': 'Email đã được đăng ký'}), 409

    db.execute("""INSERT INTO customers(full_name,phone,email,password_hash,gender)
        VALUES(%s,%s,%s,%s,%s)""",
        (name, phone, email or None, hash_pw(password), d.get('gender', 'female')))
    db.commit()

    customer = db.execute("SELECT * FROM customers WHERE phone=%s", (phone,)).fetchone()
    _set_customer_session(customer)
    return jsonify({'success': True, 'redirect': '/kh/dashboard'})


@customer_bp.route('/api/login', methods=['POST'])
def login():
    db = get_db()
    d = request.get_json()
    login_id = d.get('login', '').strip()
    password = d.get('password', '')

    customer = db.execute(
        "SELECT * FROM customers WHERE (phone=%s OR email=%s) AND is_active=1",
        (login_id, login_id)
    ).fetchone()

    if customer and customer['password_hash'] == hash_pw(password):
        _set_customer_session(customer)
        return jsonify({'success': True, 'redirect': '/kh/dashboard'})

    return jsonify({'success': False, 'message': 'Sai thông tin đăng nhập'}), 401


@customer_bp.route('/api/logout')
def logout():
    session.pop('customer_id', None)
    session.pop('customer_name', None)
    session.pop('customer_phone', None)
    session.pop('customer_membership', None)
    return redirect('/auth/login')


def _set_customer_session(c):
    session['customer_id']         = c['id']
    session['customer_name']       = c['full_name']
    session['customer_phone']      = c['phone']
    session['customer_membership'] = c['membership_level']


# ─────────────────────────── PROFILE API ───────────────────────────

@customer_bp.route('/api/me')
@customer_required
def me():
    db = get_db()
    c = db.execute("SELECT * FROM customers WHERE id=%s", (session['customer_id'],)).fetchone()
    if not c:
        return jsonify({'error': 'Not found'}), 404
    data = dict(c)
    data.pop('password_hash', None)
    # Convert date/datetime to string for JSON
    for k, v in data.items():
        if hasattr(v, 'isoformat'):
            data[k] = v.isoformat()
    return jsonify(data)


@customer_bp.route('/api/me', methods=['PUT'])
@customer_required
def update_profile():
    db = get_db()
    d   = request.get_json()
    cid = session['customer_id']
    db.execute("""UPDATE customers SET full_name=%s, email=%s, date_of_birth=%s,
        gender=%s, address=%s, skin_type=%s, allergies=%s,
        updated_at=CURRENT_TIMESTAMP WHERE id=%s""",
        (d.get('full_name'), d.get('email'), d.get('date_of_birth') or None,
         d.get('gender'), d.get('address'), d.get('skin_type'),
         d.get('allergies'), cid))
    db.commit()
    session['customer_name'] = d.get('full_name', session['customer_name'])
    return jsonify({'success': True})


# ─────────────────────────── SERVICES API ───────────────────────────

@customer_bp.route('/api/services')
def get_services():
    db = get_db()
    services   = db.execute("""
        SELECT s.*, sc.name as category_name, sc.icon as category_icon, sc.color as category_color
        FROM services s
        LEFT JOIN service_categories sc ON s.category_id = sc.id
        WHERE s.is_active=1 ORDER BY sc.id, s.price
    """).fetchall()
    categories = db.execute(
        "SELECT * FROM service_categories WHERE is_active=1 ORDER BY id"
    ).fetchall()

    ratings = db.execute("""
        SELECT service_id, AVG(rating) as avg_rating, COUNT(*) as review_count
        FROM reviews WHERE is_public=1 GROUP BY service_id
    """).fetchall()
    rating_map = {
        r['service_id']: {'avg': round(float(r['avg_rating']), 1), 'count': r['review_count']}
        for r in ratings
    }

    result = []
    for s in services:
        sd = dict(s)
        sd['rating_info'] = rating_map.get(s['id'], {'avg': 5.0, 'count': 0})
        # Convert Decimal to float
        for k in ('price', 'discount_price'):
            if sd.get(k) is not None:
                sd[k] = float(sd[k])
        result.append(sd)

    return jsonify({'services': result, 'categories': [dict(c) for c in categories]})


@customer_bp.route('/api/staff')
def get_staff():
    db = get_db()
    staff = db.execute(
        "SELECT * FROM staff WHERE is_available=1 ORDER BY rating DESC"
    ).fetchall()
    result = []
    for s in staff:
        sd = dict(s)
        if sd.get('rating') is not None:
            sd['rating'] = float(sd['rating'])
        result.append(sd)
    return jsonify({'staff': result})


# ─────────────────────────── BOOKING API ───────────────────────────

@customer_bp.route('/api/book', methods=['POST'])
@customer_required
def book_appointment():
    db  = get_db()
    d   = request.get_json()
    cid = session['customer_id']

    required = ['service_id', 'appointment_date', 'start_time']
    for f in required:
        if not d.get(f):
            return jsonify({'success': False, 'message': f'Thiếu thông tin: {f}'}), 400

    service = db.execute(
        "SELECT * FROM services WHERE id=%s AND is_active=1", (d['service_id'],)
    ).fetchone()
    if not service:
        return jsonify({'success': False, 'message': 'Dịch vụ không tồn tại'}), 404

    # Kiểm tra ngày không quá khứ
    try:
        apt_date = date.fromisoformat(d['appointment_date'])
    except ValueError:
        return jsonify({'success': False, 'message': 'Ngày không hợp lệ'}), 400

    if apt_date < date.today():
        return jsonify({'success': False, 'message': 'Không thể đặt lịch trong quá khứ'}), 400

    price       = float(service['discount_price'] or service['price'])
    discount    = float(d.get('discount', 0) or 0)
    final_price = price - discount

    start_dt = datetime.strptime(d['start_time'], '%H:%M')
    end_dt   = start_dt + timedelta(minutes=int(service['duration']))
    end_time = end_dt.strftime('%H:%M')

    staff_id = d.get('staff_id') or None

    cur = db.execute("""
        INSERT INTO appointments
        (customer_id, service_id, staff_id, appointment_date, start_time, end_time,
         status, total_price, discount, final_price, payment_method, notes, booked_by_customer)
        VALUES(%s,%s,%s,%s,%s,%s,'pending',%s,%s,%s,%s,%s,1)
    """, (
        cid, d['service_id'], staff_id,
        d['appointment_date'], d['start_time'], end_time,
        price, discount, final_price,
        d.get('payment_method', 'cash'),
        d.get('notes', '')
    ))
    db.commit()

    # Lấy ID vừa insert
    new_id = cur.lastrowid
    apt = db.execute("""
        SELECT a.*, s.name as service_name
        FROM appointments a
        JOIN services s ON a.service_id = s.id
        WHERE a.id = %s
    """, (new_id,)).fetchone()

    if not apt:
        return jsonify({'success': False, 'message': 'Lỗi tạo lịch hẹn'}), 500

    apt_dict = dict(apt)
    for k, v in apt_dict.items():
        if hasattr(v, 'isoformat'):
            apt_dict[k] = v.isoformat()
        elif hasattr(v, '__float__'):
            apt_dict[k] = float(v)

    return jsonify({'success': True, 'appointment': apt_dict, 'appointment_id': new_id})


@customer_bp.route('/api/appointments')
@customer_required
def my_appointments():
    db     = get_db()
    cid    = session['customer_id']
    status = request.args.get('status', '')

    query  = """
        SELECT a.*, s.name as service_name, s.duration,
               st.full_name as therapist_name,
               sc.name as category_name, sc.icon as category_icon
        FROM appointments a
        JOIN services s ON a.service_id = s.id
        LEFT JOIN staff st ON a.staff_id = st.id
        LEFT JOIN service_categories sc ON s.category_id = sc.id
        WHERE a.customer_id = %s
    """
    params = [cid]
    if status:
        query += " AND a.status = %s"
        params.append(status)
    query += " ORDER BY a.appointment_date DESC, a.start_time DESC"

    apts   = db.execute(query, params).fetchall()
    result = []
    for a in apts:
        ad = dict(a)
        for k, v in ad.items():
            if hasattr(v, 'isoformat'):
                ad[k] = v.isoformat()
            elif hasattr(v, '__float__') and not isinstance(v, (int, float)):
                ad[k] = float(v)
        result.append(ad)
    return jsonify({'appointments': result})


@customer_bp.route('/api/appointments/<int:apt_id>/cancel', methods=['PUT'])
@customer_required
def cancel_appointment(apt_id):
    db  = get_db()
    cid = session['customer_id']
    apt = db.execute(
        "SELECT * FROM appointments WHERE id=%s AND customer_id=%s", (apt_id, cid)
    ).fetchone()
    if not apt:
        return jsonify({'success': False, 'message': 'Không tìm thấy lịch hẹn'}), 404
    if apt['status'] not in ('pending', 'confirmed'):
        return jsonify({'success': False, 'message': 'Không thể hủy lịch hẹn này'}), 400

    db.execute(
        "UPDATE appointments SET status='cancelled', updated_at=CURRENT_TIMESTAMP WHERE id=%s",
        (apt_id,)
    )
    db.commit()
    return jsonify({'success': True})


# ─────────────────────────── REVIEWS API ───────────────────────────

@customer_bp.route('/api/reviews', methods=['GET'])
@customer_required
def my_reviews():
    db  = get_db()
    cid = session['customer_id']
    rows = db.execute("""
        SELECT a.id, a.appointment_date, s.name as service_name,
               s.id as service_id, a.staff_id, st.full_name as therapist_name,
               r.id as review_id, r.rating, r.comment, r.title, r.created_at as reviewed_at
        FROM appointments a
        JOIN services s ON a.service_id = s.id
        LEFT JOIN staff st ON a.staff_id = st.id
        LEFT JOIN reviews r ON r.appointment_id = a.id
        WHERE a.customer_id=%s AND a.status='completed'
        ORDER BY a.appointment_date DESC
    """, (cid,)).fetchall()

    result = []
    for r in rows:
        rd = dict(r)
        for k, v in rd.items():
            if hasattr(v, 'isoformat'):
                rd[k] = v.isoformat()
        result.append(rd)
    return jsonify({'appointments': result})


@customer_bp.route('/api/reviews', methods=['POST'])
@customer_required
def submit_review():
    db     = get_db()
    cid    = session['customer_id']
    d      = request.get_json()
    apt_id = d.get('appointment_id')
    rating = int(d.get('rating', 5))

    apt = db.execute("""
        SELECT * FROM appointments
        WHERE id=%s AND customer_id=%s AND status='completed'
    """, (apt_id, cid)).fetchone()
    if not apt:
        return jsonify({'success': False, 'message': 'Lịch hẹn không hợp lệ'}), 404

    existing = db.execute(
        "SELECT id FROM reviews WHERE appointment_id=%s", (apt_id,)
    ).fetchone()
    if existing:
        return jsonify({'success': False, 'message': 'Bạn đã đánh giá lịch hẹn này rồi'}), 409

    db.execute("""
        INSERT INTO reviews(appointment_id, customer_id, service_id, staff_id, rating, title, comment)
        VALUES(%s,%s,%s,%s,%s,%s,%s)
    """, (apt_id, cid, apt['service_id'], apt['staff_id'],
          rating, d.get('title', ''), d.get('comment', '')))

    db.execute("""
        UPDATE appointments SET feedback_rating=%s, feedback_text=%s,
        feedback_at=CURRENT_TIMESTAMP WHERE id=%s
    """, (rating, d.get('comment', ''), apt_id))

    if apt['staff_id']:
        avg_row = db.execute(
            "SELECT AVG(rating) as avg_r FROM reviews WHERE staff_id=%s", (apt['staff_id'],)
        ).fetchone()
        if avg_row and avg_row.get('avg_r'):
            db.execute(
                "UPDATE staff SET rating=%s WHERE id=%s",
                (round(float(avg_row['avg_r']), 1), apt['staff_id'])
            )
    db.commit()
    return jsonify({'success': True})


# ─────────────────────────── PAYMENT API ───────────────────────────

@customer_bp.route('/api/payment/<int:apt_id>', methods=['GET'])
@customer_required
def get_payment_info(apt_id):
    db  = get_db()
    cid = session['customer_id']
    apt = db.execute("""
        SELECT a.*, s.name as service_name, s.duration, st.full_name as therapist_name
        FROM appointments a
        JOIN services s ON a.service_id = s.id
        LEFT JOIN staff st ON a.staff_id = st.id
        WHERE a.id=%s AND a.customer_id=%s
    """, (apt_id, cid)).fetchone()
    if not apt:
        return jsonify({'error': 'Không tìm thấy'}), 404

    apt_dict = dict(apt)
    for k, v in apt_dict.items():
        if hasattr(v, 'isoformat'):
            apt_dict[k] = v.isoformat()
        elif hasattr(v, '__float__') and not isinstance(v, (int, float)):
            apt_dict[k] = float(v)
    return jsonify({'appointment': apt_dict})


@customer_bp.route('/api/payment/<int:apt_id>/pay', methods=['POST'])
@customer_required
def process_payment(apt_id):
    db     = get_db()
    cid    = session['customer_id']
    d      = request.get_json()
    method = d.get('method', 'cash')

    apt = db.execute(
        "SELECT * FROM appointments WHERE id=%s AND customer_id=%s", (apt_id, cid)
    ).fetchone()
    if not apt:
        return jsonify({'success': False, 'message': 'Không tìm thấy lịch hẹn'}), 404
    if apt['payment_status'] == 'paid':
        return jsonify({'success': False, 'message': 'Lịch hẹn đã được thanh toán'}), 400

    tx_ref     = f"LSP-{apt_id}-{uuid.uuid4().hex[:8].upper()}"
    pay_status = 'completed' if method in ('card', 'transfer', 'momo', 'vnpay') else 'pending'
    apt_pay    = 'paid' if pay_status == 'completed' else 'unpaid'
    paid_at    = datetime.now().isoformat() if pay_status == 'completed' else None

    db.execute("""
        INSERT INTO payments(appointment_id, customer_id, amount, method, status, transaction_ref, paid_at)
        VALUES(%s,%s,%s,%s,%s,%s,%s)
    """, (apt_id, cid, float(apt['final_price']), method, pay_status, tx_ref, paid_at))

    db.execute("""
        UPDATE appointments SET payment_method=%s, payment_status=%s,
        payment_ref=%s, updated_at=CURRENT_TIMESTAMP WHERE id=%s
    """, (method, apt_pay, tx_ref, apt_id))
    db.commit()

    return jsonify({
        'success':         True,
        'status':          pay_status,
        'transaction_ref': tx_ref,
        'amount':          float(apt['final_price']),
        'message':         'Thanh toán thành công! 🎉' if pay_status == 'completed' else 'Thanh toán tiền mặt tại quầy'
    })


# ─────────────────────────── CHATBOT ───────────────────────────────

@customer_bp.route('/api/chat', methods=['POST'])
@customer_required
def customer_chat():
    from flask import current_app
    db  = get_db()
    cid = session['customer_id']
    d   = request.get_json()
    user_message = d.get('message', '').strip()
    history      = d.get('history', [])
    session_id   = d.get('session_id', str(uuid.uuid4()))

    if not user_message:
        return jsonify({'error': 'Tin nhắn trống'}), 400

    customer = db.execute("SELECT * FROM customers WHERE id=%s", (cid,)).fetchone()
    customer = dict(customer) if customer else {}

    apts = db.execute("""
        SELECT a.*, s.name as sname FROM appointments a
        JOIN services s ON a.service_id = s.id
        WHERE a.customer_id=%s ORDER BY a.appointment_date DESC LIMIT 3
    """, (cid,)).fetchall()

    services = db.execute("""
        SELECT s.name, s.duration, s.price, s.discount_price, sc.name as cat
        FROM services s JOIN service_categories sc ON s.category_id = sc.id
        WHERE s.is_active=1
    """).fetchall()

    svc_list = "\n".join([
        f"- {s['name']} ({s['cat']}): {s['duration']} phút, {int(float(s['discount_price'] or s['price'])):,}đ"
        for s in services
    ])
    apt_hist = "\n".join([
        f"- {a['appointment_date']} {a['start_time']}: {a['sname']} ({a['status']})"
        for a in apts
    ]) or "Chưa có lịch hẹn"

    system = f"""Bạn là trợ lý AI của Lotus Spa & Wellness.
Khách hàng: {customer.get('full_name','')}, hạng {customer.get('membership_level','')}, {customer.get('loyalty_points',0)} điểm
Loại da: {customer.get('skin_type') or 'Chưa cập nhật'}
Lịch sử:\n{apt_hist}
Dịch vụ:\n{svc_list}
Giờ: 8:00-21:00 | SĐT: 0901 234 567 | Địa chỉ: 123 Nguyễn Huệ, Q1, HCM
Trả lời ngắn gọn, thân thiện, dùng emoji phù hợp, bằng tiếng Việt."""

    messages = [{'role': m['role'], 'content': m['content']} for m in history[-8:]]
    messages.append({'role': 'user', 'content': user_message})

    ai_response = _call_claude(system, messages, current_app) or _demo_response(user_message, customer)

    try:
        cs       = db.execute("SELECT id FROM chat_sessions WHERE session_id=%s", (session_id,)).fetchone()
        all_msgs = history + [{'role':'user','content':user_message},{'role':'assistant','content':ai_response}]
        if cs:
            db.execute("UPDATE chat_sessions SET messages=%s, updated_at=CURRENT_TIMESTAMP WHERE session_id=%s",
                       (json.dumps(all_msgs[-20:]), session_id))
        else:
            db.execute("INSERT INTO chat_sessions(session_id, customer_id, messages) VALUES(%s,%s,%s)",
                       (session_id, cid, json.dumps(all_msgs[-20:])))
        db.commit()
    except Exception:
        pass

    return jsonify({'success': True, 'response': ai_response, 'session_id': session_id})


def _call_claude(system, messages, app):
    import urllib.request, json as _json
    api_key = app.config.get('ANTHROPIC_API_KEY', '')
    if not api_key or 'YOUR_' in api_key:
        return None
    try:
        payload = {
            'model':      app.config.get('AI_MODEL', 'claude-sonnet-4-20250514'),
            'max_tokens': 1024,
            'system':     system,
            'messages':   messages,
        }
        req = urllib.request.Request(
            'https://api.anthropic.com/v1/messages',
            data=_json.dumps(payload).encode(),
            headers={
                'Content-Type':      'application/json',
                'x-api-key':         api_key,
                'anthropic-version': '2023-06-01',
            },
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            return _json.loads(r.read())['content'][0]['text']
    except Exception:
        return None


def _demo_response(msg, customer):
    msg  = msg.lower()
    name = (customer.get('full_name') or 'bạn').split()[0]
    pts  = customer.get('loyalty_points', 0)
    skin = customer.get('skin_type') or 'chưa cập nhật'

    if any(w in msg for w in ['chào','hello','hi','xin chào']):
        return f"🌸 Chào {name}! Mình là Lily, trợ lý AI của Lotus Spa. Mình có thể giúp bạn đặt lịch, tư vấn dịch vụ, hoặc giải đáp thắc mắc nhé! 😊"
    if any(w in msg for w in ['giá','bao nhiêu','chi phí']):
        return "💰 Bảng giá tham khảo:\n\n✨ Facial cơ bản: **299,000đ** (60p)\n💆 Massage thư giãn: **350,000đ** (60p)\n💅 Sơn gel: **250,000đ**\n🌿 Waxing: từ **200,000đ**\n👑 Gói Detox: **1,690,000đ**"
    if any(w in msg for w in ['đặt lịch','book','hẹn']):
        return f"📅 Để đặt lịch, {name} vào mục **Đặt lịch** ở menu bên trái nhé! Chọn dịch vụ → ngày giờ → xác nhận là xong 😊"
    if any(w in msg for w in ['điểm','tích lũy','loyalty']):
        return f"⭐ {name} hiện có **{pts} điểm** tích lũy! Cứ 10,000đ = 1 điểm. Đổi điểm lấy dịch vụ miễn phí tại quầy nhé 🎁"
    if any(w in msg for w in ['da','mụn','facial','dưỡng']):
        return f"✨ Với loại da **{skin}** của {name}:\n\n🌟 Facial cơ bản (299k) - làm sạch dưỡng ẩm\n🔬 Trị liệu mụn (490k) - nếu da có mụn\n⚡ Nâng cơ RF (800k) - trẻ hóa da\n\nBạn muốn đặt lịch không? 🌸"
    if any(w in msg for w in ['massage','đau lưng','thư giãn']):
        return "💆 Dịch vụ Massage:\n\n🌿 Thư giãn 60p: **350,000đ**\n🔥 Đá nóng 90p: **650,000đ**\n🙏 Thái 90p: **450,000đ**\n\nChuyên viên 5-8 năm kinh nghiệm ⭐"
    if any(w in msg for w in ['thanh toán','payment','trả tiền']):
        return "💳 Hình thức thanh toán:\n✅ Tiền mặt\n✅ Chuyển khoản\n✅ Thẻ tín dụng\n✅ MoMo\n✅ VNPay"
    if any(w in msg for w in ['giờ','địa chỉ','ở đâu','mở cửa']):
        return "📍 Lotus Spa\n⏰ 8:00 - 21:00 mỗi ngày\n📞 0901 234 567\n🗺️ 123 Nguyễn Huệ, Q1, TP.HCM"
    return f"🌸 Chào {name}! Mình có thể giúp bạn:\n📅 Đặt lịch hẹn\n💆 Tư vấn dịch vụ\n💰 Thông tin giá\n⭐ Kiểm tra điểm\n💳 Hỗ trợ thanh toán\n\nBạn cần hỗ trợ gì ạ? 😊"