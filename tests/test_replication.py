import subprocess
import time

import requests

NODE1_URL = "http://localhost:8001"
NODE2_URL = "http://localhost:8002"


def wait_for_node(url: str, timeout: int = 15):
    start = time.time()
    while time.time() - start < timeout:
        try:
            r = requests.get(f"{url}/openapi.json", timeout=2)
            if r.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Нода {url} не ответила за {timeout} сек")


def main():
    payload = b"Mini-IPFS replication test data! " * 10000

    try:
        wait_for_node(NODE1_URL)
        wait_for_node(NODE2_URL)

        # 1. Загружаем файл на ноду 1 (он сразу реплицируется на ноду 2)
        resp = requests.put(
            f"{NODE1_URL}/files",
            files={"file": ("sample.bin", payload, "application/octet-stream")},
            timeout=10,
        )
        resp.raise_for_status()
        cid = resp.json()["cid"]
        print(f"[1/3] Файл загружен на node1, CID: {cid}")

        # 2. Останавливаем node1
        subprocess.run(["docker", "stop", "ipfs-node1"], check=True)
        print("[2/3] Контейнер ipfs-node1 остановлен")

        # 3. Скачиваем файл с node2
        resp2 = requests.get(f"{NODE2_URL}/files/{cid}", timeout=10)
        resp2.raise_for_status()
        assert resp2.content == payload, "Содержимое файла не совпало!"
        print("[3/3] УСПЕХ: файл скачан с node2 после остановки node1 и полностью совпал с оригиналом!")
    finally:
        subprocess.run(["docker", "start", "ipfs-node1"], check=False)


if __name__ == "__main__":
    main()
