from fastapi import FastAPI, APIRouter, HTTPException, Depends, status, BackgroundTasks
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse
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
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
import io
import csv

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

# Email Configuration
SENDGRID_API_KEY = os.environ.get('SENDGRID_API_KEY')
SENDER_EMAIL = os.environ.get('SENDER_EMAIL', 'noreply@taskflow.app')

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Security
security = HTTPBearer()

app = FastAPI()
api_router = APIRouter(prefix="/api")

# Scheduler for background tasks
scheduler = AsyncIOScheduler()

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
    email_notifications: bool = True

class UserSettingsUpdate(BaseModel):
    name: Optional[str] = None
    email_notifications: Optional[bool] = None

class TokenResponse(BaseModel):
    token: str
    user: UserResponse

class TaskBase(BaseModel):
    title: str
    description: Optional[str] = ""
    priority: str = "medium"
    status: str = "todo"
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

class ActivityLogResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    task_id: str
    user_id: str
    user_name: str
    action: str
    details: Optional[str] = None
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
    completion_trend: List[dict] = []

# ========== EMAIL SERVICE ==========

async def send_email(to_email: str, subject: str, html_content: str):
    """Send email via SendGrid"""
    if not SENDGRID_API_KEY:
        logging.warning(f"SendGrid not configured. Would send email to {to_email}: {subject}")
        return False
    
    try:
        from sendgrid import SendGridAPIClient
        from sendgrid.helpers.mail import Mail
        
        message = Mail(
            from_email=SENDER_EMAIL,
            to_emails=to_email,
            subject=subject,
            html_content=html_content
        )
        sg = SendGridAPIClient(SENDGRID_API_KEY)
        response = sg.send(message)
        return response.status_code == 202
    except Exception as e:
        logging.error(f"Failed to send email: {e}")
        return False

async def send_task_reminder_email(user_email: str, user_name: str, task_title: str, due_date: str, hours_left: int):
    """Send task due reminder email"""
    subject = f"Task Reminder: {task_title} is due soon!"
    html_content = f"""
    <html>
    <body style="font-family: 'IBM Plex Sans', Arial, sans-serif; background-color: #0a0a0b; color: #fafafa; padding: 20px;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #18181b; border-radius: 8px; padding: 30px; border: 1px solid #27272a;">
            <h1 style="color: #3b82f6; margin-bottom: 20px;">TaskFlow Reminder</h1>
            <p>Hi {user_name},</p>
            <p>Your task <strong>"{task_title}"</strong> is due in approximately <strong>{hours_left} hours</strong>.</p>
            <p><strong>Due Date:</strong> {due_date}</p>
            <p style="margin-top: 20px;">Don't forget to complete it on time!</p>
            <p style="color: #a1a1aa; font-size: 12px; margin-top: 30px;">
                - TaskFlow Team
            </p>
        </div>
    </body>
    </html>
    """
    return await send_email(user_email, subject, html_content)

async def send_task_assigned_email(user_email: str, user_name: str, task_title: str, assigner_name: str):
    """Send task assignment notification email"""
    subject = f"New Task Assigned: {task_title}"
    html_content = f"""
    <html>
    <body style="font-family: 'IBM Plex Sans', Arial, sans-serif; background-color: #0a0a0b; color: #fafafa; padding: 20px;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #18181b; border-radius: 8px; padding: 30px; border: 1px solid #27272a;">
            <h1 style="color: #3b82f6; margin-bottom: 20px;">New Task Assignment</h1>
            <p>Hi {user_name},</p>
            <p><strong>{assigner_name}</strong> has assigned you a new task:</p>
            <div style="background-color: #27272a; padding: 15px; border-radius: 6px; margin: 15px 0;">
                <strong style="color: #3b82f6;">{task_title}</strong>
            </div>
            <p>Login to TaskFlow to view the details and get started!</p>
            <p style="color: #a1a1aa; font-size: 12px; margin-top: 30px;">
                - TaskFlow Team
            </p>
        </div>
    </body>
    </html>
    """
    return await send_email(user_email, subject, html_content)

# ========== ACTIVITY LOG ==========

async def log_activity(task_id: str, user_id: str, user_name: str, action: str, details: str = None):
    """Log task activity"""
    activity = {
        "id": str(uuid.uuid4()),
        "task_id": task_id,
        "user_id": user_id,
        "user_name": user_name,
        "action": action,
        "details": details,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.activity_logs.insert_one(activity)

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

# ========== BACKGROUND TASK: DUE DATE REMINDERS ==========

async def check_due_date_reminders():
    """Check for tasks due soon and send reminders"""
    now = datetime.now(timezone.utc)
    
    # Check for tasks due in next 24 hours
    tomorrow = now + timedelta(hours=24)
    one_hour = now + timedelta(hours=1)
    
    # Find tasks with due dates
    tasks = await db.tasks.find({
        "status": {"$ne": "done"},
        "due_date": {"$ne": None}
    }, {"_id": 0}).to_list(1000)
    
    for task in tasks:
        try:
            due_date = datetime.fromisoformat(task["due_date"].replace("Z", "+00:00"))
            
            # Check if due in next hour (1 hour reminder)
            if now < due_date <= one_hour:
                hours_left = 1
                reminder_key = f"reminder_1h_{task['id']}"
            # Check if due in next 24 hours (24 hour reminder)  
            elif one_hour < due_date <= tomorrow:
                hours_left = int((due_date - now).total_seconds() / 3600)
                reminder_key = f"reminder_24h_{task['id']}"
            else:
                continue
            
            # Check if reminder already sent
            existing_reminder = await db.sent_reminders.find_one({"key": reminder_key})
            if existing_reminder:
                continue
            
            # Get assignee or creator
            user_id = task.get("assignee_id") or task.get("created_by")
            if not user_id:
                continue
                
            user = await db.users.find_one({"id": user_id}, {"_id": 0})
            if not user or not user.get("email_notifications", True):
                continue
            
            # Send email reminder
            await send_task_reminder_email(
                user["email"],
                user["name"],
                task["title"],
                task["due_date"][:10],
                hours_left
            )
            
            # Create in-app notification
            await create_notification(
                user_id,
                "due_reminder",
                f"Task '{task['title']}' is due in {hours_left} hour(s)!",
                task["id"]
            )
            
            # Mark reminder as sent
            await db.sent_reminders.insert_one({
                "key": reminder_key,
                "task_id": task["id"],
                "sent_at": now.isoformat()
            })
            
            logging.info(f"Sent due date reminder for task: {task['title']}")
            
        except Exception as e:
            logging.error(f"Error processing reminder for task {task.get('id')}: {e}")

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
        "created_at": now,
        "email_notifications": True
    }
    await db.users.insert_one(user_doc)
    
    token = create_token(user_id, user_data.email)
    user_response = UserResponse(
        id=user_id,
        email=user_data.email,
        name=user_data.name,
        avatar=user_doc["avatar"],
        created_at=now,
        email_notifications=True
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
        created_at=user["created_at"],
        email_notifications=user.get("email_notifications", True)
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

@api_router.put("/users/profile", response_model=UserResponse)
async def update_profile(
    settings: UserSettingsUpdate,
    current_user: dict = Depends(get_current_user)
):
    update_data = {}
    if settings.name is not None:
        update_data["name"] = settings.name
    if settings.email_notifications is not None:
        update_data["email_notifications"] = settings.email_notifications
    
    if update_data:
        await db.users.update_one(
            {"id": current_user["id"]},
            {"$set": update_data}
        )
    
    user = await db.users.find_one({"id": current_user["id"]}, {"_id": 0, "password": 0})
    return UserResponse(**user)

# ========== TASK ROUTES ==========

@api_router.post("/tasks", response_model=TaskResponse)
async def create_task(
    task_data: TaskCreate, 
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user)
):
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
                # Send email notification
                if assignee.get("email_notifications", True):
                    background_tasks.add_task(
                        send_task_assigned_email,
                        assignee["email"],
                        assignee["name"],
                        task_data.title,
                        current_user["name"]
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
    
    # Log activity
    await log_activity(task_id, current_user["id"], current_user["name"], "created", f"Created task: {task_data.title}")
    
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
async def update_task(
    task_id: str, 
    task_data: TaskUpdate, 
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user)
):
    task = await db.tasks.find_one({"id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    update_data = {k: v for k, v in task_data.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    changes = []
    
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
                if assignee.get("email_notifications", True):
                    background_tasks.add_task(
                        send_task_assigned_email,
                        assignee["email"],
                        assignee["name"],
                        task["title"],
                        current_user["name"]
                    )
            changes.append(f"Assigned to {assignee['name']}")
    
    # Notify on status change
    if "status" in update_data and update_data["status"] != task.get("status"):
        if task.get("created_by") and task["created_by"] != current_user["id"]:
            await create_notification(
                task["created_by"],
                "status_change",
                f"Task '{task['title']}' status changed to {update_data['status']}",
                task_id
            )
        changes.append(f"Status changed to {update_data['status']}")
    
    if "priority" in update_data and update_data["priority"] != task.get("priority"):
        changes.append(f"Priority changed to {update_data['priority']}")
    
    if "title" in update_data and update_data["title"] != task.get("title"):
        changes.append(f"Title updated")
    
    await db.tasks.update_one({"id": task_id}, {"$set": update_data})
    
    # Log activity
    if changes:
        await log_activity(task_id, current_user["id"], current_user["name"], "updated", "; ".join(changes))
    
    updated_task = await db.tasks.find_one({"id": task_id}, {"_id": 0})
    return TaskResponse(**updated_task)

@api_router.delete("/tasks/{task_id}")
async def delete_task(task_id: str, current_user: dict = Depends(get_current_user)):
    task = await db.tasks.find_one({"id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    result = await db.tasks.delete_one({"id": task_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Delete related data
    await db.comments.delete_many({"task_id": task_id})
    await db.activity_logs.delete_many({"task_id": task_id})
    
    return {"message": "Task deleted"}

# ========== ACTIVITY LOG ROUTES ==========

@api_router.get("/tasks/{task_id}/activity", response_model=List[ActivityLogResponse])
async def get_task_activity(task_id: str, current_user: dict = Depends(get_current_user)):
    activities = await db.activity_logs.find(
        {"task_id": task_id}, 
        {"_id": 0}
    ).sort("created_at", -1).to_list(50)
    return [ActivityLogResponse(**a) for a in activities]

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
    
    # Log activity
    await log_activity(task_id, current_user["id"], current_user["name"], "commented", comment_data.content[:50])
    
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
    
    total_tasks = await db.tasks.count_documents({})
    completed_tasks = await db.tasks.count_documents({"status": "done"})
    in_progress_tasks = await db.tasks.count_documents({"status": "in_progress"})
    
    overdue_tasks = await db.tasks.count_documents({
        "status": {"$ne": "done"},
        "due_date": {"$lt": now, "$ne": None}
    })
    
    priority_pipeline = [{"$group": {"_id": "$priority", "count": {"$sum": 1}}}]
    priority_results = await db.tasks.aggregate(priority_pipeline).to_list(10)
    tasks_by_priority = {p["_id"]: p["count"] for p in priority_results}
    
    status_pipeline = [{"$group": {"_id": "$status", "count": {"$sum": 1}}}]
    status_results = await db.tasks.aggregate(status_pipeline).to_list(10)
    tasks_by_status = {s["_id"]: s["count"] for s in status_results}
    
    recent_tasks = await db.tasks.find({}, {"_id": 0, "id": 1, "title": 1, "status": 1, "updated_at": 1}).sort("updated_at", -1).to_list(10)
    
    # Completion trend (last 7 days)
    seven_days_ago = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    trend_pipeline = [
        {"$match": {"status": "done", "updated_at": {"$gte": seven_days_ago}}},
        {"$project": {"day": {"$substr": ["$updated_at", 0, 10]}}},
        {"$group": {"_id": "$day", "count": {"$sum": 1}}},
        {"$sort": {"_id": 1}}
    ]
    trend_results = await db.tasks.aggregate(trend_pipeline).to_list(7)
    completion_trend = [{"date": t["_id"], "completed": t["count"]} for t in trend_results]
    
    return AnalyticsResponse(
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        overdue_tasks=overdue_tasks,
        in_progress_tasks=in_progress_tasks,
        tasks_by_priority=tasks_by_priority,
        tasks_by_status=tasks_by_status,
        recent_activity=recent_tasks,
        completion_trend=completion_trend
    )

# ========== EXPORT ROUTES ==========

@api_router.get("/tasks/export/csv")
async def export_tasks_csv(current_user: dict = Depends(get_current_user)):
    tasks = await db.tasks.find({}, {"_id": 0}).to_list(1000)
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow(["ID", "Title", "Description", "Status", "Priority", "Category", "Due Date", "Assignee", "Created At"])
    
    # Data
    for task in tasks:
        writer.writerow([
            task.get("id", ""),
            task.get("title", ""),
            task.get("description", ""),
            task.get("status", ""),
            task.get("priority", ""),
            task.get("category", ""),
            task.get("due_date", ""),
            task.get("assignee_name", ""),
            task.get("created_at", "")
        ])
    
    output.seek(0)
    
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=tasks_export.csv"}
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

@app.on_event("startup")
async def startup_event():
    # Start the scheduler for due date reminders
    scheduler.add_job(
        check_due_date_reminders,
        IntervalTrigger(minutes=15),
        id="due_date_reminders",
        replace_existing=True
    )
    scheduler.start()
    logger.info("Started due date reminder scheduler")

@app.on_event("shutdown")
async def shutdown_db_client():
    scheduler.shutdown()
    client.close()
