import io
import os
import random

import requests
from fastapi import FastAPI, HTTPException
from PIL import Image, ImageDraw

app = FastAPI(
    title="Mini-IPFS Uploader",
    description="Сервис-генератор PNG-картинок для загрузки в ipfs-node",
    version="1.0.0",
)

IPFS_NODE_URL = os.getenv("IPFS_NODE_URL", "http://node1:8000")


def generate_image_bytes(width: int = 256, height: int = 256) -> bytes:
    """Генерирует случайную картинку в формате PNG."""
    bg_color = (
        random.randint(0, 255),
        random.randint(0, 255),
        random.randint(0, 255),
    )
    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    for _ in range(10):
        x1 = random.randint(0, width - 1)
        y1 = random.randint(0, height - 1)
        x2 = random.randint(x1, width)
        y2 = random.randint(y1, height)
        color = (
            random.randint(0, 255),
            random.randint(0, 255),
            random.randint(0, 255),
        )
        draw.rectangle([x1, y1, x2, y2], fill=color)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@app.post("/generate-and-upload", summary="Сгенерировать PNG и загрузить в IPFS-ноду")
def generate_and_upload(width: int = 256, height: int = 256):
    img_bytes = generate_image_bytes(width, height)
    url = IPFS_NODE_URL.rstrip("/") + "/files"

    try:
        resp = requests.put(
            url,
            files={"file": ("generated.png", img_bytes, "image/png")},
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as err:
        raise HTTPException(status_code=502, detail=f"Ошибка при отправке в ноду: {err}")
