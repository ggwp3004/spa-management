"""
Authentication - Đăng nhập thống nhất + Xác thực OTP qua Email
"""
from flask import Blueprint, render_template, request, session, redirect, url_for, jsonify
import hashlib, random, string, smtplib, re
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from database.db import get_db
from datetime import datetime, timedelta

auth_bp = Blueprint('auth', __name__)


def hash_password(p):
    return hashlib.sha256(p.encode()).hexdigest()


def validate_phone(phone):
    """Kiểm tra SĐT Việt Nam hợp lệ"""
    pattern = r'^(0[3|5|7|8|9])+([0-9]{8})$'
    return bool(re.match(pattern, phone.strip()))


def validate_email(email):
    """Kiểm tra định dạng email"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email.strip()))


def generate_otp():
    """Tạo mã OTP 6 chữ số"""
    return ''.join(random.choices(string.digits, k=6))


def send_otp_email(to_email, otp, name=''):
    """Gửi OTP qua Gmail SMTP"""
    from flask import current_app
    cfg = current_app.config

    gmail_user = cfg.get('GMAIL_USER', '')
    gmail_pass = cfg.get('GMAIL_APP_PASSWORD', '')

    if not gmail_user or not gmail_pass:
        # Gmail chưa cấu hình → trả về OTP để hiển thị trên màn hình
        return False, otp  # False = không gửi được, err = otp để hiện

    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f'[Lotus Spa] Mã xác thực OTP: {otp}'
        msg['From']    = f'Lotus Spa <{gmail_user}>'
        msg['To']      = to_email

        html = f"""
        <div style="font-family:Arial,sans-serif;max-width:480px;margin:0 auto;padding:20px;">
          <div style="text-align:center;margin-bottom:24px;">
            <h2 style="color:#7D3528;">🌸 Lotus Spa & Wellness</h2>
          </div>
          <div style="background:#FDF9F5;border-radius:12px;padding:28px;border:1px solid #EDE4DC;">
            <p style="font-size:16px;color:#3D2B1F;">Xin chào <strong>{name or to_email}</strong>,</p>
            <p style="color:#6B4C42;margin:12px 0;">Mã xác thực OTP của bạn là:</p>
            <div style="text-align:center;margin:20px 0;">
              <span style="font-size:36px;font-weight:bold;letter-spacing:10px;
                color:#7D3528;background:#F4E8E0;padding:12px 24px;border-radius:12px;">
                {otp}
              </span>
            </div>
            <p style="color:#8C7A72;font-size:13px;">⏰ Mã có hiệu lực trong <strong>5 phút</strong></p>
            <p style="color:#8C7A72;font-size:13px;">🔒 Không chia sẻ mã này với bất kỳ ai!</p>
          </div>
          <p style="text-align:center;color:#A08070;font-size:12px;margin-top:16px;">
            © 2026 Lotus Spa & Wellness | 123 Nguyễn Huệ, Q1, TP.HCM
          </p>
        </div>
        """
        msg.attach(MIMEText(html, 'html'))

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
            smtp.login(gmail_user, gmail_pass)
            smtp.sendmail(gmail_user, to_email, msg.as_string())

        return True, None
    except Exception as e:
        print(f'[Email] Error: {e}')
        return False, str(e)


# ── Trang login duy nhất ─────────────────────────────────────
@auth_bp.route('/login', methods=['GET'])
def login():
    if session.get('user_id'):
        return redirect('/')
    if session.get('customer_id'):
        return redirect('/kh/dashboard')
    return render_template('login.html')


# ── API đăng nhập thống nhất ─────────────────────────────────
@auth_bp.route('/api/login', methods=['POST'])
def api_login():
    data     = request.get_json() or {}
    login_id = data.get('login', '').strip()
    password = data.get('password', '')

    if not login_id or not password:
        return jsonify({'success': False, 'message': 'Vui lòng nhập đầy đủ thông tin'}), 400

    db       = get_db()
    pwd_hash = hash_password(password)

    # 1. Tìm nhân viên / admin
    user = db.execute(
        "SELECT * FROM users WHERE username=%s AND is_active=1", (login_id,)
    ).fetchone()

    if user and user['password_hash'] == pwd_hash:
        session.permanent = True
        session['user_id']   = user['id']
        session['username']  = user['username']
        session['full_name'] = user['full_name']
        session['role']      = user['role']
        return jsonify({'success': True, 'type': 'staff', 'redirect': '/'})

    # 2. Tìm khách hàng
    customer = db.execute(
        "SELECT * FROM customers WHERE (phone=%s OR email=%s) AND is_active=1",
        (login_id, login_id)
    ).fetchone()

    if customer and customer['password_hash'] and customer['password_hash'] == pwd_hash:
        # Kiểm tra đã xác thực chưa
        if not customer.get('is_verified'):
            return jsonify({
                'success':     False,
                'need_verify': True,
                'message':     'Tài khoản chưa xác thực. Vui lòng xác thực SĐT/Email!',
                'login_id':    login_id
            }), 403

        session.permanent = True
        session['customer_id']         = customer['id']
        session['customer_name']       = customer['full_name']
        session['customer_phone']      = customer['phone']
        session['customer_membership'] = customer['membership_level']
        return jsonify({'success': True, 'type': 'customer', 'redirect': '/kh/dashboard'})

    return jsonify({'success': False, 'message': 'Sai thông tin đăng nhập'}), 401


# ── API đăng ký ──────────────────────────────────────────────
@auth_bp.route('/api/register', methods=['POST'])
def api_register():
    db   = get_db()
    data = request.get_json() or {}
    name     = data.get('full_name', '').strip()
    phone    = data.get('phone', '').strip()
    email    = data.get('email', '').strip() or None
    password = data.get('password', '')
    gender   = data.get('gender', 'female')

    # Validate
    if not name or not phone or not password:
        return jsonify({'success': False, 'message': 'Vui lòng nhập đầy đủ thông tin bắt buộc'}), 400

    if not validate_phone(phone):
        return jsonify({'success': False, 'message': 'Số điện thoại không hợp lệ! VD: 0901234567'}), 400

    if len(password) < 6:
        return jsonify({'success': False, 'message': 'Mật khẩu tối thiểu 6 ký tự'}), 400

    if email and not validate_email(email):
        return jsonify({'success': False, 'message': 'Địa chỉ Email không hợp lệ!'}), 400

    if db.execute("SELECT id FROM customers WHERE phone=%s", (phone,)).fetchone():
        return jsonify({'success': False, 'message': 'Số điện thoại đã được đăng ký'}), 409

    if email and db.execute("SELECT id FROM customers WHERE email=%s", (email,)).fetchone():
        return jsonify({'success': False, 'message': 'Email đã được đăng ký'}), 409

    # Tạo tài khoản (chưa xác thực)
    db.execute("""
        INSERT INTO customers(full_name, phone, email, password_hash, gender, is_verified)
        VALUES(%s,%s,%s,%s,%s, 0)
    """, (name, phone, email, hash_password(password), gender))
    db.commit()

    # Gửi OTP xác thực
    otp        = generate_otp()
    expires_at = (datetime.now() + timedelta(minutes=5)).strftime('%Y-%m-%d %H:%M:%S')

    # Lưu OTP vào DB
    db.execute("""
        UPDATE customers SET otp_code=%s, otp_expires=%s WHERE phone=%s
    """, (otp, expires_at, phone))
    db.commit()

    # Gửi OTP qua email nếu có, ngược lại trả về OTP để test
    otp_sent  = None
    send_to   = email or None
    demo_otp  = None

    if send_to:
        ok, err = send_otp_email(send_to, otp, name)
        if ok:
            otp_sent = 'email'
            demo_otp = None  # Gửi email thật thành công
        else:
            demo_otp = err or otp  # Hiển thị OTP trên màn hình
    else:
        demo_otp = otp  # Chưa có email → hiển thị OTP

    resp = {
        'success':  True,
        'message':  'Đăng ký thành công! Vui lòng nhập mã OTP để xác thực.',
        'phone':    phone,
        'otp_sent': otp_sent,
    }
    if demo_otp:
        resp['demo_otp'] = demo_otp  # Chỉ dùng khi test, production nên bỏ
    return jsonify(resp)


# ── API xác thực OTP ─────────────────────────────────────────
@auth_bp.route('/api/verify-otp', methods=['POST'])
def verify_otp():
    db   = get_db()
    data = request.get_json() or {}
    phone = data.get('phone', '').strip()
    otp   = data.get('otp', '').strip()

    if not phone or not otp:
        return jsonify({'success': False, 'message': 'Thiếu thông tin'}), 400

    customer = db.execute(
        "SELECT * FROM customers WHERE phone=%s", (phone,)
    ).fetchone()

    if not customer:
        return jsonify({'success': False, 'message': 'Không tìm thấy tài khoản'}), 404

    if customer.get('is_verified'):
        return jsonify({'success': False, 'message': 'Tài khoản đã được xác thực rồi'}), 400

    if customer['otp_code'] != otp:
        return jsonify({'success': False, 'message': 'Mã OTP không đúng!'}), 400

    # Kiểm tra hết hạn
    if customer['otp_expires']:
        expires = customer['otp_expires']
        if isinstance(expires, str):
            expires = datetime.strptime(expires, '%Y-%m-%d %H:%M:%S')
        if datetime.now() > expires:
            return jsonify({'success': False, 'message': 'Mã OTP đã hết hạn! Vui lòng gửi lại.'}), 400

    # Xác thực thành công
    db.execute("""
        UPDATE customers SET is_verified=1, otp_code=NULL, otp_expires=NULL WHERE phone=%s
    """, (phone,))
    db.commit()

    # Tự động đăng nhập
    c = db.execute("SELECT * FROM customers WHERE phone=%s", (phone,)).fetchone()
    session.permanent = True
    session['customer_id']         = c['id']
    session['customer_name']       = c['full_name']
    session['customer_phone']      = c['phone']
    session['customer_membership'] = c['membership_level']

    return jsonify({'success': True, 'redirect': '/kh/dashboard', 'message': 'Xác thực thành công! 🎉'})


# ── API gửi lại OTP ──────────────────────────────────────────
@auth_bp.route('/api/resend-otp', methods=['POST'])
def resend_otp():
    db   = get_db()
    data = request.get_json() or {}
    phone = data.get('phone', '').strip()

    customer = db.execute(
        "SELECT * FROM customers WHERE phone=%s", (phone,)
    ).fetchone()

    if not customer:
        return jsonify({'success': False, 'message': 'Không tìm thấy tài khoản'}), 404

    otp        = generate_otp()
    expires_at = (datetime.now() + timedelta(minutes=5)).strftime('%Y-%m-%d %H:%M:%S')

    db.execute(
        "UPDATE customers SET otp_code=%s, otp_expires=%s WHERE phone=%s",
        (otp, expires_at, phone)
    )
    db.commit()

    demo_otp = None
    if customer.get('email'):
        ok, err = send_otp_email(customer['email'], otp, customer['full_name'])
        if ok:
            demo_otp = None  # Gửi thật thành công
        else:
            demo_otp = err or otp  # Hiển thị OTP
    else:
        demo_otp = otp

    resp = {'success': True, 'message': 'Đã gửi lại mã OTP!'}
    if demo_otp:
        resp['demo_otp'] = demo_otp
    return jsonify(resp)


# ── Đăng xuất ────────────────────────────────────────────────
@auth_bp.route('/logout')
def logout():
    session.clear()
    return redirect('/auth/login')


@auth_bp.route('/me')
def me():
    if session.get('user_id'):
        return jsonify({'type': 'staff', 'id': session['user_id'],
                        'full_name': session['full_name'], 'role': session['role']})
    if session.get('customer_id'):
        return jsonify({'type': 'customer', 'id': session['customer_id'],
                        'full_name': session['customer_name']})
    return jsonify({'error': 'Chưa đăng nhập'}), 401