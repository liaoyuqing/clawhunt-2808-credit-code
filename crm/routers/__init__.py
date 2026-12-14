"""HTTP routers."""

from crm.routers.companies import router as companies_router
from crm.routers.crm_lifecycle import router as lifecycle_router

__all__ = ["companies_router", "lifecycle_router"]
