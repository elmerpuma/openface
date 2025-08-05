from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, desc, and_
from typing import List, Optional
import json

from ...core.security import get_current_user
from ...models import Post as PostModel, User as UserModel, Comment as CommentModel, post_likes
from ...schemas import Post, PostCreate, PostUpdate, Comment, CommentCreate, PaginatedResponse
from ...database import get_db

router = APIRouter(prefix="/posts", tags=["posts"])

@router.post("/", response_model=Post)
async def create_post(
    post_data: PostCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new post"""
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
    
    # Convert media URLs to JSON string if provided
    media_urls_json = None
    if post_data.media_urls:
        media_urls_json = json.dumps(post_data.media_urls)
    
    db_post = PostModel(
        content=post_data.content,
        media_urls=media_urls_json,
        author_id=current_user_obj.id,
        group_id=post_data.group_id
    )
    
    db.add(db_post)
    db.commit()
    db.refresh(db_post)
    
    # Load relationships
    db_post = db.query(PostModel).options(
        joinedload(PostModel.author)
    ).filter(PostModel.id == db_post.id).first()
    
    # Add counts
    db_post.likes_count = 0
    db_post.comments_count = 0
    db_post.is_liked = False
    
    # Convert media URLs back to list
    if db_post.media_urls:
        db_post.media_urls = json.loads(db_post.media_urls)
    
    return db_post

@router.get("/", response_model=PaginatedResponse)
async def get_posts(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    group_id: Optional[int] = Query(None),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get posts feed"""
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
    
    offset = (page - 1) * per_page
    
    query = db.query(PostModel).options(
        joinedload(PostModel.author)
    )
    
    if group_id:
        query = query.filter(PostModel.group_id == group_id)
    else:
        # Show posts from followed users and own posts
        query = query.filter(
            (PostModel.author_id == current_user_obj.id) |
            (PostModel.author_id.in_(
                db.query(UserModel.id).join(
                    user_followers, UserModel.id == user_followers.c.followed_id
                ).filter(user_followers.c.follower_id == current_user_obj.id)
            ))
        )
    
    posts = query.order_by(desc(PostModel.created_at)).offset(offset).limit(per_page).all()
    
    # Add counts and like status for each post
    for post in posts:
        post.likes_count = db.query(func.count(post_likes.c.user_id)).filter(
            post_likes.c.post_id == post.id
        ).scalar()
        
        post.comments_count = db.query(func.count(CommentModel.id)).filter(
            CommentModel.post_id == post.id
        ).scalar()
        
        post.is_liked = db.query(post_likes).filter(
            and_(post_likes.c.user_id == current_user_obj.id, post_likes.c.post_id == post.id)
        ).first() is not None
        
        # Convert media URLs back to list
        if post.media_urls:
            post.media_urls = json.loads(post.media_urls)
    
    total = query.count()
    
    return PaginatedResponse(
        items=posts,
        total=total,
        page=page,
        per_page=per_page,
        pages=(total + per_page - 1) // per_page
    )

@router.get("/{post_id}", response_model=Post)
async def get_post(
    post_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific post"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    post = db.query(PostModel).options(
        joinedload(PostModel.author)
    ).filter(PostModel.id == post_id).first()
    
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found"
        )
    
    # Add counts and like status
    post.likes_count = db.query(func.count(post_likes.c.user_id)).filter(
        post_likes.c.post_id == post.id
    ).scalar()
    
    post.comments_count = db.query(func.count(CommentModel.id)).filter(
        CommentModel.post_id == post.id
    ).scalar()
    
    if current_user_obj:
        post.is_liked = db.query(post_likes).filter(
            and_(post_likes.c.user_id == current_user_obj.id, post_likes.c.post_id == post.id)
        ).first() is not None
    else:
        post.is_liked = False
    
    # Convert media URLs back to list
    if post.media_urls:
        post.media_urls = json.loads(post.media_urls)
    
    return post

@router.put("/{post_id}", response_model=Post)
async def update_post(
    post_id: int,
    post_update: PostUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a post"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    post = db.query(PostModel).filter(PostModel.id == post_id).first()
    
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found"
        )
    
    if post.author_id != current_user_obj.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this post"
        )
    
    # Update post fields
    update_data = post_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(post, field, value)
    
    db.commit()
    db.refresh(post)
    
    return post

@router.delete("/{post_id}")
async def delete_post(
    post_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a post"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    post = db.query(PostModel).filter(PostModel.id == post_id).first()
    
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found"
        )
    
    if post.author_id != current_user_obj.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this post"
        )
    
    db.delete(post)
    db.commit()
    
    return {"message": "Post deleted successfully"}

@router.post("/{post_id}/like")
async def like_post(
    post_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Like a post"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    post = db.query(PostModel).filter(PostModel.id == post_id).first()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found"
        )
    
    # Check if already liked
    existing_like = db.execute(
        post_likes.select().where(
            and_(post_likes.c.user_id == current_user_obj.id, post_likes.c.post_id == post_id)
        )
    ).first()
    
    if existing_like:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Post already liked"
        )
    
    # Create like
    db.execute(
        post_likes.insert().values(
            user_id=current_user_obj.id,
            post_id=post_id
        )
    )
    db.commit()
    
    return {"message": "Post liked successfully"}

@router.delete("/{post_id}/like")
async def unlike_post(
    post_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Unlike a post"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    # Remove like
    result = db.execute(
        post_likes.delete().where(
            and_(post_likes.c.user_id == current_user_obj.id, post_likes.c.post_id == post_id)
        )
    )
    
    if result.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Post not liked"
        )
    
    db.commit()
    return {"message": "Post unliked successfully"}

@router.get("/{post_id}/comments", response_model=List[Comment])
async def get_post_comments(
    post_id: int,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get comments for a post"""
    offset = (page - 1) * per_page
    
    comments = db.query(CommentModel).options(
        joinedload(CommentModel.author)
    ).filter(
        CommentModel.post_id == post_id,
        CommentModel.parent_id.is_(None)  # Only top-level comments
    ).order_by(
        desc(CommentModel.created_at)
    ).offset(offset).limit(per_page).all()
    
    # Load replies for each comment
    for comment in comments:
        comment.replies = db.query(CommentModel).options(
            joinedload(CommentModel.author)
        ).filter(
            CommentModel.parent_id == comment.id
        ).order_by(CommentModel.created_at).all()
    
    return comments

@router.post("/{post_id}/comments", response_model=Comment)
async def create_comment(
    post_id: int,
    comment_data: CommentCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a comment on a post"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    # Verify post exists
    post = db.query(PostModel).filter(PostModel.id == post_id).first()
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found"
        )
    
    db_comment = CommentModel(
        content=comment_data.content,
        author_id=current_user_obj.id,
        post_id=post_id,
        parent_id=comment_data.parent_id
    )
    
    db.add(db_comment)
    db.commit()
    db.refresh(db_comment)
    
    # Load author relationship
    db_comment = db.query(CommentModel).options(
        joinedload(CommentModel.author)
    ).filter(CommentModel.id == db_comment.id).first()
    
    return db_comment
