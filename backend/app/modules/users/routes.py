from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, desc
from typing import List, Optional

from ...core.security import get_current_user
from ...models import User as UserModel, Post as PostModel, user_followers
from ...schemas import User, UserUpdate, PaginatedResponse
from ...database import get_db

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/{user_id}", response_model=User)
async def get_user_profile(
    user_id: int,
    db: Session = Depends(get_db)
):
    """Get user profile by ID"""
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Add counts
    user.followers_count = db.query(func.count(user_followers.c.follower_id)).filter(
        user_followers.c.followed_id == user.id
    ).scalar()
    
    user.following_count = db.query(func.count(user_followers.c.followed_id)).filter(
        user_followers.c.follower_id == user.id
    ).scalar()
    
    user.posts_count = db.query(func.count(PostModel.id)).filter(
        PostModel.author_id == user.id
    ).scalar()
    
    return user

@router.get("/{user_id}/posts")
async def get_user_posts(
    user_id: int,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get user's posts"""
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    offset = (page - 1) * per_page
    
    posts = db.query(PostModel).options(
        joinedload(PostModel.author)
    ).filter(
        PostModel.author_id == user_id
    ).order_by(
        desc(PostModel.created_at)
    ).offset(offset).limit(per_page).all()
    
    total = db.query(func.count(PostModel.id)).filter(
        PostModel.author_id == user_id
    ).scalar()
    
    return PaginatedResponse(
        items=posts,
        total=total,
        page=page,
        per_page=per_page,
        pages=(total + per_page - 1) // per_page
    )

@router.post("/{user_id}/follow")
async def follow_user(
    user_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Follow a user"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    if not current_user_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Current user not found"
        )
    
    if current_user_obj.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot follow yourself"
        )
    
    target_user = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Check if already following
    existing_follow = db.execute(
        user_followers.select().where(
            (user_followers.c.follower_id == current_user_obj.id) &
            (user_followers.c.followed_id == user_id)
        )
    ).first()
    
    if existing_follow:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already following this user"
        )
    
    # Create follow relationship
    db.execute(
        user_followers.insert().values(
            follower_id=current_user_obj.id,
            followed_id=user_id
        )
    )
    db.commit()
    
    return {"message": "User followed successfully"}

@router.delete("/{user_id}/follow")
async def unfollow_user(
    user_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Unfollow a user"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    if not current_user_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Current user not found"
        )
    
    # Remove follow relationship
    result = db.execute(
        user_followers.delete().where(
            (user_followers.c.follower_id == current_user_obj.id) &
            (user_followers.c.followed_id == user_id)
        )
    )
    
    if result.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Not following this user"
        )
    
    db.commit()
    return {"message": "User unfollowed successfully"}

@router.get("/{user_id}/followers", response_model=List[User])
async def get_user_followers(
    user_id: int,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get user's followers"""
    offset = (page - 1) * per_page
    
    followers = db.query(UserModel).join(
        user_followers, UserModel.id == user_followers.c.follower_id
    ).filter(
        user_followers.c.followed_id == user_id
    ).offset(offset).limit(per_page).all()
    
    return followers

@router.get("/{user_id}/following", response_model=List[User])
async def get_user_following(
    user_id: int,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get users that this user is following"""
    offset = (page - 1) * per_page
    
    following = db.query(UserModel).join(
        user_followers, UserModel.id == user_followers.c.followed_id
    ).filter(
        user_followers.c.follower_id == user_id
    ).offset(offset).limit(per_page).all()
    
    return following

@router.get("/search/", response_model=List[User])
async def search_users(
    q: str = Query(..., min_length=2),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Search users by username or display name"""
    offset = (page - 1) * per_page
    
    users = db.query(UserModel).filter(
        (UserModel.username.ilike(f"%{q}%")) |
        (UserModel.display_name.ilike(f"%{q}%"))
    ).filter(
        UserModel.is_active == True
    ).offset(offset).limit(per_page).all()
    
    return users
