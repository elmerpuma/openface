from pydantic import BaseModel, EmailStr, validator
from typing import Optional, List, Dict, Any
from datetime import datetime

# Base schemas
class UserBase(BaseModel):
    email: EmailStr
    username: str
    display_name: str
    bio: Optional[str] = None
    location: Optional[str] = None
    website: Optional[str] = None

class UserCreate(UserBase):
    firebase_uid: Optional[str] = None

class UserUpdate(BaseModel):
    display_name: Optional[str] = None
    bio: Optional[str] = None
    location: Optional[str] = None
    website: Optional[str] = None
    avatar_url: Optional[str] = None

class User(UserBase):
    id: int
    avatar_url: Optional[str] = None
    is_verified: bool = False
    is_active: bool = True
    created_at: datetime
    followers_count: Optional[int] = 0
    following_count: Optional[int] = 0
    posts_count: Optional[int] = 0
    
    class Config:
        from_attributes = True

# Group schemas
class GroupBase(BaseModel):
    name: str
    description: Optional[str] = None
    is_private: bool = False

class GroupCreate(GroupBase):
    pass

class GroupUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_private: Optional[bool] = None
    avatar_url: Optional[str] = None
    cover_url: Optional[str] = None

class Group(GroupBase):
    id: int
    avatar_url: Optional[str] = None
    cover_url: Optional[str] = None
    creator_id: int
    created_at: datetime
    members_count: Optional[int] = 0
    posts_count: Optional[int] = 0
    
    class Config:
        from_attributes = True

# Post schemas
class PostBase(BaseModel):
    content: str
    group_id: Optional[int] = None

class PostCreate(PostBase):
    media_urls: Optional[List[str]] = None

class PostUpdate(BaseModel):
    content: Optional[str] = None
    is_pinned: Optional[bool] = None

class Post(PostBase):
    id: int
    media_urls: Optional[List[str]] = None
    author_id: int
    bot_id: Optional[int] = None
    is_pinned: bool = False
    created_at: datetime
    updated_at: datetime
    likes_count: Optional[int] = 0
    comments_count: Optional[int] = 0
    author: User
    is_liked: Optional[bool] = False
    
    class Config:
        from_attributes = True

# Comment schemas
class CommentBase(BaseModel):
    content: str

class CommentCreate(CommentBase):
    post_id: int
    parent_id: Optional[int] = None

class CommentUpdate(BaseModel):
    content: str

class Comment(CommentBase):
    id: int
    author_id: int
    post_id: int
    parent_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    author: User
    replies: Optional[List['Comment']] = []
    
    class Config:
        from_attributes = True

# Bot schemas
class BotBase(BaseModel):
    name: str
    description: Optional[str] = None
    specialization: str
    personality: Optional[Dict[str, Any]] = None
    
    @validator('specialization')
    def validate_specialization(cls, v):
        allowed = ['programming', 'cooking', 'fitness', 'finance', 'health', 'education', 'entertainment', 'general']
        if v not in allowed:
            raise ValueError(f'Specialization must be one of {allowed}')
        return v

class BotCreate(BotBase):
    group_id: Optional[int] = None
    is_global: bool = False
    model_config: Optional[Dict[str, Any]] = None

class BotUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    personality: Optional[Dict[str, Any]] = None
    model_config: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None
    avatar_url: Optional[str] = None

class Bot(BotBase):
    id: int
    avatar_url: Optional[str] = None
    model_config: Optional[Dict[str, Any]] = None
    is_active: bool = True
    is_global: bool = False
    creator_id: int
    group_id: Optional[int] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

# Conversation schemas
class ConversationBase(BaseModel):
    title: Optional[str] = None

class ConversationCreate(ConversationBase):
    bot_id: int

class Conversation(ConversationBase):
    id: int
    user_id: int
    bot_id: int
    created_at: datetime
    updated_at: datetime
    bot: Bot
    message_count: Optional[int] = 0
    
    class Config:
        from_attributes = True

# Message schemas
class MessageBase(BaseModel):
    content: str

class MessageCreate(MessageBase):
    conversation_id: int

class Message(MessageBase):
    id: int
    role: str  # "user" or "assistant"
    conversation_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Product schemas
class ProductBase(BaseModel):
    name: str
    description: Optional[str] = None
    price: float
    currency: str = "USD"
    category: Optional[str] = None

class ProductCreate(ProductBase):
    group_id: Optional[int] = None
    images: Optional[List[str]] = None

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    category: Optional[str] = None
    is_available: Optional[bool] = None
    images: Optional[List[str]] = None

class Product(ProductBase):
    id: int
    images: Optional[List[str]] = None
    seller_id: int
    group_id: Optional[int] = None
    is_available: bool = True
    created_at: datetime
    updated_at: datetime
    seller: User
    
    class Config:
        from_attributes = True

# Response schemas
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int

class MessageResponse(BaseModel):
    message: str
    status: str = "success"

class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    per_page: int
    pages: int

# Update forward references
Comment.model_rebuild()
