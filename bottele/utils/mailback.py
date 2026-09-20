import time
import re
import random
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
    """Menghasilkan nama lokal email format: [nama_depan][pemisah][nama_belakang][1-99].
    Contoh: budi.santoso42, adityawijaya15, dimas_saputra88
    """
    fn = random.choice(INDO_FIRST_NAMES)
    ln = random.choice(INDO_LAST_NAMES)
    num = random.randint(1, 99)
    sep = random.choice(["", ".", "_"])
    return f"{fn}{sep}{ln}{num}"

class MailbackClient:
    """Python Client for Mailback Temp-Mail API (mailback3.ryudev.site / Railway)."""

    def __init__(self, api_key: str = "anjaymabarcuy"):
        self.api_key = api_key
        self.headers = {"x-api-key": api_key} if api_key else {}

    def get_domains(self) -> list:
        """Mengambil daftar domain aktif dari Mailback API."""
        try:
            res = requests.get(f"{BASE_URL}/api/domains", headers=self.headers, timeout=10)
            res.raise_for_status()
            data = res.json()
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                if "domains" in data:
                    return data["domains"]
                if "domain" in data:
                    return [data["domain"]]
            raise Exception("Format response domain tidak dikenal")
        except Exception as e:
            print(f"[Mailback] Error get_domains: {e}")
            raise

    def create_mailbox(self, domain_name: str = DEFAULT_DOMAIN, custom_local_part: str = None) -> dict:
        """Membuat mailbox kustom dengan nama Indonesia (2 kata + angka 1-99) & domain ryudev.site."""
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
        except Exception as err:
            print(f"[Mailback] Custom creation fallback for {local_part}: {err}")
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
        """Mencari ID mailbox berdasarkan alamat email melalui POST /api/mailboxes/custom."""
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
                    mb_id = mb.get("id") or mb.get("_id")
                    if mb_id:
                        return mb_id
        except Exception as e:
            print(f"[Mailback] Warning get_mailbox_id_by_address: {e}")
        return None

    def wait_for_otp(self, mailbox_id: str, timeout_sec: int = 60, poll_interval: int = 3) -> str:
        """Mengecek inbox mailbox secara berkala hingga 6-digit OTP ditemukan."""
        start_time = time.time()
        print(f"[Mailback] Polling OTP untuk Mailbox ID: {mailbox_id}...")

        while time.time() - start_time < timeout_sec:
            try:
                res = requests.get(f"{BASE_URL}/api/mailboxes/{mailbox_id}/emails", headers=self.headers, timeout=10)
                if res.status_code == 200:
                    data = res.json()
                    emails = data.get("emails") if isinstance(data, dict) else (data if isinstance(data, list) else [])

                    for email in emails:
                        em_id = email.get("id") or email.get("_id")
                        content_str = f"{email.get('subject', '')}"
                        otp_match = re.search(r'\b\d{6}\b', content_str)
                        if otp_match:
                            otp = otp_match.group(0)
                            print(f"[Mailback] OTP Berhasil Diterima dari Subject: {otp}")
                            return otp

                        # Cek detail jika belum ketemu di subject
                        if em_id:
                            r_det = requests.get(f"{BASE_URL}/api/mailboxes/{mailbox_id}/emails/{em_id}", headers=self.headers, timeout=10)
                            if r_det.status_code == 200:
                                d_det = r_det.json().get("email", {})
                                full_body = f"{d_det.get('subject', '')} {d_det.get('textBody', '')} {d_det.get('htmlBody', '')}"
                                otp_match = re.search(r'\b\d{6}\b', full_body)
                                if otp_match:
                                    otp = otp_match.group(0)
                                    print(f"[Mailback] OTP Berhasil Diterima dari Body: {otp}")
                                    return otp
            except Exception as e:
                print(f"[Mailback] Polling warning: {e}")

            time.sleep(poll_interval)

        raise Exception(f"Timeout menunggu kode OTP setelah {timeout_sec} detik")

    def wait_for_reset_link(self, target_email: str, mailbox_id: str = None, timeout_sec: int = 120, poll_interval: int = 4) -> str | None:
        """Mengecek inbox Mailback untuk link reset password CapCut."""
        mb_id = mailbox_id or self.get_mailbox_id_by_address(target_email)
        start_time = time.time()
        print(f"[Mailback] Polling Link Reset Password CapCut untuk {target_email} (Mailbox ID: {mb_id})...")

        while time.time() - start_time < timeout_sec:
            try:
                if not mb_id:
                    mb_id = self.get_mailbox_id_by_address(target_email)

                if mb_id:
                    url = f"{BASE_URL}/api/mailboxes/{mb_id}/emails"
                    res = requests.get(url, headers=self.headers, timeout=10)
                    if res.status_code == 200:
                        data = res.json()
                        emails = data.get("emails") if isinstance(data, dict) else (data if isinstance(data, list) else [])

                        for email_obj in emails:
                            em_id = email_obj.get("id") or email_obj.get("_id")
                            subject = str(email_obj.get("subject", "")).lower()

                            # Jika email terkait reset password atau capcut, fetch detail email
                            if em_id and any(kw in subject for kw in ("reset", "password", "capcut")):
                                r_det = requests.get(f"{BASE_URL}/api/mailboxes/{mb_id}/emails/{em_id}", headers=self.headers, timeout=10)
                                if r_det.status_code == 200:
                                    d_det = r_det.json().get("email", {})
                                    body_text = str(d_det.get("textBody", "")) or str(d_det.get("text", ""))
                                    body_html = str(d_det.get("htmlBody", "")) or str(d_det.get("html", ""))
                                    body_all = body_text + " " + body_html

                                    # Regex cari URL reset password CapCut
                                    direct = re.findall(
                                        r'(https?://(?:www\.)?capcut\.com/forget-password\?[^\s<>"\'\\)]+)',
                                        body_all,
                                        re.IGNORECASE,
                                    )
                                    if direct:
                                        link = max(direct, key=len).replace("&amp;", "&").rstrip(".,;)>\"'")
                                        print(f"[Mailback] Link Reset Password Berhasil Ditemukan: {link[:70]}...")
                                        return link

                                    if body_html:
                                        hrefs = re.findall(r"""href=["'](https?://[^"']+)["']""", body_html, re.IGNORECASE)
                                        for href in hrefs:
                                            u = href.replace("&amp;", "&").rstrip(".,;)>\"'")
                                            if "capcut" in u.lower() and any(kw in u.lower() for kw in ("forget", "reset", "password", "token")):
                                                print(f"[Mailback] Link Reset Password (HTML) Berhasil Ditemukan: {u[:70]}...")
                                                return u
            except Exception as e:
                print(f"[Mailback] Warning polling link reset: {e}")

            time.sleep(poll_interval)

        return None
