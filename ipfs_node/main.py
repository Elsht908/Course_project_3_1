import json
import logging
import os
from typing import Optional

import requests
from fastapi import FastAPI, File, Header, HTTPException, Response, UploadFile

from core import assemble_file, build_manifest, compute_cid, split_into_chunks

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Mini-IPFS Node",
    description="Узел упрощённого IPFS-хранилища с HTTP-репликацией",
    version="1.0.0",
)

STORAGE_DIR = os.getenv("STORAGE_DIR", "/data")
IPFS_PEER: Optional[str] = os.getenv("IPFS_PEER")


class LocalStorage:
    """Простое файловое хранилище блоков и манифестов на диске."""

    def __init__(self, base_dir: str):
        self.blocks_dir = os.path.join(base_dir, "blocks")
        self.manifests_dir = os.path.join(base_dir, "manifests")
        os.makedirs(self.blocks_dir, exist_ok=True)
        os.makedirs(self.manifests_dir, exist_ok=True)

    def save_block(self, cid: str, data: bytes) -> None:
        path = os.path.join(self.blocks_dir, cid)
        with open(path, "wb") as f:
            f.write(data)

    def load_block(self, cid: str) -> Optional[bytes]:
        path = os.path.join(self.blocks_dir, cid)
        if not os.path.exists(path):
            return None
        with open(path, "rb") as f:
            return f.read()

    def save_manifest(self, cid: str, data: bytes) -> None:
        path = os.path.join(self.manifests_dir, cid)
        with open(path, "wb") as f:
            f.write(data)

    def load_manifest(self, cid: str) -> Optional[bytes]:
        path = os.path.join(self.manifests_dir, cid)
        if not os.path.exists(path):
            return None
        with open(path, "rb") as f:
            return f.read()


storage = LocalStorage(STORAGE_DIR)


def fetch_from_peer(endpoint: str) -> Optional[bytes]:
    """Запрашивает блок или манифест у соседней ноды по HTTP."""
    if not IPFS_PEER:
        return None

    url = IPFS_PEER.rstrip("/") + endpoint
    try:
        logger.info("Запрашиваем у напарника: %s", url)
        resp = requests.get(
            url,
            headers={"X-Peer-Request": "true"},
            timeout=5,
        )
        if resp.status_code == 200:
            return resp.content
    except requests.RequestException as err:
        logger.warning("Не удалось связаться с напарником %s: %s", url, err)
    return None


def replicate_to_peer(filename: str, content: bytes, expected_cid: str) -> bool:
    """Отправляет загруженный файл напарнику, чтобы он сразу сохранил копию."""
    if not IPFS_PEER:
        return False

    url = IPFS_PEER.rstrip("/") + "/files"
    try:
        logger.info("Реплицируем файл '%s' на %s", filename, url)
        resp = requests.put(
            url,
            files={"file": (filename, content, "application/octet-stream")},
            headers={"X-Replication": "true"},
            timeout=10,
        )
        if resp.status_code == 200:
            peer_cid = resp.json().get("cid")
            return peer_cid == expected_cid
    except requests.RequestException as err:
        logger.warning("Ошибка репликации на %s: %s", url, err)
    return False


@app.put("/files", summary="Загрузить файл, порезать на чанки и вернуть CID манифеста")
def upload_file(
    file: UploadFile = File(...),
    x_replication: str = Header(default=""),
):
    content = file.file.read()
    chunks = split_into_chunks(content)

    chunk_cids = []
    for chunk in chunks:
        cid = compute_cid(chunk)
        storage.save_block(cid, chunk)
        chunk_cids.append(cid)

    filename = file.filename if file.filename else "file"
    manifest_cid, manifest_bytes, manifest = build_manifest(
        chunk_cids=chunk_cids,
        filename=filename,
        size=len(content),
    )
    storage.save_manifest(manifest_cid, manifest_bytes)

    logger.info(
        "Загружен файл '%s' (%d байт), CID=%s, чанков=%d",
        filename,
        len(content),
        manifest_cid,
        len(chunk_cids),
    )

    if IPFS_PEER and x_replication != "true":
        replicate_to_peer(filename, content, manifest_cid)

    return {
        "cid": manifest_cid,
        "filename": manifest["filename"],
        "size": manifest["size"],
        "chunks_count": len(chunk_cids),
    }


@app.get("/manifests/{cid}", summary="Получить манифест (JSON со списком чанков)")
def get_manifest(
    cid: str,
    x_peer_request: str = Header(default=""),
):
    data = storage.load_manifest(cid)
    if data is None and x_peer_request != "true":
        data = fetch_from_peer(f"/manifests/{cid}")
        if data is not None:
            storage.save_manifest(cid, data)

    if data is None:
        raise HTTPException(status_code=404, detail="Manifest not found")

    return json.loads(data.decode("utf-8"))


@app.get("/blocks/{cid}", summary="Отдать один блок (чанк) по CID")
def get_block(
    cid: str,
    x_peer_request: str = Header(default=""),
):
    data = storage.load_block(cid)
    if data is None and x_peer_request != "true":
        data = fetch_from_peer(f"/blocks/{cid}")
        if data is not None:
            storage.save_block(cid, data)

    if data is None:
        raise HTTPException(status_code=404, detail="Block not found")

    return Response(content=data, media_type="application/octet-stream")


@app.get("/files/{cid}", summary="Скачать и собрать файл по CID манифеста")
def download_file(cid: str):
    manifest_bytes = storage.load_manifest(cid)
    if manifest_bytes is None:
        manifest_bytes = fetch_from_peer(f"/manifests/{cid}")
        if manifest_bytes is not None:
            storage.save_manifest(cid, manifest_bytes)

    if manifest_bytes is None:
        raise HTTPException(status_code=404, detail="Manifest not found")

    manifest = json.loads(manifest_bytes.decode("utf-8"))
    blocks = {}

    for chunk_cid in manifest["chunks"]:
        block_data = storage.load_block(chunk_cid)
        if block_data is None:
            block_data = fetch_from_peer(f"/blocks/{chunk_cid}")
            if block_data is not None:
                storage.save_block(chunk_cid, block_data)

        if block_data is None:
            raise HTTPException(status_code=404, detail=f"Block {chunk_cid} not found")
        blocks[chunk_cid] = block_data

    file_bytes = assemble_file(manifest, blocks)
    filename = manifest.get("filename", cid)
    return Response(
        content=file_bytes,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
