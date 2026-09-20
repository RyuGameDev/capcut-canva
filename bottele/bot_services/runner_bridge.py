import os
import time
import asyncio
import logging
from datetime import datetime
from typing import Callable, Awaitable, Any
from telegram import Message
from telegram.error import TelegramError

from bot_database import repo
from bot_utils.formatters import format_progress_text, format_refund_card

logger = logging.getLogger(__name__)

class RunnerBridge:
    """
    Bridge terpadu yang menjamin:
    1. Pre-check dan hold saldo token secara atomik sebelum task jalan.
    2. Sistem antrean (Queue FIFO): hanya 1 task yang diproses dalam satu waktu demi stabilitas RAM/server.
    3. Live progress update ke pesan Telegram dengan debounce anti rate-limit.
    4. Auto-refund 100% instan ke database MongoDB jika task gagal atau error.
    5. Pengiriman screenshot error & elemen.html ke Telegram secara otomatis.
    6. Menyimpan riwayat log task ke database.
    """

    _execution_lock = asyncio.Lock()
    _waiting_queue: list[dict] = []

    @classmethod
    async def _notify_queue_positions(cls):
        """Memperbarui informasi posisi antrean bagi pengguna yang sedang menunggu."""
        for idx, waiter in enumerate(cls._waiting_queue):
            pos = idx + 1
            msg = waiter.get("message")
            tname = waiter.get("task_name", "Otomasi")
            tx_id = waiter.get("tx_id", "")
            cost = waiter.get("cost", 1)
            try:
                queue_text = (
                    f"⏳ *SEDANG DALAM ANTREAN MESIN (Posisi: #{pos})*\n"
                    "━━━━━━━━━━━━━━━━━━━━\n"
                    f"📌 *Task:* `{tname}`\n"
                    f"💳 *Biaya:* `{cost} Token` | 🆔 *Ref:* `{tx_id}`\n\n"
                    "ℹ️ *Server Policy:* Sistem memproses 1 akun dalam satu waktu untuk menjaga kestabilan & performa server.\n"
                    "Mohon tunggu sejenak, proses akan otomatis dimulai saat giliran Anda tiba..."
                )
                await msg.edit_text(queue_text, parse_mode="Markdown")
            except Exception:
                pass

    @classmethod
    async def execute_task_with_refund(
        cls,
        user_id: int,
        engine: str,
        task_name: str,
        task_type: str,
        cost: int,
        status_message: Message,
        executor_fn: Callable[[Callable[[str], Awaitable[None]]], Awaitable[tuple[bool, Any, str]]],
        details: dict | None = None,
    ) -> tuple[bool, Any, str]:
        """
        Menjalankan executor_fn dengan antrean tunggal (FIFO), proteksi credit, dan auto-refund.
        executor_fn menerima callback (notify_cb) dan mengembalikan (is_success, data, error_reason).
        """
        # 1. Deduct credit secara atomik
        deduct_ok, tx_id, err_msg = await repo.deduct_credits_atomic(
            user_id=user_id,
            amount=cost,
            task_type=task_type,
            engine=engine,
            details=details or {},
        )

        if not deduct_ok:
            await status_message.edit_text(f"❌ *GAGAL MEMULAI:*\n{err_msg}", parse_mode="Markdown")
            return False, None, err_msg

        user_settings = await repo.get_user_settings(user_id) or {}

        # 2. Antrean Concurrency FIFO
        waiter_entry = {
            "user_id": user_id,
            "task_name": task_name,
            "message": status_message,
            "tx_id": tx_id,
            "cost": cost,
        }

        is_waiting = False
        if cls._execution_lock.locked():
            is_waiting = True
            cls._waiting_queue.append(waiter_entry)
            pos = len(cls._waiting_queue)
            try:
                queue_text = (
                    f"⏳ *SEDANG DALAM ANTREAN MESIN (Posisi: #{pos})*\n"
                    "━━━━━━━━━━━━━━━━━━━━\n"
                    f"📌 *Task:* `{task_name}`\n"
                    f"💳 *Biaya:* `{cost} Token` | 🆔 *Ref:* `{tx_id}`\n\n"
                    "ℹ️ *Server Policy:* Sistem memproses 1 akun dalam satu waktu untuk menjaga kestabilan & performa server.\n"
                    "Mohon tunggu sejenak, proses akan otomatis dimulai saat giliran Anda tiba..."
                )
                await status_message.edit_text(queue_text, parse_mode="Markdown")
            except Exception:
                pass

        async with cls._execution_lock:
            # Jika sebelumnya sempat mengantre, hapus dari list antrean dan beri tahu antrean lainnya
            if is_waiting:
                if waiter_entry in cls._waiting_queue:
                    cls._waiting_queue.remove(waiter_entry)
                asyncio.create_task(cls._notify_queue_positions())

            last_edit_time = 0.0
            current_step = "Menginisialisasi Browser Engine Stealth..."

            # Update tampilan awal saat mulai eksekusi
            try:
                await status_message.edit_text(
                    format_progress_text(task_name, current_step, tx_id, cost),
                    parse_mode="Markdown"
                )
            except Exception:
                pass

            step_history = []
            async def telegram_progress_cb(step_text: str):
                nonlocal last_edit_time, current_step
                current_step = step_text
                now_str = datetime.now().strftime("%H:%M:%S")
                step_history.append(f"[{now_str}] {step_text}")
                now = time.time()
                # Batasi edit maksimal 1x per 1.8 detik agar tidak kena limit Telegram (429)
                if now - last_edit_time >= 1.8:
                    last_edit_time = now
                    try:
                        await status_message.edit_text(
                            format_progress_text(task_name, current_step, tx_id, cost),
                            parse_mode="Markdown"
                        )
                    except TelegramError:
                        pass
                    except Exception as e:
                        logger.debug(f"Progress edit error: {e}")

            # 3. Eksekusi Engine
            try:
                ok, result_data, error_reason = await executor_fn(telegram_progress_cb)
            except Exception as e:
                logger.error(f"Unhandled exception in executor: {e}", exc_info=True)
                ok = False
                result_data = None
                error_reason = str(e)

            # 4. Handle Hasil
            if ok:
                # Berhasil -> Finalize transaksi di database
                try:
                    await repo.mark_transaction_success(tx_id, result_data if isinstance(result_data, dict) else {"res": str(result_data)})
                    await repo.log_task_result({
                        "user_id": user_id,
                        "tx_id": tx_id,
                        "engine": engine,
                        "task_type": task_type,
                        "status": "SUCCESS",
                        "cost": cost,
                        "data": result_data if isinstance(result_data, dict) else {"result": str(result_data)},
                        "steps": step_history,
                    })
                except Exception as dbe:
                    logger.error(f"Gagal mencatat transaksi sukses ke database: {dbe}")
                return True, result_data, ""
            else:
                # GAGAL -> OTOMATIS REFUND TOKEN
                fail_reason = error_reason or "Proses dihentikan atau tidak elig."
                await repo.refund_credits_atomic(
                    user_id=user_id,
                    tx_id=tx_id,
                    amount=cost,
                    reason=fail_reason,
                )
                cur_bal = await repo.get_user_credits(user_id)

                refund_msg = format_refund_card(
                    engine=engine,
                    action=task_name,
                    cost=cost,
                    balance=cur_bal,
                    reason=fail_reason,
                    tx_id=tx_id,
                )

                try:
                    await status_message.edit_text(refund_msg, parse_mode="Markdown")
                except Exception:
                    pass

                # Simpan Log ke Disk Bot & Kirim Artefak Error (Screenshot, elemen.html, log.txt)
                ss_path = None
                html_path = None
                log_path = None
                try:
                    from utils.helpers import get_error_artifacts, clear_error_artifacts, save_failure_log
                    artifacts = get_error_artifacts() or {}

                    # 1. Simpan Laporan Log Lengkap ke bot storage (results/debug/...)
                    log_path = save_failure_log(
                        engine=engine,
                        task_name=task_name,
                        tx_id=tx_id,
                        user_id=user_id,
                        fail_reason=fail_reason,
                        steps=step_history,
                        user_settings=user_settings,
                        artifacts=artifacts,
                    )
                    if log_path:
                        artifacts["log_path"] = log_path

                    ss_path = artifacts.get("screenshot_path")
                    html_path = artifacts.get("html_path")

                    # 2. Kirim Screenshot jika ada
                    if ss_path and os.path.exists(ss_path):
                        try:
                            clean_reason = (fail_reason[:120] + "...") if len(fail_reason) > 120 else fail_reason
                            caption = (
                                "📸 *Tangkapan Layar Browser Terakhir (Error)*\n"
                                "━━━━━━━━━━━━━━━━━━━━\n"
                                f"⚠️ *Penyebab:* `{clean_reason}`\n"
                                f"🆔 *Ref:* `{tx_id}`"
                            )
                            with open(ss_path, "rb") as photo_file:
                                await status_message.reply_photo(
                                    photo=photo_file,
                                    caption=caption,
                                    parse_mode="Markdown",
                                )
                        except Exception as e_ss:
                            logger.error(f"Gagal mengirim foto error screenshot ke Telegram: {e_ss}")

                    # 3. Kirim elemen.html jika ada
                    if html_path and os.path.exists(html_path):
                        try:
                            caption_doc = (
                                "📄 *Elemen DOM HTML Terakhir (`elemen.html`)*\n"
                                "━━━━━━━━━━━━━━━━━━━━\n"
                                "Gunakan file ini untuk memeriksa tag, selektor, atau pesan error halaman saat terjadi kendala."
                            )
                            with open(html_path, "rb") as doc_file:
                                await status_message.reply_document(
                                    document=doc_file,
                                    filename="elemen.html",
                                    caption=caption_doc,
                                    parse_mode="Markdown",
                                )
                        except Exception as e_doc:
                            logger.error(f"Gagal mengirim file elemen.html ke Telegram: {e_doc}")

                    # 4. Kirim File Log Analisis ke Telegram
                    if log_path and os.path.exists(log_path):
                        try:
                            caption_log = (
                                "📝 *Log Analisis Kegagalan (`log.txt`)*\n"
                                "━━━━━━━━━━━━━━━━━━━━\n"
                                f"🔍 *Tersimpan di bot:* `{log_path}`\n"
                                "File ini berisi rekaman timeline tahapan, parameter browser, dan penyebab error secara lengkap."
                            )
                            with open(log_path, "rb") as log_file_obj:
                                await status_message.reply_document(
                                    document=log_file_obj,
                                    filename=f"{engine.lower()}_{tx_id}_log.txt",
                                    caption=caption_log,
                                    parse_mode="Markdown",
                                )
                        except Exception as e_log:
                            logger.error(f"Gagal mengirim file log ke Telegram: {e_log}")

                    clear_error_artifacts()
                except Exception as e_art:
                    logger.error(f"Gagal memproses artefak error debug: {e_art}")

                # Catat ke database MongoDB dengan data artefak & timeline
                await repo.log_task_result({
                    "user_id": user_id,
                    "tx_id": tx_id,
                    "engine": engine,
                    "task_type": task_type,
                    "status": "REFUNDED",
                    "cost": cost,
                    "reason": fail_reason,
                    "steps": step_history,
                    "artifacts": {
                        "screenshot": ss_path,
                        "html": html_path,
                        "log": log_path,
                    },
                    "settings": {
                        "headless": user_settings.get("headless", True),
                        "proxy": user_settings.get("proxy", ""),
                    }
                })
                return False, None, fail_reason
