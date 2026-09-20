import os
import re
import time
import random
import asyncio
import logging
from datetime import datetime
from typing import Callable, Awaitable, Optional, Dict, Any, List
import httpx

from bot_config.settings import (
    AMPRO_API_BASE,
    AMPRO_API_KEY,
    DEFAULT_MAILBACK_DOMAIN,
    MAILBACK_API_KEY,
)

logger = logging.getLogger(__name__)

# Daftar Nama Indonesia untuk Alight Motion Generator
INDO_FIRST_NAMES = [
    'budi', 'joko', 'agung', 'bayu', 'dani', 'rizky', 'aditya', 'fajar', 'gilang', 'hendra',
    'indra', 'kevin', 'lukman', 'mahendra', 'naufal', 'pratama', 'rahmat', 'satria', 'taufik',
    'wahyu', 'yudi', 'zidan', 'anisa', 'bunga', 'citra', 'dewi', 'elena', 'fitri', 'gita',
    'hana', 'indah', 'jessica', 'kartika', 'lestari', 'maya', 'nuria', 'putri', 'ratna', 'sari',
    'tania', 'wulan', 'yulia', 'dimas', 'bagus', 'alfin', 'arief', 'bagas', 'candra', 'donny'
]

INDO_LAST_NAMES = [
    'santoso', 'wijaya', 'saputra', 'hidayat', 'nugroho', 'susanto', 'kurniawan', 'wibowo',
    'pratama', 'setiawan', 'utomo', 'firmansyah', 'ramadhan', 'hidayatullah', 'lesmana', 'subakti',
    'perdana', 'kusuma', 'adams', 'maharani', 'lestari', 'rahmawati', 'syahputra', 'hakim',
    'prasetya', 'hadi', 'firmansyah', 'wibisono', 'purnomo', 'syah', 'subrata', 'subagyo'
]

def generate_indo_email(domain: str = DEFAULT_MAILBACK_DOMAIN) -> Dict[str, str]:
    first = random.choice(INDO_FIRST_NAMES)
    last = random.choice(INDO_LAST_NAMES)
    num = random.randint(1, 99)
    raw_local = f"{first}{last}{num}".lower()
    local_part = re.sub(r'[^a-z0-9]', '', raw_local)
    clean_dom = domain.strip().lstrip("@")
    return {
        "local_part": local_part,
        "email": f"{local_part}@{clean_dom}"
    }

class AlightMotionBridge:
    MAILBACK_BASE_URL = os.getenv("MAILBACK_BASE_URL", "https://temp-mail-backend-production-0f7e.up.railway.app").rstrip("/")

    @classmethod
    def _get_headers(cls) -> dict:
        key = MAILBACK_API_KEY
        return {"x-api-key": key} if key else {}

    @classmethod
    async def create_mailbox(cls, client: httpx.AsyncClient, local_part: str, domain: str) -> Dict[str, Any]:
        clean_dom = domain.strip().lstrip("@")
        headers = cls._get_headers()
        try:
            res = await client.post(
                f"{cls.MAILBACK_BASE_URL}/api/mailboxes/custom",
                json={"localPart": local_part, "domain": clean_dom},
                headers=headers,
                timeout=12.0
            )
            if res.status_code in (200, 201):
                data = res.json()
                mb = data.get("mailbox") or data
                return {
                    "id": mb.get("id") or mb.get("_id"),
                    "address": mb.get("address") or f"{local_part}@{clean_dom}",
                    "localPart": mb.get("localPart") or local_part,
                    "domain": mb.get("domain") or clean_dom
                }
        except Exception:
            pass

        # Fallback ke random endpoint
        try:
            res_rand = await client.post(
                f"{cls.MAILBACK_BASE_URL}/api/mailboxes/random",
                json={"domain": clean_dom},
                headers=headers,
                timeout=12.0
            )
            if res_rand.status_code in (200, 201):
                data = res_rand.json()
                mb = data.get("mailbox") or data
                return {
                    "id": mb.get("id") or mb.get("_id"),
                    "address": mb.get("address") or f"{mb.get('localPart')}@{clean_dom}",
                    "localPart": mb.get("localPart"),
                    "domain": mb.get("domain") or clean_dom
                }
        except Exception as e:
            raise RuntimeError(f"Gagal membuat mailbox Mailback: {e}")

        raise RuntimeError("Gagal membuat mailbox di server Mailback")

    @classmethod
    async def wait_for_magic_link(cls, client: httpx.AsyncClient, mailbox_id: str, timeout_sec: int = 45, poll_interval: float = 2.0) -> str:
        headers = cls._get_headers()
        start = time.time()
        while time.time() - start < timeout_sec:
            try:
                res = await client.get(
                    f"{cls.MAILBACK_BASE_URL}/api/mailboxes/{mailbox_id}/emails",
                    headers=headers,
                    timeout=10.0
                )
                if res.status_code == 200:
                    data = res.json()
                    emails = data.get("emails") if isinstance(data, dict) else (data if isinstance(data, list) else [])
                    for em in emails:
                        content_str = f"{em.get('subject', '')} {em.get('textBody', '') or em.get('text', '')} {em.get('htmlBody', '') or em.get('html', '')}"
                        match = (
                            re.search(r'https?://[^\s"\'<>]+(?:oobCode|mode=signIn|alightcreative|alight-creative)[^\s"\'<>]*', content_str, re.IGNORECASE) or
                            re.search(r'https?://(?:alight-creative\.firebaseapp\.com|alightcreative\.com)[^\s"\'<>]*', content_str, re.IGNORECASE)
                        )
                        if match:
                            return match.group(0).replace("&amp;", "&")

                        em_id = em.get("id") or em.get("_id")
                        if em_id:
                            try:
                                r_det = await client.get(
                                    f"{cls.MAILBACK_BASE_URL}/api/mailboxes/{mailbox_id}/emails/{em_id}",
                                    headers=headers,
                                    timeout=10.0
                                )
                                if r_det.status_code == 200:
                                    d_det = r_det.json().get("email", {})
                                    detail_str = f"{d_det.get('subject', '')} {d_det.get('textBody', '')} {d_det.get('htmlBody', '')}"
                                    m_det = (
                                        re.search(r'https?://[^\s"\'<>]+(?:oobCode|mode=signIn|alightcreative|alight-creative)[^\s"\'<>]*', detail_str, re.IGNORECASE) or
                                        re.search(r'https?://(?:alight-creative\.firebaseapp\.com|alightcreative\.com)[^\s"\'<>]*', detail_str, re.IGNORECASE)
                                    )
                                    if m_det:
                                        return m_det.group(0).replace("&amp;", "&")
                            except Exception:
                                pass
            except Exception:
                pass
            await asyncio.sleep(poll_interval)

        raise TimeoutError(f"Timeout menunggu email Alight Creative ({timeout_sec}s)")

    @classmethod
    async def call_send_api(cls, client: httpx.AsyncClient, email: str) -> Dict[str, Any]:
        url = f"{AMPRO_API_BASE}/api/am?action=send&apikey={AMPRO_API_KEY}&email={httpx.URL(email)}"
        try:
            res = await client.get(url, timeout=20.0)
            if res.status_code == 200:
                return res.json()
            return {"status": False, "error": f"HTTP {res.status_code}: {res.text}"}
        except Exception as e:
            return {"status": False, "error": str(e) or "Gagal menghubungi server aktivasi AM"}

    @classmethod
    async def call_verif_api(cls, client: httpx.AsyncClient, email: str, magic_link: str) -> Dict[str, Any]:
        clean_url = magic_link.replace("&amp;", "&").strip()
        target_url = f"{AMPRO_API_BASE}/api/am"
        params = {
            "action": "verif",
            "apikey": AMPRO_API_KEY,
            "email": email,
            "url": clean_url
        }
        try:
            res = await client.get(target_url, params=params, timeout=25.0)
            if res.status_code == 200:
                return res.json()
            return {"status": False, "error": f"HTTP {res.status_code}: {res.text}"}
        except Exception as e:
            return {"status": False, "error": str(e) or "Gagal memverifikasi Magic Link"}

    @classmethod
    async def generate_single_account(
        cls,
        domain: str = DEFAULT_MAILBACK_DOMAIN,
        notify_cb: Optional[Callable[[str], Awaitable[None]]] = None,
    ) -> tuple[bool, Optional[Dict[str, Any]], str]:
        """Menghasilkan 1 akun Alight Motion Pro 1 Tahun secara otomatis."""
        em_info = generate_indo_email(domain)
        local_part = em_info["local_part"]
        email_addr = em_info["email"]
        tempmail_url = f"https://tempmail.ryudev.id/{email_addr}"

        async with httpx.AsyncClient(timeout=35.0) as client:
            try:
                if notify_cb:
                    await notify_cb(f"Mendaftarkan mailbox: `{email_addr}`...")
                mb = await cls.create_mailbox(client, local_part, domain)
                mb_id = mb["id"]
                mb_addr = mb["address"]

                if notify_cb:
                    await notify_cb(f"Mengirim Magic Link aktivasi ke `{mb_addr}`...")
                send_res = await cls.call_send_api(client, mb_addr)
                if not send_res.get("status"):
                    err = send_res.get("error") or send_res.get("message") or "Gagal mengirim link aktivasi Alight Creative."
                    return False, None, err

                if notify_cb:
                    await notify_cb("Menunggu email Magic Link dari Alight Creative...")
                magic_link = await cls.wait_for_magic_link(client, mb_id, timeout_sec=45)

                if notify_cb:
                    await notify_cb("Memverifikasi Magic Link Alight Motion Pro 1 Tahun...")
                verif_res = await cls.call_verif_api(client, mb_addr, magic_link)

                if verif_res.get("status"):
                    res_data = {
                        "email": mb_addr,
                        "tempmail_url": tempmail_url,
                        "magic_link": magic_link,
                        "verif_data": verif_res.get("data", {}),
                        "quick_format": f"{mb_addr}|{tempmail_url}",
                    }
                    return True, res_data, ""
                else:
                    err = verif_res.get("error") or verif_res.get("message") or "Gagal verifikasi Magic Link."
                    return False, None, err

            except Exception as e:
                logger.error(f"Error single account AM: {e}", exc_info=True)
                return False, None, str(e)

    @classmethod
    async def generate_mass_accounts(
        cls,
        count: int,
        concurrency: int = 5,
        domain: str = DEFAULT_MAILBACK_DOMAIN,
        notify_cb: Optional[Callable[[str], Awaitable[None]]] = None,
    ) -> tuple[bool, Optional[Dict[str, Any]], str]:
        """Menghasilkan sejumlah akun Alight Motion Pro secara paralel (Multi-Worker)."""
        concurrency = max(1, min(concurrency, 10))
        sem = asyncio.Semaphore(concurrency)
        success_list: List[Dict[str, Any]] = []
        failed_list: List[Dict[str, Any]] = []
        lock = asyncio.Lock()
        processed = 0

        async def worker(idx: int):
            nonlocal processed
            async with sem:
                em_info = generate_indo_email(domain)
                local_part = em_info["local_part"]
                email_addr = em_info["email"]
                tempmail_url = f"https://tempmail.ryudev.id/{email_addr}"

                async with httpx.AsyncClient(timeout=35.0) as client:
                    try:
                        mb = await cls.create_mailbox(client, local_part, domain)
                        mb_id = mb["id"]
                        mb_addr = mb["address"]

                        send_res = await cls.call_send_api(client, mb_addr)
                        if not send_res.get("status"):
                            err = send_res.get("error") or "Gagal kirim link"
                            async with lock:
                                processed += 1
                                failed_list.append({"email": mb_addr, "reason": err})
                            return

                        magic_link = await cls.wait_for_magic_link(client, mb_id, timeout_sec=40)
                        verif_res = await cls.call_verif_api(client, mb_addr, magic_link)

                        async with lock:
                            processed += 1
                            if verif_res.get("status"):
                                success_list.append({
                                    "email": mb_addr,
                                    "tempmail_url": tempmail_url,
                                    "quick_format": f"{mb_addr}|{tempmail_url}",
                                    "verif_data": verif_res.get("data", {}),
                                })
                            else:
                                err = verif_res.get("error") or "Gagal verifikasi"
                                failed_list.append({"email": mb_addr, "reason": err})

                            if notify_cb and (processed % 2 == 0 or processed == count):
                                await notify_cb(f"Progres Mass AM Pro: {processed}/{count} Akun (Sukses: {len(success_list)}, Gagal: {len(failed_list)})")

                    except Exception as ex:
                        async with lock:
                            processed += 1
                            failed_list.append({"email": email_addr, "reason": str(ex)})

        if notify_cb:
            await notify_cb(f"Memulai Mass Generate {count} Akun AM Pro (Concurrency: {concurrency} Worker)...")

        tasks = [worker(i) for i in range(1, count + 1)]
        await asyncio.gather(*tasks)

        if not success_list:
            last_err = failed_list[0]["reason"] if failed_list else "Semua akun gagal digenerate."
            return False, None, f"Semua akun gagal diproses ({last_err})"

        result_payload = {
            "total_requested": count,
            "success_count": len(success_list),
            "failed_count": len(failed_list),
            "success_list": success_list,
            "failed_list": failed_list,
        }
        return True, result_payload, ""

    @classmethod
    async def send_manual_magic_link(cls, email: str, notify_cb: Optional[Callable[[str], Awaitable[None]]] = None) -> tuple[bool, str]:
        async with httpx.AsyncClient(timeout=25.0) as client:
            if notify_cb:
                await notify_cb(f"Mengirim Magic Link Alight Creative ke `{email}`...")
            res = await cls.call_send_api(client, email)
            if res.get("status"):
                return True, "Magic link berhasil dikirim! Silakan periksa inbox/spam email Anda."
            err = res.get("error") or res.get("message") or "Gagal mengirim Magic Link"
            return False, err

    @classmethod
    async def verify_manual_magic_link(
        cls,
        email: str,
        magic_link: str,
        notify_cb: Optional[Callable[[str], Awaitable[None]]] = None,
    ) -> tuple[bool, Optional[Dict[str, Any]], str]:
        async with httpx.AsyncClient(timeout=25.0) as client:
            if notify_cb:
                await notify_cb(f"Memverifikasi status Alight Motion Pro untuk `{email}`...")
            res = await cls.call_verif_api(client, email, magic_link)
            if res.get("status"):
                return True, res.get("data", {}), ""
            err = res.get("error") or res.get("message") or "Gagal verifikasi Magic Link"
            return False, None, err
