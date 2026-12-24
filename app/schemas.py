from pydantic import BaseModel, Field


class BusinessCardSchema(BaseModel):
    full_name: str | None = None
    company: str | None = None
    title: str | None = None
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    website: str | None = None
    address: str | None = None
