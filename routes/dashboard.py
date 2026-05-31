"""
Dashboard Routes - Main pages
"""
from flask import Blueprint, render_template, session, redirect, url_for, jsonify, request
from database.db import get_db
from datetime import datetime, date, timedelta
from functools import wraps

dashboard_bp = Blueprint('dashboard', __name__)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@dashboard_bp.route('/')
@login_required
def index():
    return render_template('dashboard.html', user=session)


@dashboard_bp.route('/customers-page')
@login_required
def customers_page():
    return render_template('customers.html', user=session)


@dashboard_bp.route('/appointments-page')
@login_required
def appointments_page():
    return render_template('appointments.html', user=session)


@dashboard_bp.route('/services-page')
@login_required
def services_page():
    return render_template('services.html', user=session)


@dashboard_bp.route('/staff-page')
@login_required
def staff_page():
    return render_template('staff.html', user=session)


@dashboard_bp.route('/reports-page')
@login_required
def reports_page():
    return render_template('reports.html', user=session)


@dashboard_bp.route('/reviews-page')
@login_required
def reviews_page():
    return render_template('reviews.html', user=session)


@dashboard_bp.route('/api/reviews')
@login_required
def get_reviews():
    db = get_db()
    page     = int(request.args.get('page', 1))
    per_page = 10
    offset   = (page - 1) * per_page
    rating   = request.args.get('rating', '')
    search   = request.args.get('search', '')

    query = """
        SELECT r.*, c.full_name as customer_name, c.phone as customer_phone,
               s.name as service_name, st.full_name as therapist_name,
               a.appointment_date
        FROM reviews r
        JOIN customers c ON r.customer_id = c.id
        JOIN services s ON r.service_id = s.id
        LEFT JOIN staff st ON r.staff_id = st.id
        LEFT JOIN appointments a ON r.appointment_id = a.id
        WHERE 1=1
    """
    params = []
    count_query = """
        SELECT COUNT(*) as cnt FROM reviews r
        JOIN customers c ON r.customer_id = c.id
        JOIN services s ON r.service_id = s.id
        LEFT JOIN staff st ON r.staff_id = st.id
        LEFT JOIN appointments a ON r.appointment_id = a.id
        WHERE 1=1
    """
    count_params = []

    if rating:
        query       += ' AND r.rating = %s'
        count_query += ' AND r.rating = %s'
        params.append(int(rating))
        count_params.append(int(rating))
    if search:
        query       += ' AND (c.full_name LIKE %s OR s.name LIKE %s)'
        count_query += ' AND (c.full_name LIKE %s OR s.name LIKE %s)'
        params      += [f'%{search}%', f'%{search}%']
        count_params += [f'%{search}%', f'%{search}%']

    total_row = db.execute(count_query, count_params).fetchone()
    total = total_row.get('cnt', 0) if total_row else 0

    query += ' ORDER BY r.created_at DESC LIMIT %s OFFSET %s'
    params += [per_page, offset]
    rows = db.execute(query, params).fetchall()

    stats_row = db.execute("""
        SELECT
            AVG(rating)                                    as avg_rating,
            COUNT(*)                                       as total,
            SUM(CASE WHEN rating=5 THEN 1 ELSE 0 END)    as five_star,
            SUM(CASE WHEN rating=4 THEN 1 ELSE 0 END)    as four_star,
            SUM(CASE WHEN rating=3 THEN 1 ELSE 0 END)    as three_star,
            SUM(CASE WHEN rating<=2 THEN 1 ELSE 0 END)   as low_star
        FROM reviews
    """).fetchone() or {}

    return jsonify({
        'reviews': [dict(r) for r in rows],
        'total':   total,
        'page':    page,
        'pages':   (total + per_page - 1) // per_page if per_page else 1,
        'stats': {
            'avg':       round(float(stats_row.get('avg_rating') or 0), 1),
            'total':     stats_row.get('total', 0),
            'five_star': stats_row.get('five_star', 0),
            'four_star': stats_row.get('four_star', 0),
            'three_star':stats_row.get('three_star', 0),
            'low_star':  stats_row.get('low_star', 0),
        }
    })


@dashboard_bp.route('/api/dashboard/stats')
@login_required
def dashboard_stats():
    db = get_db()
    today            = date.today().isoformat()
    this_month_start = date.today().replace(day=1).isoformat()
    last_month_start = (date.today().replace(day=1) - timedelta(days=1)).replace(day=1).isoformat()
    last_month_end   = (date.today().replace(day=1) - timedelta(days=1)).isoformat()

    def fetch_count(sql, params=()):
        row = db.execute(sql, params).fetchone()
        return row.get('cnt', 0) if row else 0

    def fetch_total(sql, params=()):
        row = db.execute(sql, params).fetchone()
        return float(row.get('total', 0) or 0) if row else 0

    today_apts    = fetch_count("SELECT COUNT(*) as cnt FROM appointments WHERE appointment_date=%s", (today,))
    monthly_rev   = fetch_total("SELECT COALESCE(SUM(final_price),0) as total FROM appointments WHERE appointment_date>=%s AND status='completed'", (this_month_start,))
    last_month_rev= fetch_total("SELECT COALESCE(SUM(final_price),0) as total FROM appointments WHERE appointment_date BETWEEN %s AND %s AND status='completed'", (last_month_start, last_month_end))
    total_customers = fetch_count("SELECT COUNT(*) as cnt FROM customers")
    new_customers = fetch_count("SELECT COUNT(*) as cnt FROM customers WHERE created_at>=%s", (this_month_start,))
    pending       = fetch_count("SELECT COUNT(*) as cnt FROM appointments WHERE appointment_date=%s AND status='pending'", (today,))
    completed_today = fetch_count("SELECT COUNT(*) as cnt FROM appointments WHERE appointment_date=%s AND status='completed'", (today,))

    top_services = db.execute("""
        SELECT s.name, COUNT(a.id) as count, SUM(a.final_price) as revenue
        FROM appointments a
        JOIN services s ON a.service_id = s.id
        WHERE a.appointment_date >= %s AND a.status='completed'
        GROUP BY s.id, s.name ORDER BY count DESC LIMIT 5
    """, (this_month_start,)).fetchall()

    weekly_data = []
    for i in range(6, -1, -1):
        day = (date.today() - timedelta(days=i)).isoformat()
        rev = fetch_total("SELECT COALESCE(SUM(final_price),0) as total FROM appointments WHERE appointment_date=%s AND status='completed'", (day,))
        weekly_data.append({'date': day, 'revenue': rev})

    recent_apts = db.execute("""
        SELECT a.id, c.full_name as customer, s.name as service,
               a.start_time, a.status, a.final_price, st.full_name as therapist
        FROM appointments a
        JOIN customers c ON a.customer_id = c.id
        JOIN services s ON a.service_id = s.id
        LEFT JOIN staff st ON a.staff_id = st.id
        WHERE a.appointment_date = %s
        ORDER BY a.start_time LIMIT 10
    """, (today,)).fetchall()

    revenue_change = 0
    if last_month_rev > 0:
        revenue_change = round(((monthly_rev - last_month_rev) / last_month_rev) * 100, 1)

    return jsonify({
        'today_appointments':  today_apts,
        'monthly_revenue':     monthly_rev,
        'revenue_change':      revenue_change,
        'total_customers':     total_customers,
        'new_customers':       new_customers,
        'pending':             pending,
        'completed_today':     completed_today,
        'top_services':        [dict(s) for s in top_services],
        'weekly_data':         weekly_data,
        'recent_appointments': [dict(a) for a in recent_apts],
    })