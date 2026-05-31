"""Staff Routes - availability check, detailed reviews, revenue report"""
from flask import Blueprint, request, jsonify, session
from database.db import get_db
from functools import wraps

staff_bp = Blueprint('staff', __name__)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


def any_login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id') and not session.get('customer_id'):
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


@staff_bp.route('/', methods=['GET'])
@any_login_required
def get_staff():
    db = get_db()
    rows = db.execute("SELECT * FROM staff WHERE is_available=1 ORDER BY full_name").fetchall()
    result = []
    for s in rows:
        sd = dict(s)
        sd['rating'] = float(sd['rating']) if sd.get('rating') else 5.0
        result.append(sd)
    return jsonify({'staff': result})


@staff_bp.route('/available', methods=['GET'])
@any_login_required
def get_available_staff():
    """Nhân viên rảnh theo ngày giờ - rảnh xếp lên đầu"""
    db = get_db()
    apt_date   = request.args.get('date', '')
    start_time = request.args.get('start_time', '')
    end_time   = request.args.get('end_time', '')

    all_staff = db.execute(
        "SELECT * FROM staff WHERE is_available=1 ORDER BY rating DESC"
    ).fetchall()

    busy_ids = set()
    if apt_date and start_time and end_time:
        busy = db.execute("""
            SELECT DISTINCT staff_id FROM appointments
            WHERE appointment_date=%s AND status NOT IN ('cancelled')
            AND NOT (end_time <= %s OR start_time >= %s)
            AND staff_id IS NOT NULL
        """, (apt_date, start_time, end_time)).fetchall()
        busy_ids = {b['staff_id'] for b in busy}

    result = []
    for s in all_staff:
        sd = dict(s)
        sd['rating']  = float(sd['rating']) if sd.get('rating') else 5.0
        sd['is_free'] = s['id'] not in busy_ids
        result.append(sd)

    # Rảnh lên đầu, rồi theo rating cao nhất
    result.sort(key=lambda x: (0 if x['is_free'] else 1, -x['rating']))
    return jsonify({'staff': result})


@staff_bp.route('/<int:staff_id>/reviews', methods=['GET'])
@login_required
def get_staff_reviews(staff_id):
    """Đánh giá chi tiết từng nhân viên"""
    db = get_db()
    staff = db.execute("SELECT * FROM staff WHERE id=%s", (staff_id,)).fetchone()
    if not staff:
        return jsonify({'error': 'Không tìm thấy nhân viên'}), 404

    reviews = db.execute("""
        SELECT r.*, c.full_name as customer_name,
               s.name as service_name, a.appointment_date
        FROM reviews r
        JOIN customers c ON r.customer_id = c.id
        JOIN services s  ON r.service_id  = s.id
        LEFT JOIN appointments a ON r.appointment_id = a.id
        WHERE r.staff_id=%s AND r.is_public=1
        ORDER BY r.created_at DESC
    """, (staff_id,)).fetchall()

    stats = db.execute("""
        SELECT COUNT(*) as total, AVG(rating) as avg_rating,
               SUM(CASE WHEN rating=5 THEN 1 ELSE 0 END) as five_star,
               SUM(CASE WHEN rating=4 THEN 1 ELSE 0 END) as four_star,
               SUM(CASE WHEN rating=3 THEN 1 ELSE 0 END) as three_star,
               SUM(CASE WHEN rating<=2 THEN 1 ELSE 0 END) as low_star
        FROM reviews WHERE staff_id=%s AND is_public=1
    """, (staff_id,)).fetchone() or {}

    result = []
    for r in reviews:
        rd = dict(r)
        for k, v in rd.items():
            if hasattr(v, 'isoformat'): rd[k] = v.isoformat()
        result.append(rd)

    sd = dict(staff)
    sd['rating'] = float(sd['rating']) if sd.get('rating') else 5.0
    return jsonify({
        'staff':   sd,
        'reviews': result,
        'stats': {
            'total':      stats.get('total', 0),
            'avg_rating': round(float(stats.get('avg_rating') or 0), 1),
            'five_star':  stats.get('five_star', 0),
            'four_star':  stats.get('four_star', 0),
            'three_star': stats.get('three_star', 0),
            'low_star':   stats.get('low_star', 0),
        }
    })


@staff_bp.route('/revenue', methods=['GET'])
@login_required
def staff_revenue():
    """Doanh thu chi tiết từng nhân viên"""
    db        = get_db()
    date_from = request.args.get('date_from', '')
    date_to   = request.args.get('date_to', '')

    cond   = ""
    params = []
    if date_from:
        cond += " AND a.appointment_date >= %s"
        params.append(date_from)
    if date_to:
        cond += " AND a.appointment_date <= %s"
        params.append(date_to)

    rows = db.execute(f"""
        SELECT st.id, st.full_name, st.specialization, st.rating,
               COUNT(a.id) as total_apts,
               SUM(CASE WHEN a.status='completed' THEN 1 ELSE 0 END) as completed,
               COALESCE(SUM(CASE WHEN a.status='completed' THEN a.final_price ELSE 0 END), 0) as revenue,
               COALESCE(AVG(CASE WHEN a.status='completed' THEN a.final_price ELSE NULL END), 0) as avg_price
        FROM staff st
        LEFT JOIN appointments a ON a.staff_id = st.id {cond}
        GROUP BY st.id, st.full_name, st.specialization, st.rating
        ORDER BY revenue DESC
    """, params).fetchall()

    result = []
    for r in rows:
        rd = dict(r)
        for k in ('rating', 'revenue', 'avg_price'):
            rd[k] = float(rd[k] or 0)
        result.append(rd)
    return jsonify({'staff_revenue': result})


@staff_bp.route('/', methods=['POST'])
@login_required
def create_staff():
    db   = get_db()
    data = request.get_json()
    db.execute("""
        INSERT INTO staff(full_name, phone, email, specialization, experience_years, bio)
        VALUES(%s,%s,%s,%s,%s,%s)
    """, (data['full_name'], data.get('phone'), data.get('email'),
          data.get('specialization'), data.get('experience_years', 0), data.get('bio')))
    db.commit()
    return jsonify({'success': True}), 201


@staff_bp.route('/<int:staff_id>', methods=['PUT'])
@login_required
def update_staff(staff_id):
    db   = get_db()
    data = request.get_json()
    db.execute("""
        UPDATE staff SET full_name=%s, phone=%s, email=%s,
        specialization=%s, experience_years=%s, bio=%s WHERE id=%s
    """, (data['full_name'], data.get('phone'), data.get('email'),
          data.get('specialization'), data.get('experience_years', 0),
          data.get('bio'), staff_id))
    db.commit()
    return jsonify({'success': True})
