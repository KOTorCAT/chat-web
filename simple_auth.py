import hashlib
import hmac
from jose import JWTError, jwt
from datetime import datetime, timedelta
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
import models
import logging

logger = logging.getLogger(__name__)

# Настройки
SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 300

def verify_password(plain_password, hashed_password):
    logger.info(f"🔐 Проверка пароля для пользователя")
    
    try:
        # Простое сравнение SHA256 хешей
        computed_hash = hashlib.sha256(plain_password.encode()).hexdigest()
        result = hmac.compare_digest(computed_hash, hashed_password)
        
        logger.info(f"🔐 Результат проверки: {result}")
        return result
    except Exception as e:
        logger.error(f"🔐 Ошибка проверки пароля: {e}")
        return False

def get_password_hash(password):
    # Простой SHA256 хеш
    return hashlib.sha256(password.encode()).hexdigest()

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(db: Session, token: str):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Неверные учетные данные",
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError as e:
        raise credentials_exception
    
    user = db.query(models.User).filter(models.User.username == username).first()
    if user is None:
        raise credentials_exception
    return user

def authenticate_user(db: Session, username: str, password: str):
    logger.info(f"🔐 Аутентификация пользователя: {username}")
    
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user:
        logger.warning(f"❌ Пользователь не найден: {username}")
        return False
    
    # Проверяем пароль
    is_valid = verify_password(password, user.hashed_password)
    logger.info(f"🔐 Результат аутентификации для {username}: {is_valid}")
    
    return is_valid