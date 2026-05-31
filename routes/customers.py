"""
Customer Management Routes
"""
from flask import Blueprint, request, jsonify, session
from database.db import get_db
from datetime import datetime
from functools import wraps

customers_bp = Blueprint('customers', __name__)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


@customers_bp.route('/', methods=['GET'])
@login_required
def get_customers():
    db = get_db()
    search = request.args.get('search', '')
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 10))
    membership = request.args.get('membership', '')
    offset = (page - 1) * per_page
    
    query = "SELECT * FROM customers WHERE 1=1"
    params = []
    
    if search:
        query += " AND (full_name LIKE %s OR phone LIKE %s OR email LIKE %s)"
        params += [f'%{search}%', f'%{search}%', f'%{search}%']
    
    if membership:
        query += " AND membership_level = %s"
        params.append(membership)
    
    total = (db.execute(query.replace("SELECT *", "SELECT COUNT(*) as cnt"), params).fetchone() or {}).get("cnt", 0)
    
    query += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
    params += [per_page, offset]
    
    customers = db.execute(query, params).fetchall()
    
    return jsonify({
        'customers': [dict(c) for c in customers],
        'total': total,
        'page': page,
        'pages': (total + per_page - 1) // per_page
    })


@customers_bp.route('/<int:customer_id>', methods=['GET'])
@login_required
def get_customer(customer_id):
    db = get_db()
    customer = db.execute("SELECT * FROM customers WHERE id=%s", (customer_id,)).fetchone()
    
    if not customer:
        return jsonify({'error': 'Không tìm thấy khách hàng'}), 404
    
    # Get appointment history
    appointments = db.execute("""
        SELECT a.*, s.name as service_name, st.full_name as therapist_name
        FROM appointments a
        JOIN services s ON a.service_id = s.id
        LEFT JOIN staff st ON a.staff_id = st.id
        WHERE a.customer_id = %s
        ORDER BY a.appointment_date DESC, a.start_time DESC
        LIMIT 20
    """, (customer_id,)).fetchall()
    
    return jsonify({
        'customer': dict(customer),
        'appointments': [dict(a) for a in appointments]
    })


@customers_bp.route('/', methods=['POST'])
@login_required
def create_customer():
    db = get_db()
    data = request.get_json()
    
    required = ['full_name', 'phone']
    for field in required:
        if not data.get(field):
            return jsonify({'error': f'Thiếu trường: {field}'}), 400
    
    # Check phone duplicate
    existing = db.execute("SELECT id FROM customers WHERE phone=%s", (data['phone'],)).fetchone()
    if existing:
        return jsonify({'error': 'Số điện thoại đã tồn tại'}), 409
    
    db.execute("""
        INSERT INTO customers (full_name, phone, email, date_of_birth, gender, address, skin_type, allergies, notes)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        data['full_name'], data['phone'], data.get('email'),
        data.get('date_of_birth'), data.get('gender', 'female'),
        data.get('address'), data.get('skin_type'), data.get('allergies'), data.get('notes')
    ))
    db.commit()
    
    customer = db.execute("SELECT * FROM customers WHERE phone=%s", (data['phone'],)).fetchone()
    return jsonify({'success': True, 'customer': dict(customer)}), 201


@customers_bp.route('/<int:customer_id>', methods=['PUT'])
@login_required
def update_customer(customer_id):
    db = get_db()
    data = request.get_json()
    
    existing = db.execute("SELECT id FROM customers WHERE id=%s", (customer_id,)).fetchone()
    if not existing:
        return jsonify({'error': 'Không tìm thấy khách hàng'}), 404
    
    db.execute("""
        UPDATE customers SET 
            full_name=%s, phone=%s, email=%s, date_of_birth=%s, gender=%s,
            address=%s, skin_type=%s, allergies=%s, notes=%s, updated_at=CURRENT_TIMESTAMP
        WHERE id=%s
    """, (
        data['full_name'], data['phone'], data.get('email'),
        data.get('date_of_birth'), data.get('gender', 'female'),
        data.get('address'), data.get('skin_type'), data.get('allergies'),
        data.get('notes'), customer_id
    ))
    db.commit()
    
    customer = db.execute("SELECT * FROM customers WHERE id=%s", (customer_id,)).fetchone()
    return jsonify({'success': True, 'customer': dict(customer)})


@customers_bp.route('/<int:customer_id>', methods=['DELETE'])
@login_required
def delete_customer(customer_id):
    db = get_db()
    db.execute("DELETE FROM customers WHERE id=%s", (customer_id,))
    db.commit()
    return jsonify({'success': True})
