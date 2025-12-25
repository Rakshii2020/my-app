from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
import jwt
from passlib.context import CryptContext

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Configuration
JWT_SECRET = os.environ.get('JWT_SECRET', 'super-secret-key-change-in-production')
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Security
security = HTTPBearer()

app = FastAPI()
api_router = APIRouter(prefix="/api")

# ========== MODELS ==========

class UserBase(BaseModel):
    email: EmailStr
    name: str

class UserCreate(UserBase):
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    email: str
    name: str
    avatar: Optional[str] = None
    created_at: str

class TokenResponse(BaseModel):
    token: str
    user: UserResponse

class TaskBase(BaseModel):
    title: str
    description: Optional[str] = ""
    priority: str = "medium"  # low, medium, high, urgent
    status: str = "todo"  # todo, in_progress, review, done
    category: Optional[str] = None
    due_date: Optional[str] = None
    assignee_id: Optional[str] = None

class TaskCreate(TaskBase):
    pass

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    category: Optional[str] = None
    due_date: Optional[str] = None
    assignee_id: Optional[str] = None

class TaskResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    title: str
    description: str
    priority: str
    status: str
    category: Optional[str]
    due_date: Optional[str]
    assignee_id: Optional[str]
    assignee_name: Optional[str] = None
    created_by: str
    created_by_name: Optional[str] = None
    created_at: str
    updated_at: str
    comments_count: int = 0

class CommentCreate(BaseModel):
    content: str

class CommentResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    task_id: str
    content: str
    user_id: str
    user_name: str
    user_avatar: Optional[str] = None
    created_at: str

class NotificationResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    user_id: str
    type: str
    message: str
    task_id: Optional[str] = None
    is_read: bool
    created_at: str

class CategoryResponse(BaseModel):
    name: str
    count: int

class AnalyticsResponse(BaseModel):
    total_tasks: int
    completed_tasks: int
    overdue_tasks: int
    in_progress_tasks: int
    tasks_by_priority: dict
    tasks_by_status: dict
    recent_activity: List[dict]

# ========== HELPERS ==========

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_token(user_id: str, email: str) -> str:
    payload = {
        "user_id": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("user_id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        user = await db.users.find_one({"id": user_id}, {"_id": 0, "password": 0})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def create_notification(user_id: str, notification_type: str, message: str, task_id: str = None):
    notification = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "type": notification_type,
        "message": message,
        "task_id": task_id,
        "is_read": False,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.notifications.insert_one(notification)

# ========== AUTH ROUTES ==========

@api_router.post("/auth/register", response_model=TokenResponse)
async def register(user_data: UserCreate):
    existing = await db.users.find_one({"email": user_data.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    
    user_doc = {
        "id": user_id,
        "email": user_data.email,
        "name": user_data.name,
        "password": hash_password(user_data.password),
        "avatar": f"https://api.dicebear.com/7.x/initials/svg?seed={user_data.name}",
        "created_at": now
    }
    await db.users.insert_one(user_doc)
    
    token = create_token(user_id, user_data.email)
    user_response = UserResponse(
        id=user_id,
        email=user_data.email,
        name=user_data.name,
        avatar=user_doc["avatar"],
        created_at=now
    )
    return TokenResponse(token=token, user=user_response)

@api_router.post("/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin):
    user = await db.users.find_one({"email": credentials.email})
    if not user or not verify_password(credentials.password, user["password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    token = create_token(user["id"], user["email"])
    user_response = UserResponse(
        id=user["id"],
        email=user["email"],
        name=user["name"],
        avatar=user.get("avatar"),
        created_at=user["created_at"]
    )
    return TokenResponse(token=token, user=user_response)

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(**current_user)

# ========== USER ROUTES ==========

@api_router.get("/users", response_model=List[UserResponse])
async def get_users(current_user: dict = Depends(get_current_user)):
    users = await db.users.find({}, {"_id": 0, "password": 0}).to_list(100)
    return [UserResponse(**u) for u in users]

@api_router.put("/users/profile")
async def update_profile(
    name: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    update_data = {}
    if name:
        update_data["name"] = name
    
    if update_data:
        await db.users.update_one(
            {"id": current_user["id"]},
            {"$set": update_data}
        )
    
    user = await db.users.find_one({"id": current_user["id"]}, {"_id": 0, "password": 0})
    return UserResponse(**user)

# ========== TASK ROUTES ==========

@api_router.post("/tasks", response_model=TaskResponse)
async def create_task(task_data: TaskCreate, current_user: dict = Depends(get_current_user)):
    task_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    
    assignee_name = None
    if task_data.assignee_id:
        assignee = await db.users.find_one({"id": task_data.assignee_id}, {"_id": 0})
        if assignee:
            assignee_name = assignee["name"]
            if task_data.assignee_id != current_user["id"]:
                await create_notification(
                    task_data.assignee_id,
                    "task_assigned",
                    f"You've been assigned to: {task_data.title}",
                    task_id
                )
    
    task_doc = {
        "id": task_id,
        "title": task_data.title,
        "description": task_data.description or "",
        "priority": task_data.priority,
        "status": task_data.status,
        "category": task_data.category,
        "due_date": task_data.due_date,
        "assignee_id": task_data.assignee_id,
        "assignee_name": assignee_name,
        "created_by": current_user["id"],
        "created_by_name": current_user["name"],
        "created_at": now,
        "updated_at": now,
        "comments_count": 0
    }
    await db.tasks.insert_one(task_doc)
    
    return TaskResponse(**task_doc)

@api_router.get("/tasks", response_model=List[TaskResponse])
async def get_tasks(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    assignee_id: Optional[str] = None,
    search: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    query = {}
    
    if status:
        query["status"] = status
    if priority:
        query["priority"] = priority
    if category:
        query["category"] = category
    if assignee_id:
        query["assignee_id"] = assignee_id
    if search:
        query["$or"] = [
            {"title": {"$regex": search, "$options": "i"}},
            {"description": {"$regex": search, "$options": "i"}}
        ]
    
    tasks = await db.tasks.find(query, {"_id": 0}).sort("created_at", -1).to_list(500)
    return [TaskResponse(**t) for t in tasks]

@api_router.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str, current_user: dict = Depends(get_current_user)):
    task = await db.tasks.find_one({"id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskResponse(**task)

@api_router.put("/tasks/{task_id}", response_model=TaskResponse)
async def update_task(task_id: str, task_data: TaskUpdate, current_user: dict = Depends(get_current_user)):
    task = await db.tasks.find_one({"id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    update_data = {k: v for k, v in task_data.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    # Handle assignee change notification
    if "assignee_id" in update_data and update_data["assignee_id"] != task.get("assignee_id"):
        assignee = await db.users.find_one({"id": update_data["assignee_id"]}, {"_id": 0})
        if assignee:
            update_data["assignee_name"] = assignee["name"]
            if update_data["assignee_id"] != current_user["id"]:
                await create_notification(
                    update_data["assignee_id"],
                    "task_assigned",
                    f"You've been assigned to: {task['title']}",
                    task_id
                )
    
    # Notify on status change
    if "status" in update_data and update_data["status"] != task.get("status"):
        if task.get("created_by") and task["created_by"] != current_user["id"]:
            await create_notification(
                task["created_by"],
                "status_change",
                f"Task '{task['title']}' status changed to {update_data['status']}",
                task_id
            )
    
    await db.tasks.update_one({"id": task_id}, {"$set": update_data})
    updated_task = await db.tasks.find_one({"id": task_id}, {"_id": 0})
    return TaskResponse(**updated_task)

@api_router.delete("/tasks/{task_id}")
async def delete_task(task_id: str, current_user: dict = Depends(get_current_user)):
    result = await db.tasks.delete_one({"id": task_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Delete related comments
    await db.comments.delete_many({"task_id": task_id})
    
    return {"message": "Task deleted"}

# ========== COMMENT ROUTES ==========

@api_router.post("/tasks/{task_id}/comments", response_model=CommentResponse)
async def create_comment(task_id: str, comment_data: CommentCreate, current_user: dict = Depends(get_current_user)):
    task = await db.tasks.find_one({"id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    comment_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    
    comment_doc = {
        "id": comment_id,
        "task_id": task_id,
        "content": comment_data.content,
        "user_id": current_user["id"],
        "user_name": current_user["name"],
        "user_avatar": current_user.get("avatar"),
        "created_at": now
    }
    await db.comments.insert_one(comment_doc)
    
    # Update comments count
    await db.tasks.update_one({"id": task_id}, {"$inc": {"comments_count": 1}})
    
    # Notify task creator
    if task.get("created_by") and task["created_by"] != current_user["id"]:
        await create_notification(
            task["created_by"],
            "new_comment",
            f"{current_user['name']} commented on '{task['title']}'",
            task_id
        )
    
    return CommentResponse(**comment_doc)

@api_router.get("/tasks/{task_id}/comments", response_model=List[CommentResponse])
async def get_comments(task_id: str, current_user: dict = Depends(get_current_user)):
    comments = await db.comments.find({"task_id": task_id}, {"_id": 0}).sort("created_at", 1).to_list(100)
    return [CommentResponse(**c) for c in comments]

# ========== NOTIFICATION ROUTES ==========

@api_router.get("/notifications", response_model=List[NotificationResponse])
async def get_notifications(current_user: dict = Depends(get_current_user)):
    notifications = await db.notifications.find(
        {"user_id": current_user["id"]}, 
        {"_id": 0}
    ).sort("created_at", -1).to_list(50)
    return [NotificationResponse(**n) for n in notifications]

@api_router.put("/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: str, current_user: dict = Depends(get_current_user)):
    await db.notifications.update_one(
        {"id": notification_id, "user_id": current_user["id"]},
        {"$set": {"is_read": True}}
    )
    return {"message": "Notification marked as read"}

@api_router.put("/notifications/read-all")
async def mark_all_notifications_read(current_user: dict = Depends(get_current_user)):
    await db.notifications.update_many(
        {"user_id": current_user["id"]},
        {"$set": {"is_read": True}}
    )
    return {"message": "All notifications marked as read"}

# ========== CATEGORY ROUTES ==========

@api_router.get("/categories", response_model=List[CategoryResponse])
async def get_categories(current_user: dict = Depends(get_current_user)):
    pipeline = [
        {"$match": {"category": {"$ne": None}}},
        {"$group": {"_id": "$category", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}}
    ]
    categories = await db.tasks.aggregate(pipeline).to_list(50)
    return [CategoryResponse(name=c["_id"], count=c["count"]) for c in categories]

# ========== ANALYTICS ROUTES ==========

@api_router.get("/analytics", response_model=AnalyticsResponse)
async def get_analytics(current_user: dict = Depends(get_current_user)):
    now = datetime.now(timezone.utc).isoformat()
    
    # Total tasks
    total_tasks = await db.tasks.count_documents({})
    
    # Completed tasks
    completed_tasks = await db.tasks.count_documents({"status": "done"})
    
    # In progress tasks
    in_progress_tasks = await db.tasks.count_documents({"status": "in_progress"})
    
    # Overdue tasks
    overdue_tasks = await db.tasks.count_documents({
        "status": {"$ne": "done"},
        "due_date": {"$lt": now, "$ne": None}
    })
    
    # Tasks by priority
    priority_pipeline = [
        {"$group": {"_id": "$priority", "count": {"$sum": 1}}}
    ]
    priority_results = await db.tasks.aggregate(priority_pipeline).to_list(10)
    tasks_by_priority = {p["_id"]: p["count"] for p in priority_results}
    
    # Tasks by status
    status_pipeline = [
        {"$group": {"_id": "$status", "count": {"$sum": 1}}}
    ]
    status_results = await db.tasks.aggregate(status_pipeline).to_list(10)
    tasks_by_status = {s["_id"]: s["count"] for s in status_results}
    
    # Recent activity (last 10 tasks updated)
    recent_tasks = await db.tasks.find({}, {"_id": 0, "id": 1, "title": 1, "status": 1, "updated_at": 1}).sort("updated_at", -1).to_list(10)
    
    return AnalyticsResponse(
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        overdue_tasks=overdue_tasks,
        in_progress_tasks=in_progress_tasks,
        tasks_by_priority=tasks_by_priority,
        tasks_by_status=tasks_by_status,
        recent_activity=recent_tasks
    )

# ========== HEALTH CHECK ==========

@api_router.get("/")
async def root():
    return {"message": "Task Management API is running"}

@api_router.get("/health")
async def health_check():
    return {"status": "healthy"}

# Include the router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
