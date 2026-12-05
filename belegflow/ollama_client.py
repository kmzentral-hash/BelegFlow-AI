import base64
import math

from .local_http import LocalHTTPError, request_json

BASE_URL = "http://127.0.0.1:11434"

OCR_MODEL = "glm-ocr:latest"
EMBED_MODEL = "nomic-embed-text-v2-moe:latest"
CHAT_MODEL = "gemma4:latest"


class OllamaError(RuntimeError):
    pass


def request(endpoint, payload=None, timeout=180):
    try:
        result = request_json(
            endpoint,
            payload,
            timeout=timeout,
            max_response=16 * 1024 * 1024,
        )
    except (LocalHTTPError, ValueError) as exc:
        raise OllamaError("Local Ollama request failed") from exc

    if result.get("error"):
        raise OllamaError("Ollama returned an error")

    return result


def available_models():
    result = request("/api/tags", timeout=10)
    return [model["name"] for model in result.get("models", [])]


def ocr_image(image_bytes):
    if not image_bytes or len(image_bytes) > 25 * 1024 * 1024:
        raise ValueError("Invalid image size")

    image = base64.b64encode(image_bytes).decode("ascii")

    result = request(
        "/api/generate",
        {
            "model": OCR_MODEL,
            "prompt": "Text Recognition:",
            "images": [image],
            "stream": False,
            "keep_alive": 0,
            "options": {"temperature": 0},
        },
    )

    text = result.get("response")

    if not isinstance(text, str) or not text.strip():
        raise OllamaError("OCR returned no text")

    return text.strip()


def embed(text, query=False):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Empty embedding input")

    prefix = "search_query: " if query else "search_document: "

    result = request(
        "/api/embed",
        {
            "model": EMBED_MODEL,
            "input": prefix + text,
            "truncate": False,
            "keep_alive": 0,
        },
    )

    vectors = result.get("embeddings")

    if not isinstance(vectors, list) or len(vectors) != 1:
        raise OllamaError("Invalid embedding response")

    vector = vectors[0]

    if not vector or not all(
        isinstance(x, (int, float)) and math.isfinite(x) for x in vector
    ):
        raise OllamaError("Invalid embedding vector")

    return vector


def similarity(first, second):
    if not first or len(first) != len(second):
        raise ValueError("Incompatible embeddings")

    dot = sum(a * b for a, b in zip(first, second, strict=True))
    norm_a = math.sqrt(sum(a * a for a in first))
    norm_b = math.sqrt(sum(b * b for b in second))

    if not norm_a or not norm_b:
        raise ValueError("Invalid vector norm")

    return dot / (norm_a * norm_b)
