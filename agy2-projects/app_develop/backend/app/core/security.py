"""API Security and Role Verification.

Verifies clinician permissions and custom X-Role header policies.
"""

from typing import Optional
from fastapi import Header, HTTPException, status


async def verify_clinician_role(
    x_role: Optional[str] = Header(None, alias="X-Role", description="User role to verify access")
) -> str:
    """Verifies that the user role provided in the X-Role header is 'clinician'.

    Args:
        x_role: The role passed in the HTTP headers (optional).

    Returns:
        The validated role string.

    Raises:
        HTTPException: 403 Access denied if the role is not 'clinician'.
    """
    if x_role != "clinician":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Clinician role required."
        )
    return x_role

