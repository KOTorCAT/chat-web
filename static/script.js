// Хранение токена
let authToken = localStorage.getItem('token');

// Функции для авторизации
async function login() {
    const form = document.getElementById('loginForm');
    const formData = new FormData(form);
    
    const loginData = {
        username: formData.get('username'),
        password: formData.get('password')
    };
    
    try {
        const response = await fetch('/api/auth/login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            body: `username=${encodeURIComponent(loginData.username)}&password=${encodeURIComponent(loginData.password)}`
        });
        
        if (response.ok) {
            const data = await response.json();
            localStorage.setItem('token', data.access_token);
            localStorage.setItem('username', data.username);
            
            showMessage('Вход успешен! Перенаправляем...', 'success');
            setTimeout(() => {
                window.location.href = '/chat';
            }, 1000);
        } else {
            const errorData = await response.json();
            showMessage(errorData.detail || 'Ошибка входа', 'error');
        }
    } catch (error) {
        console.error('Login error:', error);
        showMessage('Ошибка подключения к серверу', 'error');
    }
}

async function register() {
    const form = document.getElementById('registerForm');
    const formData = new FormData(form);
    
    const registerData = {
        username: formData.get('username'),
        email: formData.get('email'),
        password: formData.get('password')
    };
    
    try {
        const response = await fetch('/api/auth/register', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(registerData)
        });
        
        if (response.ok) {
            showMessage('Регистрация успешна! Теперь войдите.', 'success');
            form.reset();
            setTimeout(() => {
                window.location.href = '/login';
            }, 2000);
        } else {
            const errorData = await response.json();
            showMessage(errorData.detail || 'Ошибка регистрации', 'error');
        }
    } catch (error) {
        console.error('Network error:', error);
        showMessage('Ошибка подключения к серверу', 'error');
    }
}

// Обновите функцию sendMessage для использования токена
async function sendMessage() {
    const input = document.getElementById('messageInput');
    const message = input.value.trim();
    
    if (!message) return;
    
    const token = localStorage.getItem('token');
    
    try {
        const response = await fetch('/api/messages', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify({
                content: message
            })
        });
        
        if (response.ok) {
            input.value = '';
        } else {
            if (response.status === 401) {
                localStorage.removeItem('token');
                window.location.href = '/login';
            }
        }
    } catch (error) {
        console.error('Ошибка отправки сообщения:', error);
    }
}