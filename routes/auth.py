"""
Authentication - 1 trang đăng nhập cho tất cả (admin, staff, khách hàng)
Hệ thống tự nhận loại tài khoản và redirect đúng nơi.
"""
from flask import Blueprint, render_template, request, session, redirect, url_for, jsonify
import hashlib
from database.db import get_db

auth_bp = Blueprint('auth', __name__)


def hash_password(p):
    return hashlib.sha256(p.encode()).hexdigest()


# ── Trang login duy nhất ──────────────────────────────────────
@auth_bp.route('/login', methods=['GET'])
def login():
    # Nếu đã đăng nhập → chuyển đúng trang
    if session.get('user_id'):
        return redirect('/')
    if session.get('customer_id'):
        return redirect('/kh/dashboard')
    return render_template('login.html')


# ── API đăng nhập thống nhất ──────────────────────────────────
@auth_bp.route('/api/login', methods=['POST'])
def api_login():
    """
    Nhận { login, password }
    login  = username (staff) hoặc phone/email (khách hàng)
    Hệ thống tìm staff trước, nếu không thấy thì tìm khách hàng.
    """
    data     = request.get_json() or {}
    login_id = data.get('login', '').strip()
    password = data.get('password', '')

    if not login_id or not password:
        return jsonify({'success': False, 'message': 'Vui lòng nhập đầy đủ thông tin'}), 400

    db = get_db()
    pwd_hash = hash_password(password)

    # 1️⃣  Thử tìm nhân viên / admin (username)
    user = db.execute(
        "SELECT * FROM users WHERE username=? AND is_active=1",
        (login_id,)
    ).fetchone()

    if user and user['password_hash'] == pwd_hash:
        session.permanent = True
        session['user_id']   = user['id']
        session['username']  = user['username']
        session['full_name'] = user['full_name']
        session['role']      = user['role']
        return jsonify({
            'success':  True,
            'type':     'staff',
            'role':     user['role'],
            'name':     user['full_name'],
            'redirect': '/'
        })

    # 2️⃣  Thử tìm khách hàng (phone hoặc email)
    customer = db.execute(
        "SELECT * FROM customers WHERE (phone=? OR email=?) AND is_active=1",
        (login_id, login_id)
    ).fetchone()

    if customer and customer['password_hash'] and customer['password_hash'] == pwd_hash:
        session.permanent = True
        session['customer_id']         = customer['id']
        session['customer_name']       = customer['full_name']
        session['customer_phone']      = customer['phone']
        session['customer_membership'] = customer['membership_level']
        return jsonify({
            'success':  True,
            'type':     'customer',
            'name':     customer['full_name'],
            'redirect': '/kh/dashboard'
        })

    return jsonify({'success': False, 'message': 'Sai thông tin đăng nhập'}), 401


# ── API đăng ký khách hàng ────────────────────────────────────
@auth_bp.route('/api/register', methods=['POST'])
def api_register():
    db   = get_db()
    data = request.get_json() or {}
    name     = data.get('full_name', '').strip()
    phone    = data.get('phone', '').strip()
    email    = data.get('email', '').strip() or None
    password = data.get('password', '')
    gender   = data.get('gender', 'female')

    if not name or not phone or not password:
        return jsonify({'success': False, 'message': 'Vui lòng nhập đầy đủ thông tin bắt buộc'}), 400
    if len(password) < 6:
        return jsonify({'success': False, 'message': 'Mật khẩu tối thiểu 6 ký tự'}), 400
    if db.execute("SELECT id FROM customers WHERE phone=?", (phone,)).fetchone():
        return jsonify({'success': False, 'message': 'Số điện thoại đã được đăng ký'}), 409
    if email and db.execute("SELECT id FROM customers WHERE email=?", (email,)).fetchone():
        return jsonify({'success': False, 'message': 'Email đã được đăng ký'}), 409

    db.execute(
        "INSERT INTO customers(full_name,phone,email,password_hash,gender) VALUES(?,?,?,?,?)",
        (name, phone, email, hash_password(password), gender)
    )
    db.commit()

    customer = db.execute("SELECT * FROM customers WHERE phone=?", (phone,)).fetchone()
    session.permanent = True
    session['customer_id']         = customer['id']
    session['customer_name']       = customer['full_name']
    session['customer_phone']      = customer['phone']
    session['customer_membership'] = customer['membership_level']
    return jsonify({'success': True, 'redirect': '/kh/dashboard'})


# ── Đăng xuất ─────────────────────────────────────────────────
@auth_bp.route('/logout')
def logout():
    session.clear()
    return redirect('/auth/login')


# ── Thông tin user hiện tại ───────────────────────────────────
@auth_bp.route('/me')
def me():
    if session.get('user_id'):
        return jsonify({
            'type':      'staff',
            'id':        session['user_id'],
            'username':  session['username'],
            'full_name': session['full_name'],
            'role':      session['role']
        })
    if session.get('customer_id'):
        return jsonify({
            'type':       'customer',
            'id':         session['customer_id'],
            'full_name':  session['customer_name'],
            'membership': session['customer_membership']
        })
    return jsonify({'error': 'Chưa đăng nhập'}), 401
