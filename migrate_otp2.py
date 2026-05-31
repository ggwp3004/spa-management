"""Chạy 1 lần để thêm cột OTP vào bảng customers"""
import pymysql, os

def read_env():
    cfg = {'MYSQL_HOST':'localhost','MYSQL_PORT':3306,'MYSQL_USER':'root','MYSQL_PASSWORD':'','MYSQL_DATABASE':'lotus_spa'}
    if os.path.exists('.env'):
        for line in open('.env').readlines():
            line = line.strip()
            if '=' in line and not line.startswith('#'):
                k, v = line.split('=', 1)
                cfg[k.strip()] = v.strip()
    return cfg

cfg  = read_env()
conn = pymysql.connect(host=cfg['MYSQL_HOST'], port=int(cfg['MYSQL_PORT']),
    user=cfg['MYSQL_USER'], password=cfg['MYSQL_PASSWORD'],
    database=cfg['MYSQL_DATABASE'], charset='utf8mb4')

with conn.cursor() as cur:
    for col, sql in [
        ('is_verified', "ALTER TABLE customers ADD COLUMN is_verified TINYINT(1) DEFAULT 0"),
        ('otp_code',    "ALTER TABLE customers ADD COLUMN otp_code VARCHAR(10)"),
        ('otp_expires', "ALTER TABLE customers ADD COLUMN otp_expires DATETIME"),
    ]:
        try:
            cur.execute(sql); print(f'✅ Thêm cột {col}')
        except Exception as e:
            print(f'⚠️  {col}: {e}')
    cur.execute("UPDATE customers SET is_verified=1 WHERE is_verified=0 OR is_verified IS NULL")
    print(f'✅ Đánh dấu {cur.rowcount} khách hàng cũ đã xác thực')

conn.commit(); conn.close()
print('\n🎉 Xong! Chạy lại: python app.py')
