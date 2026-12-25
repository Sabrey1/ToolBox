from pydantic import BaseModel, Field


class OcrImageInfo(BaseModel):
    width: int = Field(ge=1)
    height: int = Field(ge=1)


class OcrResponse(BaseModel):
    text: str
    language: str
    language_label: str
    auto_detected: bool
    processing_ms: int = Field(ge=0)
    image: OcrImageInfo


class OcrLanguageOut(BaseModel):
    code: str
    label: str


class OcrLanguagesResponse(BaseModel):
    auto: str
    languages: list[OcrLanguageOut]
