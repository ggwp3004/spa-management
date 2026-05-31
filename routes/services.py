"""Services Routes"""
from flask import Blueprint, request, jsonify, session
from database.db import get_db
from functools import wraps

services_bp = Blueprint('services', __name__)

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


@services_bp.route('/', methods=['GET'])
@login_required
def get_services():
    db = get_db()
    category_id = request.args.get('category_id', '')
    
    query = """
        SELECT s.*, sc.name as category_name, sc.icon as category_icon
        FROM services s
        LEFT JOIN service_categories sc ON s.category_id = sc.id
        WHERE s.is_active=1
    """
    params = []
    if category_id:
        query += " AND s.category_id=%s"
        params.append(category_id)
    
    query += " ORDER BY sc.id, s.price"
    services = db.execute(query, params).fetchall()
    
    categories = db.execute("SELECT * FROM service_categories WHERE is_active=1 ORDER BY id").fetchall()
    
    return jsonify({
        'services': [dict(s) for s in services],
        'categories': [dict(c) for c in categories]
    })


@services_bp.route('/', methods=['POST'])
@login_required
def create_service():
    db = get_db()
    data = request.get_json()
    
    db.execute("""
        INSERT INTO services (category_id, name, description, duration, price, discount_price)
        VALUES (%s,%s,%s,%s,%s,%s)
    """, (data['category_id'], data['name'], data.get('description'),
          data['duration'], data['price'], data.get('discount_price')))
    db.commit()
    return jsonify({'success': True}), 201


@services_bp.route('/<int:service_id>', methods=['PUT'])
@login_required
def update_service(service_id):
    db = get_db()
    data = request.get_json()
    db.execute("""
        UPDATE services SET category_id=%s, name=%s, description=%s, duration=%s, 
        price=%s, discount_price=%s WHERE id=%s
    """, (data['category_id'], data['name'], data.get('description'),
          data['duration'], data['price'], data.get('discount_price'), service_id))
    db.commit()
    return jsonify({'success': True})


@services_bp.route('/<int:service_id>', methods=['DELETE'])
@login_required
def delete_service(service_id):
    db = get_db()
    db.execute("UPDATE services SET is_active=0 WHERE id=%s", (service_id,))
    db.commit()
    return jsonify({'success': True})
