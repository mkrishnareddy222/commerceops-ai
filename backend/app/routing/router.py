from fastapi import APIRouter

from app.routing.classifier import router_instance
from app.routing.schemas import IntentRouteRequest, IntentRouteResponse

router = APIRouter(prefix="/api/v1/routing", tags=["intent routing"])


@router.post("/classify", response_model=IntentRouteResponse)
def classify(request: IntentRouteRequest) -> IntentRouteResponse:
    return IntentRouteResponse(**router_instance.classify(request.text))


@router.get("/assets")
def routing_assets() -> dict:
    return {
        "training_path": str(router_instance.training_path),
        "intent_count": len(router_instance.examples),
        "example_count": sum(len(items) for items in router_instance.examples.values()),
    }
