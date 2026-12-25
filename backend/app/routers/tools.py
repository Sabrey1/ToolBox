from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.config import Settings, get_settings
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.ocr import (
    OcrImageInfo,
    OcrLanguageOut,
    OcrLanguagesResponse,
    OcrResponse,
)
from app.services import ocr as ocr_service
from app.services import pdf_to_word as pdf_service
from app.services.pdf_to_word import (
    DOCX_MEDIA_TYPE,
    PdfBusyError,
    PdfConversionError,
    PdfEncryptedError,
    PdfInvalidError,
    PdfNoTextError,
    PdfTimeoutError,
    PdfTooLargeError,
    PdfTooManyPagesError,
    PdfUnavailableError,
    build_content_disposition,
    convert_pdf_to_docx,
)
from app.services.ocr import (
    AUTO_LANGUAGE_LABEL,
    LANGUAGE_OPTIONS,
    OcrBusyError,
    OcrEngineError,
    OcrImageTooLargeError,
    OcrInvalidImageError,
    OcrInvalidLanguageError,
    OcrTimeoutError,
    OcrUnavailableError,
    run_ocr,
)

router = APIRouter(prefix="/api/tools", tags=["tools"])


@router.get(
    "/image-to-text/languages",
    response_model=OcrLanguagesResponse,
    summary="List OCR languages supported by the Image to Text tool",
)
def list_ocr_languages(
    _: User = Depends(get_current_user),
) -> OcrLanguagesResponse:
    return OcrLanguagesResponse(
        auto=AUTO_LANGUAGE_LABEL,
        languages=[
            OcrLanguageOut(code=language.code, label=language.label)
            for language in LANGUAGE_OPTIONS
        ],
    )


@router.post(
    "/image-to-text",
    response_model=OcrResponse,
    summary="Extract text from an uploaded image using local OCR",
)
async def image_to_text(
    response: Response,
    file: UploadFile = File(...),
    language: str = Form("auto"),
    settings: Settings = Depends(get_settings),
    _: User = Depends(get_current_user),
) -> OcrResponse:
    try:
        image_bytes = await file.read(ocr_service.OCR_MAX_BYTES + 1)
        if len(image_bytes) > ocr_service.OCR_MAX_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Image must be 10 MB or smaller",
            )

        result = await run_in_threadpool(run_ocr, image_bytes, language, settings)
    except HTTPException:
        raise
    except OcrInvalidLanguageError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported OCR language",
        ) from exc
    except OcrImageTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Image must be 10 MB or smaller",
        ) from exc
    except OcrInvalidImageError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except OcrUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OCR engine is unavailable right now",
        ) from exc
    except OcrBusyError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="OCR is busy right now. Please try again in a moment.",
        ) from exc
    except OcrTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="OCR timed out. Try a smaller or simpler image.",
        ) from exc
    except OcrEngineError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="OCR engine could not read this image",
        ) from exc
    finally:
        await file.close()

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return OcrResponse(
        text=result.text,
        language=result.language,
        language_label=result.language_label,
        auto_detected=result.auto_detected,
        processing_ms=result.processing_ms,
        image=OcrImageInfo(width=result.image_width, height=result.image_height),
    )


@router.post(
    "/pdf-to-word",
    summary="Convert a text-based PDF into an editable Word document",
    response_class=Response,
)
async def pdf_to_word(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
    _: User = Depends(get_current_user),
) -> Response:
    try:
        pdf_bytes = await file.read(pdf_service.PDF_MAX_BYTES + 1)
        if len(pdf_bytes) > pdf_service.PDF_MAX_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="PDF must be 20 MB or smaller",
            )

        result = await run_in_threadpool(
            convert_pdf_to_docx, pdf_bytes, file.filename, settings
        )
    except HTTPException:
        raise
    except PdfTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except PdfBusyError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc
    except PdfUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except PdfTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except PdfConversionError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except (
        PdfInvalidError,
        PdfEncryptedError,
        PdfNoTextError,
        PdfTooManyPagesError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    finally:
        await file.close()

    headers = {
        "Content-Disposition": build_content_disposition(result.filename),
        "Cache-Control": "no-store",
        "Pragma": "no-cache",
        "X-PDF-Pages": str(result.pages),
        "X-Conversion-Time-Ms": str(result.processing_ms),
    }
    return Response(
        content=result.docx_bytes,
        media_type=DOCX_MEDIA_TYPE,
        headers=headers,
    )
