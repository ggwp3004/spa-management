"""Staff Routes"""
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


@staff_bp.route('/', methods=['GET'])
@login_required
def get_staff():
    db = get_db()
    staff = db.execute("SELECT * FROM staff WHERE is_available=1 ORDER BY full_name").fetchall()
    return jsonify({'staff': [dict(s) for s in staff]})


@staff_bp.route('/', methods=['POST'])
@login_required
def create_staff():
    db = get_db()
    data = request.get_json()
    db.execute("""
        INSERT INTO staff (full_name, phone, email, specialization, experience_years, bio)
        VALUES (?,?,?,?,?,?)
    """, (data['full_name'], data.get('phone'), data.get('email'),
          data.get('specialization'), data.get('experience_years', 0), data.get('bio')))
    db.commit()
    return jsonify({'success': True}), 201


@staff_bp.route('/<int:staff_id>', methods=['PUT'])
@login_required
def update_staff(staff_id):
    db = get_db()
    data = request.get_json()
    db.execute("""
        UPDATE staff SET full_name=?, phone=?, email=?, specialization=?, 
        experience_years=?, bio=? WHERE id=?
    """, (data['full_name'], data.get('phone'), data.get('email'),
          data.get('specialization'), data.get('experience_years', 0), 
          data.get('bio'), staff_id))
    db.commit()
    return jsonify({'success': True})
@staff_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_staff(id):
    from database.db import connect_db
    from flask import request, redirect, render_template

    conn = connect_db()
    cursor = conn.cursor()

    if request.method == 'POST':
        full_name = request.form['full_name']
        phone = request.form['phone']
        email = request.form['email']

        cursor.execute("""
            UPDATE staff
            SET full_name=?, phone=?, email=?
            WHERE id=?
        """, (full_name, phone, email, id))

        conn.commit()
        conn.close()
        return redirect('/staff-page')

    cursor.execute("SELECT * FROM staff WHERE id=?", (id,))
    staff = cursor.fetchone()
    conn.close()

    return render_template('edit_staff.html', staff=staff)