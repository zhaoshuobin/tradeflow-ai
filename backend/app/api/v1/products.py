import uuid

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Query, Response, UploadFile, status

from app.core.demo_guard import ensure_demo_sku_deletable
from app.core.deps import CurrentUser, DbSession
from app.schemas.product import (
    ProductCreate,
    ProductImportResult,
    ProductListResponse,
    ProductRead,
    ProductUpdate,
)
from app.services import product_service
from app.services.product_service import ProductConflictError, ProductNotFoundError

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=ProductListResponse)
async def list_products(
    current_user: CurrentUser,
    db: DbSession,
    q: str | None = Query(default=None, description="Search by SKU, name or HS code"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> ProductListResponse:
    items, total = await product_service.list_products(
        db=db,
        owner_id=current_user,
        q=q,
        skip=skip,
        limit=limit,
    )
    return ProductListResponse(
        items=[ProductRead.from_orm_model(item) for item in items],
        total=total,
    )


@router.get("/{product_id}", response_model=ProductRead)
async def get_product(
    product_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> ProductRead:
    try:
        product = await product_service.get_product(db, current_user, product_id)
    except ProductNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ProductRead.from_orm_model(product)


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreate,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    db: DbSession,
) -> ProductRead:
    try:
        product = await product_service.create_product(db, current_user, payload)
    except ProductConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    background_tasks.add_task(product_service.refresh_product_embeddings, [product.id])
    return ProductRead.from_orm_model(product)


@router.put("/{product_id}", response_model=ProductRead)
async def update_product(
    product_id: uuid.UUID,
    payload: ProductUpdate,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    db: DbSession,
) -> ProductRead:
    try:
        product = await product_service.update_product(
            db, current_user, product_id, payload
        )
    except ProductNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProductConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    background_tasks.add_task(product_service.refresh_product_embeddings, [product.id])
    return ProductRead.from_orm_model(product)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> Response:
    try:
        product = await product_service.get_product(db, current_user, product_id)
        ensure_demo_sku_deletable(current_user, product.sku)
        await product_service.delete_product(db, current_user, product_id)
    except ProductNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/import", response_model=ProductImportResult)
async def import_products_csv(
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    db: DbSession,
    file: UploadFile = File(...),
) -> ProductImportResult:
    content = await file.read()
    try:
        result, affected_ids = await product_service.import_products_from_csv(
            db=db,
            owner_id=current_user,
            csv_bytes=content,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if affected_ids:
        background_tasks.add_task(product_service.refresh_product_embeddings, affected_ids)
    return result
