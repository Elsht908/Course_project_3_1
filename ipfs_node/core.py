import hashlib
import json

CHUNK_SIZE = 256 * 1024  # 256 КБ


def compute_cid(data: bytes) -> str:
    """Считает SHA-256 хэш (CID) для переданных байтов."""
    return hashlib.sha256(data).hexdigest()


def split_into_chunks(data: bytes, chunk_size: int = CHUNK_SIZE) -> list[bytes]:
    """Режет данные на чанки фиксированного размера."""
    if len(data) == 0:
        return [b""]

    chunks = []
    i = 0
    while i < len(data):
        chunk = data[i : i + chunk_size]
        chunks.append(chunk)
        i += chunk_size
    return chunks


def build_manifest(
    chunk_cids: list[str],
    filename: str = "file",
    size: int = 0,
) -> tuple[str, bytes, dict]:
    """Формирует манифест (JSON) со списком CID чанков и считает его собственный CID."""
    manifest = {
        "filename": filename,
        "size": size,
        "chunks": chunk_cids,
    }
    manifest_text = json.dumps(manifest, sort_keys=True, ensure_ascii=False)
    manifest_bytes = manifest_text.encode("utf-8")
    manifest_cid = compute_cid(manifest_bytes)
    return manifest_cid, manifest_bytes, manifest


def assemble_file(manifest: dict, blocks: dict[str, bytes]) -> bytes:
    """Собирает исходный файл из словаря блоков по порядку из манифеста."""
    result = b""
    for cid in manifest["chunks"]:
        if cid not in blocks:
            raise KeyError(f"Блок {cid} не найден")
        result += blocks[cid]
    return result
