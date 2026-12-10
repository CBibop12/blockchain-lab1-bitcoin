"""Мінімальний клієнт до публічних Bitcoin block explorer API.

Основне джерело — Esplora API (mempool.space; той самий API використовує
btcscan.org). Для перехресної перевірки використовується BlockCypher.
Усі відповіді кешуються у data/cache, щоб результати були відтворюваними
і не залежали від повторних мережевих запитів.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "data" / "cache"

MEMPOOL = "https://mempool.space/api"
BTCSCAN = "https://btcscan.org/api"
BLOCKCYPHER = "https://api.blockcypher.com/v1/btc/main"

_session = requests.Session()
_session.headers["User-Agent"] = "btc-lab-client/1.0"


def _cache_path(url: str) -> Path:
    key = hashlib.sha1(url.encode()).hexdigest()[:16]
    return CACHE_DIR / f"{key}.json"


def get(url: str, *, as_text: bool = False, retries: int = 4):
    """GET із файловим кешем і повторними спробами."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = _cache_path(url)
    if path.exists():
        payload = json.loads(path.read_text())
        return payload["body"]

    for attempt in range(retries):
        resp = _session.get(url, timeout=30)
        if resp.status_code == 429:
            time.sleep(2 ** attempt)
            continue
        resp.raise_for_status()
        body = resp.text if as_text else resp.json()
        path.write_text(json.dumps({"url": url, "body": body}, ensure_ascii=False))
        return body
    raise RuntimeError(f"Не вдалося отримати {url}")


# --- Esplora (mempool.space / btcscan.org) ---------------------------------

def block_hash_at_height(height: int) -> str:
    return get(f"{MEMPOOL}/block-height/{height}", as_text=True).strip()


def block(block_hash: str, base: str = MEMPOOL) -> dict:
    return get(f"{base}/block/{block_hash}")


def block_header_hex(block_hash: str) -> str:
    return get(f"{MEMPOOL}/block/{block_hash}/header", as_text=True).strip()


def block_txids(block_hash: str) -> list[str]:
    return get(f"{MEMPOOL}/block/{block_hash}/txids")


def block_txs(block_hash: str, start: int = 0) -> list[dict]:
    return get(f"{MEMPOOL}/block/{block_hash}/txs/{start}")


def block_at_timestamp(ts: int) -> dict:
    """Останній блок, видобутий не пізніше за ts (UNIX time)."""
    return get(f"{MEMPOOL}/v1/mining/blocks/timestamp/{ts}")


def difficulty_adjustments() -> list[list]:
    """Усі коригування складності: [timestamp, height, difficulty, ratio]."""
    return get(f"{MEMPOOL}/v1/mining/difficulty-adjustments/all")


# --- BlockCypher ----------------------------------------------------------

def blockcypher_block(height: int) -> dict:
    return get(f"{BLOCKCYPHER}/blocks/{height}?limit=1")
