"""Завдання 3. Аналіз структури блоку Bitcoin.

Скрипт:
  1. отримує блок через кілька block explorer'ів (mempool.space, btcscan.org,
     BlockCypher) і порівнює атрибути;
  2. завантажує «сирий» 80-байтний заголовок і розбирає його на поля;
  3. перевіряє Proof-of-Work: SHA256d(header) <= target(nBits);
  4. перераховує Merkle root із txid усіх транзакцій блоку;
  5. перевіряє зв'язок із попереднім блоком (hashPrevBlock);
  6. аналізує coinbase-транзакцію (винагорода майнера).

Результат зберігається у data/block_structure.json.
"""

from __future__ import annotations

import hashlib
import json
import struct
from datetime import datetime, timezone

import btc_api as api

BLOCK_HEIGHT = 900_000
MAX_TARGET = 0x00FFFF * 256 ** (0x1D - 3)  # target при difficulty = 1 (genesis)
SAT = 100_000_000


def sha256d(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def bits_to_target(bits: int) -> int:
    exponent = bits >> 24
    mantissa = bits & 0x00FFFFFF
    return mantissa * 256 ** (exponent - 3)


def parse_header(header: bytes) -> dict:
    assert len(header) == 80, "заголовок блоку має займати рівно 80 байт"
    version, = struct.unpack_from("<I", header, 0)
    prev_hash = header[4:36][::-1].hex()
    merkle_root = header[36:68][::-1].hex()
    timestamp, bits, nonce = struct.unpack_from("<III", header, 68)
    return {
        "version": version,
        "prev_block_hash": prev_hash,
        "merkle_root": merkle_root,
        "timestamp": timestamp,
        "bits": bits,
        "nonce": nonce,
    }


def merkle_root(txids: list[str]) -> str:
    """Обчислення кореня дерева Меркла (txid подаються у звичному big-endian)."""
    level = [bytes.fromhex(t)[::-1] for t in txids]
    depth = 0
    while len(level) > 1:
        if len(level) % 2:  # непарна кількість — дублюємо останній вузол
            level.append(level[-1])
        level = [sha256d(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
        depth += 1
    return level[0][::-1].hex(), depth


def leading_zero_bits(h: int) -> int:
    return 256 - h.bit_length()


def main() -> dict:
    block_hash = api.block_hash_at_height(BLOCK_HEIGHT)
    blk = api.block(block_hash)
    blk_btcscan = api.block(block_hash, base=api.BTCSCAN)
    blk_cypher = api.blockcypher_block(BLOCK_HEIGHT)

    # --- 1. Розбір заголовка -------------------------------------------------
    header = bytes.fromhex(api.block_header_hex(block_hash))
    fields = parse_header(header)
    computed_hash = sha256d(header)[::-1].hex()

    # --- 2. Proof-of-Work ---------------------------------------------------
    target = bits_to_target(fields["bits"])
    hash_int = int(computed_hash, 16)
    difficulty = MAX_TARGET / target

    # --- 3. Merkle root -------------------------------------------------------
    txids = api.block_txids(block_hash)
    computed_merkle, tree_depth = merkle_root(txids)

    # --- 4. Зв'язок із попереднім блоком --------------------------------------
    prev_hash_api = api.block_hash_at_height(BLOCK_HEIGHT - 1)

    # --- 5. Coinbase-транзакція ----------------------------------------------
    coinbase = api.block_txs(block_hash)[0]
    halvings = BLOCK_HEIGHT // 210_000
    subsidy = (50 * SAT) >> halvings
    coinbase_out = sum(v["value"] for v in coinbase["vout"])
    fees = coinbase_out - subsidy

    version = fields["version"]
    result = {
        "height": BLOCK_HEIGHT,
        "hash": block_hash,
        "header_hex": header.hex(),
        "header_fields": fields,
        "version_hex": f"0x{version:08x}",
        "version_bip9_prefix": f"{version >> 29:03b}",
        "time_utc": datetime.fromtimestamp(fields["timestamp"], timezone.utc).isoformat(),
        "median_time_utc": datetime.fromtimestamp(blk["mediantime"], timezone.utc).isoformat(),
        "bits_hex": f"0x{fields['bits']:08x}",
        "target_hex": f"{target:064x}",
        "difficulty_computed": difficulty,
        "difficulty_api": blk["difficulty"],
        "hash_computed": computed_hash,
        "hash_matches": computed_hash == block_hash,
        "pow_valid": hash_int <= target,
        "hash_leading_zero_bits": leading_zero_bits(hash_int),
        "target_leading_zero_bits": leading_zero_bits(target),
        "expected_hashes": 2 ** 256 / (target + 1),
        "tx_count": blk["tx_count"],
        "size": blk["size"],
        "weight": blk["weight"],
        "vsize": blk_cypher.get("vsize"),
        "merkle_root_api": blk["merkle_root"],
        "merkle_root_computed": computed_merkle,
        "merkle_matches": computed_merkle == blk["merkle_root"] == fields["merkle_root"],
        "merkle_tree_depth": tree_depth,
        "prev_hash_matches": fields["prev_block_hash"] == prev_hash_api == blk["previousblockhash"],
        "coinbase_txid": coinbase["txid"],
        "coinbase_script_hex": coinbase["vin"][0]["scriptsig"],
        "coinbase_outputs_sat": coinbase_out,
        "subsidy_sat": subsidy,
        "fees_sat": fees,
        "fees_blockcypher_sat": blk_cypher.get("fees"),
        "explorers_agree": all(
            [
                blk_btcscan["merkle_root"] == blk_cypher["mrkl_root"] == blk["merkle_root"],
                blk_btcscan["nonce"] == blk_cypher["nonce"] == blk["nonce"] == fields["nonce"],
                blk_btcscan["bits"] == blk_cypher["bits"] == blk["bits"] == fields["bits"],
                blk_btcscan["tx_count"] == blk_cypher["n_tx"] == blk["tx_count"],
            ]
        ),
        "blockcypher_relayed_by": blk_cypher.get("relayed_by"),
        "blockcypher_received_time": blk_cypher.get("received_time"),
    }

    out = api.ROOT / "data" / "block_structure.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False))

    print(f"Блок #{BLOCK_HEIGHT}: {block_hash}")
    for k in ("version_hex", "time_utc", "bits_hex", "nonce", "tx_count", "size", "weight"):
        print(f"  {k:24s} {result.get(k, fields.get(k))}")
    print(f"  target                   {result['target_hex']}")
    print(f"  difficulty (обч./API)    {difficulty:,.1f} / {blk['difficulty']:,.1f}")
    print(f"  SHA256d(header)==hash    {result['hash_matches']}")
    print(f"  hash <= target (PoW)     {result['pow_valid']}  "
          f"(нульових біт: {result['hash_leading_zero_bits']} / {result['target_leading_zero_bits']})")
    print(f"  Merkle root збігається   {result['merkle_matches']} (глибина дерева {tree_depth})")
    print(f"  hashPrevBlock коректний  {result['prev_hash_matches']}")
    print(f"  Coinbase: {coinbase_out / SAT} BTC = {subsidy / SAT} субсидія + {fees / SAT} комісії")
    print(f"  Дані explorer'ів збігаються: {result['explorers_agree']}")
    return result


if __name__ == "__main__":
    main()
