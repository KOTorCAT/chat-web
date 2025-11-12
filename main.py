from fastapi import FastAPI, Request, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from typing import List, Dict
import json
import traceback
import logging
from datetime import datetime, timedelta
import asyncio
from fastapi import Form

# Импорты наших модулей
import models, schemas
from auth import authenticate_user, create_access_token, get_current_active_user, get_password_hash
from database import get_db, create_tables, SessionLocal
from config import settings
from services.user_service import UserService

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="FastAPI Chat", 
    description="Веб-чат с аутентификацией", 
    version="1.0.0"
)

# Создаем таблицы при запуске
create_tables()

# Монтируем статические файлы и шаблоны
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Менеджер соединений WebSocket
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {"general": []}
        self.user_connections: Dict[str, Dict] = {}

    async def connect(self, websocket: WebSocket, username: str, room: str = "general"):
        await websocket.accept()
        if room not in self.active_connections:
            self.active_connections[room] = []
        
        self.active_connections[room].append(websocket)
        self.user_connections[username] = {"websocket": websocket, "room": room}
        
        await self.broadcast({
            "type": "user_joined",
            "username": username,
            "message": f"{username} присоединился к чату",
            "timestamp": datetime.now().isoformat()
        }, room)

    def disconnect(self, websocket: WebSocket, username: str, room: str):
        if room in self.active_connections and websocket in self.active_connections[room]:
            self.active_connections[room].remove(websocket)
        
        if username in self.user_connections:
            del self.user_connections[username]
        
        asyncio.create_task(self.broadcast({
            "type": "user_left", 
            "username": username,
            "message": f"{username} покинул чат",
            "timestamp": datetime.now().isoformat()
        }, room))

    async def broadcast(self, message: dict, room: str):
        if room in self.active_connections:
            disconnected = []
            for connection in self.active_connections[room]:
                try:
                    await connection.send_text(json.dumps(message))
                except Exception:
                    disconnected.append(connection)
            
            for connection in disconnected:
                if connection in self.active_connections[room]:
                    self.active_connections[room].remove(connection)

    async def broadcast_message(self, message_data: dict, room: str = "general"):
        await self.broadcast({
            "type": "new_message",
            "message": message_data,
            "timestamp": datetime.now().isoformat()
        }, room)

    def get_online_users(self, room: str):
        online_users = []
        for username, info in self.user_connections.items():
            if info["room"] == room:
                online_users.append(username)
        return online_users

manager = ConnectionManager()

# Роуты для страниц
@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.get("/chat", response_class=HTMLResponse)
async def chat_page(request: Request, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_active_user)):
    messages = db.query(models.Message).join(models.User).order_by(models.Message.created_at.desc()).limit(100).all()
    messages.reverse()
    
    online_users = manager.get_online_users("general")
    
    return templates.TemplateResponse("chat.html", {
        "request": request, 
        "user": current_user,
        "messages": messages,
        "online_users": online_users
    })

# API роуты - Аутентификация
@app.post("/api/auth/register", response_model=schemas.UserResponse)
async def register(user_data: schemas.UserCreate, db: Session = Depends(get_db)):
    user, error = UserService.create_user(db, user_data)
    if error:
        raise HTTPException(status_code=400, detail=error)
    return user

@app.post("/api/auth/login", response_model=schemas.Token)
async def login(
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    user = authenticate_user(db, username, password)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Неверный username или пароль",
        )
    
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    
    return {
        "access_token": access_token, 
        "token_type": "bearer", 
        "username": user.username
    }

@app.get("/api/auth/me", response_model=schemas.UserResponse)
async def read_users_me(current_user: models.User = Depends(get_current_active_user)):
    return current_user

# API роуты - Сообщения
@app.post("/api/messages", response_model=schemas.MessageResponse)
async def create_message(
    message_data: schemas.MessageCreate, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    db_message = models.Message(
        content=message_data.content,
        user_id=current_user.id,
        room="general"
    )
    db.add(db_message)
    db.commit()
    db.refresh(db_message)
    
    message_response = schemas.MessageResponse(
        id=db_message.id,
        content=db_message.content,
        user_id=db_message.user_id,
        username=current_user.username,
        created_at=db_message.created_at,
        room=db_message.room
    )
    
    await manager.broadcast_message(message_response.dict())
    return message_response

@app.get("/api/messages", response_model=List[schemas.MessageResponse])
async def get_messages(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    messages = db.query(models.Message).join(models.User).filter(
        models.Message.room == "general"
    ).order_by(models.Message.created_at.asc()).limit(100).all()
    
    return [schemas.MessageResponse(
        id=msg.id,
        content=msg.content,
        user_id=msg.user_id,
        username=msg.user.username,
        created_at=msg.created_at,
        room=msg.room
    ) for msg in messages]

# WebSocket endpoint
@app.websocket("/ws/{username}")
async def websocket_endpoint(websocket: WebSocket, username: str):
    await manager.connect(websocket, username)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                message_data = json.loads(data)
                
                if message_data.get("type") == "message":
                    content = message_data.get("content", "")
                    
                    db = SessionLocal()
                    try:
                        user = db.query(models.User).filter(models.User.username == username).first()
                        if user and content.strip():
                            db_message = models.Message(
                                content=content,
                                user_id=user.id,
                                room="general"
                            )
                            db.add(db_message)
                            db.commit()
                            
                            await manager.broadcast_message({
                                "id": db_message.id,
                                "content": content,
                                "user_id": user.id,
                                "username": username,
                                "created_at": db_message.created_at.isoformat(),
                                "room": "general"
                            })
                    finally:
                        db.close()
                        
            except json.JSONDecodeError:
                if data.strip():
                    db = SessionLocal()
                    try:
                        user = db.query(models.User).filter(models.User.username == username).first()
                        if user:
                            db_message = models.Message(
                                content=data,
                                user_id=user.id,
                                room="general"
                            )
                            db.add(db_message)
                            db.commit()
                            
                            await manager.broadcast_message({
                                "id": db_message.id,
                                "content": data,
                                "user_id": user.id,
                                "username": username,
                                "created_at": db_message.created_at.isoformat(),
                                "room": "general"
                            })
                    finally:
                        db.close()
                
    except WebSocketDisconnect:
        manager.disconnect(websocket, username)

@app.get("/api/online-users")
async def get_online_users():
    return {"online_users": manager.get_online_users("general")}

@app.get("/api/health")
async def health_check():
    return {"status": "ok", "message": "Server is running"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)