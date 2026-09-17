import email as _email_lib
import imaplib
import random
import re
import time
import requests

BASE_URL = "https://temp-mail-backend-production-0f7e.up.railway.app"
DEFAULT_DOMAIN = "ryudev.site"

INDO_FIRST_NAMES = [
    "budi", "aditya", "dimas", "rizky", "bayu", "fajar", "gilang", "hendra", "indra",
    "joko", "kevin", "lukman", "mahendra", "nugroho", "pratama", "rahmat", "satria",
    "taufik", "wahyu", "yusuf", "anisa", "citra", "dewi", "eka", "fitri", "gita",
    "indah", "lestari", "maya", "nita", "putri", "ratna", "sari", "tri", "wulan"
]

INDO_LAST_NAMES = [
    "santoso", "wijaya", "pratama", "saputra", "kurniawan", "hidayat", "nugraha",
    "wibowo", "setiawan", "ramadhan", "kusuma", "firmansyah", "perdana", "lesmana",
    "gunawan", "suryana", "utama", "sutrisno", "subagyo", "wicaksono", "budiman"
]

def generate_indonesian_local_part() -> str:
    """Menghasilkan nama lokal email format: [nama_depan][pemisah][nama_belakang][1-99]."""
    fn = random.choice(INDO_FIRST_NAMES)
    ln = random.choice(INDO_LAST_NAMES)
    num = random.randint(1, 99)
    sep = random.choice(["", ".", "_"])
    return f"{fn}{sep}{ln}{num}"

class MailbackClient:
    """Client untuk Temp-Mail API (Mailback) milik ryudev."""

    def __init__(self, api_key: str = "anjaymabarcuy"):
        self.api_key = api_key
        self.headers = {"x-api-key": api_key} if api_key else {}

    def get_domains(self) -> list:
        try:
            res = requests.get(f"{BASE_URL}/api/domains", headers=self.headers, timeout=10)
            res.raise_for_status()
            data = res.json()
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                return data.get("domains") or [data.get("domain")]
            return [DEFAULT_DOMAIN]
        except Exception:
            return [DEFAULT_DOMAIN]

    def create_mailbox(self, domain_name: str = DEFAULT_DOMAIN, custom_local_part: str = None) -> dict:
        domain = domain_name or DEFAULT_DOMAIN
        local_part = custom_local_part or generate_indonesian_local_part()

        try:
            res = requests.post(
                f"{BASE_URL}/api/mailboxes/custom",
                json={"localPart": local_part, "domain": domain},
                headers=self.headers,
                timeout=10
            )
            res.raise_for_status()
            data = res.json()
            mailbox = data.get("mailbox") or data
            return {
                "id": mailbox.get("id") or mailbox.get("_id"),
                "address": mailbox.get("address") or f"{local_part}@{domain}",
                "domain": domain,
                "localPart": local_part
            }
        except Exception:
            res = requests.post(
                f"{BASE_URL}/api/mailboxes/random",
                json={"domain": domain},
                headers=self.headers,
                timeout=10
            )
            res.raise_for_status()
            data = res.json()
            mailbox = data.get("mailbox") or data
            return {
                "id": mailbox.get("id") or mailbox.get("_id"),
                "address": mailbox.get("address") or f"{mailbox.get('localPart')}@{domain}",
                "domain": domain,
                "localPart": mailbox.get("localPart")
            }

    def get_mailbox_id_by_address(self, address: str) -> str | None:
        try:
            addr_clean = address.lower().strip()
            if "@" in addr_clean:
                lp, dom = addr_clean.split("@", 1)
            else:
                lp, dom = addr_clean, DEFAULT_DOMAIN
            res = requests.post(
                f"{BASE_URL}/api/mailboxes/custom",
                json={"localPart": lp, "domain": dom},
                headers=self.headers,
                timeout=10
            )
            if res.status_code in (200, 201):
                data = res.json()
                mb = data.get("mailbox") or data
                if isinstance(mb, dict):
                    return mb.get("id") or mb.get("_id")
        except Exception:
            pass
        return None

    def wait_for_otp(self, target_email: str, mailbox_id: str = None, timeout_sec: int = 90, poll_interval: int = 3) -> str:
        """Menunggu kode OTP 6 digit dari Canva."""
        mb_id = mailbox_id or self.get_mailbox_id_by_address(target_email)
        start_time = time.time()

        while time.time() - start_time < timeout_sec:
            try:
                if not mb_id:
                    mb_id = self.get_mailbox_id_by_address(target_email)

                if mb_id:
                    res = requests.get(f"{BASE_URL}/api/mailboxes/{mb_id}/emails", headers=self.headers, timeout=10)
                    if res.status_code == 200:
                        data = res.json()
                        emails = data.get("emails") if isinstance(data, dict) else (data if isinstance(data, list) else [])

                        for email in emails:
                            em_id = email.get("id") or email.get("_id")
                            content_str = f"{email.get('subject', '')}"
                            otp_match = re.search(r'\b\d{6}\b', content_str)
                            if otp_match:
                                return otp_match.group(0)

                            if em_id:
                                r_det = requests.get(f"{BASE_URL}/api/mailboxes/{mb_id}/emails/{em_id}", headers=self.headers, timeout=10)
                                if r_det.status_code == 200:
                                    d_det = r_det.json().get("email", {})
                                    full_body = f"{d_det.get('subject', '')} {d_det.get('textBody', '')} {d_det.get('htmlBody', '')}"
                                    otp_match = re.search(r'\b\d{6}\b', full_body)
                                    if otp_match:
                                        return otp_match.group(0)
            except Exception:
                pass

            time.sleep(poll_interval)

        raise TimeoutError(f"Timeout menunggu kode OTP Canva setelah {timeout_sec} detik")

def read_canva_code_imap(
    imap_user: str,
    imap_pass: str,
    target_email: str,
    imap_server: str = "imap.gmail.com",
    imap_port: int = 993,
    timeout: int = 90,
) -> str | None:
    """Fallback membaca kode OTP 6 digit dari IMAP standar (Gmail dll)."""
    if not imap_user or not imap_pass:
        return None
    deadline = time.time() + timeout
    last_ids: set = set()
    while time.time() < deadline:
        try:
            with imaplib.IMAP4_SSL(imap_server, imap_port) as mail:
                mail.login(imap_user, imap_pass)
                mail.select("INBOX")
                _, data = mail.search(None, f'(TO "{target_email}")')
                ids = data[0].split() if data[0] else []
                if not ids:
                    _, data = mail.search(None, "UNSEEN")
                    ids = data[0].split() if data[0] else []
                if not ids:
                    _, data = mail.search(None, "ALL")
                    all_ids = data[0].split() if data[0] else []
                    ids = all_ids[-10:]
                new_ids = [i for i in ids if i not in last_ids]
                last_ids.update(ids)
                for eid in reversed(new_ids[-5:]):
                    _, msg_data = mail.fetch(eid, "(RFC822)")
                    if not msg_data or not msg_data[0]:
                        continue
                    msg = _email_lib.message_from_bytes(msg_data[0][1])
                    to_field = (msg.get("To", "") or "") + (msg.get("Delivered-To", "") or "")
                    if target_email.lower() not in to_field.lower():
                        continue
                    body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() in ("text/plain", "text/html"):
                                try:
                                    body = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                                    break
                                except Exception:
                                    pass
                    else:
                        try:
                            body = msg.get_payload(decode=True).decode("utf-8", errors="ignore")
                        except Exception:
                            pass
                    codes = re.findall(r"\b(\d{6})\b", body)
                    if codes:
                        return codes[0]
        except Exception:
            pass
        time.sleep(3)
    return None
