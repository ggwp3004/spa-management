"""
Appointments Routes - Fixed for MySQL
"""
from flask import Blueprint, request, jsonify, session
from database.db import get_db
from functools import wraps
from datetime import date, datetime, timedelta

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
    db       = get_db()
    apt_date = request.args.get('date', date.today().isoformat())
    status   = request.args.get('status', '')
    customer_id = request.args.get('customer_id', '')
    page     = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    offset   = (page - 1) * per_page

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
    count_query = """
        SELECT COUNT(*) as cnt
        FROM appointments a
        JOIN customers c ON a.customer_id = c.id
        JOIN services s ON a.service_id = s.id
        LEFT JOIN staff st ON a.staff_id = st.id
        WHERE 1=1
    """
    params       = []
    count_params = []

    if apt_date:
        query       += " AND a.appointment_date = %s"
        count_query += " AND a.appointment_date = %s"
        params.append(apt_date)
        count_params.append(apt_date)

    if status:
        query       += " AND a.status = %s"
        count_query += " AND a.status = %s"
        params.append(status)
        count_params.append(status)

    if customer_id:
        query       += " AND a.customer_id = %s"
        count_query += " AND a.customer_id = %s"
        params.append(customer_id)
        count_params.append(customer_id)

    total_row = db.execute(count_query, count_params).fetchone()
    total     = total_row.get('cnt', 0) if total_row else 0

    query += " ORDER BY a.start_time LIMIT %s OFFSET %s"
    params += [per_page, offset]

    appointments = db.execute(query, params).fetchall()

    result = []
    for a in appointments:
        ad = dict(a)
        for k, v in ad.items():
            if hasattr(v, 'isoformat'):
                ad[k] = v.isoformat()
            elif hasattr(v, '__float__') and not isinstance(v, (int, float)):
                ad[k] = float(v)
        result.append(ad)

    return jsonify({
        'appointments': result,
        'total':        total,
        'page':         page,
        'pages':        (total + per_page - 1) // per_page if per_page else 1
    })


@appointments_bp.route('/', methods=['POST'])
@login_required
def create_appointment():
    db = get_db()
    d  = request.get_json()

    required = ['customer_id', 'service_id', 'appointment_date', 'start_time']
    for f in required:
        if not d.get(f):
            return jsonify({'error': f'Thiếu trường: {f}'}), 400

    service = db.execute(
        "SELECT * FROM services WHERE id=%s", (d['service_id'],)
    ).fetchone()
    if not service:
        return jsonify({'error': 'Dịch vụ không tồn tại'}), 404

    price       = float(service['discount_price'] or service['price'])
    discount    = float(d.get('discount', 0) or 0)
    final_price = price - discount

    start_dt = datetime.strptime(d['start_time'], '%H:%M')
    end_dt   = start_dt + timedelta(minutes=int(service['duration']))
    end_time = end_dt.strftime('%H:%M')

    db.execute("""
        INSERT INTO appointments
        (customer_id, service_id, staff_id, appointment_date, start_time, end_time,
         status, total_price, discount, final_price, payment_method, notes, created_by)
        VALUES(%s,%s,%s,%s,%s,%s,'pending',%s,%s,%s,%s,%s,%s)
    """, (
        d['customer_id'], d['service_id'], d.get('staff_id') or None,
        d['appointment_date'], d['start_time'], end_time,
        price, discount, final_price,
        d.get('payment_method'), d.get('notes'),
        session['user_id']
    ))
    db.commit()
    return jsonify({'success': True}), 201


@appointments_bp.route('/<int:apt_id>/status', methods=['PUT'])
@login_required
def update_status(apt_id):
    db       = get_db()
    d        = request.get_json()
    new_status = d.get('status')

    valid = ['pending', 'confirmed', 'in_progress', 'completed', 'cancelled']
    if new_status not in valid:
        return jsonify({'error': 'Trạng thái không hợp lệ'}), 400

    db.execute(
        "UPDATE appointments SET status=%s, updated_at=CURRENT_TIMESTAMP WHERE id=%s",
        (new_status, apt_id)
    )

    # Nếu hoàn thành → cập nhật thống kê khách hàng
    if new_status == 'completed':
        apt = db.execute(
            "SELECT * FROM appointments WHERE id=%s", (apt_id,)
        ).fetchone()
        if apt:
            points = int(float(apt['final_price']) / 10000)
            db.execute("""
                UPDATE customers SET
                    total_spent    = total_spent + %s,
                    visit_count    = visit_count + 1,
                    loyalty_points = loyalty_points + %s,
                    updated_at     = CURRENT_TIMESTAMP
                WHERE id=%s
            """, (float(apt['final_price']), points, apt['customer_id']))

    db.commit()
    return jsonify({'success': True})


@appointments_bp.route('/<int:apt_id>', methods=['DELETE'])
@login_required
def delete_appointment(apt_id):
    db = get_db()
    db.execute("DELETE FROM appointments WHERE id=%s", (apt_id,))
    db.commit()
    return jsonify({'success': True})