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
    raise RuntimeError(f"timeout waiting for {url}")


def main():
    payload = b"Mini-IPFS replication test data! " * 10000

    try:
        wait_for_node(NODE1_URL)
        wait_for_node(NODE2_URL)

        resp = requests.put(
            f"{NODE1_URL}/files",
            files={"file": ("sample.bin", payload, "application/octet-stream")},
            timeout=10,
        )
        resp.raise_for_status()
        cid = resp.json()["cid"]
        print("uploaded:", cid)

        subprocess.run(["docker", "stop", "ipfs-node1"], check=True)
        print("node1 stopped")

        resp2 = requests.get(f"{NODE2_URL}/files/{cid}", timeout=10)
        resp2.raise_for_status()
        assert resp2.content == payload, "content mismatch"
        print("ok, file matches")
    finally:
        subprocess.run(["docker", "start", "ipfs-node1"], check=False)


if __name__ == "__main__":
    main()