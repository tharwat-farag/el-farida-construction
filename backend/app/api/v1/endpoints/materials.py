import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CompanyAuthContext, require_active_permission
from app.db.session import get_db
from app.schemas.materials import (
    InventoryBalanceResponse,
    InventorySummaryResponse,
    MaterialAlternativeCreateRequest,
    MaterialAlternativeResponse,
    MaterialCategoryCreateRequest,
    MaterialCategoryResponse,
    MaterialCreateRequest,
    MaterialListResponse,
    MaterialResponse,
    MaterialUpdateRequest,
    SelectBOQSupplierPriceRequest,
    StockAdjustmentRequest,
    StockIssueRequest,
    StockMovementResponse,
    StockReceiptRequest,
    StockReversalRequest,
    StockTransferRequest,
    SupplierContactCreateRequest,
    SupplierContactResponse,
    SupplierCreateRequest,
    SupplierEvaluationCreateRequest,
    SupplierEvaluationResponse,
    SupplierListResponse,
    SupplierMaterialLinkRequest,
    SupplierMaterialResponse,
    SupplierPriceCreateRequest,
    SupplierPriceResponse,
    SupplierResponse,
    SupplierUpdateRequest,
    UnitOfMeasureCreateRequest,
    UnitOfMeasureResponse,
    WarehouseCreateRequest,
    WarehouseResponse,
    WarehouseUpdateRequest,
)
from app.services import materials as svc

router = APIRouter(tags=["Materials, Suppliers & Inventory"])


# --- Units & Categories ---
@router.get("/units-of-measure", response_model=list[UnitOfMeasureResponse])
def list_uoms(
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.read")),
    db: Session = Depends(get_db),
) -> list[UnitOfMeasureResponse]:
    return svc.list_uoms(db, ctx.company.id)


@router.post("/units-of-measure", response_model=UnitOfMeasureResponse, status_code=status.HTTP_201_CREATED)
def create_uom(
    payload: UnitOfMeasureCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.create")),
    db: Session = Depends(get_db),
) -> UnitOfMeasureResponse:
    return svc.create_uom(db, ctx.company.id, payload)


@router.get("/material-categories", response_model=list[MaterialCategoryResponse])
def list_categories(
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.read")),
    db: Session = Depends(get_db),
) -> list[MaterialCategoryResponse]:
    return svc.list_categories(db, ctx.company.id)


@router.post("/material-categories", response_model=MaterialCategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: MaterialCategoryCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.create")),
    db: Session = Depends(get_db),
) -> MaterialCategoryResponse:
    return svc.create_category(db, ctx.company.id, payload)


# --- Materials ---
@router.get("/materials", response_model=MaterialListResponse)
def list_materials(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    include_archived: bool = Query(default=False),
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.read")),
    db: Session = Depends(get_db),
) -> MaterialListResponse:
    return svc.list_materials(
        db,
        ctx.company.id,
        page=page,
        page_size=page_size,
        search=search,
        category_id=category_id,
        include_archived=include_archived,
    )


@router.post("/materials", response_model=MaterialResponse, status_code=status.HTTP_201_CREATED)
def create_material(
    payload: MaterialCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.create")),
    db: Session = Depends(get_db),
) -> MaterialResponse:
    return svc.create_material(
        db, company_id=ctx.company.id, actor_user_id=ctx.user.id, payload=payload
    )


@router.get("/materials/{material_id}", response_model=MaterialResponse)
def get_material(
    material_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.read")),
    db: Session = Depends(get_db),
) -> MaterialResponse:
    m = svc._get_material_or_404(db, ctx.company.id, material_id)
    return svc._mat_to_response(db, m)


@router.patch("/materials/{material_id}", response_model=MaterialResponse)
def update_material(
    material_id: uuid.UUID,
    payload: MaterialUpdateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.update")),
    db: Session = Depends(get_db),
) -> MaterialResponse:
    return svc.update_material(
        db,
        company_id=ctx.company.id,
        material_id=material_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


@router.post("/materials/{material_id}/archive", response_model=MaterialResponse)
def archive_material(
    material_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.archive")),
    db: Session = Depends(get_db),
) -> MaterialResponse:
    return svc.archive_material(
        db, company_id=ctx.company.id, material_id=material_id, actor_user_id=ctx.user.id
    )


@router.post("/materials/{material_id}/restore", response_model=MaterialResponse)
def restore_material(
    material_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.restore")),
    db: Session = Depends(get_db),
) -> MaterialResponse:
    return svc.restore_material(
        db, company_id=ctx.company.id, material_id=material_id, actor_user_id=ctx.user.id
    )


@router.get("/materials/{material_id}/alternatives", response_model=list[MaterialAlternativeResponse])
def list_material_alternatives(
    material_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.read")),
    db: Session = Depends(get_db),
) -> list[MaterialAlternativeResponse]:
    return svc.list_material_alternatives(db, company_id=ctx.company.id, material_id=material_id)


@router.post(
    "/materials/{material_id}/alternatives",
    response_model=MaterialAlternativeResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_material_alternative(
    material_id: uuid.UUID,
    payload: MaterialAlternativeCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("materials.update")),
    db: Session = Depends(get_db),
) -> MaterialAlternativeResponse:
    return svc.add_material_alternative(
        db, company_id=ctx.company.id, material_id=material_id, payload=payload
    )


# --- Suppliers ---
@router.get("/suppliers", response_model=SupplierListResponse)
def list_suppliers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    ctx: CompanyAuthContext = Depends(require_active_permission("suppliers.read")),
    db: Session = Depends(get_db),
) -> SupplierListResponse:
    return svc.list_suppliers(
        db, ctx.company.id, page=page, page_size=page_size, search=search, include_archived=include_archived
    )


@router.post("/suppliers", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("suppliers.create")),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    return svc.create_supplier(
        db, company_id=ctx.company.id, actor_user_id=ctx.user.id, payload=payload
    )


@router.get("/suppliers/{supplier_id}", response_model=SupplierResponse)
def get_supplier(
    supplier_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("suppliers.read")),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    s = svc._get_supplier_or_404(db, ctx.company.id, supplier_id)
    return svc._sup_to_response(db, s)


@router.patch("/suppliers/{supplier_id}", response_model=SupplierResponse)
def update_supplier(
    supplier_id: uuid.UUID,
    payload: SupplierUpdateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("suppliers.update")),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    return svc.update_supplier(
        db,
        company_id=ctx.company.id,
        supplier_id=supplier_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


@router.post("/suppliers/{supplier_id}/archive", response_model=SupplierResponse)
def archive_supplier(
    supplier_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("suppliers.archive")),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    return svc.archive_supplier(
        db, company_id=ctx.company.id, supplier_id=supplier_id, actor_user_id=ctx.user.id
    )


@router.post("/suppliers/{supplier_id}/restore", response_model=SupplierResponse)
def restore_supplier(
    supplier_id: uuid.UUID,
    ctx: CompanyAuthContext = Depends(require_active_permission("suppliers.restore")),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    return svc.restore_supplier(
        db, company_id=ctx.company.id, supplier_id=supplier_id, actor_user_id=ctx.user.id
    )


@router.post(
    "/suppliers/{supplier_id}/contacts",
    response_model=SupplierContactResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_supplier_contact(
    supplier_id: uuid.UUID,
    payload: SupplierContactCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("suppliers.update")),
    db: Session = Depends(get_db),
) -> SupplierContactResponse:
    return svc.add_supplier_contact(
        db, company_id=ctx.company.id, supplier_id=supplier_id, payload=payload
    )


@router.post(
    "/suppliers/{supplier_id}/evaluations",
    response_model=SupplierEvaluationResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_supplier_evaluation(
    supplier_id: uuid.UUID,
    payload: SupplierEvaluationCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("suppliers.update")),
    db: Session = Depends(get_db),
) -> SupplierEvaluationResponse:
    return svc.add_supplier_evaluation(
        db,
        company_id=ctx.company.id,
        supplier_id=supplier_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


@router.post(
    "/suppliers/{supplier_id}/materials",
    response_model=SupplierMaterialResponse,
    status_code=status.HTTP_201_CREATED,
)
def link_supplier_material(
    supplier_id: uuid.UUID,
    payload: SupplierMaterialLinkRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("suppliers.update")),
    db: Session = Depends(get_db),
) -> SupplierMaterialResponse:
    return svc.link_supplier_material(
        db, company_id=ctx.company.id, supplier_id=supplier_id, payload=payload
    )


# --- Supplier Prices ---
@router.get("/supplier-prices", response_model=list[SupplierPriceResponse])
def list_supplier_prices(
    material_id: uuid.UUID | None = Query(default=None),
    supplier_id: uuid.UUID | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("supplier_prices.read")),
    db: Session = Depends(get_db),
) -> list[SupplierPriceResponse]:
    return svc.list_supplier_prices(
        db, ctx.company.id, material_id=material_id, supplier_id=supplier_id
    )


@router.post("/supplier-prices", response_model=SupplierPriceResponse, status_code=status.HTTP_201_CREATED)
def create_supplier_price(
    payload: SupplierPriceCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("supplier_prices.create")),
    db: Session = Depends(get_db),
) -> SupplierPriceResponse:
    return svc.create_supplier_price(
        db, company_id=ctx.company.id, actor_user_id=ctx.user.id, payload=payload
    )


# --- Warehouses ---
@router.get("/warehouses", response_model=list[WarehouseResponse])
def list_warehouses(
    ctx: CompanyAuthContext = Depends(require_active_permission("warehouses.read")),
    db: Session = Depends(get_db),
) -> list[WarehouseResponse]:
    return svc.list_warehouses(db, ctx.company.id)


@router.post("/warehouses", response_model=WarehouseResponse, status_code=status.HTTP_201_CREATED)
def create_warehouse(
    payload: WarehouseCreateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("warehouses.create")),
    db: Session = Depends(get_db),
) -> WarehouseResponse:
    return svc.create_warehouse(
        db, company_id=ctx.company.id, actor_user_id=ctx.user.id, payload=payload
    )


@router.patch("/warehouses/{warehouse_id}", response_model=WarehouseResponse)
def update_warehouse(
    warehouse_id: uuid.UUID,
    payload: WarehouseUpdateRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("warehouses.update")),
    db: Session = Depends(get_db),
) -> WarehouseResponse:
    return svc.update_warehouse(
        db,
        company_id=ctx.company.id,
        warehouse_id=warehouse_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


# --- Inventory & Stock Movements ---
@router.get("/inventory/summary", response_model=InventorySummaryResponse)
def get_inventory_summary(
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.read")),
    db: Session = Depends(get_db),
) -> InventorySummaryResponse:
    return svc.get_inventory_summary(db, ctx.company.id)


@router.get("/inventory/balances", response_model=list[InventoryBalanceResponse])
def list_balances(
    warehouse_id: uuid.UUID | None = Query(default=None),
    material_id: uuid.UUID | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.read")),
    db: Session = Depends(get_db),
) -> list[InventoryBalanceResponse]:
    return svc.list_balances(
        db, ctx.company.id, warehouse_id=warehouse_id, material_id=material_id
    )


@router.get("/inventory/movements", response_model=list[StockMovementResponse])
def list_movements(
    warehouse_id: uuid.UUID | None = Query(default=None),
    material_id: uuid.UUID | None = Query(default=None),
    project_id: uuid.UUID | None = Query(default=None),
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.read")),
    db: Session = Depends(get_db),
) -> list[StockMovementResponse]:
    return svc.list_movements(
        db,
        ctx.company.id,
        warehouse_id=warehouse_id,
        material_id=material_id,
        project_id=project_id,
    )


@router.post("/inventory/receipts", response_model=StockMovementResponse, status_code=status.HTTP_201_CREATED)
def receive_stock(
    payload: StockReceiptRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.receive")),
    db: Session = Depends(get_db),
) -> StockMovementResponse:
    return svc.receive_stock(
        db, company_id=ctx.company.id, actor_user_id=ctx.user.id, payload=payload
    )


@router.post("/inventory/issues", response_model=StockMovementResponse, status_code=status.HTTP_201_CREATED)
def issue_stock(
    payload: StockIssueRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.issue")),
    db: Session = Depends(get_db),
) -> StockMovementResponse:
    return svc.issue_stock(
        db, company_id=ctx.company.id, actor_user_id=ctx.user.id, payload=payload
    )


@router.post("/inventory/transfers", response_model=list[StockMovementResponse], status_code=status.HTTP_201_CREATED)
def transfer_stock(
    payload: StockTransferRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.transfer")),
    db: Session = Depends(get_db),
) -> list[StockMovementResponse]:
    return svc.transfer_stock(
        db, company_id=ctx.company.id, actor_user_id=ctx.user.id, payload=payload
    )


@router.post("/inventory/adjustments", response_model=StockMovementResponse, status_code=status.HTTP_201_CREATED)
def adjust_stock(
    payload: StockAdjustmentRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.adjust")),
    db: Session = Depends(get_db),
) -> StockMovementResponse:
    return svc.adjust_stock(
        db, company_id=ctx.company.id, actor_user_id=ctx.user.id, payload=payload
    )


@router.post("/inventory/movements/{movement_id}/reverse", response_model=StockMovementResponse, status_code=status.HTTP_201_CREATED)
def reverse_movement(
    movement_id: uuid.UUID,
    payload: StockReversalRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("inventory.reverse")),
    db: Session = Depends(get_db),
) -> StockMovementResponse:
    return svc.reverse_movement(
        db,
        company_id=ctx.company.id,
        movement_id=movement_id,
        actor_user_id=ctx.user.id,
        payload=payload,
    )


# --- BOQ Material Integration ---
@router.post("/boq-components/{component_id}/select-supplier-price")
def select_boq_supplier_price(
    component_id: uuid.UUID,
    payload: SelectBOQSupplierPriceRequest,
    ctx: CompanyAuthContext = Depends(require_active_permission("boq.materials.select")),
    db: Session = Depends(get_db),
) -> dict:
    return svc.apply_supplier_price_to_boq_component(
        db,
        company_id=ctx.company.id,
        component_id=component_id,
        supplier_price_id=payload.supplier_price_id,
    )
