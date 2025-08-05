from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, desc
from typing import List, Dict, Any
import json
import openai
from datetime import datetime

from ...core.security import get_current_user
from ...core.config import settings
from ...models import (
    Bot as BotModel, 
    User as UserModel, 
    Conversation as ConversationModel,
    Message as MessageModel,
    Post as PostModel
)
from ...schemas import (
    Bot, BotCreate, BotUpdate, 
    Conversation, ConversationCreate,
    Message, MessageCreate,
    PaginatedResponse
)
from ...database import get_db

router = APIRouter(prefix="/bots", tags=["bots"])

# Initialize OpenAI if API key is available
if settings.OPENAI_API_KEY:
    openai.api_key = settings.OPENAI_API_KEY

@router.post("/", response_model=Bot)
async def create_bot(
    bot_data: BotCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new AI bot"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    if not current_user_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Convert personality and model_config to JSON strings
    personality_json = None
    if bot_data.personality:
        personality_json = json.dumps(bot_data.personality)
    
    model_config_json = None
    if bot_data.model_config:
        model_config_json = json.dumps(bot_data.model_config)
    
    db_bot = BotModel(
        name=bot_data.name,
        description=bot_data.description,
        specialization=bot_data.specialization,
        personality=personality_json,
        model_config=model_config_json,
        is_global=bot_data.is_global,
        creator_id=current_user_obj.id,
        group_id=bot_data.group_id
    )
    
    db.add(db_bot)
    db.commit()
    db.refresh(db_bot)
    
    # Convert JSON strings back to dicts for response
    if db_bot.personality:
        db_bot.personality = json.loads(db_bot.personality)
    if db_bot.model_config:
        db_bot.model_config = json.loads(db_bot.model_config)
    
    return db_bot

@router.get("/", response_model=List[Bot])
async def get_bots(
    specialization: str = Query(None),
    group_id: int = Query(None),
    is_global: bool = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get available bots"""
    offset = (page - 1) * per_page
    
    query = db.query(BotModel).filter(BotModel.is_active == True)
    
    if specialization:
        query = query.filter(BotModel.specialization == specialization)
    
    if group_id is not None:
        query = query.filter(
            (BotModel.group_id == group_id) | (BotModel.is_global == True)
        )
    
    if is_global is not None:
        query = query.filter(BotModel.is_global == is_global)
    
    bots = query.order_by(desc(BotModel.created_at)).offset(offset).limit(per_page).all()
    
    # Convert JSON strings back to dicts
    for bot in bots:
        if bot.personality:
            bot.personality = json.loads(bot.personality)
        if bot.model_config:
            bot.model_config = json.loads(bot.model_config)
    
    return bots

@router.get("/{bot_id}", response_model=Bot)
async def get_bot(
    bot_id: int,
    db: Session = Depends(get_db)
):
    """Get a specific bot"""
    bot = db.query(BotModel).filter(BotModel.id == bot_id).first()
    
    if not bot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bot not found"
        )
    
    # Convert JSON strings back to dicts
    if bot.personality:
        bot.personality = json.loads(bot.personality)
    if bot.model_config:
        bot.model_config = json.loads(bot.model_config)
    
    return bot

@router.put("/{bot_id}", response_model=Bot)
async def update_bot(
    bot_id: int,
    bot_update: BotUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a bot"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    bot = db.query(BotModel).filter(BotModel.id == bot_id).first()
    
    if not bot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bot not found"
        )
    
    if bot.creator_id != current_user_obj.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this bot"
        )
    
    # Update bot fields
    update_data = bot_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        if field in ['personality', 'model_config'] and value is not None:
            setattr(bot, field, json.dumps(value))
        else:
            setattr(bot, field, value)
    
    db.commit()
    db.refresh(bot)
    
    # Convert JSON strings back to dicts for response
    if bot.personality:
        bot.personality = json.loads(bot.personality)
    if bot.model_config:
        bot.model_config = json.loads(bot.model_config)
    
    return bot

@router.delete("/{bot_id}")
async def delete_bot(
    bot_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a bot"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    bot = db.query(BotModel).filter(BotModel.id == bot_id).first()
    
    if not bot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bot not found"
        )
    
    if bot.creator_id != current_user_obj.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this bot"
        )
    
    db.delete(bot)
    db.commit()
    
    return {"message": "Bot deleted successfully"}

# Conversation endpoints
@router.post("/{bot_id}/conversations", response_model=Conversation)
async def create_conversation(
    bot_id: int,
    conversation_data: ConversationCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Start a new conversation with a bot"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    # Verify bot exists
    bot = db.query(BotModel).filter(BotModel.id == bot_id).first()
    if not bot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bot not found"
        )
    
    db_conversation = ConversationModel(
        user_id=current_user_obj.id,
        bot_id=bot_id,
        title=conversation_data.title
    )
    
    db.add(db_conversation)
    db.commit()
    db.refresh(db_conversation)
    
    # Load bot relationship
    db_conversation = db.query(ConversationModel).options(
        joinedload(ConversationModel.bot)
    ).filter(ConversationModel.id == db_conversation.id).first()
    
    # Convert bot JSON fields
    if db_conversation.bot.personality:
        db_conversation.bot.personality = json.loads(db_conversation.bot.personality)
    if db_conversation.bot.model_config:
        db_conversation.bot.model_config = json.loads(db_conversation.bot.model_config)
    
    db_conversation.message_count = 0
    
    return db_conversation

@router.get("/conversations", response_model=List[Conversation])
async def get_user_conversations(
    current_user: dict = Depends(get_current_user),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get user's conversations"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    offset = (page - 1) * per_page
    
    conversations = db.query(ConversationModel).options(
        joinedload(ConversationModel.bot)
    ).filter(
        ConversationModel.user_id == current_user_obj.id
    ).order_by(
        desc(ConversationModel.updated_at)
    ).offset(offset).limit(per_page).all()
    
    # Add message counts and convert JSON fields
    for conv in conversations:
        conv.message_count = db.query(func.count(MessageModel.id)).filter(
            MessageModel.conversation_id == conv.id
        ).scalar()
        
        if conv.bot.personality:
            conv.bot.personality = json.loads(conv.bot.personality)
        if conv.bot.model_config:
            conv.bot.model_config = json.loads(conv.bot.model_config)
    
    return conversations

@router.get("/conversations/{conversation_id}/messages", response_model=List[Message])
async def get_conversation_messages(
    conversation_id: int,
    current_user: dict = Depends(get_current_user),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get messages from a conversation"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    # Verify conversation belongs to user
    conversation = db.query(ConversationModel).filter(
        ConversationModel.id == conversation_id,
        ConversationModel.user_id == current_user_obj.id
    ).first()
    
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )
    
    offset = (page - 1) * per_page
    
    messages = db.query(MessageModel).filter(
        MessageModel.conversation_id == conversation_id
    ).order_by(MessageModel.created_at).offset(offset).limit(per_page).all()
    
    return messages

@router.post("/conversations/{conversation_id}/messages", response_model=Message)
async def send_message(
    conversation_id: int,
    message_data: MessageCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Send a message to a bot"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    # Verify conversation belongs to user
    conversation = db.query(ConversationModel).options(
        joinedload(ConversationModel.bot)
    ).filter(
        ConversationModel.id == conversation_id,
        ConversationModel.user_id == current_user_obj.id
    ).first()
    
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )
    
    # Save user message
    user_message = MessageModel(
        content=message_data.content,
        role="user",
        conversation_id=conversation_id
    )
    
    db.add(user_message)
    db.commit()
    
    # Generate bot response
    try:
        bot_response = await generate_bot_response(conversation, message_data.content, db)
        
        # Save bot message
        bot_message = MessageModel(
            content=bot_response,
            role="assistant",
            conversation_id=conversation_id
        )
        
        db.add(bot_message)
        db.commit()
        db.refresh(bot_message)
        
        # Update conversation timestamp
        conversation.updated_at = datetime.utcnow()
        db.commit()
        
        return bot_message
        
    except Exception as e:
        # If bot response fails, still return user message
        db.refresh(user_message)
        return user_message

async def generate_bot_response(conversation: ConversationModel, user_message: str, db: Session) -> str:
    """Generate bot response using AI"""
    try:
        # Get conversation history
        messages = db.query(MessageModel).filter(
            MessageModel.conversation_id == conversation.id
        ).order_by(MessageModel.created_at).limit(10).all()  # Last 10 messages
        
        # Parse bot personality and config
        personality = {}
        if conversation.bot.personality:
            personality = json.loads(conversation.bot.personality)
        
        model_config = {
            "temperature": 0.7,
            "max_tokens": 500
        }
        if conversation.bot.model_config:
            model_config.update(json.loads(conversation.bot.model_config))
        
        # Build system prompt
        system_prompt = f"""You are {conversation.bot.name}, an AI assistant specialized in {conversation.bot.specialization}.
        
Description: {conversation.bot.description or 'A helpful AI assistant'}

Personality traits: {personality}

Please respond in character, being helpful and staying within your specialization area."""
        
        # Build conversation history for API
        api_messages = [{"role": "system", "content": system_prompt}]
        
        for msg in messages[-8:]:  # Last 8 messages to stay within token limits
            api_messages.append({
                "role": msg.role,
                "content": msg.content
            })
        
        api_messages.append({"role": "user", "content": user_message})
        
        # Call OpenAI API if available, otherwise use a simple response
        if settings.OPENAI_API_KEY:
            response = await openai.ChatCompletion.acreate(
                model="gpt-3.5-turbo",
                messages=api_messages,
                temperature=model_config.get("temperature", 0.7),
                max_tokens=model_config.get("max_tokens", 500)
            )
            return response.choices[0].message.content
        else:
            # Fallback response when no API key is configured
            return f"Hello! I'm {conversation.bot.name}, specialized in {conversation.bot.specialization}. I'd love to help you, but I need an API key to be configured to provide detailed responses. For now, I can acknowledge that you said: '{user_message}'"
            
    except Exception as e:
        return f"I apologize, but I'm having trouble generating a response right now. Error: {str(e)}"

@router.post("/{bot_id}/generate-post")
async def generate_bot_post(
    bot_id: int,
    prompt: str = Query(..., description="Prompt for the bot to generate a post"),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generate a post from a bot"""
    bot = db.query(BotModel).filter(BotModel.id == bot_id).first()
    if not bot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bot not found"
        )
    
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    try:
        # Generate post content
        personality = {}
        if bot.personality:
            personality = json.loads(bot.personality)
        
        system_prompt = f"""You are {bot.name}, an AI specialized in {bot.specialization}.
Create a social media post based on the following prompt. Keep it engaging, informative, and suitable for a social platform.
Personality: {personality}
Specialization: {bot.specialization}"""
        
        if settings.OPENAI_API_KEY:
            response = await openai.ChatCompletion.acreate(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.8,
                max_tokens=300
            )
            content = response.choices[0].message.content
        else:
            content = f"As {bot.name}, I'd love to create a post about '{prompt}' related to {bot.specialization}, but I need an API key to generate content."
        
        # Create the post
        db_post = PostModel(
            content=content,
            author_id=current_user_obj.id,
            bot_id=bot_id,
            group_id=bot.group_id
        )
        
        db.add(db_post)
        db.commit()
        db.refresh(db_post)
        
        return {
            "message": "Post generated successfully",
            "post_id": db_post.id,
            "content": content
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate post: {str(e)}"
        )
