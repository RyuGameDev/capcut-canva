import uuid
import logging
from datetime import datetime
from bot_database.connection import get_database
from bot_database.models import create_user_document, default_user_settings

logger = logging.getLogger(__name__)

class DatabaseRepository:
    def __init__(self):
        self.db = get_database()
        self.users = self.db["users"]
        self.transactions = self.db["transactions"]
        self.tasks = self.db["tasks"]

    async def get_or_create_user(self, user_id: int, username: str | None = None, first_name: str | None = None) -> dict:
        """Mengambil data user atau membuat data baru jika belum terdaftar."""
        user = await self.users.find_one({"user_id": user_id})
        if not user:
            user = create_user_document(user_id, username, first_name)
            await self.users.insert_one(user)
            logger.info(f"User baru dibuat di database: ID {user_id} (@{username})")
        else:
            # Perbarui username atau first_name jika berubah
            updates = {}
            if username and user.get("username") != username:
                updates["username"] = username
            if first_name and user.get("first_name") != first_name:
                updates["first_name"] = first_name
            # Pastikan field settings ada
            if "settings" not in user:
                updates["settings"] = default_user_settings()
            if updates:
                updates["updated_at"] = datetime.utcnow()
                await self.users.update_one({"user_id": user_id}, {"$set": updates})
                user = await self.users.find_one({"user_id": user_id})
        return user

    async def get_user(self, user_id: int) -> dict | None:
        return await self.users.find_one({"user_id": user_id})

    async def get_user_credits(self, user_id: int) -> int:
        user = await self.users.find_one({"user_id": user_id}, {"credits": 1})
        if user:
            return user.get("credits", 0)
        return 0

    async def set_user_engine(self, user_id: int, engine_name: str):
        """Mengatur pilihan engine aktif pengguna ('capcut' atau 'canva')."""
        await self.users.update_one(
            {"user_id": user_id},
            {"$set": {"engine": engine_name, "updated_at": datetime.utcnow()}}
        )

    async def get_user_engine(self, user_id: int) -> str:
        user = await self.users.find_one({"user_id": user_id}, {"engine": 1})
        if user and user.get("engine"):
            return user.get("engine")
        return "capcut"

    async def get_user_settings(self, user_id: int) -> dict:
        user = await self.users.find_one({"user_id": user_id}, {"settings": 1})
        if user and "settings" in user:
            base = default_user_settings()
            base.update(user["settings"])
            return base
        return default_user_settings()

    async def update_user_setting(self, user_id: int, key: str, value: any):
        """Memperbarui salah satu preferensi pengaturan mandiri pengguna."""
        await self.users.update_one(
            {"user_id": user_id},
            {"$set": {f"settings.{key}": value, "updated_at": datetime.utcnow()}}
        )

    async def deduct_credits_atomic(
        self,
        user_id: int,
        amount: int,
        task_type: str,
        engine: str,
        details: dict | None = None
    ) -> tuple[bool, str, str]:
        """
        Memotong credit secara atomik. Jika saldo tidak cukup, gagal.
        Mengembalikan tuple: (is_success, tx_id, error_message)
        """
        tx_id = f"TX-{uuid.uuid4().hex[:12].upper()}"
        
        # Atomic update dengan find_one_and_update
        updated_user = await self.users.find_one_and_update(
            {"user_id": user_id, "credits": {"$gte": amount}},
            {"$inc": {"credits": -amount}, "$set": {"updated_at": datetime.utcnow()}},
            return_document=True
        )

        if not updated_user:
            cur_credits = await self.get_user_credits(user_id)
            return False, "", f"Saldo credit Anda tidak mencukupi! (Saldo Anda: {cur_credits}, Butuh: {amount})"

        # Catat transaksi berstatus PENDING
        tx_doc = {
            "tx_id": tx_id,
            "user_id": user_id,
            "type": task_type,
            "engine": engine,
            "amount": amount,
            "status": "PENDING",
            "details": details or {},
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        await self.transactions.insert_one(tx_doc)
        logger.info(f"Credit dideduksi: User {user_id} -{amount} credits untuk {task_type} ({engine}) [TX: {tx_id}]")
        return True, tx_id, ""

    async def mark_transaction_success(self, tx_id: str, result_data: dict | None = None):
        """Menandai transaksi berhasil (tidak di-refund)."""
        updates = {
            "status": "SUCCESS",
            "updated_at": datetime.utcnow(),
        }
        if result_data:
            updates["result_data"] = result_data
        await self.transactions.update_one({"tx_id": tx_id}, {"$set": updates})
        logger.info(f"Transaksi {tx_id} sukses ditutup.")

    async def refund_credits_atomic(self, user_id: int, tx_id: str, amount: int, reason: str) -> bool:
        """
        MEREFUND token secara instan jika eksekusi bot/engine gagal.
        Credit dikembalikan 100% ke saldo pengguna di MongoDB.
        """
        try:
            # Kembalikan saldo credit ke user
            await self.users.update_one(
                {"user_id": user_id},
                {"$inc": {"credits": amount}, "$set": {"updated_at": datetime.utcnow()}}
            )

            # Update status transaksi menjadi REFUNDED
            await self.transactions.update_one(
                {"tx_id": tx_id},
                {
                    "$set": {
                        "status": "REFUNDED",
                        "refund_reason": reason,
                        "refunded_at": datetime.utcnow(),
                        "updated_at": datetime.utcnow(),
                    }
                }
            )
            logger.info(f"AUTO-REFUND BERHASIL: {amount} credits dikembalikan ke User {user_id} [TX: {tx_id}] Alasan: {reason}")
            return True
        except Exception as e:
            logger.error(f"Gagal me-refund credit User {user_id} [TX: {tx_id}]: {e}")
            return False

    async def admin_add_credits(self, user_id: int, amount: int, admin_id: int) -> int:
        """Admin menambahkan credit ke user."""
        res = await self.users.find_one_and_update(
            {"user_id": user_id},
            {"$inc": {"credits": amount}, "$set": {"updated_at": datetime.utcnow()}},
            return_document=True
        )
        if res:
            # Catat log transaksi admin
            tx_id = f"ADM-{uuid.uuid4().hex[:8].upper()}"
            await self.transactions.insert_one({
                "tx_id": tx_id,
                "user_id": user_id,
                "type": "ADMIN_ADD",
                "amount": amount,
                "status": "SUCCESS",
                "admin_id": admin_id,
                "created_at": datetime.utcnow(),
            })
            return res.get("credits", 0)
        return -1

    async def admin_set_credits(self, user_id: int, amount: int, admin_id: int) -> int:
        """Admin mengatur jumlah pasti credit user."""
        res = await self.users.find_one_and_update(
            {"user_id": user_id},
            {"$set": {"credits": amount, "updated_at": datetime.utcnow()}},
            return_document=True
        )
        if res:
            tx_id = f"ADM-{uuid.uuid4().hex[:8].upper()}"
            await self.transactions.insert_one({
                "tx_id": tx_id,
                "user_id": user_id,
                "type": "ADMIN_SET",
                "amount": amount,
                "status": "SUCCESS",
                "admin_id": admin_id,
                "created_at": datetime.utcnow(),
            })
            return res.get("credits", 0)
        return -1

    async def get_total_users(self) -> int:
        return await self.users.count_documents({})

    async def log_task_result(self, task_data: dict):
        """Menyimpan riwayat task ke koleksi tasks."""
        task_data["created_at"] = datetime.utcnow()
        await self.tasks.insert_one(task_data)

    # =========================================================================
    # DYNAMIC PRICING CONFIGURATION (CAPCUT & CANVA)
    # =========================================================================

    def _default_pricing(self) -> dict:
        return {
            "capcut": {
                "getlink": 1,
                "pay": 2,
                "getlink_pay": 3,
                "link_email": 1,
            },
            "canva": {
                "getlink": 1,
                "pay": 2,
                "getlink_pay": 3,
            },
            "alightmotion": {
                "rate_per_token": 10,  # 1 Token = 10 Akun Mass
                "manual": 1,           # 1 Token = 1 Akun Manual
            }
        }

    async def get_pricing_config(self) -> dict:
        """Mengambil konfigurasi tarif harga terbaru dari database MongoDB."""
        defaults = self._default_pricing()
        try:
            doc = await self.db["system_config"].find_one({"_id": "pricing_config"})
            if doc:
                if "capcut" in doc:
                    defaults["capcut"].update(doc["capcut"])
                if "canva" in doc:
                    defaults["canva"].update(doc["canva"])
                if "alightmotion" in doc:
                    defaults["alightmotion"].update(doc["alightmotion"])
        except Exception as e:
            logger.warning(f"Gagal memuat pricing dari DB, menggunakan default: {e}")
        return defaults

    async def set_service_price(self, engine: str, action: str, price: int, admin_id: int) -> tuple[bool, str]:
        """Admin mengubah harga token untuk layanan tertentu di CapCut, Canva, atau Alight Motion."""
        engine = engine.lower()
        action = action.lower()
        if engine not in ("capcut", "canva", "alightmotion"):
            return False, "Engine harus 'capcut', 'canva', atau 'alightmotion'!"

        valid_actions = {
            "capcut": ["getlink", "pay", "getlink_pay", "link_email"],
            "canva": ["getlink", "pay", "getlink_pay"],
            "alightmotion": ["rate_per_token", "manual"],
        }
        if action not in valid_actions[engine]:
            return False, f"Layanan '{action}' tidak valid untuk engine {engine}. Pilihan: {', '.join(valid_actions[engine])}"

        if price <= 0 and action == "rate_per_token":
            return False, "Rate akun per token harus lebih dari 0!"
        elif price < 0:
            return False, "Harga token tidak boleh negatif!"

        await self.db["system_config"].update_one(
            {"_id": "pricing_config"},
            {
                "$set": {
                    f"{engine}.{action}": price,
                    "updated_at": datetime.utcnow(),
                    "updated_by": admin_id,
                }
            },
            upsert=True
        )
        logger.info(f"Admin {admin_id} mengubah harga {engine}.{action} menjadi {price}.")
        return True, f"Berhasil mengubah tarif {engine.upper()} [{action}] menjadi {price}."

    # =========================================================================
    # REDEEM CODES / VOUCHER SYSTEM
    # =========================================================================

    async def create_redeem_code(
        self,
        credits: int,
        max_uses: int = 1,
        custom_code: str | None = None,
        admin_id: int = 0
    ) -> str:
        """Membuat kode redeem baru berisi sejumlah credit token."""
        if custom_code and custom_code.strip():
            code = custom_code.strip().upper()
        else:
            code = f"RYU-{uuid.uuid4().hex[:4].upper()}-{uuid.uuid4().hex[:4].upper()}"

        doc = {
            "code": code,
            "credits": credits,
            "max_uses": max(1, max_uses),
            "used_count": 0,
            "used_by": [],
            "created_by": admin_id,
            "is_active": True,
            "created_at": datetime.utcnow(),
        }
        await self.db["redeem_codes"].update_one(
            {"code": code},
            {"$set": doc},
            upsert=True
        )
        logger.info(f"Kode redeem dibuat: {code} (+{credits} Token, kuota: {max_uses}x) oleh Admin {admin_id}")
        return code

    async def redeem_voucher(self, user_id: int, raw_code: str) -> tuple[bool, int, str]:
        """
        Pengguna mengklaim kode redeem.
        Mengembalikan tuple: (is_success, credits_gained, message)
        """
        code = raw_code.strip().upper()
        redeem_col = self.db["redeem_codes"]

        voucher = await redeem_col.find_one({"code": code})
        if not voucher:
            return False, 0, "Kode redeem tidak ditemukan atau salah!"

        if not voucher.get("is_active", True):
            return False, 0, "Kode redeem ini sudah dinonaktifkan!"

        used_by = voucher.get("used_by", [])
        if user_id in used_by:
            return False, 0, "Anda sudah pernah menggunakan kode redeem ini!"

        used_count = voucher.get("used_count", 0)
        max_uses = voucher.get("max_uses", 1)
        if used_count >= max_uses:
            return False, 0, "Kuota penggunaan kode redeem ini sudah habis!"

        credits_to_add = voucher.get("credits", 0)

        # Update kuota voucher secara atomik
        update_voucher = await redeem_col.find_one_and_update(
            {"code": code, "used_count": {"$lt": max_uses}},
            {
                "$inc": {"used_count": 1},
                "$push": {"used_by": user_id},
                "$set": {"updated_at": datetime.utcnow()}
            },
            return_document=True
        )
        if not update_voucher:
            return False, 0, "Maaf, kuota kode redeem baru saja habis terpakai!"

        # Tambah saldo pengguna di MongoDB
        await self.users.update_one(
            {"user_id": user_id},
            {
                "$inc": {"credits": credits_to_add},
                "$set": {"updated_at": datetime.utcnow()}
            }
        )

        # Catat transaksi
        tx_id = f"RDM-{uuid.uuid4().hex[:8].upper()}"
        await self.transactions.insert_one({
            "tx_id": tx_id,
            "user_id": user_id,
            "type": "REDEEM_CODE",
            "amount": credits_to_add,
            "code": code,
            "status": "SUCCESS",
            "created_at": datetime.utcnow(),
        })

        logger.info(f"User {user_id} berhasil me-redeem code {code} (+{credits_to_add} Token)")
        return True, credits_to_add, f"Selamat! Kode berhasil diklaim. +{credits_to_add} Token telah ditambahkan ke saldo Anda."

    async def list_active_redeem_codes(self) -> list[dict]:
        """Menampilkan daftar semua kode redeem yang aktif."""
        cursor = self.db["redeem_codes"].find({"is_active": True}).sort("created_at", -1)
        return await cursor.to_list(length=50)

    async def delete_redeem_code(self, raw_code: str) -> bool:
        """Menonaktifkan kode redeem."""
        code = raw_code.strip().upper()
        res = await self.db["redeem_codes"].update_one(
            {"code": code},
            {"$set": {"is_active": False, "updated_at": datetime.utcnow()}}
        )
        return res.modified_count > 0

