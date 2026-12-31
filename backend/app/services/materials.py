import uuid
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from math import ceil

from fastapi import HTTPException, status
from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.company import Company, CompanySettings
from app.models.estimation import BOQItem, BOQRevision, EstimationCostComponent
from app.models.finance import Currency
from app.models.materials import (
    InventoryBalance,
    Material,
    MaterialAlternative,
    MaterialCategory,
    MaterialPriceHistory,
    MaterialSupplier,
    StockMovement,
    SupplierContact,
    SupplierEvaluation,
    SupplierMaterial,
    UnitOfMeasure,
    Warehouse,
)
from app.models.projects import Project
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
from app.services.audit import record_audit_log
from app.services.estimation import recalculate_revision

MONEY_Q = Decimal("0.0001")
QTY_Q = Decimal("0.0001")
ZERO = Decimal("0.0000")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _q(val: Decimal, quantum: Decimal = MONEY_Q) -> Decimal:
    return val.quantize(quantum, rounding=ROUND_HALF_UP)


def _lock_company(db: Session, company_id: uuid.UUID) -> None:
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(select(Company.id).where(Company.id == company_id).with_for_update())


def _next_code(db: Session, model, company_id: uuid.UUID, col_name: str, prefix: str) -> str:
    _lock_company(db, company_id)
    col = getattr(model, col_name)
    values = db.scalars(select(col).where(model.company_id == company_id)).all()
    max_seq = 0
    for val in values:
        if val and val.startswith(f"{prefix}-"):
            tail = val.split("-", 1)[1]
            if tail.isdigit():
                max_seq = max(max_seq, int(tail))
    return f"{prefix}-{max_seq + 1:06d}"


def _ensure_currency(db: Session, code: str) -> str:
    c = db.get(Currency, code.upper())
    if not c:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported currency code '{code}'.",
        )
    return c.code


# --- Units & Categories ---
def list_uoms(db: Session, company_id: uuid.UUID) -> list[UnitOfMeasureResponse]:
    rows = db.scalars(
        select(UnitOfMeasure)
        .where(UnitOfMeasure.company_id == company_id)
        .order_by(UnitOfMeasure.code)
    ).all()
    return [UnitOfMeasureResponse(id=r.id, code=r.code, name_en=r.name_en, name_ar=r.name_ar) for r in rows]


def create_uom(db: Session, company_id: uuid.UUID, payload: UnitOfMeasureCreateRequest) -> UnitOfMeasureResponse:
    dup = db.scalar(
        select(UnitOfMeasure).where(
            UnitOfMeasure.company_id == company_id,
            UnitOfMeasure.code == payload.code.strip(),
        )
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Unit '{payload.code}' already exists.")
    uom = UnitOfMeasure(
        company_id=company_id,
        code=payload.code.strip(),
        name_en=payload.name_en.strip(),
        name_ar=payload.name_ar,
    )
    db.add(uom)
    db.commit()
    db.refresh(uom)
    return UnitOfMeasureResponse(id=uom.id, code=uom.code, name_en=uom.name_en, name_ar=uom.name_ar)


def list_categories(db: Session, company_id: uuid.UUID) -> list[MaterialCategoryResponse]:
    rows = db.scalars(
        select(MaterialCategory)
        .where(MaterialCategory.company_id == company_id)
        .order_by(MaterialCategory.code)
    ).all()
    return [
        MaterialCategoryResponse(
            id=r.id, code=r.code, name_en=r.name_en, name_ar=r.name_ar, parent_id=r.parent_id
        )
        for r in rows
    ]


def create_category(
    db: Session, company_id: uuid.UUID, payload: MaterialCategoryCreateRequest
) -> MaterialCategoryResponse:
    dup = db.scalar(
        select(MaterialCategory).where(
            MaterialCategory.company_id == company_id,
            MaterialCategory.code == payload.code.strip(),
        )
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Category '{payload.code}' already exists.")
    cat = MaterialCategory(
        company_id=company_id,
        code=payload.code.strip(),
        name_en=payload.name_en.strip(),
        name_ar=payload.name_ar,
        parent_id=payload.parent_id,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return MaterialCategoryResponse(
        id=cat.id, code=cat.code, name_en=cat.name_en, name_ar=cat.name_ar, parent_id=cat.parent_id
    )


# --- Materials ---
def _mat_to_response(db: Session, m: Material) -> MaterialResponse:
    uom = db.get(UnitOfMeasure, m.unit_id)
    return MaterialResponse(
        id=m.id,
        company_id=m.company_id,
        code=m.code,
        name_en=m.name_en,
        name_ar=m.name_ar,
        description=m.description,
        specifications=m.specifications,
        category_id=m.category_id,
        subcategory=m.subcategory,
        unit_id=m.unit_id,
        unit_code=uom.code if uom else None,
        brand=m.brand,
        model_ref=m.model_ref,
        sku=m.sku,
        barcode=m.barcode,
        default_wastage_percent=m.default_wastage_percent,
        low_stock_threshold=m.low_stock_threshold,
        is_active=m.is_active,
        deleted_at=m.deleted_at,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def _get_material_or_404(db: Session, company_id: uuid.UUID, material_id: uuid.UUID) -> Material:
    m = db.scalar(
        select(Material).where(Material.id == material_id, Material.company_id == company_id)
    )
    if not m:
        raise HTTPException(status_code=404, detail="Material not found.")
    return m


def list_materials(
    db: Session,
    company_id: uuid.UUID,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    category_id: uuid.UUID | None = None,
    include_archived: bool = False,
) -> MaterialListResponse:
    stmt = select(Material).where(Material.company_id == company_id)
    if not include_archived:
        stmt = stmt.where(Material.deleted_at.is_(None))
    if category_id:
        stmt = stmt.where(Material.category_id == category_id)
    if search and search.strip():
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Material.code.ilike(like),
                Material.name_en.ilike(like),
                Material.name_ar.ilike(like),
                Material.brand.ilike(like),
                Material.sku.ilike(like),
            )
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(desc(Material.created_at)).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return MaterialListResponse(
        items=[_mat_to_response(db, m) for m in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total > 0 else 0,
    )


def create_material(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: MaterialCreateRequest,
) -> MaterialResponse:
    uom = db.scalar(
        select(UnitOfMeasure).where(
            UnitOfMeasure.id == payload.unit_id,
            UnitOfMeasure.company_id == company_id,
        )
    )
    if not uom:
        raise HTTPException(status_code=400, detail="Invalid unit_id for this company.")

    code = payload.code.strip() if payload.code else _next_code(db, Material, company_id, "code", "MAT")
    dup = db.scalar(
        select(Material).where(Material.company_id == company_id, Material.code == code)
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Material code '{code}' already exists.")

    m = Material(
        company_id=company_id,
        code=code,
        name_en=payload.name_en.strip(),
        name_ar=payload.name_ar,
        description=payload.description,
        specifications=payload.specifications,
        category_id=payload.category_id,
        subcategory=payload.subcategory,
        unit_id=uom.id,
        brand=payload.brand,
        model_ref=payload.model_ref,
        sku=payload.sku,
        barcode=payload.barcode,
        default_wastage_percent=payload.default_wastage_percent,
        low_stock_threshold=payload.low_stock_threshold,
        is_active=payload.is_active,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(m)
    db.flush()
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="material.create",
        entity_type="material",
        entity_id=m.id,
        metadata={"code": m.code},
    )
    db.commit()
    db.refresh(m)
    return _mat_to_response(db, m)


def update_material(
    db: Session,
    *,
    company_id: uuid.UUID,
    material_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: MaterialUpdateRequest,
) -> MaterialResponse:
    m = _get_material_or_404(db, company_id, material_id)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(m, k, v)
    m.updated_by = actor_user_id
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="material.update",
        entity_type="material",
        entity_id=m.id,
        metadata={"fields": sorted(updates.keys())},
    )
    db.commit()
    db.refresh(m)
    return _mat_to_response(db, m)


def archive_material(
    db: Session, *, company_id: uuid.UUID, material_id: uuid.UUID, actor_user_id: uuid.UUID
) -> MaterialResponse:
    m = _get_material_or_404(db, company_id, material_id)
    if m.deleted_at is not None:
        raise HTTPException(status_code=409, detail="Material is already archived.")
    has_stock = db.scalar(
        select(func.sum(InventoryBalance.quantity)).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.material_id == material_id,
        )
    )
    if has_stock and has_stock > ZERO:
        raise HTTPException(
            status_code=409,
            detail="Cannot archive material with positive inventory balance.",
        )
    m.deleted_at = _utcnow()
    m.is_active = False
    m.updated_by = actor_user_id
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="material.archive",
        entity_type="material",
        entity_id=m.id,
    )
    db.commit()
    db.refresh(m)
    return _mat_to_response(db, m)


def restore_material(
    db: Session, *, company_id: uuid.UUID, material_id: uuid.UUID, actor_user_id: uuid.UUID
) -> MaterialResponse:
    m = _get_material_or_404(db, company_id, material_id)
    if m.deleted_at is None:
        raise HTTPException(status_code=409, detail="Material is not archived.")
    m.deleted_at = None
    m.is_active = True
    m.updated_by = actor_user_id
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="material.restore",
        entity_type="material",
        entity_id=m.id,
    )
    db.commit()
    db.refresh(m)
    return _mat_to_response(db, m)


def add_material_alternative(
    db: Session,
    *,
    company_id: uuid.UUID,
    material_id: uuid.UUID,
    payload: MaterialAlternativeCreateRequest,
) -> MaterialAlternativeResponse:
    _get_material_or_404(db, company_id, material_id)
    alt = _get_material_or_404(db, company_id, payload.alternative_material_id)
    if material_id == alt.id:
        raise HTTPException(status_code=400, detail="Material cannot be an alternative to itself.")
    link = MaterialAlternative(
        company_id=company_id,
        material_id=material_id,
        alternative_material_id=alt.id,
        relation_type=payload.relation_type,
        notes=payload.notes,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return MaterialAlternativeResponse(
        id=link.id,
        material_id=link.material_id,
        alternative_material_id=link.alternative_material_id,
        alternative_code=alt.code,
        alternative_name_en=alt.name_en,
        relation_type=link.relation_type,
        notes=link.notes,
    )


def list_material_alternatives(
    db: Session, *, company_id: uuid.UUID, material_id: uuid.UUID
) -> list[MaterialAlternativeResponse]:
    _get_material_or_404(db, company_id, material_id)
    rows = db.scalars(
        select(MaterialAlternative).where(
            MaterialAlternative.company_id == company_id,
            MaterialAlternative.material_id == material_id,
        )
    ).all()
    res: list[MaterialAlternativeResponse] = []
    for r in rows:
        alt = db.get(Material, r.alternative_material_id)
        res.append(
            MaterialAlternativeResponse(
                id=r.id,
                material_id=r.material_id,
                alternative_material_id=r.alternative_material_id,
                alternative_code=alt.code if alt else None,
                alternative_name_en=alt.name_en if alt else None,
                relation_type=r.relation_type,
                notes=r.notes,
            )
        )
    return res


# --- Suppliers ---
def _sup_to_response(db: Session, s: MaterialSupplier) -> SupplierResponse:
    avg_rating = db.scalar(
        select(func.avg(SupplierEvaluation.overall_score)).where(
            SupplierEvaluation.supplier_id == s.id
        )
    )
    return SupplierResponse(
        id=s.id,
        company_id=s.company_id,
        code=s.code,
        name=s.name,
        name_ar=s.name_ar,
        category=s.category,
        tax_number=s.tax_number,
        registration_number=s.registration_number,
        phone=s.phone,
        email=s.email,
        address=s.address,
        payment_terms=s.payment_terms,
        notes=s.notes,
        is_active=s.is_active,
        deleted_at=s.deleted_at,
        avg_rating=_q(Decimal(str(avg_rating)), Decimal("0.01")) if avg_rating is not None else None,
        created_at=s.created_at,
        updated_at=s.updated_at,
    )


def _get_supplier_or_404(db: Session, company_id: uuid.UUID, supplier_id: uuid.UUID) -> MaterialSupplier:
    s = db.scalar(
        select(MaterialSupplier).where(
            MaterialSupplier.id == supplier_id,
            MaterialSupplier.company_id == company_id,
        )
    )
    if not s:
        raise HTTPException(status_code=404, detail="Supplier not found.")
    return s


def list_suppliers(
    db: Session,
    company_id: uuid.UUID,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    include_archived: bool = False,
) -> SupplierListResponse:
    stmt = select(MaterialSupplier).where(MaterialSupplier.company_id == company_id)
    if not include_archived:
        stmt = stmt.where(MaterialSupplier.deleted_at.is_(None))
    if search and search.strip():
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                MaterialSupplier.code.ilike(like),
                MaterialSupplier.name.ilike(like),
                MaterialSupplier.name_ar.ilike(like),
                MaterialSupplier.phone.ilike(like),
            )
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(desc(MaterialSupplier.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return SupplierListResponse(
        items=[_sup_to_response(db, s) for s in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total > 0 else 0,
    )


def create_supplier(
    db: Session, *, company_id: uuid.UUID, actor_user_id: uuid.UUID, payload: SupplierCreateRequest
) -> SupplierResponse:
    code = payload.code.strip() if payload.code else _next_code(db, MaterialSupplier, company_id, "code", "SUP")
    dup = db.scalar(
        select(MaterialSupplier).where(
            MaterialSupplier.company_id == company_id, MaterialSupplier.code == code
        )
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Supplier code '{code}' already exists.")
    s = MaterialSupplier(
        company_id=company_id,
        code=code,
        name=payload.name.strip(),
        name_ar=payload.name_ar,
        category=payload.category,
        tax_number=payload.tax_number,
        registration_number=payload.registration_number,
        phone=payload.phone,
        email=str(payload.email) if payload.email else None,
        address=payload.address,
        payment_terms=payload.payment_terms,
        notes=payload.notes,
        is_active=payload.is_active,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(s)
    db.flush()
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="supplier.create",
        entity_type="supplier",
        entity_id=s.id,
        metadata={"code": s.code},
    )
    db.commit()
    db.refresh(s)
    return _sup_to_response(db, s)


def update_supplier(
    db: Session,
    *,
    company_id: uuid.UUID,
    supplier_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: SupplierUpdateRequest,
) -> SupplierResponse:
    s = _get_supplier_or_404(db, company_id, supplier_id)
    updates = payload.model_dump(exclude_unset=True)
    if "email" in updates and updates["email"] is not None:
        updates["email"] = str(updates["email"])
    for k, v in updates.items():
        setattr(s, k, v)
    s.updated_by = actor_user_id
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="supplier.update",
        entity_type="supplier",
        entity_id=s.id,
    )
    db.commit()
    db.refresh(s)
    return _sup_to_response(db, s)


def archive_supplier(
    db: Session, *, company_id: uuid.UUID, supplier_id: uuid.UUID, actor_user_id: uuid.UUID
) -> SupplierResponse:
    s = _get_supplier_or_404(db, company_id, supplier_id)
    if s.deleted_at is not None:
        raise HTTPException(status_code=409, detail="Supplier is already archived.")
    s.deleted_at = _utcnow()
    s.is_active = False
    s.updated_by = actor_user_id
    db.commit()
    db.refresh(s)
    return _sup_to_response(db, s)


def restore_supplier(
    db: Session, *, company_id: uuid.UUID, supplier_id: uuid.UUID, actor_user_id: uuid.UUID
) -> SupplierResponse:
    s = _get_supplier_or_404(db, company_id, supplier_id)
    if s.deleted_at is None:
        raise HTTPException(status_code=409, detail="Supplier is not archived.")
    s.deleted_at = None
    s.is_active = True
    s.updated_by = actor_user_id
    db.commit()
    db.refresh(s)
    return _sup_to_response(db, s)


def add_supplier_contact(
    db: Session, *, company_id: uuid.UUID, supplier_id: uuid.UUID, payload: SupplierContactCreateRequest
) -> SupplierContactResponse:
    _get_supplier_or_404(db, company_id, supplier_id)
    c = SupplierContact(
        company_id=company_id,
        supplier_id=supplier_id,
        name=payload.name.strip(),
        role=payload.role,
        phone=payload.phone,
        email=str(payload.email) if payload.email else None,
        is_primary=payload.is_primary,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return SupplierContactResponse(
        id=c.id, supplier_id=c.supplier_id, name=c.name, role=c.role, phone=c.phone, email=c.email, is_primary=c.is_primary
    )


def add_supplier_evaluation(
    db: Session,
    *,
    company_id: uuid.UUID,
    supplier_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: SupplierEvaluationCreateRequest,
) -> SupplierEvaluationResponse:
    _get_supplier_or_404(db, company_id, supplier_id)
    overall = _q(
        (Decimal(payload.quality_score) + Decimal(payload.delivery_score) + Decimal(payload.price_score))
        / Decimal("3"),
        Decimal("0.01"),
    )
    ev = SupplierEvaluation(
        company_id=company_id,
        supplier_id=supplier_id,
        quality_score=payload.quality_score,
        delivery_score=payload.delivery_score,
        price_score=payload.price_score,
        overall_score=overall,
        comments=payload.comments,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return SupplierEvaluationResponse(
        id=ev.id,
        supplier_id=ev.supplier_id,
        quality_score=ev.quality_score,
        delivery_score=ev.delivery_score,
        price_score=ev.price_score,
        overall_score=ev.overall_score,
        comments=ev.comments,
        created_at=ev.created_at,
    )


def link_supplier_material(
    db: Session, *, company_id: uuid.UUID, supplier_id: uuid.UUID, payload: SupplierMaterialLinkRequest
) -> SupplierMaterialResponse:
    _get_supplier_or_404(db, company_id, supplier_id)
    m = _get_material_or_404(db, company_id, payload.material_id)
    link = SupplierMaterial(
        company_id=company_id,
        supplier_id=supplier_id,
        material_id=m.id,
        supplier_sku=payload.supplier_sku,
        lead_time_days=payload.lead_time_days,
        is_preferred=payload.is_preferred,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return SupplierMaterialResponse(
        id=link.id,
        supplier_id=link.supplier_id,
        material_id=link.material_id,
        material_code=m.code,
        material_name_en=m.name_en,
        supplier_sku=link.supplier_sku,
        lead_time_days=link.lead_time_days,
        is_preferred=link.is_preferred,
    )


# --- Supplier Prices (append-only history) ---
def _price_to_response(db: Session, p: MaterialPriceHistory) -> SupplierPriceResponse:
    m = db.get(Material, p.material_id)
    s = db.get(MaterialSupplier, p.supplier_id) if p.supplier_id else None
    return SupplierPriceResponse(
        id=p.id,
        company_id=p.company_id,
        material_id=p.material_id,
        material_code=m.code if m else None,
        material_name_en=m.name_en if m else None,
        supplier_id=p.supplier_id,
        supplier_name=s.name if s else None,
        currency_code=p.currency_code,
        unit_price=p.unit_price,
        min_order_quantity=p.min_order_quantity,
        source=p.source,
        notes=p.notes,
        effective_from=p.effective_from,
        effective_to=p.effective_to,
        is_active=p.is_active,
        created_at=p.created_at,
    )


def create_supplier_price(
    db: Session, *, company_id: uuid.UUID, actor_user_id: uuid.UUID, payload: SupplierPriceCreateRequest
) -> SupplierPriceResponse:
    _get_material_or_404(db, company_id, payload.material_id)
    if payload.supplier_id:
        _get_supplier_or_404(db, company_id, payload.supplier_id)
    currency_code = _ensure_currency(db, payload.currency_code)

    if payload.effective_to and payload.effective_to < payload.effective_from:
        raise HTTPException(
            status_code=400, detail="effective_to must be on or after effective_from."
        )

    # Overlap guard for active price of the same (company, material, supplier, currency)
    existing = db.scalars(
        select(MaterialPriceHistory).where(
            MaterialPriceHistory.company_id == company_id,
            MaterialPriceHistory.material_id == payload.material_id,
            MaterialPriceHistory.supplier_id == payload.supplier_id,
            MaterialPriceHistory.currency_code == currency_code,
            MaterialPriceHistory.is_active.is_(True),
        )
    ).all()
    for ex in existing:
        ex_from = ex.effective_from.replace(tzinfo=timezone.utc) if ex.effective_from.tzinfo is None else ex.effective_from
        ex_to = ex.effective_to.replace(tzinfo=timezone.utc) if ex.effective_to and ex.effective_to.tzinfo is None else ex.effective_to
        new_from = payload.effective_from.replace(tzinfo=timezone.utc) if payload.effective_from.tzinfo is None else payload.effective_from
        new_to = payload.effective_to.replace(tzinfo=timezone.utc) if payload.effective_to and payload.effective_to.tzinfo is None else payload.effective_to
        if (ex_to is None or new_from <= ex_to) and (new_to is None or ex_from <= new_to):
            raise HTTPException(
                status_code=409,
                detail="Conflicting active price record exists for this effective date range.",
            )

    rec = MaterialPriceHistory(
        company_id=company_id,
        material_id=payload.material_id,
        supplier_id=payload.supplier_id,
        currency_code=currency_code,
        unit_price=_q(payload.unit_price, MONEY_Q),
        min_order_quantity=payload.min_order_quantity,
        source=payload.source,
        notes=payload.notes,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        is_active=True,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(rec)
    db.flush()
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="supplier_price.create",
        entity_type="material_price_history",
        entity_id=rec.id,
        metadata={
            "material_id": str(rec.material_id),
            "currency_code": rec.currency_code,
            "unit_price": str(rec.unit_price),
        },
    )
    db.commit()
    db.refresh(rec)
    return _price_to_response(db, rec)


def list_supplier_prices(
    db: Session,
    company_id: uuid.UUID,
    *,
    material_id: uuid.UUID | None = None,
    supplier_id: uuid.UUID | None = None,
) -> list[SupplierPriceResponse]:
    stmt = select(MaterialPriceHistory).where(MaterialPriceHistory.company_id == company_id)
    if material_id:
        stmt = stmt.where(MaterialPriceHistory.material_id == material_id)
    if supplier_id:
        stmt = stmt.where(MaterialPriceHistory.supplier_id == supplier_id)
    rows = db.scalars(stmt.order_by(desc(MaterialPriceHistory.effective_from))).all()
    return [_price_to_response(db, p) for p in rows]


# --- Warehouses ---
def _wh_to_response(w: Warehouse) -> WarehouseResponse:
    return WarehouseResponse(
        id=w.id,
        company_id=w.company_id,
        code=w.code,
        name_en=w.name_en,
        name_ar=w.name_ar,
        address=w.address,
        location=w.location,
        manager_user_id=w.manager_user_id,
        phone=w.phone,
        email=w.email,
        is_active=w.is_active,
        created_at=w.created_at,
        updated_at=w.updated_at,
    )


def _get_warehouse_or_404(db: Session, company_id: uuid.UUID, warehouse_id: uuid.UUID) -> Warehouse:
    w = db.scalar(
        select(Warehouse).where(
            Warehouse.id == warehouse_id,
            Warehouse.company_id == company_id,
            Warehouse.deleted_at.is_(None),
        )
    )
    if not w:
        raise HTTPException(status_code=404, detail="Warehouse not found.")
    return w


def list_warehouses(db: Session, company_id: uuid.UUID) -> list[WarehouseResponse]:
    rows = db.scalars(
        select(Warehouse)
        .where(Warehouse.company_id == company_id, Warehouse.deleted_at.is_(None))
        .order_by(Warehouse.code)
    ).all()
    return [_wh_to_response(w) for w in rows]


def create_warehouse(
    db: Session, *, company_id: uuid.UUID, actor_user_id: uuid.UUID, payload: WarehouseCreateRequest
) -> WarehouseResponse:
    dup = db.scalar(
        select(Warehouse).where(
            Warehouse.company_id == company_id, Warehouse.code == payload.code.strip()
        )
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Warehouse code '{payload.code}' already exists.")
    w = Warehouse(
        company_id=company_id,
        code=payload.code.strip(),
        name_en=payload.name_en.strip(),
        name_ar=payload.name_ar,
        address=payload.address,
        location=payload.location,
        manager_user_id=payload.manager_user_id,
        phone=payload.phone,
        email=str(payload.email) if payload.email else None,
        is_active=payload.is_active,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(w)
    db.commit()
    db.refresh(w)
    return _wh_to_response(w)


def update_warehouse(
    db: Session,
    *,
    company_id: uuid.UUID,
    warehouse_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: WarehouseUpdateRequest,
) -> WarehouseResponse:
    w = _get_warehouse_or_404(db, company_id, warehouse_id)
    updates = payload.model_dump(exclude_unset=True)
    if "email" in updates and updates["email"] is not None:
        updates["email"] = str(updates["email"])
    for k, v in updates.items():
        setattr(w, k, v)
    w.updated_by = actor_user_id
    db.commit()
    db.refresh(w)
    return _wh_to_response(w)


# --- Inventory (Concurrency-Safe WAC Ledger) ---
def _get_company_base_currency(db: Session, company_id: uuid.UUID) -> str:
    """Returns the company's configured base currency code without silent fallbacks."""
    code = db.scalar(
        select(CompanySettings.base_currency_code).where(
            CompanySettings.company_id == company_id
        )
    )
    if not code:
        raise HTTPException(
            status_code=400,
            detail="Company base currency is not configured in company settings.",
        )
    return code.strip().upper()


def _get_or_create_balance(
    db: Session,
    *,
    company_id: uuid.UUID,
    warehouse_id: uuid.UUID,
    material_id: uuid.UUID,
    currency_code: str,
) -> InventoryBalance:
    stmt = select(InventoryBalance).where(
        InventoryBalance.company_id == company_id,
        InventoryBalance.warehouse_id == warehouse_id,
        InventoryBalance.material_id == material_id,
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    bal = db.scalar(stmt)
    if not bal:
        bal = InventoryBalance(
            company_id=company_id,
            warehouse_id=warehouse_id,
            material_id=material_id,
            quantity=ZERO,
            avg_unit_cost=ZERO,
            currency_code=currency_code,
        )
        db.add(bal)
        db.flush()
    return bal


def _mov_to_response(db: Session, mv: StockMovement) -> StockMovementResponse:
    w = db.get(Warehouse, mv.warehouse_id)
    m = db.get(Material, mv.material_id)
    return StockMovementResponse(
        id=mv.id,
        movement_number=mv.movement_number,
        movement_type=mv.movement_type,
        warehouse_id=mv.warehouse_id,
        warehouse_code=w.code if w else None,
        related_warehouse_id=mv.related_warehouse_id,
        material_id=mv.material_id,
        material_code=m.code if m else None,
        supplier_id=mv.supplier_id,
        project_id=mv.project_id,
        reverses_movement_id=mv.reverses_movement_id,
        quantity=mv.quantity,
        unit_cost=mv.unit_cost,
        total_cost=mv.total_cost,
        currency_code=mv.currency_code,
        reference_number=mv.reference_number,
        reason=mv.reason,
        notes=mv.notes,
        idempotency_key=mv.idempotency_key,
        occurred_at=mv.occurred_at,
        created_at=mv.created_at,
    )


def _check_idempotency(db: Session, company_id: uuid.UUID, key: str) -> StockMovement | None:
    return db.scalar(
        select(StockMovement).where(
            StockMovement.company_id == company_id,
            StockMovement.idempotency_key == key.strip(),
        )
    )


def receive_stock(
    db: Session,
    *,
    company_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: StockReceiptRequest,
    commit: bool = True,
) -> StockMovementResponse:
    existing = _check_idempotency(db, company_id, payload.idempotency_key)
    if existing:
        raise HTTPException(
            status_code=409,
            detail="Duplicate stock posting detected for this idempotency_key.",
        )

    w = _get_warehouse_or_404(db, company_id, payload.warehouse_id)
    m = _get_material_or_404(db, company_id, payload.material_id)
    if payload.supplier_id:
        _get_supplier_or_404(db, company_id, payload.supplier_id)
    ccy = _ensure_currency(db, payload.currency_code)

    bal = _get_or_create_balance(
        db, company_id=company_id, warehouse_id=w.id, material_id=m.id, currency_code=ccy
    )
    if payload.currency_code and bal.currency_code != ccy:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Currency mismatch for warehouse/material balance: balance is in "
                f"'{bal.currency_code}' but adjustment is in '{ccy}'."
            ),
        )
    if bal.currency_code != ccy:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Currency mismatch for warehouse/material balance: balance is in "
                f"'{bal.currency_code}' but receipt is in '{ccy}'."
            ),
        )
    qty = _q(payload.quantity, QTY_Q)
    unit_cost = _q(payload.unit_cost, MONEY_Q)
    total_cost = _q(qty * unit_cost, MONEY_Q)

    # Weighted Average Cost (WAC) update
    old_val = bal.quantity * bal.avg_unit_cost
    new_qty = _q(bal.quantity + qty, QTY_Q)
    bal.avg_unit_cost = _q((old_val + total_cost) / new_qty, MONEY_Q) if new_qty > ZERO else ZERO
    bal.quantity = new_qty

    reference_number = payload.reference_number.strip() if payload.reference_number else None
    if not reference_number and payload.reference_type and payload.reference_id:
        reference_number = f"{payload.reference_type.strip()}:{payload.reference_id}"[:100]

    mv = StockMovement(
        company_id=company_id,
        movement_number=_next_code(db, StockMovement, company_id, "movement_number", "MOV"),
        movement_type="receipt",
        warehouse_id=w.id,
        material_id=m.id,
        supplier_id=payload.supplier_id,
        quantity=qty,
        unit_cost=unit_cost,
        total_cost=total_cost,
        currency_code=ccy,
        reference_number=reference_number,
        notes=payload.notes,
        idempotency_key=payload.idempotency_key.strip(),
        occurred_at=payload.occurred_at or _utcnow(),
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(mv)
    db.flush()
    audit_meta: dict[str, str] = {
        "qty": str(qty),
        "warehouse_id": str(w.id),
        "material_id": str(m.id),
    }
    if reference_number:
        audit_meta["reference_number"] = reference_number
    if payload.reference_type:
        audit_meta["reference_type"] = payload.reference_type.strip()
    if payload.reference_id:
        audit_meta["reference_id"] = str(payload.reference_id)
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="inventory.receipt",
        entity_type="stock_movement",
        entity_id=mv.id,
        metadata=audit_meta,
    )
    if commit:
        db.commit()
        db.refresh(mv)
    else:
        db.flush()
    return _mov_to_response(db, mv)


def issue_stock(
    db: Session, *, company_id: uuid.UUID, actor_user_id: uuid.UUID, payload: StockIssueRequest
) -> StockMovementResponse:
    if _check_idempotency(db, company_id, payload.idempotency_key):
        raise HTTPException(
            status_code=409,
            detail="Duplicate stock posting detected for this idempotency_key.",
        )

    w = _get_warehouse_or_404(db, company_id, payload.warehouse_id)
    m = _get_material_or_404(db, company_id, payload.material_id)
    if payload.project_id:
        proj = db.scalar(
            select(Project).where(
                Project.id == payload.project_id,
                Project.company_id == company_id,
                Project.deleted_at.is_(None),
            )
        )
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found in active company.")

    base_ccy = _get_company_base_currency(db, company_id)
    bal = _get_or_create_balance(
        db, company_id=company_id, warehouse_id=w.id, material_id=m.id, currency_code=base_ccy
    )
    qty = _q(payload.quantity, QTY_Q)
    if bal.quantity < qty:
        raise HTTPException(
            status_code=409,
            detail=f"Insufficient stock. Available: {bal.quantity}, requested: {qty}.",
        )

    unit_cost = bal.avg_unit_cost
    total_cost = _q(qty * unit_cost, MONEY_Q)
    bal.quantity = _q(bal.quantity - qty, QTY_Q)

    mv = StockMovement(
        company_id=company_id,
        movement_number=_next_code(db, StockMovement, company_id, "movement_number", "MOV"),
        movement_type="issue",
        warehouse_id=w.id,
        material_id=m.id,
        project_id=payload.project_id,
        quantity=qty,
        unit_cost=unit_cost,
        total_cost=total_cost,
        currency_code=bal.currency_code,
        reference_number=payload.reference_number,
        reason=payload.reason,
        notes=payload.notes,
        idempotency_key=payload.idempotency_key.strip(),
        occurred_at=payload.occurred_at or _utcnow(),
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(mv)
    db.flush()
    record_audit_log(
        db,
        company_id=company_id,
        actor_user_id=actor_user_id,
        action="inventory.issue",
        entity_type="stock_movement",
        entity_id=mv.id,
        metadata={"qty": str(qty), "project_id": str(payload.project_id) if payload.project_id else None},
    )
    db.commit()
    db.refresh(mv)
    return _mov_to_response(db, mv)


def transfer_stock(
    db: Session, *, company_id: uuid.UUID, actor_user_id: uuid.UUID, payload: StockTransferRequest
) -> list[StockMovementResponse]:
    if payload.from_warehouse_id == payload.to_warehouse_id:
        raise HTTPException(status_code=400, detail="Source and destination warehouses must differ.")
    if _check_idempotency(db, company_id, f"{payload.idempotency_key}:out"):
        raise HTTPException(
            status_code=409,
            detail="Duplicate stock transfer detected for this idempotency_key.",
        )

    src_w = _get_warehouse_or_404(db, company_id, payload.from_warehouse_id)
    dst_w = _get_warehouse_or_404(db, company_id, payload.to_warehouse_id)
    m = _get_material_or_404(db, company_id, payload.material_id)

    base_ccy = _get_company_base_currency(db, company_id)
    src_bal = _get_or_create_balance(
        db, company_id=company_id, warehouse_id=src_w.id, material_id=m.id, currency_code=base_ccy
    )
    qty = _q(payload.quantity, QTY_Q)
    if src_bal.quantity < qty:
        raise HTTPException(
            status_code=409,
            detail=f"Insufficient stock in source warehouse. Available: {src_bal.quantity}, requested: {qty}.",
        )

    unit_cost = src_bal.avg_unit_cost
    total_cost = _q(qty * unit_cost, MONEY_Q)
    src_bal.quantity = _q(src_bal.quantity - qty, QTY_Q)

    dst_bal = _get_or_create_balance(
        db, company_id=company_id, warehouse_id=dst_w.id, material_id=m.id, currency_code=src_bal.currency_code
    )
    if dst_bal.currency_code != src_bal.currency_code:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Currency mismatch on stock transfer: source warehouse balance is in "
                f"'{src_bal.currency_code}' but destination warehouse balance is in "
                f"'{dst_bal.currency_code}'."
            ),
        )
    old_val = dst_bal.quantity * dst_bal.avg_unit_cost
    new_dst_qty = _q(dst_bal.quantity + qty, QTY_Q)
    dst_bal.avg_unit_cost = _q((old_val + total_cost) / new_dst_qty, MONEY_Q) if new_dst_qty > ZERO else ZERO
    dst_bal.quantity = new_dst_qty

    when = payload.occurred_at or _utcnow()
    mv_out = StockMovement(
        company_id=company_id,
        movement_number=_next_code(db, StockMovement, company_id, "movement_number", "MOV"),
        movement_type="transfer_out",
        warehouse_id=src_w.id,
        related_warehouse_id=dst_w.id,
        material_id=m.id,
        quantity=qty,
        unit_cost=unit_cost,
        total_cost=total_cost,
        currency_code=src_bal.currency_code,
        reference_number=payload.reference_number,
        notes=payload.notes,
        idempotency_key=f"{payload.idempotency_key.strip()}:out",
        occurred_at=when,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(mv_out)
    db.flush()
    mv_in = StockMovement(
        company_id=company_id,
        movement_number=_next_code(db, StockMovement, company_id, "movement_number", "MOV"),
        movement_type="transfer_in",
        warehouse_id=dst_w.id,
        related_warehouse_id=src_w.id,
        material_id=m.id,
        quantity=qty,
        unit_cost=unit_cost,
        total_cost=total_cost,
        currency_code=src_bal.currency_code,
        reference_number=payload.reference_number,
        notes=payload.notes,
        idempotency_key=f"{payload.idempotency_key.strip()}:in",
        occurred_at=when,
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(mv_in)
    db.commit()
    db.refresh(mv_out)
    db.refresh(mv_in)
    return [_mov_to_response(db, mv_out), _mov_to_response(db, mv_in)]


def adjust_stock(
    db: Session, *, company_id: uuid.UUID, actor_user_id: uuid.UUID, payload: StockAdjustmentRequest
) -> StockMovementResponse:
    if _check_idempotency(db, company_id, payload.idempotency_key):
        raise HTTPException(
            status_code=409,
            detail="Duplicate stock adjustment detected for this idempotency_key.",
        )
    w = _get_warehouse_or_404(db, company_id, payload.warehouse_id)
    m = _get_material_or_404(db, company_id, payload.material_id)
    ccy = (
        _ensure_currency(db, payload.currency_code)
        if payload.currency_code
        else _get_company_base_currency(db, company_id)
    )
    bal = _get_or_create_balance(
        db, company_id=company_id, warehouse_id=w.id, material_id=m.id, currency_code=ccy
    )
    if payload.currency_code and bal.currency_code != ccy:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Currency mismatch for warehouse/material balance: balance is in "
                f"'{bal.currency_code}' but adjustment is in '{ccy}'."
            ),
        )
    qty = _q(payload.quantity, QTY_Q)
    if payload.direction == "out":
        if bal.quantity < qty:
            raise HTTPException(
                status_code=409,
                detail=f"Insufficient stock for adjustment out. Available: {bal.quantity}.",
            )
        unit_cost = bal.avg_unit_cost
        bal.quantity = _q(bal.quantity - qty, QTY_Q)
        m_type = "adjustment_out"
    else:
        unit_cost = _q(payload.unit_cost if payload.unit_cost is not None else bal.avg_unit_cost, MONEY_Q)
        old_val = bal.quantity * bal.avg_unit_cost
        new_qty = _q(bal.quantity + qty, QTY_Q)
        bal.avg_unit_cost = _q((old_val + (qty * unit_cost)) / new_qty, MONEY_Q) if new_qty > ZERO else ZERO
        bal.quantity = new_qty
        m_type = "adjustment_in"

    mv = StockMovement(
        company_id=company_id,
        movement_number=_next_code(db, StockMovement, company_id, "movement_number", "MOV"),
        movement_type=m_type,
        warehouse_id=w.id,
        material_id=m.id,
        quantity=qty,
        unit_cost=unit_cost,
        total_cost=_q(qty * unit_cost, MONEY_Q),
        currency_code=bal.currency_code,
        reason=payload.reason.strip(),
        notes=payload.notes,
        idempotency_key=payload.idempotency_key.strip(),
        occurred_at=payload.occurred_at or _utcnow(),
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(mv)
    db.commit()
    db.refresh(mv)
    return _mov_to_response(db, mv)


def reverse_movement(
    db: Session,
    *,
    company_id: uuid.UUID,
    movement_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: StockReversalRequest,
) -> StockMovementResponse:
    if _check_idempotency(db, company_id, payload.idempotency_key):
        raise HTTPException(
            status_code=409, detail="Duplicate reversal detected for this idempotency_key."
        )
    orig = db.scalar(
        select(StockMovement).where(
            StockMovement.id == movement_id, StockMovement.company_id == company_id
        )
    )
    if not orig:
        raise HTTPException(status_code=404, detail="Stock movement not found.")

    if orig.movement_type in {"transfer_in", "transfer_out"}:
        raise HTTPException(
            status_code=409,
            detail=(
                "Standalone reversal of transfer movements is not permitted because it "
                "breaks source/destination balance conservation. Record a paired reverse "
                "transfer instead."
            ),
        )
    if orig.movement_type == "reversal":
        raise HTTPException(status_code=409, detail="Cannot reverse a reversal movement.")

    # Acquire the warehouse/material balance row lock BEFORE checking duplicate
    # reversal state so concurrent reversal requests serialize on PostgreSQL.
    bal = _get_or_create_balance(
        db,
        company_id=company_id,
        warehouse_id=orig.warehouse_id,
        material_id=orig.material_id,
        currency_code=orig.currency_code,
    )
    already = db.scalar(
        select(StockMovement.id).where(StockMovement.reverses_movement_id == orig.id)
    )
    if already:
        raise HTTPException(status_code=409, detail="This movement has already been reversed.")

    if orig.movement_type in {"receipt", "adjustment_in"}:
        if bal.quantity < orig.quantity:
            raise HTTPException(
                status_code=409,
                detail="Cannot reverse incoming movement: insufficient stock remains.",
            )
        # Policy: exact WAC reversal of an incoming movement is only safe when no
        # subsequent ledger movement has been posted for this (warehouse, material)
        # balance. Order strictly by posting sequence (movement_number, monotonically
        # generated under company lock on PostgreSQL) and created_at tie-breaker —
        # NEVER by business date (occurred_at).
        subsequent = db.scalar(
            select(StockMovement.id).where(
                StockMovement.company_id == company_id,
                StockMovement.warehouse_id == orig.warehouse_id,
                StockMovement.material_id == orig.material_id,
                StockMovement.id != orig.id,
                or_(
                    StockMovement.movement_number > orig.movement_number,
                    and_(
                        StockMovement.movement_number == orig.movement_number,
                        StockMovement.created_at > orig.created_at,
                    ),
                ),
            ).limit(1)
        )
        if subsequent is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Cannot reverse incoming movement after subsequent stock movements "
                    "have occurred because exact Weighted Average Cost reversal is unsafe. "
                    "Record a compensating stock adjustment instead."
                ),
            )
        old_val = bal.quantity * bal.avg_unit_cost
        new_qty = _q(bal.quantity - orig.quantity, QTY_Q)
        if new_qty == ZERO:
            bal.avg_unit_cost = ZERO
        else:
            new_val = old_val - orig.total_cost
            if new_val < ZERO:
                raise HTTPException(
                    status_code=409,
                    detail="Cannot reverse incoming movement: resulting inventory valuation would be negative.",
                )
            bal.avg_unit_cost = _q(new_val / new_qty, MONEY_Q)
        bal.quantity = new_qty
    elif orig.movement_type in {"issue", "adjustment_out"}:
        # Returning outgoing quantity at its original frozen unit_cost preserves WAC exactly.
        old_val = bal.quantity * bal.avg_unit_cost
        new_qty = _q(bal.quantity + orig.quantity, QTY_Q)
        bal.avg_unit_cost = _q((old_val + orig.total_cost) / new_qty, MONEY_Q) if new_qty > ZERO else ZERO
        bal.quantity = new_qty
    else:
        raise HTTPException(status_code=409, detail=f"Unsupported movement type for reversal: {orig.movement_type}.")

    rev = StockMovement(
        company_id=company_id,
        movement_number=_next_code(db, StockMovement, company_id, "movement_number", "MOV"),
        movement_type="reversal",
        warehouse_id=orig.warehouse_id,
        material_id=orig.material_id,
        project_id=orig.project_id,
        reverses_movement_id=orig.id,
        quantity=orig.quantity,
        unit_cost=orig.unit_cost,
        total_cost=orig.total_cost,
        currency_code=orig.currency_code,
        reference_number=orig.reference_number,
        reason=payload.reason.strip(),
        idempotency_key=payload.idempotency_key.strip(),
        occurred_at=_utcnow(),
        created_by=actor_user_id,
        updated_by=actor_user_id,
    )
    db.add(rev)
    try:
        db.flush()
        record_audit_log(
            db,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="inventory.reversal",
            entity_type="stock_movement",
            entity_id=rev.id,
            metadata={
                "reverses_movement_id": str(orig.id),
                "qty": str(orig.quantity),
                "new_avg_unit_cost": str(bal.avg_unit_cost),
            },
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This movement has already been reversed or duplicate idempotency_key.",
        )
    db.refresh(rev)
    return _mov_to_response(db, rev)


def list_balances(
    db: Session,
    company_id: uuid.UUID,
    *,
    warehouse_id: uuid.UUID | None = None,
    material_id: uuid.UUID | None = None,
) -> list[InventoryBalanceResponse]:
    stmt = select(InventoryBalance).where(InventoryBalance.company_id == company_id)
    if warehouse_id:
        stmt = stmt.where(InventoryBalance.warehouse_id == warehouse_id)
    if material_id:
        stmt = stmt.where(InventoryBalance.material_id == material_id)
    rows = db.scalars(stmt).all()
    res: list[InventoryBalanceResponse] = []
    for b in rows:
        w = db.get(Warehouse, b.warehouse_id)
        m = db.get(Material, b.material_id)
        threshold = b.low_stock_threshold if b.low_stock_threshold is not None else (m.low_stock_threshold if m else None)
        is_low = threshold is not None and threshold > ZERO and b.quantity <= threshold
        res.append(
            InventoryBalanceResponse(
                id=b.id,
                warehouse_id=b.warehouse_id,
                warehouse_code=w.code if w else None,
                warehouse_name_en=w.name_en if w else None,
                material_id=b.material_id,
                material_code=m.code if m else None,
                material_name_en=m.name_en if m else None,
                quantity=b.quantity,
                avg_unit_cost=b.avg_unit_cost,
                stock_value=_q(b.quantity * b.avg_unit_cost, MONEY_Q),
                currency_code=b.currency_code,
                low_stock_threshold=threshold,
                is_low_stock=is_low,
                updated_at=b.updated_at,
            )
        )
    return res


def get_inventory_summary(db: Session, company_id: uuid.UUID) -> InventorySummaryResponse:
    balances = list_balances(db, company_id)
    wh_count = db.scalar(
        select(func.count(Warehouse.id)).where(
            Warehouse.company_id == company_id, Warehouse.deleted_at.is_(None)
        )
    ) or 0
    valuation: dict[str, Decimal] = {}
    for b in balances:
        valuation[b.currency_code] = _q(
            valuation.get(b.currency_code, ZERO) + b.stock_value, MONEY_Q
        )
    return InventorySummaryResponse(
        total_materials_in_stock=len({b.material_id for b in balances if b.quantity > ZERO}),
        total_warehouses=wh_count,
        low_stock_items_count=sum(1 for b in balances if b.is_low_stock),
        total_valuation_by_currency=valuation,
    )


def list_movements(
    db: Session,
    company_id: uuid.UUID,
    *,
    warehouse_id: uuid.UUID | None = None,
    material_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
) -> list[StockMovementResponse]:
    stmt = select(StockMovement).where(StockMovement.company_id == company_id)
    if warehouse_id:
        stmt = stmt.where(StockMovement.warehouse_id == warehouse_id)
    if material_id:
        stmt = stmt.where(StockMovement.material_id == material_id)
    if project_id:
        stmt = stmt.where(StockMovement.project_id == project_id)
    rows = db.scalars(stmt.order_by(desc(StockMovement.created_at)).limit(100)).all()
    return [_mov_to_response(db, mv) for mv in rows]


# --- BOQ Material Price Snapshot Integration ---
def apply_supplier_price_to_boq_component(
    db: Session,
    *,
    company_id: uuid.UUID,
    component_id: uuid.UUID,
    supplier_price_id: uuid.UUID,
) -> dict:
    comp = db.get(EstimationCostComponent, component_id)
    if not comp:
        raise HTTPException(status_code=404, detail="BOQ cost component not found.")
    item = db.get(BOQItem, comp.boq_item_id)
    if not item:
        raise HTTPException(status_code=404, detail="BOQ item not found.")
    rev = db.scalar(
        select(BOQRevision).where(
            BOQRevision.id == item.revision_id,
            BOQRevision.company_id == company_id,
        )
    )
    if not rev:
        raise HTTPException(status_code=404, detail="Estimate not found.")
    if rev.status in {"approved", "superseded"}:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot modify component on '{rev.status}' estimate. Create a new revision.",
        )

    price = db.scalar(
        select(MaterialPriceHistory).where(
            MaterialPriceHistory.id == supplier_price_id,
            MaterialPriceHistory.company_id == company_id,
        )
    )
    if not price:
        raise HTTPException(status_code=404, detail="Supplier price record not found.")

    # Snapshot exact price, currency, source, effective date (never auto-converts currencies).
    comp.material_id = price.material_id
    comp.supplier_price_id = price.id
    comp.unit_rate = price.unit_price
    comp.price_currency_code = price.currency_code
    comp.price_source = "supplier_price"
    comp.price_effective_date = price.effective_from.date()
    db.flush()
    recalculate_revision(db, rev)
    db.commit()
    db.refresh(comp)
    return {
        "component_id": str(comp.id),
        "material_id": str(comp.material_id),
        "supplier_price_id": str(comp.supplier_price_id),
        "unit_rate": str(comp.unit_rate),
        "price_currency_code": comp.price_currency_code,
        "price_effective_date": str(comp.price_effective_date),
    }
