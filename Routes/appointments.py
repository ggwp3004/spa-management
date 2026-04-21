"""
Appointments Routes
"""
from flask import Blueprint, request, jsonify, session
from database.db import get_db
from functools import wraps
from datetime import date

appointments_bp = Blueprint('appointments', __name__)

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


@appointments_bp.route('/', methods=['GET'])
@login_required
def get_appointments():
    db = get_db()
    apt_date = request.args.get('date', date.today().isoformat())
    status = request.args.get('status', '')
    customer_id = request.args.get('customer_id', '')
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    offset = (page - 1) * per_page

    query = """
        SELECT a.*, c.full_name as customer_name, c.phone as customer_phone,
               s.name as service_name, s.duration,
               st.full_name as therapist_name
        FROM appointments a
        JOIN customers c ON a.customer_id = c.id
        JOIN services s ON a.service_id = s.id
        LEFT JOIN staff st ON a.staff_id = st.id
        WHERE 1=1
    """
    params = []

    if apt_date:
        query += " AND a.appointment_date = ?"
        params.append(apt_date)
    if status:
        query += " AND a.status = ?"
        params.append(status)
    if customer_id:
        query += " AND a.customer_id = ?"
        params.append(customer_id)

    count_query = query.replace(
        "SELECT a.*, c.full_name as customer_name, c.phone as customer_phone, s.name as service_name, s.duration, st.full_name as therapist_name",
        "SELECT COUNT(*)"
    )
    total = db.execute(count_query, params).fetchone()[0]

    query += " ORDER BY a.start_time LIMIT ? OFFSET ?"
    params += [per_page, offset]

    appointments = db.execute(query, params).fetchall()
    return jsonify({
        'appointments': [dict(a) for a in appointments],
        'total': total,
        'page': page,
        'pages': (total + per_page - 1) // per_page
    })


@appointments_bp.route('/', methods=['POST'])
@login_required
def create_appointment():
    db = get_db()
    data = request.get_json()

    required = ['customer_id', 'service_id', 'appointment_date', 'start_time']
    for f in required:
        if not data.get(f):
            return jsonify({'error': f'Thiếu trường: {f}'}), 400

    service = db.execute("SELECT * FROM services WHERE id=?", (data['service_id'],)).fetchone()
    if not service:
        return jsonify({'error': 'Dịch vụ không tồn tại'}), 404

    price = service['discount_price'] or service['price']
    discount = data.get('discount', 0)
    final_price = price - discount

    # Calculate end time
    from datetime import datetime, timedelta
    start_dt = datetime.strptime(data['start_time'], '%H:%M')
    end_dt = start_dt + timedelta(minutes=service['duration'])
    end_time = end_dt.strftime('%H:%M')

    db.execute("""
        INSERT INTO appointments (customer_id, service_id, staff_id, appointment_date, 
            start_time, end_time, status, total_price, discount, final_price, 
            payment_method, notes, created_by)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, (
        data['customer_id'], data['service_id'], data.get('staff_id'),
        data['appointment_date'], data['start_time'], end_time,
        'pending', price, discount, final_price,
        data.get('payment_method'), data.get('notes'), session['user_id']
    ))
    db.commit()
    return jsonify({'success': True}), 201


@appointments_bp.route('/<int:apt_id>/status', methods=['PUT'])
@login_required
def update_status(apt_id):
    db = get_db()
    data = request.get_json()
    new_status = data.get('status')

    valid = ['pending', 'confirmed', 'in_progress', 'completed', 'cancelled']
    if new_status not in valid:
        return jsonify({'error': 'Trạng thái không hợp lệ'}), 400

    db.execute(
        "UPDATE appointments SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
        (new_status, apt_id)
    )
    
    # If completed, update customer stats
    if new_status == 'completed':
        apt = db.execute("SELECT * FROM appointments WHERE id=?", (apt_id,)).fetchone()
        if apt:
            points = int(apt['final_price'] / 10000)
            db.execute("""
                UPDATE customers SET 
                    total_spent = total_spent + ?,
                    visit_count = visit_count + 1,
                    loyalty_points = loyalty_points + ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id=?
            """, (apt['final_price'], points, apt['customer_id']))
    
    db.commit()
    return jsonify({'success': True})


@appointments_bp.route('/<int:apt_id>', methods=['DELETE'])
@login_required
def delete_appointment(apt_id):
    db = get_db()
    db.execute("DELETE FROM appointments WHERE id=?", (apt_id,))
    db.commit()
    return jsonify({'success': True})
