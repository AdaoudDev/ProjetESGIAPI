from typing import Literal
from pydantic import BaseModel, Field

class ConteneurACreer(BaseModel):
    name: str = Field(..., pattern=r"^[a-z][a-z0-9-]{1,30}$")
    image: Literal["nginx:alpine", "redis:alpine", "postgres:alpine"]