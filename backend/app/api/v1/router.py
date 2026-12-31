from fastapi import APIRouter

from app.api.v1.endpoints import auth, companies, customers, diagnostics, estimates, finance, health, materials, procurement, projects, quotations, real_estate, site_execution

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(companies.router)
api_router.include_router(customers.router)
api_router.include_router(projects.router)
api_router.include_router(estimates.router)
api_router.include_router(materials.router)
api_router.include_router(quotations.router)
api_router.include_router(site_execution.router)
api_router.include_router(real_estate.router)
api_router.include_router(finance.router)
api_router.include_router(diagnostics.router)
api_router.include_router(procurement.router)
