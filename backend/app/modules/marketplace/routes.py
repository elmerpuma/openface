from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, desc
from typing import List, Optional
import json

from ...core.security import get_current_user
from ...models import Product as ProductModel, User as UserModel, Group as GroupModel
from ...schemas import Product, ProductCreate, ProductUpdate, PaginatedResponse
from ...database import get_db

router = APIRouter(prefix="/marketplace", tags=["marketplace"])

@router.post("/", response_model=Product)
async def create_product(
    product_data: ProductCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new product listing"""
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
    
    # Convert images list to JSON string if provided
    images_json = None
    if product_data.images:
        images_json = json.dumps(product_data.images)
    
    db_product = ProductModel(
        name=product_data.name,
        description=product_data.description,
        price=product_data.price,
        currency=product_data.currency,
        category=product_data.category,
        images=images_json,
        seller_id=current_user_obj.id,
        group_id=product_data.group_id
    )
    
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    
    # Load relationships
    db_product = db.query(ProductModel).options(
        joinedload(ProductModel.seller)
    ).filter(ProductModel.id == db_product.id).first()
    
    # Convert images back to list
    if db_product.images:
        db_product.images = json.loads(db_product.images)
    
    return db_product

@router.get("/", response_model=PaginatedResponse)
async def get_products(
    category: Optional[str] = Query(None),
    group_id: Optional[int] = Query(None),
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get products from marketplace"""
    offset = (page - 1) * per_page
    
    query = db.query(ProductModel).options(
        joinedload(ProductModel.seller)
    ).filter(ProductModel.is_available == True)
    
    if category:
        query = query.filter(ProductModel.category == category)
    
    if group_id:
        query = query.filter(ProductModel.group_id == group_id)
    
    if min_price is not None:
        query = query.filter(ProductModel.price >= min_price)
    
    if max_price is not None:
        query = query.filter(ProductModel.price <= max_price)
    
    if search:
        query = query.filter(
            (ProductModel.name.ilike(f"%{search}%")) |
            (ProductModel.description.ilike(f"%{search}%"))
        )
    
    products = query.order_by(desc(ProductModel.created_at)).offset(offset).limit(per_page).all()
    
    # Convert images back to list for each product
    for product in products:
        if product.images:
            product.images = json.loads(product.images)
    
    total = query.count()
    
    return PaginatedResponse(
        items=products,
        total=total,
        page=page,
        per_page=per_page,
        pages=(total + per_page - 1) // per_page
    )

@router.get("/{product_id}", response_model=Product)
async def get_product(
    product_id: int,
    db: Session = Depends(get_db)
):
    """Get a specific product"""
    product = db.query(ProductModel).options(
        joinedload(ProductModel.seller)
    ).filter(ProductModel.id == product_id).first()
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found"
        )
    
    # Convert images back to list
    if product.images:
        product.images = json.loads(product.images)
    
    return product

@router.put("/{product_id}", response_model=Product)
async def update_product(
    product_id: int,
    product_update: ProductUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a product"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    product = db.query(ProductModel).filter(ProductModel.id == product_id).first()
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found"
        )
    
    if product.seller_id != current_user_obj.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this product"
        )
    
    # Update product fields
    update_data = product_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        if field == 'images' and value is not None:
            setattr(product, field, json.dumps(value))
        else:
            setattr(product, field, value)
    
    db.commit()
    db.refresh(product)
    
    # Load relationships for response
    product = db.query(ProductModel).options(
        joinedload(ProductModel.seller)
    ).filter(ProductModel.id == product_id).first()
    
    # Convert images back to list
    if product.images:
        product.images = json.loads(product.images)
    
    return product

@router.delete("/{product_id}")
async def delete_product(
    product_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a product"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    product = db.query(ProductModel).filter(ProductModel.id == product_id).first()
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found"
        )
    
    if product.seller_id != current_user_obj.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this product"
        )
    
    db.delete(product)
    db.commit()
    
    return {"message": "Product deleted successfully"}

@router.get("/categories/", response_model=List[str])
async def get_categories(db: Session = Depends(get_db)):
    """Get all product categories"""
    categories = db.query(ProductModel.category).filter(
        ProductModel.category.isnot(None),
        ProductModel.is_available == True
    ).distinct().all()
    
    return [cat[0] for cat in categories if cat[0]]

@router.get("/my-products/", response_model=List[Product])
async def get_my_products(
    current_user: dict = Depends(get_current_user),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get current user's products"""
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
    
    products = db.query(ProductModel).options(
        joinedload(ProductModel.seller)
    ).filter(
        ProductModel.seller_id == current_user_obj.id
    ).order_by(
        desc(ProductModel.created_at)
    ).offset(offset).limit(per_page).all()
    
    # Convert images back to list for each product
    for product in products:
        if product.images:
            product.images = json.loads(product.images)
    
    return products

@router.patch("/{product_id}/toggle-availability")
async def toggle_product_availability(
    product_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Toggle product availability"""
    current_user_id = current_user.get("sub") or current_user.get("uid")
    current_user_obj = db.query(UserModel).filter(
        (UserModel.firebase_uid == current_user_id) | 
        (UserModel.id == int(current_user_id) if current_user_id.isdigit() else -1)
    ).first()
    
    product = db.query(ProductModel).filter(ProductModel.id == product_id).first()
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found"
        )
    
    if product.seller_id != current_user_obj.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this product"
        )
    
    product.is_available = not product.is_available
    db.commit()
    
    status_text = "available" if product.is_available else "unavailable"
    return {"message": f"Product marked as {status_text}"}

@router.get("/seller/{seller_id}/products", response_model=List[Product])
async def get_seller_products(
    seller_id: int,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get products from a specific seller"""
    # Verify seller exists
    seller = db.query(UserModel).filter(UserModel.id == seller_id).first()
    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller not found"
        )
    
    offset = (page - 1) * per_page
    
    products = db.query(ProductModel).options(
        joinedload(ProductModel.seller)
    ).filter(
        ProductModel.seller_id == seller_id,
        ProductModel.is_available == True
    ).order_by(
        desc(ProductModel.created_at)
    ).offset(offset).limit(per_page).all()
    
    # Convert images back to list for each product
    for product in products:
        if product.images:
            product.images = json.loads(product.images)
    
    return products
