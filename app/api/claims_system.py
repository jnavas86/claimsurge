"""The stand-in claims system's own screen: a plain list of its records, read through the connector."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app.connector import ClaimsSystem

router = APIRouter(prefix="/claims-system")


def claims_system(request: Request) -> ClaimsSystem:
    claims = request.app.state.claims
    if claims is None:
        raise HTTPException(503, "The claims system isn't set up here. Run azd up first.")
    return claims


@router.get("/policies")
def policies(claims: ClaimsSystem = Depends(claims_system)) -> list[dict]:
    return claims.policies()


@router.get("/claims")
def claims_with_records(claims: ClaimsSystem = Depends(claims_system)) -> list[dict]:
    return claims.claims()
