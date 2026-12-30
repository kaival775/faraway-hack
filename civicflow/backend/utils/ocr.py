import io
import logging
import mimetypes
import os
from pathlib import Path
from typing import Optional, Union

import httpx

logger = logging.getLogger("civicflow.ocr")

OCR_API_URL = os.getenv("OCR_API_URL", "http://localhost:8081")
OCR_API_ENABLED = os.getenv("OCR_API_ENABLED", "true").lower() == "true"


def _extract_pdf_text_locally(file_bytes: bytes) -> str:
    """Best-effort local text extraction for text-based PDFs via PyPDF2."""
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(io.BytesIO(file_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(p.strip() for p in pages if p.strip())
    except Exception as e:
        logger.debug(f"Local PDF extraction failed: {e}")
        return ""


async def extract_text_from_document(
    source: Union[bytes, str, Path],
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
) -> Union[dict, str]:
    """
    Extract text from a document.
    - When called with (file_bytes, filename, content_type): returns structured dict.
    - When called with (file_path_str,): reads file and returns extracted plain text string.
    Falls back to local PyPDF2 extraction for text-based PDFs when OCR service is unreachable.
    """
    path_mode = isinstance(source, (str, Path))
    if path_mode:
        p = Path(source)
        filename = filename or p.name
        content_type = content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"
        try:
            file_bytes = p.read_bytes()
        except Exception as e:
            logger.error(f"Could not read {p}: {e}")
            return ""
    else:
        file_bytes = source
        filename = filename or "document"
        content_type = content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"

    result = None
    if OCR_API_ENABLED:
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{OCR_API_URL}/ocr",
                    files={"file": (filename, file_bytes, content_type)},
                )
                if response.status_code == 200:
                    result = response.json()
                    logger.info(f"OCR success for {filename}")
                else:
                    logger.warning(f"OCR service returned {response.status_code}")
        except httpx.ConnectError:
            logger.warning(f"OCR service unreachable at {OCR_API_URL}")
        except Exception as e:
            logger.error(f"OCR call failed: {e}")

    if result is None:
        # Local fallback for PDFs and plain text files
        lower_name = filename.lower()
        local_text = ""
        if lower_name.endswith(".pdf") or content_type == "application/pdf":
            local_text = _extract_pdf_text_locally(file_bytes)
        elif lower_name.endswith(".txt") or content_type.startswith("text/"):
            local_text = file_bytes.decode("utf-8", errors="ignore").strip()

        if local_text:
            result = {
                "success": True,
                "fallback_mode": True,
                "engine": "pypdf2-local" if lower_name.endswith(".pdf") else "text-local",
                "message": "Extracted locally (OCR service unavailable).",
                "pages": [{"page": 1, "lines": local_text.splitlines()}],
                "metadata": {"filename": filename, "processing_mode": "local_fallback"},
            }
        else:
            result = _fallback_response(filename)

    if path_mode:
        lines = []
        for page in result.get("pages", []):
            lines.extend(page.get("lines", []))
        return "\n".join(lines)

    return result


def _fallback_response(filename: str) -> dict:
    return {
        "success": False,
        "fallback_mode": True,
        "engine": "none",
        "message": "OCR service unavailable. Manual review required.",
        "pages": [],
        "metadata": {"filename": filename, "processing_mode": "fallback"}
    }