from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, desc
from typing import List

from ...core.security import get_current_user
from ...models import Group as GroupModel, User as UserModel, Post as PostModel, user_groups
from ...schemas import Group, GroupCreate, GroupUpdate, PaginatedResponse
from ...database import get_db

router = APIRouter(prefix="/groups", tags=["groups"])

@router.post("/", response_model=Group)
async def create_group(
    group_data: GroupCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new group"""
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
    
    db_group = GroupModel(
        name=group_data.name,
        description=group_data.description,
        is_private=group_data.is_private,
        creator_id=current_user_obj.id
    )
    
    db.add(db_group)
    db.commit()
    db.refresh(db_group)
    
    # Add creator as first member
    db.execute(
        user_groups.insert().values(
            user_id=current_user_obj.id,
            group_id=db_group.id
        )
    )
    db.commit()
    
    # Add counts
    db_group.members_count = 1
    db_group.posts_count = 0
    
    return db_group

@router.get("/", response_model=List[Group])
async def get_groups(
    search: str = Query(None),
    is_private: bool = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get groups"""
    offset = (page - 1) * per_page
    
    query = db.query(GroupModel)
    
    if search:
        query = query.filter(
            (GroupModel.name.ilike(f"%{search}%")) |
            (GroupModel.description.ilike(f"%{search}%"))
        )
    
    if is_private is not None:
        query = query.filter(GroupModel.is_private == is_private)
    else:
        # By default, only show public groups unless specifically requested
        query = query.filter(GroupModel.is_private == False)
    
    groups = query.order_by(desc(GroupModel.created_at)).offset(offset).limit(per_page).all()
    
    # Add counts for each group
    for group in groups:
        group.members_count = db.query(func.count(user_groups.c.user_id)).filter(
            user_groups.c.group_id == group.id
        ).scalar()
        
        group.posts_count = db.query(func.count(PostModel.id)).filter(
            PostModel.group_id == group.id
        ).scalar()
    
    return groups

@router.get("/{group_id}", response_model=Group)
async def get_group(
    group_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific group"""
    group = db.query(GroupModel).filter(GroupModel.id == group_id).first()
    
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group not found"
        )
    
    # Check if user has access to private group
    if group.is_private:
        current_user_id = current_user.get("sub") or current_user.get("uid")
        current_user_obj = db.query(UserModel).filter(
            (UserModel.firebase_uid == current_user_id) | 
            (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
        ).first()
        
        if not current_user_obj:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required"
            )
        
        # Check if user is member
        is_member = db.execute(
            user_groups.select().where(
                (user_groups.c.user_id == current_user_obj.id) &
                (user_groups.c.group_id == group_id)
            )
        ).first()
        
        if not is_member and group.creator_id != current_user_obj.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to private group"
            )
    
    # Add counts
    group.members_count = db.query(func.count(user_groups.c.user_id)).filter(
        user_groups.c.group_id == group.id
    ).scalar()
    
    group.posts_count = db.query(func.count(PostModel.id)).filter(
        PostModel.group_id == group.id
    ).scalar()
    
    return group

@router.put("/{group_id}", response_model=Group)
async def update_group(
    group_id: int,
    group_update: GroupUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a group"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    group = db.query(GroupModel).filter(GroupModel.id == group_id).first()
    
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group not found"
        )
    
    if group.creator_id != current_user_obj.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this group"
        )
    
    # Update group fields
    update_data = group_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(group, field, value)
    
    db.commit()
    db.refresh(group)
    
    return group

@router.delete("/{group_id}")
async def delete_group(
    group_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a group"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    group = db.query(GroupModel).filter(GroupModel.id == group_id).first()
    
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group not found"
        )
    
    if group.creator_id != current_user_obj.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this group"
        )
    
    db.delete(group)
    db.commit()
    
    return {"message": "Group deleted successfully"}

@router.post("/{group_id}/join")
async def join_group(
    group_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Join a group"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    group = db.query(GroupModel).filter(GroupModel.id == group_id).first()
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group not found"
        )
    
    if group.is_private:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot join private group without invitation"
        )
    
    # Check if already a member
    existing_membership = db.execute(
        user_groups.select().where(
            (user_groups.c.user_id == current_user_obj.id) &
            (user_groups.c.group_id == group_id)
        )
    ).first()
    
    if existing_membership:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already a member of this group"
        )
    
    # Add membership
    db.execute(
        user_groups.insert().values(
            user_id=current_user_obj.id,
            group_id=group_id
        )
    )
    db.commit()
    
    return {"message": "Joined group successfully"}

@router.delete("/{group_id}/leave")
async def leave_group(
    group_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Leave a group"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    group = db.query(GroupModel).filter(GroupModel.id == group_id).first()
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group not found"
        )
    
    if group.creator_id == current_user_obj.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Group creator cannot leave the group. Delete the group instead."
        )
    
    # Remove membership
    result = db.execute(
        user_groups.delete().where(
            (user_groups.c.user_id == current_user_obj.id) &
            (user_groups.c.group_id == group_id)
        )
    )
    
    if result.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Not a member of this group"
        )
    
    db.commit()
    return {"message": "Left group successfully"}

@router.get("/{group_id}/members", response_model=List[UserModel])
async def get_group_members(
    group_id: int,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get group members"""
    group = db.query(GroupModel).filter(GroupModel.id == group_id).first()
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group not found"
        )
    
    # Check access for private groups
    if group.is_private:
        current_user_id = current_user.get("sub") or current_user.get("uid")
        current_user_obj = db.query(UserModel).filter(
            (UserModel.firebase_uid == current_user_id) | 
            (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
        ).first()
        
        if not current_user_obj:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required"
            )
        
        # Check if user is member
        is_member = db.execute(
            user_groups.select().where(
                (user_groups.c.user_id == current_user_obj.id) &
                (user_groups.c.group_id == group_id)
            )
        ).first()
        
        if not is_member and group.creator_id != current_user_obj.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to private group"
            )
    
    offset = (page - 1) * per_page
    
    members = db.query(UserModel).join(
        user_groups, UserModel.id == user_groups.c.user_id
    ).filter(
        user_groups.c.group_id == group_id
    ).offset(offset).limit(per_page).all()
    
    return members

@router.get("/my-groups", response_model=List[Group])
async def get_my_groups(
    current_user: dict = Depends(get_current_user),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get current user's groups"""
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
    
    groups = db.query(GroupModel).join(
        user_groups, GroupModel.id == user_groups.c.group_id
    ).filter(
        user_groups.c.user_id == current_user_obj.id
    ).order_by(desc(GroupModel.created_at)).offset(offset).limit(per_page).all()
    
    # Add counts for each group
    for group in groups:
        group.members_count = db.query(func.count(user_groups.c.user_id)).filter(
            user_groups.c.group_id == group.id
        ).scalar()
        
        group.posts_count = db.query(func.count(PostModel.id)).filter(
            PostModel.group_id == group.id
        ).scalar()
    
    return groups

@router.post("/{group_id}/invite/{user_id}")
async def invite_user_to_group(
    group_id: int,
    user_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Invite a user to a private group"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    group = db.query(GroupModel).filter(GroupModel.id == group_id).first()
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group not found"
        )
    
    # Only group creator can invite users to private groups
    if group.creator_id != current_user_obj.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only group creator can invite users"
        )
    
    # Check if user exists
    invited_user = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not invited_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Check if user is already a member
    existing_membership = db.execute(
        user_groups.select().where(
            (user_groups.c.user_id == user_id) &
            (user_groups.c.group_id == group_id)
        )
    ).first()
    
    if existing_membership:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is already a member of this group"
        )
    
    # Add user to group
    db.execute(
        user_groups.insert().values(
            user_id=user_id,
            group_id=group_id
        )
    )
    db.commit()
    
    return {"message": f"User {invited_user.username} invited to group successfully"}
