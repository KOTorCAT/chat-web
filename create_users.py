import sqlite3
import hashlib

def create_users():
    # Подключаемся к базе
    conn = sqlite3.connect('chat_app.db')
    cursor = conn.cursor()
    
    # Создаем таблицу пользователей если её нет
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username VARCHAR(50) UNIQUE NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            hashed_password VARCHAR(255) NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Создаем таблицу сообщений если её нет
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            room VARCHAR(50) DEFAULT 'general',
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Создаем тестовых пользователей с простыми хешами
    test_users = [
        ("alex", "alex@example.com", "password123"),
        ("maria", "maria@example.com", "password123"), 
        ("bread", "mikhail.b.smirnov@gmail.com", "password123")
    ]
    
    for username, email, password in test_users:
        # Простой SHA256 хеш
        hashed_password = hashlib.sha256(password.encode()).hexdigest()
        
        # Вставляем пользователя
        try:
            cursor.execute(
                "INSERT INTO users (username, email, hashed_password) VALUES (?, ?, ?)",
                (username, email, hashed_password)
            )
            print(f"✅ Создан пользователь: {username}")
        except sqlite3.IntegrityError:
            print(f"⚠️  Пользователь {username} уже существует")
    
    # Сохраняем изменения
    conn.commit()
    
    # Проверяем созданных пользователей
    cursor.execute("SELECT username, hashed_password FROM users")
    users = cursor.fetchall()
    
    print("\n🔍 Проверка пользователей:")
    for username, hashed_password in users:
        test_password = "password123"
        test_hash = hashlib.sha256(test_password.encode()).hexdigest()
        password_ok = (test_hash == hashed_password)
        print(f"   {username}: пароль {'✅ правильный' if password_ok else '❌ неправильный'}")
    
    conn.close()
    print("\n🎉 База данных готова!")

if __name__ == "__main__":
    create_users()