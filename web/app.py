
import os

import grpc
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from grpc_service import transfer_pb2
from grpc_service import transfer_pb2_grpc


app = Flask(__name__)
app.secret_key = os.getenv(
    "FLASK_SECRET_KEY",
    "kpt-team17-secret-key"
)

# Alamat gRPC:
# Lokal  : localhost:50051
# Docker : grpc-service:50051
GRPC_HOST = os.getenv("GRPC_HOST", "localhost:50051")


def get_grpc_stub():
    channel = grpc.insecure_channel(GRPC_HOST)
    stub = transfer_pb2_grpc.TransferServiceStub(channel)

    return channel, stub


@app.route("/")
def index():
    channel, stub = get_grpc_stub()

    try:
        accounts = stub.GetAccounts(
            transfer_pb2.Empty()
        )

        history = stub.GetHistory(
            transfer_pb2.HistoryRequest(account_id="")
        )

        return render_template(
            "index.html",
            accounts=accounts.accounts,
            history=history.mutations
        )

    except grpc.RpcError:
        flash(
            "Tidak dapat terhubung ke gRPC Server.",
            "error"
        )

        return render_template(
            "index.html",
            accounts=[],
            history=[]
        )

    finally:
        channel.close()


@app.route("/transfer", methods=["POST"])
def transfer():
    sender_id = request.form.get("sender_id", "")
    receiver_id = request.form.get("receiver_id", "")
    amount_text = request.form.get("amount", "")
    idempotency_key = request.form.get(
        "idempotency_key", ""
    ).strip()

    try:
        amount = int(amount_text)

        channel, stub = get_grpc_stub()

        try:
            result = stub.Transfer(
                transfer_pb2.TransferRequest(
                    sender_id=sender_id,
                    receiver_id=receiver_id,
                    amount=amount,
                    idempotency_key=idempotency_key
                )
            )

            category = (
                "success" if result.success else "error"
            )

            flash(result.message, category)

        finally:
            channel.close()

    except ValueError:
        flash(
            "Jumlah transfer harus berupa angka.",
            "error"
        )

    except grpc.RpcError:
        flash(
            "gRPC Server tidak dapat dihubungi.",
            "error"
        )

    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=os.getenv("FLASK_DEBUG", "0") == "1"
    )
