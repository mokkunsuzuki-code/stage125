# api/qsp_server_async.py
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, Optional

from diagnostics.logging_config import get_logger
from qsp_core.qsp_108_protocol import QSP108Ciphertext, qsp108_decrypt
from transport.message_frame import (
    ErrorCode,
    QSPFrameHeader,
    QSPFrameType,
    decode_frame,
    encode_error_payload,
    encode_frame,
)

logger = get_logger(__name__, "SERVER")

DEBUG_KEY = b"\x11" * 32


class SessionState(Enum):
    INIT = "INIT"
    HANDSHAKE_DONE = "HANDSHAKE_DONE"
    ESTABLISHED = "ESTABLISHED"
    CLOSING = "CLOSING"
    CLOSED = "CLOSED"


@dataclass
class ClientSession:
    addr: str
    state: SessionState = SessionState.INIT
    last_seq_per_stream: Dict[int, int] = field(default_factory=dict)
    window_start: float = 0.0
    msg_count: int = 0
    session_id: Optional[str] = None


class QSPServerAsync:
    """
    Stage125 Server

    - Handshake 検証
    - MSG フレームの復号
    - ERROR フレーム送信
    - rate-limit / replay / 不正フレームの検知
    """

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 9025,
        save_dir: Path = Path("received_stage125"),
        max_messages_per_sec: int = 50,
    ) -> None:
        self.host = host
        self.port = port
        self.save_dir = save_dir
        self.save_dir.mkdir(parents=True, exist_ok=True)

        self.max_messages_per_sec = max_messages_per_sec
        self.sessions: Dict[asyncio.StreamWriter, ClientSession] = {}

    # ---------- public API ----------

    async def start(self) -> None:
        server = await asyncio.start_server(self._handle_client, self.host, self.port)
        logger.info(f"Stage125 server started on ({self.host}, {self.port})")
        async with server:
            await server.serve_forever()

    # ---------- internal helpers ----------

    async def _handle_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        addr = writer.get_extra_info("peername")
        addr_str = f"{addr[0]}:{addr[1]}"
        session = ClientSession(addr=addr_str, state=SessionState.INIT)
        self.sessions[writer] = session
        logger.info(f"Client connected from {addr_str}")

        try:
            # ---- Handshake ----
            header, payload = await decode_frame(reader)
            if header.frame_type != QSPFrameType.HANDSHAKE:
                await self._send_error_and_close(
                    writer,
                    ErrorCode.INVALID_FRAME,
                    "First frame must be HANDSHAKE",
                    close_reason="CLOSE_PROTOCOL_VIOLATION",
                )
                return

            handshake = self._parse_handshake(payload, writer)
            if handshake is None:
                return  # エラー送信済み

            session.state = SessionState.HANDSHAKE_DONE
            session.session_id = handshake.get("session_id")
            logger.info(f"Handshake received from {addr_str}: {handshake}")

            # レート制限用ウィンドウ初期化
            session.window_start = time.time()
            session.msg_count = 0

            # ---- Main loop ----
            while True:
                try:
                    header, payload = await decode_frame(reader)
                except asyncio.IncompleteReadError:
                    # 通常の切断
                    logger.info(f"Client disconnected normally: {addr_str}")
                    break
                except Exception as e:
                    logger.error(f"Decode error from {addr_str}: {e}")
                    await self._send_error_and_close(
                        writer,
                        ErrorCode.INVALID_FRAME,
                        f"Decode error: {e}",
                        close_reason="CLOSE_ERROR",
                    )
                    return

                if not self._validate_header(session, header, writer):
                    return  # _validate_header 内でエラー送信＆クローズ済み

                # レート制限
                if not self._check_rate_limit(session, writer):
                    return

                if header.frame_type == QSPFrameType.MSG:
                    await self._handle_text(session, header, payload, writer)
                elif header.frame_type == QSPFrameType.FILE:
                    await self._handle_file(session, header, payload, writer)
                elif header.frame_type == QSPFrameType.ERROR:
                    # クライアントからの ERROR はログに残して終了
                    logger.error(
                        f"ERROR frame from client {addr_str}, closing session."
                    )
                    break
                else:
                    await self._send_error_and_close(
                        writer,
                        ErrorCode.INVALID_FRAME,
                        f"Unsupported frame_type={header.frame_type}",
                        close_reason="CLOSE_PROTOCOL_VIOLATION",
                    )
                    return

        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass
            session.state = SessionState.CLOSED
            logger.info(f"Session closed: {addr_str}")
            self.sessions.pop(writer, None)

    # ---------- validation / rate-limit ----------

    def _validate_header(
        self,
        session: ClientSession,
        header: QSPFrameHeader,
        writer: asyncio.StreamWriter,
    ) -> bool:
        # version check
        if header.version != 1:
            asyncio.create_task(
                self._send_error_and_close(
                    writer,
                    ErrorCode.UNSUPPORTED_VERSION,
                    f"Unsupported version={header.version}",
                    close_reason="CLOSE_PROTOCOL_VIOLATION",
                )
            )
            return False

        # payload len check (decode_frame で一応保証されているが、安全のため)
        if header.payload_len < 0:
            asyncio.create_task(
                self._send_error_and_close(
                    writer,
                    ErrorCode.INVALID_FRAME,
                    "Negative payload_len",
                    close_reason="CLOSE_PROTOCOL_VIOLATION",
                )
            )
            return False

        # state machine
        if session.state == SessionState.INIT:
            asyncio.create_task(
                self._send_error_and_close(
                    writer,
                    ErrorCode.INVALID_FRAME,
                    "Handshake not completed",
                    close_reason="CLOSE_PROTOCOL_VIOLATION",
                )
            )
            return False

        # replay 攻撃 / seq チェック
        last_seq = session.last_seq_per_stream.get(header.stream_id, 0)
        if header.seq <= last_seq:
            asyncio.create_task(
                self._send_error_and_close(
                    writer,
                    ErrorCode.REPLAY_ATTACK,
                    f"Replay detected: sid={header.stream_id}, seq={header.seq}, last_seq={last_seq}",
                    close_reason="CLOSE_PROTOCOL_VIOLATION",
                )
            )
            return False
        session.last_seq_per_stream[header.stream_id] = header.seq

        return True

    def _check_rate_limit(
        self,
        session: ClientSession,
        writer: asyncio.StreamWriter,
    ) -> bool:
        now = time.time()
        if now - session.window_start >= 1.0:
            session.window_start = now
            session.msg_count = 0

        session.msg_count += 1
        if session.msg_count > self.max_messages_per_sec:
            asyncio.create_task(
                self._send_error_and_close(
                    writer,
                    ErrorCode.RATE_LIMITED,
                    "Too many messages per second",
                    close_reason="CLOSE_RATE_LIMIT",
                )
            )
            return False
        return True

    # ---------- frame handlers ----------

    def _parse_handshake(
        self, payload: bytes, writer: asyncio.StreamWriter
    ) -> Optional[dict]:
        try:
            handshake = json.loads(payload.decode("utf-8"))
        except Exception as e:
            asyncio.create_task(
                self._send_error_and_close(
                    writer,
                    ErrorCode.INVALID_FRAME,
                    f"Invalid handshake JSON: {e}",
                    close_reason="CLOSE_PROTOCOL_VIOLATION",
                )
            )
            return None

        if "protocol" not in handshake or handshake["protocol"] != "QSP-125":
            asyncio.create_task(
                self._send_error_and_close(
                    writer,
                    ErrorCode.INVALID_FRAME,
                    "protocol must be 'QSP-125'",
                    close_reason="CLOSE_PROTOCOL_VIOLATION",
                )
            )
            return None

        return handshake

    async def _handle_text(
        self,
        session: ClientSession,
        header: QSPFrameHeader,
        payload: bytes,
        writer: asyncio.StreamWriter,
    ) -> None:
        # payload を QSP108Ciphertext に分解
        if len(payload) < 12 + 16:
            await self._send_error_and_close(
                writer,
                ErrorCode.INVALID_FRAME,
                "TEXT payload too short",
                close_reason="CLOSE_PROTOCOL_VIOLATION",
            )
            return

        iv = payload[:12]
        tag = payload[-16:]
        ct = payload[12:-16]
        cipher = QSP108Ciphertext(iv=iv, ciphertext=ct, tag=tag)

        try:
            plaintext = qsp108_decrypt(DEBUG_KEY, cipher)
        except Exception as e:
            await self._send_error_and_close(
                writer,
                ErrorCode.DECRYPT_FAIL,
                f"Decrypt fail: {e}",
                close_reason="CLOSE_ERROR",
            )
            return

        session.state = SessionState.ESTABLISHED
        text = plaintext.decode("utf-8", errors="replace")
        logger.info(
            f"TEXT decrypted from {session.addr}: sid={header.stream_id}, seq={header.seq}, text={text}"
        )

        # 保存しておきたい場合はファイルに書き出す
        save_path = self.save_dir / f"stream{header.stream_id}_seq{header.seq}.txt"
        save_path.write_text(text, encoding="utf-8")

    async def _handle_file(
        self,
        session: ClientSession,
        header: QSPFrameHeader,
        payload: bytes,
        writer: asyncio.StreamWriter,
    ) -> None:
        # Stage125 では簡単のため、FILE はそのまま保存のみ（暗号化を想定しない）
        save_path = self.save_dir / f"file_stream{header.stream_id}_seq{header.seq}.bin"
        save_path.write_bytes(payload)
        logger.info(
            f"FILE saved from {session.addr}: {save_path} ({len(payload)} bytes)"
        )

    async def _send_error_and_close(
        self,
        writer: asyncio.StreamWriter,
        code: ErrorCode,
        detail: str,
        close_reason: str,
    ) -> None:
        addr = writer.get_extra_info("peername")
        addr_str = f"{addr[0]}:{addr[1]}" if addr else "unknown"
        logger.error(
            f"Send ERROR to {addr_str}: code={code.name}, reason={close_reason}, detail={detail}"
        )

        payload = encode_error_payload(code, detail)
        header = QSPFrameHeader(
            version=1,
            frame_type=QSPFrameType.ERROR,
            stream_id=0,
            seq=0,
            payload_len=len(payload),
        )
        try:
            writer.write(encode_frame(header, payload))
            await writer.drain()
        except Exception as e:
            logger.error(f"Failed to send ERROR frame: {e}")
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass
