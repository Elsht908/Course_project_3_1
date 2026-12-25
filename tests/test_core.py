import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ipfs_node"))

import pytest
from core import assemble_file, build_manifest, compute_cid, split_into_chunks


def test_split_into_chunks():
    data = b"abcdefghij"
    chunks = split_into_chunks(data, chunk_size=4)
    assert chunks == [b"abcd", b"efgh", b"ij"]


def test_compute_cid_deterministic_and_sensitive():
    cid1 = compute_cid(b"hello world")
    cid2 = compute_cid(b"hello world")
    cid3 = compute_cid(b"hello worlD")
    assert cid1 == cid2
    assert cid1 != cid3


def test_build_manifest_and_assemble_file():
    original = b"0123456789" * 100
    chunks = split_into_chunks(original, chunk_size=128)
    blocks = {}
    cids = []
    for chunk in chunks:
        cid = compute_cid(chunk)
        blocks[cid] = chunk
        cids.append(cid)

    manifest_cid, _, manifest = build_manifest(cids, filename="test.bin", size=len(original))
    assert len(manifest_cid) == 64
    assert manifest["chunks"] == cids
    assert manifest["size"] == len(original)

    assembled = assemble_file(manifest, blocks)
    assert assembled == original


def test_assemble_file_missing_block():
    _, _, manifest = build_manifest(["nonexistent_cid"], filename="broken.bin", size=10)
    with pytest.raises(KeyError):
        assemble_file(manifest, {})
