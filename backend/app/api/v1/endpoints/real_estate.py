import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CompanyAuthContext, require_active_permission
from app.db.session import get_db
from app.schemas.real_estate import (
    AvailabilitySummaryResponse,
    HandoverCreateRequest,
    HandoverDefectCreateRequest,
    HandoverResponse,
    InstallmentPlanCreateRequest,
    InstallmentPlanResponse,
    PropertySaleCreateRequest,
    PropertySaleResponse,
    ReservationCreateRequest,
    ReservationResponse,
    UnitCreateRequest,
    UnitFeatureCreateRequest,
    UnitFeatureResponse,
    UnitPriceHistoryResponse,
    UnitPriceUpdateRequest,
    UnitResponse,
    UnitTypeCreateRequest,
    UnitTypeResponse,
)
from app.services import real_estate as svc

router = APIRouter(tags=["Real Estate Development"])


@router.get("/unit-types", response_model=list[UnitTypeResponse])
def list_unit_types(ctx: CompanyAuthContext = Depends(require_active_permission("units.read")), db: Session = Depends(get_db)):
    return svc.list_unit_types(db, ctx.company.id)


@router.post("/unit-types", response_model=UnitTypeResponse, status_code=status.HTTP_201_CREATED)
def create_unit_type(payload: UnitTypeCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("units.create")), db: Session = Depends(get_db)):
    return svc.create_unit_type(db, ctx.company.id, payload)


@router.get("/units", response_model=list[UnitResponse])
def list_units(development_project_id: uuid.UUID | None = Query(default=None), status_filter: str | None = Query(default=None, alias="status"), ctx: CompanyAuthContext = Depends(require_active_permission("units.read")), db: Session = Depends(get_db)):
    return svc.list_units(db, ctx.company.id, development_project_id, status_filter)


@router.get("/development-projects")
def list_development_projects(ctx: CompanyAuthContext = Depends(require_active_permission("units.read")), db: Session = Depends(get_db)):
    return svc.list_development_projects(db, ctx.company.id)


@router.get("/units/{unit_id}", response_model=UnitResponse)
def get_unit(unit_id: uuid.UUID, ctx: CompanyAuthContext = Depends(require_active_permission("units.read")), db: Session = Depends(get_db)):
    return svc.get_unit(db, ctx.company.id, unit_id)


@router.post("/units", response_model=UnitResponse, status_code=status.HTTP_201_CREATED)
def create_unit(payload: UnitCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("units.create")), db: Session = Depends(get_db)):
    return svc.create_unit(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/units/{unit_id}/price", response_model=UnitResponse)
def update_unit_price(unit_id: uuid.UUID, payload: UnitPriceUpdateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("units.manage_pricing")), db: Session = Depends(get_db)):
    return svc.update_unit_price(db, company_id=ctx.company.id, unit_id=unit_id, actor=ctx.user.id, payload=payload)


@router.get("/units/{unit_id}/price-history", response_model=list[UnitPriceHistoryResponse])
def list_unit_price_history(unit_id: uuid.UUID, ctx: CompanyAuthContext = Depends(require_active_permission("units.read")), db: Session = Depends(get_db)):
    return svc.list_unit_price_history(db, ctx.company.id, unit_id)


@router.post("/units/{unit_id}/features", response_model=UnitFeatureResponse, status_code=status.HTTP_201_CREATED)
def add_unit_feature(unit_id: uuid.UUID, payload: UnitFeatureCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("units.manage_features")), db: Session = Depends(get_db)):
    return svc.add_unit_feature(db, company_id=ctx.company.id, unit_id=unit_id, payload=payload)


@router.get("/units/{unit_id}/features", response_model=list[UnitFeatureResponse])
def list_unit_features(unit_id: uuid.UUID, ctx: CompanyAuthContext = Depends(require_active_permission("units.read")), db: Session = Depends(get_db)):
    return svc.list_unit_features(db, ctx.company.id, unit_id)


@router.get("/real-estate/availability", response_model=AvailabilitySummaryResponse)
def get_availability(development_project_id: uuid.UUID | None = Query(default=None), ctx: CompanyAuthContext = Depends(require_active_permission("units.read")), db: Session = Depends(get_db)):
    return svc.get_availability_summary(db, ctx.company.id, development_project_id)


@router.get("/reservations", response_model=list[ReservationResponse])
def list_reservations(ctx: CompanyAuthContext = Depends(require_active_permission("reservations.read")), db: Session = Depends(get_db)):
    return svc.list_reservations(db, ctx.company.id)


@router.post("/reservations", response_model=ReservationResponse, status_code=status.HTTP_201_CREATED)
def create_reservation(payload: ReservationCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("reservations.create")), db: Session = Depends(get_db)):
    return svc.create_reservation(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/reservations/{reservation_id}/cancel", response_model=ReservationResponse)
def cancel_reservation(reservation_id: uuid.UUID, ctx: CompanyAuthContext = Depends(require_active_permission("reservations.cancel")), db: Session = Depends(get_db)):
    return svc.cancel_reservation(db, company_id=ctx.company.id, reservation_id=reservation_id, actor=ctx.user.id)


@router.post("/reservations/{reservation_id}/convert-to-sale", response_model=PropertySaleResponse, status_code=status.HTTP_201_CREATED)
def convert_reservation_to_sale(reservation_id: uuid.UUID, payload: PropertySaleCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("property_sales.create")), db: Session = Depends(get_db)):
    return svc.convert_reservation_to_sale(db, company_id=ctx.company.id, reservation_id=reservation_id, actor=ctx.user.id, payload=payload)


@router.get("/property-sales", response_model=list[PropertySaleResponse])
def list_property_sales(ctx: CompanyAuthContext = Depends(require_active_permission("property_sales.read")), db: Session = Depends(get_db)):
    return svc.list_property_sales(db, ctx.company.id)


@router.post("/property-sales", response_model=PropertySaleResponse, status_code=status.HTTP_201_CREATED)
def create_property_sale(payload: PropertySaleCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("property_sales.create")), db: Session = Depends(get_db)):
    return svc.create_property_sale(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/installment-plans", response_model=InstallmentPlanResponse, status_code=status.HTTP_201_CREATED)
def create_installment_plan(payload: InstallmentPlanCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("installment_plans.create")), db: Session = Depends(get_db)):
    return svc.create_installment_plan(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.get("/installment-plans", response_model=list[InstallmentPlanResponse])
def list_installment_plans(sale_id: uuid.UUID | None = Query(default=None), ctx: CompanyAuthContext = Depends(require_active_permission("installment_plans.read")), db: Session = Depends(get_db)):
    return svc.list_installment_plans(db, ctx.company.id, sale_id)


@router.get("/handovers", response_model=list[HandoverResponse])
def list_handovers(ctx: CompanyAuthContext = Depends(require_active_permission("handovers.read")), db: Session = Depends(get_db)):
    return svc.list_handovers(db, ctx.company.id)


@router.post("/handovers", response_model=HandoverResponse, status_code=status.HTTP_201_CREATED)
def create_handover(payload: HandoverCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("handovers.create")), db: Session = Depends(get_db)):
    return svc.create_handover(db, company_id=ctx.company.id, actor=ctx.user.id, payload=payload)


@router.post("/handovers/{handover_id}/defects", status_code=status.HTTP_201_CREATED)
def add_handover_defect(handover_id: uuid.UUID, payload: HandoverDefectCreateRequest, ctx: CompanyAuthContext = Depends(require_active_permission("handovers.create")), db: Session = Depends(get_db)):
    d = svc.add_handover_defect(db, company_id=ctx.company.id, handover_id=handover_id, actor=ctx.user.id, payload=payload)
    return {"id": str(d.id), "handover_id": str(d.handover_id), "status": d.status}


@router.post("/handovers/{handover_id}/complete", response_model=HandoverResponse)
def complete_handover(handover_id: uuid.UUID, ctx: CompanyAuthContext = Depends(require_active_permission("handovers.complete")), db: Session = Depends(get_db)):
    return svc.complete_handover(db, company_id=ctx.company.id, handover_id=handover_id, actor=ctx.user.id)
