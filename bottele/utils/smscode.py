import asyncio
import os
import random
import time
import urllib.request
import json
from utils.logger import log

SMSCODE_API_KEY_DEFAULT = os.getenv("SMSCODE_API_KEY", "3f49897e8a85e2db6c819e41cc213e61be3885cd21bab3209e257637db281ea4")
SMSCODE_BASE_URL = "https://api.smscode.gg/v1"


def _make_request(url: str, method: str = "GET", body_data: dict | None = None, api_key: str | None = None) -> dict:
    key = api_key or SMSCODE_API_KEY_DEFAULT
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }
    if method == "POST" and body_data:
        idemp_key = f"idemp-{int(time.time()*1000)}-{random.randint(1000, 9999)}"
        headers["Idempotency-Key"] = idemp_key
        data_bytes = json.dumps(body_data).encode("utf-8")
    else:
        data_bytes = None

    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def find_dana_catalog_product_id(api_key: str | None = None) -> int:
    """Mencari product ID katalog DANA Indonesia di SMSCODE.GG (fallback default 488)."""
    try:
        key = api_key or SMSCODE_API_KEY_DEFAULT
        # 1. Country Indonesia
        res_countries = _make_request(f"{SMSCODE_BASE_URL}/catalog/countries", api_key=key)
        countries = res_countries.get("data", [])
        indo = next((c for c in countries if c.get("name", "").lower() == "indonesia" or c.get("code", "").upper() == "ID"), None)
        if not indo:
            return 488
        country_id = indo["id"]

        # 2. Service DANA
        res_services = _make_request(f"{SMSCODE_BASE_URL}/catalog/services?country_id={country_id}", api_key=key)
        services = res_services.get("data", [])
        dana_svc = next((s for s in services if "dana" in s.get("name", "").lower() or s.get("code", "").lower() == "dana"), None)
        if not dana_svc:
            return 488
        platform_id = dana_svc["id"]

        # 3. Products
        res_products = _make_request(f"{SMSCODE_BASE_URL}/catalog/products?country_id={country_id}", api_key=key)
        products = res_products.get("data", [])
        avail = [p for p in products if p.get("platform_id") == platform_id and p.get("available", 0) > 0]
        if not avail:
            return 488

        avail.sort(key=lambda x: float(x.get("price", 999)))
        sel = avail[0]
        return int(sel.get("catalog_product_id") or sel.get("id") or 488)
    except Exception:
        return 488


async def order_smscode_number(api_key: str | None = None) -> tuple[str, str]:
    """Memesan nomor virtual Nokos DANA baru dari SMSCODE.GG. Mengembalikan tuple (order_id, phone_number_without_62)."""
    key = api_key or SMSCODE_API_KEY_DEFAULT
    catalog_product_id = find_dana_catalog_product_id(key)

    body = {
        "catalog_product_id": catalog_product_id,
        "quantity": 1
    }

    loop = asyncio.get_event_loop()
    res = await loop.run_in_executor(None, lambda: _make_request(f"{SMSCODE_BASE_URL}/orders/create", method="POST", body_data=body, api_key=key))

    if not res.get("success"):
        err_msg = res.get("error", {}).get("message") or "Gagal membuat order Nokos"
        raise Exception(err_msg)

    data = res.get("data") or res
    orders = data.get("orders") or []
    if not orders:
        raise Exception("Response order Nokos kosong")

    order = orders[0]
    order_id = str(order["id"])
    raw_num = str(order["phone_number"]).strip()

    if raw_num.startswith("+62"):
        raw_num = raw_num[3:]
    elif raw_num.startswith("62"):
        raw_num = raw_num[2:]

    return order_id, raw_num


async def get_smscode_otp(order_id: str, api_key: str | None = None, timeout_sec: int = 120) -> str:
    """Polling kode OTP DANA 6-digit."""
    key = api_key or SMSCODE_API_KEY_DEFAULT
    deadline = time.time() + timeout_sec
    loop = asyncio.get_event_loop()

    while time.time() < deadline:
        try:
            res = await loop.run_in_executor(None, lambda: _make_request(f"{SMSCODE_BASE_URL}/orders/{order_id}", api_key=key))
            data = res.get("data") or res.get("order") or res
            order_obj = data.get("orders")[0] if isinstance(data, dict) and data.get("orders") else data

            if isinstance(order_obj, dict):
                otp = order_obj.get("otp_code")
                if otp:
                    return str(otp).strip()
                status = order_obj.get("status", "").upper()
                if status in ("EXPIRED", "CANCELLED", "FAILED"):
                    raise Exception(f"Order status terminal: {status}")
        except Exception as e:
            if "terminal" in str(e).lower():
                raise e

        await asyncio.sleep(5)

    raise Exception(f"Timeout {timeout_sec}s menunggu OTP SMS")


async def cancel_smscode_order(order_id: str, api_key: str | None = None) -> bool:
    """Membatalkan order nomor SMSCODE.GG."""
    key = api_key or SMSCODE_API_KEY_DEFAULT
    try:
        loop = asyncio.get_event_loop()
        res = await loop.run_in_executor(None, lambda: _make_request(f"{SMSCODE_BASE_URL}/orders/cancel", method="POST", body_data={"id": order_id}, api_key=key))
        return bool(res.get("success") or (res.get("data") and res["data"].get("success")))
    except Exception:
        return False


async def finish_smscode_order(order_id: str, api_key: str | None = None) -> bool:
    """Menyelesaikan order nomor SMSCODE.GG setelah OTP berhasil dipakai."""
    key = api_key or SMSCODE_API_KEY_DEFAULT
    try:
        loop = asyncio.get_event_loop()
        res = await loop.run_in_executor(None, lambda: _make_request(f"{SMSCODE_BASE_URL}/orders/finish", method="POST", body_data={"id": order_id}, api_key=key))
        return bool(res.get("success") or (res.get("data") and res["data"].get("success")))
    except Exception:
        return False
