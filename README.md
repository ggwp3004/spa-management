# 🌸 Lotus Spa Management System

> Hệ thống quản lý spa chuyên nghiệp tích hợp Chatbot AI (Anthropic Claude), xây dựng bằng **Python + Flask + SQLite** với giao diện web đẹp.

---

## ✨ Tính năng chính

| Module | Mô tả |
|--------|-------|
| 📊 **Dashboard** | Tổng quan doanh thu, lịch hẹn, biểu đồ thống kê real-time |
| 📅 **Lịch hẹn** | Đặt lịch, quản lý trạng thái, tìm kiếm theo ngày |
| 👥 **Khách hàng** | Hồ sơ chi tiết, phân hạng thành viên, lịch sử dịch vụ |
| 💆 **Dịch vụ** | Quản lý danh mục, bảng giá, khuyến mãi |
| 👩‍⚕️ **Nhân viên** | Hồ sơ chuyên viên, chuyên môn, đánh giá |
| 📈 **Báo cáo** | Biểu đồ doanh thu, top dịch vụ, phân tích thành viên |
| 🤖 **AI Chatbot** | Tư vấn khách hàng tự động 24/7 với Claude API |

---

## 🗂️ Cấu trúc Project

```
spa_management/
│
├── app.py                    # 🚀 Entry point chính
├── requirements.txt          # 📦 Thư viện Python
├── .env.example              # 🔑 Mẫu cấu hình môi trường
│
├── config/
│   └── settings.py           # ⚙️ Cấu hình app, API keys
│
├── database/
│   └── db.py                 # 🗃️ SQLite init, schema, seed data
│
├── routes/                   # 🛣️ API & Page routes
│   ├── auth.py               #   Đăng nhập / đăng xuất
│   ├── dashboard.py          #   Dashboard + stats API
│   ├── customers.py          #   CRUD khách hàng
│   ├── appointments.py       #   CRUD lịch hẹn
│   ├── services.py           #   CRUD dịch vụ
│   ├── staff.py              #   CRUD nhân viên
│   └── chatbot.py            #   AI Chatbot (Claude API)
│
└── frontend/
    ├── templates/            # 🎨 HTML (Jinja2)
    │   ├── base.html         #   Layout chính + Sidebar + Chatbot
    │   ├── login.html        #   Trang đăng nhập
    │   ├── dashboard.html    #   Dashboard
    │   ├── customers.html    #   Quản lý khách hàng
    │   ├── appointments.html #   Quản lý lịch hẹn
    │   ├── services.html     #   Quản lý dịch vụ
    │   ├── staff.html        #   Quản lý nhân viên
    │   ├── reports.html      #   Báo cáo
    │   └── 404.html          #   Trang lỗi
    └── static/
        ├── css/              # 💅 Custom CSS (nếu cần)
        ├── js/               # ⚡ Custom JS (nếu cần)
        └── images/           # 🖼️ Hình ảnh
```

---

## 🚀 Cài đặt & Chạy

### 1. Yêu cầu
- **Python 3.10+**
- **VS Code** (khuyến nghị) với extension: Python, Jinja

### 2. Clone / Mở project
```bash
# Mở thư mục spa_management trong VS Code
code spa_management/
```

### 3. Tạo môi trường ảo
```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Cài thư viện
```bash
pip install -r requirements.txt
```

### 5. Cấu hình biến môi trường
```bash
# Copy file mẫu
cp .env.example .env

# Mở .env và điền API key (tuỳ chọn, chatbot vẫn chạy ở chế độ demo nếu không có)
ANTHROPIC_API_KEY=sk-ant-api03-xxxx...
```

### 6. Chạy ứng dụng
```bash
python app.py
```

Truy cập: **http://127.0.0.1:5000**

---

## 🔑 Tài khoản mặc định

| Tài khoản | Mật khẩu | Quyền |
|-----------|----------|-------|
| `admin` | `admin123` | Quản trị viên |
| `receptionist` | `staff123` | Lễ tân |

---

## 🤖 Tích hợp AI Chatbot

Chatbot sử dụng **Anthropic Claude API** với context đầy đủ về spa:

- 🌟 Tư vấn dịch vụ theo nhu cầu khách
- 💰 Báo giá & so sánh dịch vụ
- 📅 Hỗ trợ quy trình đặt lịch
- ✨ Tư vấn chăm sóc da & sức khỏe
- 👑 Thông tin chương trình thành viên

**Không có API key:** Chatbot tự động dùng chế độ **Demo offline** với câu trả lời thông minh theo kịch bản.

Để bật AI thật:
1. Đăng ký tại [console.anthropic.com](https://console.anthropic.com)
2. Tạo API key
3. Thêm vào file `.env`: `ANTHROPIC_API_KEY=sk-ant-...`

---

## 🗃️ Database Schema

SQLite với các bảng chính:

```
users           → Tài khoản nhân viên / admin
customers       → Hồ sơ khách hàng
service_categories → Danh mục dịch vụ
services        → Chi tiết dịch vụ & giá
staff           → Hồ sơ chuyên viên
appointments    → Lịch hẹn & trạng thái
products        → Sản phẩm / tồn kho
chat_sessions   → Lịch sử chat AI
daily_reports   → Cache báo cáo ngày
```

---

## 📡 REST API Endpoints

### Auth
- `POST /auth/login` — Đăng nhập
- `GET  /auth/logout` — Đăng xuất

### Dashboard
- `GET /api/dashboard/stats` — Thống kê tổng quan

### Customers
- `GET    /api/customers/` — Danh sách (hỗ trợ search, filter, phân trang)
- `POST   /api/customers/` — Tạo mới
- `GET    /api/customers/<id>` — Chi tiết + lịch sử hẹn
- `PUT    /api/customers/<id>` — Cập nhật
- `DELETE /api/customers/<id>` — Xóa

### Appointments
- `GET    /api/appointments/` — Danh sách (filter ngày, trạng thái)
- `POST   /api/appointments/` — Tạo lịch hẹn
- `PUT    /api/appointments/<id>/status` — Cập nhật trạng thái
- `DELETE /api/appointments/<id>` — Xóa

### Services
- `GET    /api/services/` — Danh sách + danh mục
- `POST   /api/services/` — Thêm dịch vụ
- `PUT    /api/services/<id>` — Cập nhật
- `DELETE /api/services/<id>` — Ẩn dịch vụ

### Staff
- `GET  /api/staff/` — Danh sách nhân viên
- `POST /api/staff/` — Thêm nhân viên

### Chatbot
- `POST /api/chatbot/chat` — Gửi tin nhắn AI
- `GET  /api/chatbot/history/<session_id>` — Lịch sử chat

---

## 🎨 Công nghệ sử dụng

| Layer | Tech |
|-------|------|
| Backend | Python 3, Flask, SQLite |
| Frontend | HTML5, CSS3, Vanilla JS |
| UI Components | Chart.js (biểu đồ), Font Awesome (icons) |
| Fonts | Cormorant Garamond + DM Sans |
| AI | Anthropic Claude API |
| IDE | VS Code |

---

## 🔧 Phát triển thêm

Gợi ý tính năng có thể bổ sung:
- [ ] Gửi SMS/Email nhắc lịch hẹn tự động
- [ ] Quản lý kho sản phẩm & xuất nhập
- [ ] In hóa đơn PDF
- [ ] Ứng dụng mobile (React Native)
- [ ] Tích hợp thanh toán online (VNPay, MoMo)
- [ ] Đa chi nhánh

---

*Xây dựng với ❤️ cho ngành làm đẹp Việt Nam 🇻🇳*
