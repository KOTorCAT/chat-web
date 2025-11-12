from sqlalchemy.orm import Session
import models
from auth import get_password_hash
from schemas import UserCreate

class UserService:
    @staticmethod
    def create_user(db: Session, user: UserCreate):
        # Проверяем существующего пользователя
        db_user = db.query(models.User).filter(
            (models.User.username == user.username) | 
            (models.User.email == user.email)
        ).first()
        
        if db_user:
            return None, "Username или email уже заняты"
        
        # Создаем пользователя
        hashed_password = get_password_hash(user.password)
        db_user = models.User(
            username=user.username,
            email=user.email,
            hashed_password=hashed_password
        )
        
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        
        return db_user, None

    @staticmethod
    def get_user_by_username(db: Session, username: str):
        return db.query(models.User).filter(models.User.username == username).first()

    @staticmethod
    def get_user_by_email(db: Session, email: str):
        return db.query(models.User).filter(models.User.email == email).first()