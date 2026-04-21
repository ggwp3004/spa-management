let chatOpen = false;
function toggleChat() {
    const widget = document.getElementById('chat-widget');
    widget.classList.toggle('hidden');
    chatOpen = !chatOpen;
}

async function sendChat() {
    const input = document.getElementById('chat-input');
    const message = input.value.trim();
    if (!message) return;

    // Hiển thị tin nhắn người dùng
    // ... (code thêm bubble chat)

    const res = await fetch('/chat/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message })
    });
    const data = await res.json();

    // Hiển thị reply từ AI
    input.value = '';
}