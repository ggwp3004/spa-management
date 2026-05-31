"""
Database Module - MySQL (PyMySQL)
Fixed: Foreign key constraint error
"""
import hashlib
import pymysql
import pymysql.cursors
from flask import g, current_app


class MySQLDB:
    """Wrapper giúp dùng giống sqlite3."""
    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, params=None):
        cur = self._conn.cursor()
        cur.execute(sql, params or ())
        return cur

    def executemany(self, sql, seq):
        cur = self._conn.cursor()
        cur.executemany(sql, seq)
        return cur

    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()

    def __getattr__(self, name):
        return getattr(self._conn, name)


def get_db():
    if 'db' not in g:
        cfg = current_app.config
        _conn = pymysql.connect(
            host        = cfg['MYSQL_HOST'],
            port        = cfg['MYSQL_PORT'],
            user        = cfg['MYSQL_USER'],
            password    = cfg['MYSQL_PASSWORD'],
            database    = cfg['MYSQL_DATABASE'],
            charset     = 'utf8mb4',
            cursorclass = pymysql.cursors.DictCursor,
            autocommit  = False,
        )
        g.db = MySQLDB(_conn)
    return g.db


def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def hash_pw(p):
    return hashlib.sha256(p.encode()).hexdigest()


def _create_database_if_not_exists(cfg):
    conn = pymysql.connect(
        host     = cfg['MYSQL_HOST'],
        port     = cfg['MYSQL_PORT'],
        user     = cfg['MYSQL_USER'],
        password = cfg['MYSQL_PASSWORD'],
        charset  = 'utf8mb4',
    )
    with conn.cursor() as cur:
        cur.execute(
            f"CREATE DATABASE IF NOT EXISTS `{cfg['MYSQL_DATABASE']}` "
            f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
    conn.commit()
    conn.close()


def init_db():
    cfg = current_app.config
    _create_database_if_not_exists(cfg)

    conn = pymysql.connect(
        host        = cfg['MYSQL_HOST'],
        port        = cfg['MYSQL_PORT'],
        user        = cfg['MYSQL_USER'],
        password    = cfg['MYSQL_PASSWORD'],
        database    = cfg['MYSQL_DATABASE'],
        charset     = 'utf8mb4',
        cursorclass = pymysql.cursors.DictCursor,
    )

    with conn.cursor() as cur:
        # Tắt kiểm tra FK khi tạo bảng
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")

        # ── Tạo bảng KHÔNG có FK trước ──────────────────────
        cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id            INT AUTO_INCREMENT PRIMARY KEY,
            username      VARCHAR(100) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            full_name     VARCHAR(200) NOT NULL,
            email         VARCHAR(200),
            phone         VARCHAR(20),
            role          VARCHAR(50)  DEFAULT 'staff',
            avatar        VARCHAR(255) DEFAULT 'default.png',
            is_active     TINYINT(1)   DEFAULT 1,
            created_at    DATETIME     DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id               INT AUTO_INCREMENT PRIMARY KEY,
            full_name        VARCHAR(200) NOT NULL,
            phone            VARCHAR(20)  UNIQUE NOT NULL,
            email            VARCHAR(200) UNIQUE,
            password_hash    VARCHAR(255),
            date_of_birth    DATE,
            gender           VARCHAR(10)  DEFAULT 'female',
            address          TEXT,
            skin_type        VARCHAR(100),
            allergies        TEXT,
            notes            TEXT,
            loyalty_points   INT           DEFAULT 0,
            total_spent      DECIMAL(15,2) DEFAULT 0,
            visit_count      INT           DEFAULT 0,
            membership_level VARCHAR(20)   DEFAULT 'standard',
            is_active        TINYINT(1)    DEFAULT 1,
            created_at       DATETIME      DEFAULT CURRENT_TIMESTAMP,
            updated_at       DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS service_categories (
            id          INT AUTO_INCREMENT PRIMARY KEY,
            name        VARCHAR(200) NOT NULL,
            description TEXT,
            icon        VARCHAR(10)  DEFAULT '💆',
            color       VARCHAR(20)  DEFAULT '#E8A598',
            is_active   TINYINT(1)   DEFAULT 1
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # ── Tạo bảng CÓ FK sau ──────────────────────────────
        cur.execute("""
        CREATE TABLE IF NOT EXISTS services (
            id             INT AUTO_INCREMENT PRIMARY KEY,
            category_id    INT,
            name           VARCHAR(200)  NOT NULL,
            description    TEXT,
            duration       INT           NOT NULL,
            price          DECIMAL(15,2) NOT NULL,
            discount_price DECIMAL(15,2),
            image          VARCHAR(255),
            is_active      TINYINT(1)    DEFAULT 1,
            created_at     DATETIME      DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_svc_cat FOREIGN KEY (category_id)
                REFERENCES service_categories(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS staff (
            id               INT AUTO_INCREMENT PRIMARY KEY,
            user_id          INT,
            full_name        VARCHAR(200) NOT NULL,
            phone            VARCHAR(20),
            email            VARCHAR(200),
            specialization   VARCHAR(200),
            experience_years INT          DEFAULT 0,
            bio              TEXT,
            avatar           VARCHAR(255) DEFAULT 'therapist_default.png',
            rating           DECIMAL(3,1) DEFAULT 5.0,
            is_available     TINYINT(1)   DEFAULT 1,
            working_days     VARCHAR(100) DEFAULT 'Mon,Tue,Wed,Thu,Fri,Sat',
            created_at       DATETIME     DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_staff_user FOREIGN KEY (user_id)
                REFERENCES users(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id                 INT AUTO_INCREMENT PRIMARY KEY,
            customer_id        INT,
            service_id         INT,
            staff_id           INT,
            appointment_date   DATE          NOT NULL,
            start_time         VARCHAR(10)   NOT NULL,
            end_time           VARCHAR(10)   NOT NULL,
            status             VARCHAR(20)   DEFAULT 'pending',
            total_price        DECIMAL(15,2) NOT NULL,
            discount           DECIMAL(15,2) DEFAULT 0,
            final_price        DECIMAL(15,2) NOT NULL,
            payment_status     VARCHAR(20)   DEFAULT 'unpaid',
            payment_method     VARCHAR(50),
            payment_ref        VARCHAR(100),
            notes              TEXT,
            feedback_rating    INT,
            feedback_text      TEXT,
            feedback_at        DATETIME,
            created_by         INT,
            booked_by_customer TINYINT(1)    DEFAULT 0,
            created_at         DATETIME      DEFAULT CURRENT_TIMESTAMP,
            updated_at         DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            CONSTRAINT fk_apt_cust    FOREIGN KEY (customer_id) REFERENCES customers(id)  ON DELETE SET NULL,
            CONSTRAINT fk_apt_svc     FOREIGN KEY (service_id)  REFERENCES services(id)   ON DELETE SET NULL,
            CONSTRAINT fk_apt_staff   FOREIGN KEY (staff_id)    REFERENCES staff(id)      ON DELETE SET NULL,
            CONSTRAINT fk_apt_creator FOREIGN KEY (created_by)  REFERENCES users(id)      ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id              INT AUTO_INCREMENT PRIMARY KEY,
            appointment_id  INT,
            customer_id     INT,
            amount          DECIMAL(15,2) NOT NULL,
            method          VARCHAR(50)   NOT NULL,
            status          VARCHAR(20)   DEFAULT 'pending',
            transaction_ref VARCHAR(100),
            gateway_response TEXT,
            paid_at         DATETIME,
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_pay_apt  FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE SET NULL,
            CONSTRAINT fk_pay_cust FOREIGN KEY (customer_id)    REFERENCES customers(id)    ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            id             INT AUTO_INCREMENT PRIMARY KEY,
            appointment_id INT UNIQUE,
            customer_id    INT,
            service_id     INT,
            staff_id       INT,
            rating         INT NOT NULL,
            title          VARCHAR(255),
            comment        TEXT,
            is_public      TINYINT(1) DEFAULT 1,
            created_at     DATETIME   DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_rev_apt   FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE SET NULL,
            CONSTRAINT fk_rev_cust  FOREIGN KEY (customer_id)    REFERENCES customers(id)    ON DELETE SET NULL,
            CONSTRAINT fk_rev_svc   FOREIGN KEY (service_id)     REFERENCES services(id)     ON DELETE SET NULL,
            CONSTRAINT fk_rev_staff FOREIGN KEY (staff_id)       REFERENCES staff(id)        ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS chat_sessions (
            id             INT AUTO_INCREMENT PRIMARY KEY,
            session_id     VARCHAR(100) UNIQUE NOT NULL,
            customer_id    INT,
            customer_phone VARCHAR(20),
            customer_name  VARCHAR(200),
            messages       LONGTEXT DEFAULT ('[]'),
            created_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at     DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            CONSTRAINT fk_chat_cust FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS daily_reports (
            id                     INT AUTO_INCREMENT PRIMARY KEY,
            report_date            DATE UNIQUE NOT NULL,
            total_appointments     INT           DEFAULT 0,
            completed_appointments INT           DEFAULT 0,
            total_revenue          DECIMAL(15,2) DEFAULT 0,
            new_customers          INT           DEFAULT 0,
            created_at             DATETIME DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # Bật lại FK
        cur.execute("SET FOREIGN_KEY_CHECKS = 1")

    conn.commit()
    _seed(conn)
    conn.close()
    current_app.teardown_appcontext(close_db)


def _seed(conn):
    with conn.cursor() as cur:

        cur.execute("SELECT id FROM users WHERE username='admin'")
        if not cur.fetchone():
            cur.execute(
                "INSERT INTO users(username,password_hash,full_name,email,role) VALUES(%s,%s,%s,%s,%s)",
                ('admin', hash_pw('admin123'), 'Quản trị viên', 'admin@lotusspa.vn', 'admin')
            )
            cur.execute(
                "INSERT INTO users(username,password_hash,full_name,email,role) VALUES(%s,%s,%s,%s,%s)",
                ('receptionist', hash_pw('staff123'), 'Lễ tân Hoa', 'hoa@lotusspa.vn', 'receptionist')
            )

        cur.execute("SELECT id FROM service_categories LIMIT 1")
        if not cur.fetchone():
            cur.executemany(
                "INSERT INTO service_categories(name,description,icon,color) VALUES(%s,%s,%s,%s)",
                [
                    ('Chăm sóc da mặt', 'Dưỡng da chuyên sâu',    '✨', '#F4A7B9'),
                    ('Massage body',    'Thư giãn toàn thân',      '💆', '#A8D8EA'),
                    ('Nail & Foot',     'Chăm sóc móng cao cấp',   '💅', '#D4B8E0'),
                    ('Waxing & Tẩy lông','Tẩy lông an toàn',       '🌿', '#B5E8C8'),
                    ('Gói VIP Combo',   'Trọn gói đặc biệt',       '👑', '#FFD700'),
                ]
            )

        cur.execute("SELECT id FROM services LIMIT 1")
        if not cur.fetchone():
            cur.executemany(
                "INSERT INTO services(category_id,name,description,duration,price,discount_price) VALUES(%s,%s,%s,%s,%s,%s)",
                [
                    (1,'Facial cơ bản',           'Làm sạch, tẩy tế bào chết, dưỡng ẩm', 60, 350000, 299000),
                    (1,'Trị liệu mụn chuyên sâu', 'Điều trị mụn viêm, mụn đầu đen',      90, 550000, 490000),
                    (1,'Nâng cơ RF',              'Trẻ hóa da, xóa nhăn công nghệ RF',   75, 800000, None),
                    (2,'Massage thư giãn 60p',    'Tinh dầu thảo mộc, toàn thân',        60, 400000, 350000),
                    (2,'Massage đá nóng',         'Thư giãn cơ sâu với đá nóng',         90, 650000, None),
                    (2,'Massage Thái truyền thống','Kỹ thuật cổ truyền 90 phút',          90, 500000, 450000),
                    (3,'Sơn gel cao cấp',         'Sơn gel nhập khẩu bền đến 3 tuần',    60, 250000, None),
                    (3,'Nail art thiết kế',       'Thiết kế móng nghệ thuật',            90, 400000, None),
                    (3,'Foot spa đầy đủ',         'Ngâm chân, massage, chăm sóc gót',    60, 300000, 270000),
                    (4,'Waxing tay/chân',         'Tẩy lông bằng sáp ấm',               30, 200000, None),
                    (5,'Gói Cô dâu Full day',     'Trọn gói ngày cưới',                 360,3500000,2990000),
                    (5,'Gói Detox Weekend',       'Combo 2 ngày thư giãn toàn diện',    180,2000000,1690000),
                ]
            )

        cur.execute("SELECT id FROM staff LIMIT 1")
        if not cur.fetchone():
            cur.executemany(
                "INSERT INTO staff(user_id,full_name,phone,specialization,experience_years,bio,rating) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                [
                    (1,'Nguyễn Thị Hương','0901111222','Chăm sóc da mặt',  5,'Chuyên gia da liễu 5 năm kinh nghiệm',  4.9),
                    (2,'Trần Minh Khoa',  '0902222333','Massage body',      8,'Thạc sĩ vật lý trị liệu, massage Thái', 4.8),
                    (1,'Lê Thị Lan',      '0903333444','Nail & Waxing',     3,'Nail artist nhiều giải thưởng',          4.9),
                    (2,'Phạm Quốc Bảo',   '0904444555','Massage & Foot spa',6,'Chuyên gia foot reflexology',            4.7),
                    (1,'Võ Thị Mai',      '0905555666','Chăm sóc da & Tẩy lông',4,'Chuyên gia waxing da nhạy cảm',   4.8),
                ]
            )

        cur.execute("SELECT id FROM customers LIMIT 1")
        if not cur.fetchone():
            pwd = hash_pw('kh123456')
            cur.executemany(
                """INSERT INTO customers
                   (full_name,phone,email,password_hash,gender,skin_type,
                    loyalty_points,total_spent,visit_count,membership_level)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                [
                    ('Nguyễn Thị Ánh', '0901000001','anh@gmail.com', pwd,'female','Da hỗn hợp',1500,5200000, 8,'gold'),
                    ('Trần Bích Ngọc', '0902000002','ngoc@gmail.com',pwd,'female','Da khô',     800,2800000, 5,'silver'),
                    ('Lê Văn Hùng',    '0903000003','hung@gmail.com',pwd,'male',  None,         200, 650000, 2,'standard'),
                    ('Phạm Thị Thu',   '0904000004','thu@gmail.com', pwd,'female','Da dầu mụn',3200,9800000,15,'diamond'),
                    ('Hoàng Minh Châu','0905000005','chau@gmail.com',pwd,'female',None,         600,1900000, 4,'silver'),
                ]
            )

    conn.commit()
