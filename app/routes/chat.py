from flask import Blueprint, request, jsonify
import google.generativeai as genai
from app.config import Config

chat_bp = Blueprint('chat_bp', __name__)
genai.configure(api_key=Config.GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.0-flash')

SYSTEM_PROMPT = """Bạn là trợ lý AI thân thiện của Spa Harmony. 
Bạn tư vấn dịch vụ spa, gợi ý gói chăm sóc da, trả lời lịch hẹn, 
khuyến mãi. Trả lời ngắn gọn, lịch sự, tiếng Việt."""

@chat_bp.route('/send', methods=['POST'])
def send_message():
    data = request.json
    user_message = data.get('message')
    
    chat = model.start_chat(history=[])
    response = chat.send_message(f"{SYSTEM_PROMPT}\nNgười dùng: {user_message}")
    
    return jsonify({'reply': response.text})