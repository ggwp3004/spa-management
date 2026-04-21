"""Database Module - Extended with customer accounts, reviews, payments"""
import sqlite3, os, hashlib
from flask import g, current_app

def get_db():
    if 'db' not in g:
        db_path = current_app.config['DATABASE_PATH']
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        g.db = sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

def close_db(e=None):
    db = g.pop('db', None)
    if db is not None: db.close()

def hash_pw(p): return hashlib.sha256(p.encode()).hexdigest()

def init_db():
    db_path = current_app.config['DATABASE_PATH']
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL, email TEXT, phone TEXT,
        role TEXT DEFAULT 'staff', avatar TEXT DEFAULT 'default.png',
        is_active INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS customers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL, phone TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE, password_hash TEXT,
        date_of_birth DATE, gender TEXT DEFAULT 'female',
        address TEXT, skin_type TEXT, allergies TEXT, notes TEXT,
        loyalty_points INTEGER DEFAULT 0, total_spent REAL DEFAULT 0,
        visit_count INTEGER DEFAULT 0, membership_level TEXT DEFAULT 'standard',
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS service_categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        description TEXT, icon TEXT DEFAULT '💆', color TEXT DEFAULT '#E8A598',
        is_active INTEGER DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS services (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_id INTEGER REFERENCES service_categories(id),
        name TEXT NOT NULL, description TEXT, duration INTEGER NOT NULL,
        price REAL NOT NULL, discount_price REAL, image TEXT,
        is_active INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS staff (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER REFERENCES users(id),
        full_name TEXT NOT NULL, phone TEXT, email TEXT,
        specialization TEXT, experience_years INTEGER DEFAULT 0, bio TEXT,
        avatar TEXT DEFAULT 'therapist_default.png', rating REAL DEFAULT 5.0,
        is_available INTEGER DEFAULT 1,
        working_days TEXT DEFAULT 'Mon,Tue,Wed,Thu,Fri,Sat',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER REFERENCES customers(id),
        service_id INTEGER REFERENCES services(id),
        staff_id INTEGER REFERENCES staff(id),
        appointment_date DATE NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL,
        status TEXT DEFAULT 'pending',
        total_price REAL NOT NULL, discount REAL DEFAULT 0, final_price REAL NOT NULL,
        payment_status TEXT DEFAULT 'unpaid', payment_method TEXT, payment_ref TEXT,
        notes TEXT, feedback_rating INTEGER, feedback_text TEXT, feedback_at TIMESTAMP,
        created_by INTEGER REFERENCES users(id), booked_by_customer INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        appointment_id INTEGER REFERENCES appointments(id),
        customer_id INTEGER REFERENCES customers(id),
        amount REAL NOT NULL, method TEXT NOT NULL,
        status TEXT DEFAULT 'pending', transaction_ref TEXT,
        gateway_response TEXT, paid_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        appointment_id INTEGER UNIQUE REFERENCES appointments(id),
        customer_id INTEGER REFERENCES customers(id),
        service_id INTEGER REFERENCES services(id),
        staff_id INTEGER REFERENCES staff(id),
        rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
        title TEXT, comment TEXT, is_public INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS chat_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT UNIQUE NOT NULL,
        customer_id INTEGER REFERENCES customers(id),
        customer_phone TEXT, customer_name TEXT,
        messages TEXT DEFAULT '[]',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS daily_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        report_date DATE UNIQUE NOT NULL,
        total_appointments INTEGER DEFAULT 0, completed_appointments INTEGER DEFAULT 0,
        total_revenue REAL DEFAULT 0, new_customers INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    conn.commit()
    _seed(conn)
    conn.close()
    current_app.teardown_appcontext(close_db)

def _seed(conn):
    if not conn.execute("SELECT id FROM users WHERE username='admin'").fetchone():
        conn.execute("INSERT INTO users(username,password_hash,full_name,email,role) VALUES('admin',?,'Quản trị viên','admin@lotusspa.vn','admin')", (hash_pw('admin123'),))
        conn.execute("INSERT INTO users(username,password_hash,full_name,email,role) VALUES('receptionist',?,'Lễ tân Hoa','hoa@lotusspa.vn','receptionist')", (hash_pw('staff123'),))
    if not conn.execute("SELECT id FROM service_categories LIMIT 1").fetchone():
        conn.executemany("INSERT INTO service_categories(name,description,icon,color) VALUES(?,?,?,?)", [
            ('Chăm sóc da mặt','Dưỡng da chuyên sâu','✨','#F4A7B9'),
            ('Massage body','Thư giãn toàn thân','💆','#A8D8EA'),
            ('Nail & Foot','Chăm sóc móng cao cấp','💅','#D4B8E0'),
            ('Waxing & Tẩy lông','Tẩy lông an toàn','🌿','#B5E8C8'),
            ('Gói VIP Combo','Trọn gói đặc biệt','👑','#FFD700'),
        ])
    if not conn.execute("SELECT id FROM services LIMIT 1").fetchone():
        conn.executemany("INSERT INTO services(category_id,name,description,duration,price,discount_price) VALUES(?,?,?,?,?,?)", [
            (1,'Facial cơ bản','Làm sạch, tẩy tế bào chết, dưỡng ẩm',60,350000,299000),
            (1,'Trị liệu mụn chuyên sâu','Điều trị mụn viêm, mụn đầu đen',90,550000,490000),
            (1,'Nâng cơ RF','Trẻ hóa da, xóa nhăn công nghệ RF',75,800000,None),
            (2,'Massage thư giãn 60p','Tinh dầu thảo mộc, toàn thân',60,400000,350000),
            (2,'Massage đá nóng','Thư giãn cơ sâu với đá nóng',90,650000,None),
            (2,'Massage Thái truyền thống','Kỹ thuật cổ truyền 90 phút',90,500000,450000),
            (3,'Sơn gel cao cấp','Sơn gel nhập khẩu bền đến 3 tuần',60,250000,None),
            (3,'Nail art thiết kế','Thiết kế móng nghệ thuật',90,400000,None),
            (3,'Foot spa đầy đủ','Ngâm chân, massage, chăm sóc gót',60,300000,270000),
            (4,'Waxing tay/chân','Tẩy lông bằng sáp ấm',30,200000,None),
            (5,'Gói Cô dâu Full day','Trọn gói ngày cưới',360,3500000,2990000),
            (5,'Gói Detox Weekend','Combo 2 ngày thư giãn toàn diện',180,2000000,1690000),
        ])
    if not conn.execute("SELECT id FROM staff LIMIT 1").fetchone():
        conn.executemany("INSERT INTO staff(user_id,full_name,phone,specialization,experience_years,bio,rating) VALUES(?,?,?,?,?,?,?)", [
            (1,'Nguyễn Thị Hương','0901111222','Chăm sóc da mặt',5,'Chuyên gia da liễu 5 năm kinh nghiệm',4.9),
            (2,'Trần Minh Khoa','0902222333','Massage body',8,'Thạc sĩ vật lý trị liệu, massage Thái & đá nóng',4.8),
            (1,'Lê Thị Lan','0903333444','Nail & Waxing',3,'Nail artist nhiều giải thưởng',4.9),
            (2,'Phạm Quốc Bảo','0904444555','Massage & Foot spa',6,'Chuyên gia foot reflexology',4.7),
            (1,'Võ Thị Mai','0905555666','Chăm sóc da & Tẩy lông',4,'Chuyên gia waxing da nhạy cảm',4.8),
        ])
    if not conn.execute("SELECT id FROM customers LIMIT 1").fetchone():
        pwd = hash_pw('kh123456')
        conn.executemany("""INSERT INTO customers(full_name,phone,email,password_hash,gender,skin_type,loyalty_points,total_spent,visit_count,membership_level)
            VALUES(?,?,?,?,?,?,?,?,?,?)""", [
            ('Nguyễn Thị Ánh','0901000001','anh@gmail.com',pwd,'female','Da hỗn hợp',1500,5200000,8,'gold'),
            ('Trần Bích Ngọc','0902000002','ngoc@gmail.com',pwd,'female','Da khô',800,2800000,5,'silver'),
            ('Lê Văn Hùng','0903000003','hung@gmail.com',pwd,'male',None,200,650000,2,'standard'),
            ('Phạm Thị Thu','0904000004','thu@gmail.com',pwd,'female','Da dầu mụn',3200,9800000,15,'diamond'),
            ('Hoàng Minh Châu','0905000005','chau@gmail.com',pwd,'female',None,600,1900000,4,'silver'),
        ])
    conn.commit()
