from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MessageOut(BaseModel):
    ok: bool = True
    message: str = ""


class Timestamped(ORMModel):
    id: str
    created_at: datetime
    updated_at: datetime
