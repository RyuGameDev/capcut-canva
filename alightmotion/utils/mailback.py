import asyncio
import random
import re
import time
from typing import Optional, List, Dict, Any
import httpx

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

def generate_indo_email(domain: str = 'ryudev.site') -> Dict[str, str]:
    """Menghasilkan email acak bernuansa Indonesia: 2 kata + nomor 1-99 @ domain."""
    first = random.choice(INDO_FIRST_NAMES)
    last = random.choice(INDO_LAST_NAMES)
    num = random.randint(1, 99)
    raw_local = f"{first}{last}{num}".lower()
    local_part = re.sub(r'[^a-z0-9]', '', raw_local)
    return {
        "local_part": local_part,
        "email": f"{local_part}@{domain.lstrip('@')}"
    }

class MailbackClient:
    """Client asinkron & sinkron untuk Temp-Mail API (Mailback) Railway."""

    def __init__(self, base_url: str, api_key: str = "anjaymabarcuy"):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.headers = {"x-api-key": api_key} if api_key else {}

    async def get_domains(self) -> List[str]:
        async with httpx.AsyncClient(headers=self.headers, timeout=10.0) as client:
            try:
                res = await client.get(f"{self.base_url}/api/domains")
                res.raise_for_status()
                data = res.json()
                if isinstance(data, list):
                    return [d.get("name") if isinstance(d, dict) else str(d) for d in data]
                if isinstance(data, dict):
                    domains = data.get("domains")
                    if isinstance(domains, list):
                        return [d.get("name") if isinstance(d, dict) else str(d) for d in domains]
                    if data.get("domain"):
                        return [str(data.get("domain"))]
                return ["ryudev.site"]
            except Exception:
                return ["ryudev.site"]

    async def create_custom_mailbox(self, local_part: str, domain: str = "ryudev.site") -> Dict[str, Any]:
        """Membuat mailbox custom di Mailback API."""
        async with httpx.AsyncClient(headers=self.headers, timeout=12.0) as client:
            clean_dom = domain.lstrip("@")
            try:
                res = await client.post(
                    f"{self.base_url}/api/mailboxes/custom",
                    json={"localPart": local_part, "domain": clean_dom}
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

            # Fallback ke endpoint random
            try:
                res_rand = await client.post(
                    f"{self.base_url}/api/mailboxes/random",
                    json={"domain": clean_dom}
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
                raise RuntimeError(f"Gagal membuat mailbox di Mailback: {e}")

        raise RuntimeError("Gagal membuat mailbox di Mailback service")

    async def wait_for_magic_link(
        self,
        mailbox_id: str,
        timeout_sec: int = 45,
        poll_interval_sec: float = 2.0
    ) -> str:
        """Menunggu email masuk dan mengekstrak Alight Creative / Firebase Magic Link."""
        start_time = time.time()
        async with httpx.AsyncClient(headers=self.headers, timeout=10.0) as client:
            while time.time() - start_time < timeout_sec:
                try:
                    res = await client.get(f"{self.base_url}/api/mailboxes/{mailbox_id}/emails")
                    if res.status_code == 200:
                        data = res.json()
                        emails = data.get("emails") if isinstance(data, dict) else (data if isinstance(data, list) else [])

                        for email in emails:
                            content_str = f"{email.get('subject', '')} {email.get('textBody', '') or email.get('text', '')} {email.get('htmlBody', '') or email.get('html', '')}"

                            # Regex format magic link Alight Creative / Firebase Auth
                            match = (
                                re.search(r'https?://[^\s"\'<>]+(?:oobCode|mode=signIn|alightcreative|alight-creative)[^\s"\'<>]*', content_str, re.IGNORECASE) or
                                re.search(r'https?://(?:alight-creative\.firebaseapp\.com|alightcreative\.com)[^\s"\'<>]*', content_str, re.IGNORECASE)
                            )
                            if match:
                                return match.group(0).replace("&amp;", "&")

                            # Jika belum ketemu di list, coba fetch detail email jika ada id
                            em_id = email.get("id") or email.get("_id")
                            if em_id:
                                try:
                                    r_det = await client.get(f"{self.base_url}/api/mailboxes/{mailbox_id}/emails/{em_id}")
                                    if r_det.status_code == 200:
                                        d_det = r_det.json().get("email", {})
                                        detail_str = f"{d_det.get('subject', '')} {d_det.get('textBody', '')} {d_det.get('htmlBody', '')}"
                                        match_det = (
                                            re.search(r'https?://[^\s"\'<>]+(?:oobCode|mode=signIn|alightcreative|alight-creative)[^\s"\'<>]*', detail_str, re.IGNORECASE) or
                                            re.search(r'https?://(?:alight-creative\.firebaseapp\.com|alightcreative\.com)[^\s"\'<>]*', detail_str, re.IGNORECASE)
                                        )
                                        if match_det:
                                            return match_det.group(0).replace("&amp;", "&")
                                except Exception:
                                    pass
                except Exception:
                    pass

                await asyncio.sleep(poll_interval_sec)

        raise TimeoutError(f"Timeout menunggu email aktivasi dari Alight Creative ({timeout_sec}s)")
