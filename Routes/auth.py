"""
Authentication Routes
"""
from flask import Blueprint, render_template, request, session, redirect, url_for, jsonify
import hashlib
from database.db import get_db

auth_bp = Blueprint('auth', __name__)


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        if session.get('user_id'):
            return redirect(url_for('dashboard.index'))
        if session.get('customer_id'):
            return redirect('/kh/dashboard')
        return render_template('login.html')
    
    data = request.get_json() or request.form
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    if not username or not password:
        return jsonify({'success': False, 'message': 'Vui lòng nhập đầy đủ thông tin'}), 400
    
    db = get_db()
    user = db.execute(
        "SELECT * FROM users WHERE username=? AND is_active=1",
        (username,)
    ).fetchone()
    
    if user and user['password_hash'] == hash_password(password):
        session.permanent = True
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['full_name'] = user['full_name']
        session['role'] = user['role']
        return jsonify({'success': True, 'redirect': '/'})
    
    return jsonify({'success': False, 'message': 'Sai tên đăng nhập hoặc mật khẩu'}), 401


@auth_bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.login'))


@auth_bp.route('/me')
def me():
    if not session.get('user_id'):
        return jsonify({'error': 'Unauthorized'}), 401
    return jsonify({
        'id': session['user_id'],
        'username': session['username'],
        'full_name': session['full_name'],
        'role': session['role']
    })
