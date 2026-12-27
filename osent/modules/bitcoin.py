"""Bitcoin address lookup via the Blockstream Esplora API."""

import hashlib

from osent import validators
from osent.http import fetch

ESPLORA_ADDRESS = "https://blockstream.info/api/address/{addr}"
ESPLORA_TXS = "https://blockstream.info/api/address/{addr}/txs"
BLOCKSTREAM_PAGE = "https://blockstream.info/address/{addr}"
MEMPOOL_PAGE = "https://mempool.space/address/{addr}"

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def scan(address, fetch_func=None):
    fetch_func = fetch_func or fetch
    if not validators.is_valid_btc(address):
        return {"error": "invalid_btc_address", "message": f"not a valid Bitcoin address: {address!r}"}

    result = {"address": address, "explorer_link": BLOCKSTREAM_PAGE.format(addr=address)}

    response = fetch_func(ESPLORA_ADDRESS.format(addr=address))
    if response["status"] is None:
        result.update({"status": "error", "message": response["message"]})
        return result
    if response.get("error") == "rate_limited":
        result.update({"status": "rate_limited", "message": "API rate limit reached"})
        return result
    if not response["ok"] or not response["json"]:
        result.update({
            "status": "not_found",
            "message": response.get("json", {}).get("error", f"HTTP {response['status']}") if isinstance(response.get("json"), dict) else f"HTTP {response['status']}",
        })
        return result

    data = response["json"]
    chain = data.get("chain_stats", {})
    mempool = data.get("mempool_stats", {})
    funded = chain.get("funded_txo_sum", 0)
    spent = chain.get("spent_txo_sum", 0)
    pending = max(mempool.get("funded_txo_sum", 0) - mempool.get("spent_txo_sum", 0), 0)
    tx_count = chain.get("tx_count", 0) + mempool.get("tx_count", 0)

    result.update({
        "status": "found",
        "chain": _detect_chain(address),
        "total_received_btc": _satoshi_to_btc(funded),
        "total_sent_btc": _satoshi_to_btc(spent),
        "final_balance_btc": _satoshi_to_btc(funded - spent + pending),
        "unconfirmed_balance_btc": _satoshi_to_btc(pending),
        "transaction_count": tx_count,
    })

    txs_response = fetch_func(ESPLORA_TXS.format(addr=address))
    result["recent_transactions"] = _parse_transactions(txs_response)
    result["mempool_link"] = MEMPOOL_PAGE.format(addr=address)
    return result


def _detect_chain(address):
    if address.startswith("bc1q"):
        return "SegWit (bech32 P2WPKH)"
    if address.startswith("bc1p"):
        return "Taproot (bech32m P2TR)"
    if address.startswith("3"):
        return "Legacy P2SH"
    return "Legacy P2PKH"


def _parse_transactions(response):
    if not response["ok"] or not isinstance(response["json"], list):
        return []
    transactions = []
    for tx in response["json"][:10]:
        total = sum(
            out.get("value", 0)
            for out in tx.get("vout", [])
        )
        transactions.append({
            "hash": tx.get("txid"),
            "time": tx.get("status", {}).get("block_time"),
            "size": tx.get("size"),
            "total_output_btc": _satoshi_to_btc(total),
            "confirmed": tx.get("status", {}).get("confirmed", False),
        })
    return transactions


def _satoshi_to_btc(value):
    return round(value / 1e8, 8)
