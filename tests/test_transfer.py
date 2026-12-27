
import uuid
import grpc

from grpc_service import transfer_pb2
from grpc_service import transfer_pb2_grpc


def get_stub():
    channel = grpc.insecure_channel("localhost:50051")
    stub = transfer_pb2_grpc.TransferServiceStub(channel)
    return channel, stub


def test_get_accounts():
    channel, stub = get_stub()

    try:
        result = stub.GetAccounts(transfer_pb2.Empty())

        account_ids = [account.account_id for account in result.accounts]

        assert "A001" in account_ids
        assert "A002" in account_ids
    finally:
        channel.close()


def test_transfer_with_unique_key():
    channel, stub = get_stub()

    try:
        key = f"PYTEST-{uuid.uuid4()}"

        result = stub.Transfer(
            transfer_pb2.TransferRequest(
                sender_id="A001",
                receiver_id="A002",
                amount=1000,
                idempotency_key=key
            )
        )

        assert result.success is True
        assert result.duplicate is False
    finally:
        channel.close()


def test_retry_same_key():
    channel, stub = get_stub()

    try:
        key = f"PYTEST-RETRY-{uuid.uuid4()}"

        request = transfer_pb2.TransferRequest(
            sender_id="A001",
            receiver_id="A002",
            amount=1000,
            idempotency_key=key
        )

        first = stub.Transfer(request)
        second = stub.Transfer(request)

        assert first.success is True
        assert second.success is True
        assert second.duplicate is True
        assert first.transaction_id == second.transaction_id
    finally:
        channel.close()


def test_same_key_different_request():
    channel, stub = get_stub()

    try:
        key = f"PYTEST-DIFF-{uuid.uuid4()}"

        first = stub.Transfer(
            transfer_pb2.TransferRequest(
                sender_id="A001",
                receiver_id="A002",
                amount=1000,
                idempotency_key=key
            )
        )

        second = stub.Transfer(
            transfer_pb2.TransferRequest(
                sender_id="A001",
                receiver_id="A002",
                amount=2000,
                idempotency_key=key
            )
        )

        assert first.success is True
        assert second.success is False
        assert "berbeda" in second.message.lower()
    finally:
        channel.close()
