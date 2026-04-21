"""
╔══════════════════════════════════════════════════════════╗
║   SPA MANAGEMENT SYSTEM  v2.0  |  Python + Flask         ║
║   + Customer Portal with AI Chatbot & Payments           ║
╚══════════════════════════════════════════════════════════╝
"""
from flask import Flask, render_template, jsonify, session, redirect, url_for
import os
from config.settings import Config
from database.db import init_db
from routes.customers import customers_bp
from routes.appointments import appointments_bp
from routes.services import services_bp
from routes.staff import staff_bp
from routes.dashboard import dashboard_bp
from routes.chatbot import chatbot_bp
from routes.auth import auth_bp
from routes.customer_portal import customer_bp

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from flask_cors import CORS
    _cors = True
except ImportError:
    _cors = False


def create_app():
    app = Flask(
        __name__,
        template_folder='frontend/templates',
        static_folder='frontend/static'
    )
    app.config.from_object(Config)
    if _cors:
        CORS(app)

    with app.app_context():
        init_db()

    # Staff / admin routes
    app.register_blueprint(auth_bp,         url_prefix='/auth')
    app.register_blueprint(dashboard_bp,    url_prefix='/')
    app.register_blueprint(customers_bp,    url_prefix='/api/customers')
    app.register_blueprint(appointments_bp, url_prefix='/api/appointments')
    app.register_blueprint(services_bp,     url_prefix='/api/services')
    app.register_blueprint(staff_bp,        url_prefix='/api/staff')
    app.register_blueprint(chatbot_bp,      url_prefix='/api/chatbot')

    # Customer portal  ← NEW
    app.register_blueprint(customer_bp,     url_prefix='/kh')

    @app.errorhandler(404)
    def not_found(e):
        return render_template('404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({'error': 'Internal server error'}), 500

    return app


if __name__ == '__main__':
    app = create_app()
    print("""
    ╔═════════════════════════════════════════════════════╗
    ║  🌸  LOTUS SPA MANAGEMENT SYSTEM v2.0  🌸          ║
    ║                                                     ║
    ║  👨‍💼 Staff portal  : http://127.0.0.1:5000          ║
    ║                                                     ║
    ║  Press CTRL+C to stop                               ║
    ╚═════════════════════════════════════════════════════╝
    """)
    app.run(debug=True, host='0.0.0.0', port=5000)
