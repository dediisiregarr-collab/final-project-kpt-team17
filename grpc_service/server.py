
import logging
import sys
from concurrent import futures
from threading import Lock, current_thread
from uuid import uuid4

import grpc

from database.db import get_connection, init_db
from grpc_service import transfer_pb2
from grpc_service import transfer_pb2_grpc


# Lock untuk melindungi proses transfer bersamaan
transfer_lock = Lock()


class TransferService(transfer_pb2_grpc.TransferServiceServicer):

    def Transfer(self, request, context):
        response = self._process_transfer(request)

        if response.duplicate:
            status = "DUPLIKAT"
        elif response.success:
            status = "BERHASIL"
        else:
            status = "DITOLAK"

        logging.info(
            "[%s] key=%s %s->%s amount=%s %s: %s",
            current_thread().name, request.idempotency_key,
            request.sender_id, request.receiver_id, request.amount,
            status, response.message
        )
        return response

    def _process_transfer(self, request):
        sender_id = request.sender_id
        receiver_id = request.receiver_id
        amount = request.amount
        idempotency_key = request.idempotency_key

        # Validasi permintaan
        if not sender_id or not receiver_id:
            return self.error_response("ID rekening tidak boleh kosong.")

        if sender_id == receiver_id:
            return self.error_response("Rekening pengirim dan penerima harus berbeda.")

        if amount <= 0:
            return self.error_response("Jumlah transfer harus lebih dari 0.")

        if not idempotency_key:
            return self.error_response("Idempotency Key wajib diisi.")

        with transfer_lock:
            try:
                with get_connection() as conn:
                    conn.execute("BEGIN IMMEDIATE")

                    # Periksa apakah key pernah digunakan
                    existing = conn.execute(
                        """
                        SELECT * FROM transactions
                        WHERE idempotency_key = ?
                        """,
                        (idempotency_key,)
                    ).fetchone()

                    if existing:
                        # Key yang sama tidak boleh digunakan
                        # untuk permintaan transfer berbeda
                        same_request = (
                            existing["sender_id"] == sender_id
                            and existing["receiver_id"] == receiver_id
                            and existing["amount"] == amount
                        )

                        if not same_request:
                            return self.error_response(
                                "Idempotency Key sudah digunakan untuk permintaan berbeda."
                            )

                        mutations = conn.execute(
                            """
                            SELECT account_id, balance_after
                            FROM mutations
                            WHERE transaction_id = ?
                            """,
                            (existing["transaction_id"],)
                        ).fetchall()

                        balances = {
                            row["account_id"]: row["balance_after"]
                            for row in mutations
                        }

                        return transfer_pb2.TransferResponse(
                            success=True,
                            message="Transfer sudah pernah diproses. Tidak ada transfer ulang.",
                            transaction_id=existing["transaction_id"],
                            duplicate=True,
                            sender_balance=balances.get(sender_id, 0),
                            receiver_balance=balances.get(receiver_id, 0)
                        )

                    # Ambil rekening pengirim dan penerima
                    sender = conn.execute(
                        "SELECT * FROM accounts WHERE account_id = ?",
                        (sender_id,)
                    ).fetchone()

                    receiver = conn.execute(
                        "SELECT * FROM accounts WHERE account_id = ?",
                        (receiver_id,)
                    ).fetchone()

                    if not sender or not receiver:
                        return self.error_response("Rekening tidak ditemukan.")

                    if sender["balance"] < amount:
                        return self.error_response("Saldo tidak mencukupi.")

                    # Hitung saldo baru
                    sender_balance = sender["balance"] - amount
                    receiver_balance = receiver["balance"] + amount

                    transaction_id = str(uuid4())

                    # Simpan transaksi
                    conn.execute(
                        """
                        INSERT INTO transactions
                        (transaction_id, idempotency_key, sender_id,
                         receiver_id, amount, status)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            transaction_id,
                            idempotency_key,
                            sender_id,
                            receiver_id,
                            amount,
                            "success"
                        )
                    )

                    # Perbarui saldo
                    conn.execute(
                        """
                        UPDATE accounts
                        SET balance = ?
                        WHERE account_id = ?
                        """,
                        (sender_balance, sender_id)
                    )

                    conn.execute(
                        """
                        UPDATE accounts
                        SET balance = ?
                        WHERE account_id = ?
                        """,
                        (receiver_balance, receiver_id)
                    )

                    # Catat mutasi pengirim
                    conn.execute(
                        """
                        INSERT INTO mutations
                        (transaction_id, account_id, transaction_type,
                         amount, balance_after, description)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            transaction_id,
                            sender_id,
                            "debit",
                            amount,
                            sender_balance,
                            "Transfer saldo keluar"
                        )
                    )

                    # Catat mutasi penerima
                    conn.execute(
                        """
                        INSERT INTO mutations
                        (transaction_id, account_id, transaction_type,
                         amount, balance_after, description)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            transaction_id,
                            receiver_id,
                            "credit",
                            amount,
                            receiver_balance,
                            "Transfer saldo masuk"
                        )
                    )

                    return transfer_pb2.TransferResponse(
                        success=True,
                        message="Transfer berhasil.",
                        transaction_id=transaction_id,
                        duplicate=False,
                        sender_balance=sender_balance,
                        receiver_balance=receiver_balance
                    )

            except Exception as error:
                print(f"Kesalahan transfer: {error}")
                return self.error_response("Terjadi kesalahan saat memproses transfer.")

    def error_response(self, message):
        return transfer_pb2.TransferResponse(
            success=False,
            message=message,
            duplicate=False
        )

    def GetAccounts(self, request, context):
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM accounts ORDER BY account_id"
            ).fetchall()

            accounts = [
                transfer_pb2.Account(
                    account_id=row["account_id"],
                    account_name=row["account_name"],
                    balance=row["balance"]
                )
                for row in rows
            ]

            return transfer_pb2.AccountsResponse(accounts=accounts)

    def GetHistory(self, request, context):
        with get_connection() as conn:
            if request.account_id:
                rows = conn.execute(
                    """
                    SELECT * FROM mutations
                    WHERE account_id = ?
                    ORDER BY mutation_id DESC
                    """,
                    (request.account_id,)
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM mutations
                    ORDER BY mutation_id DESC
                    """
                ).fetchall()

            mutations = [
                transfer_pb2.Mutation(
                    transaction_id=row["transaction_id"],
                    account_id=row["account_id"],
                    transaction_type=row["transaction_type"],
                    amount=row["amount"],
                    balance_after=row["balance_after"],
                    description=row["description"] or "",
                    created_at=row["created_at"]
                )
                for row in rows
            ]

            return transfer_pb2.HistoryResponse(mutations=mutations)


def serve():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        stream=sys.stdout
    )
    init_db()

    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10)
    )

    transfer_pb2_grpc.add_TransferServiceServicer_to_server(
        TransferService(), server
    )

    server.add_insecure_port("[::]:50051")
    server.start()

    print("gRPC Server berjalan pada port 50051.")

    server.wait_for_termination()


if __name__ == "__main__":
    serve()
