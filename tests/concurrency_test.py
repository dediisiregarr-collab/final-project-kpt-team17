from concurrent.futures import ThreadPoolExecutor
import grpc

from grpc_service import transfer_pb2
from grpc_service import transfer_pb2_grpc


def send_transfer(key):
    with grpc.insecure_channel("localhost:50051") as channel:
        stub = transfer_pb2_grpc.TransferServiceStub(channel)

        request = transfer_pb2.TransferRequest(
            sender_id="A001",
            receiver_id="A002",
            amount=600000,
            idempotency_key=key
        )

        return stub.Transfer(request)


if __name__ == "__main__":
    keys = [
        "KPT-CONCURRENT-001",
        "KPT-CONCURRENT-002"
    ]

    print("Memulai 2 transfer secara bersamaan...\n")

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(send_transfer, keys))

    for index, result in enumerate(results, start=1):
        print(f"Permintaan {index}:")
        print(f"Status       : {'BERHASIL' if result.success else 'GAGAL'}")
        print(f"Pesan        : {result.message}")
        print(f"Transaction  : {result.transaction_id}")
        print("-" * 40)

    success_count = sum(result.success for result in results)
    failed_count = len(results) - success_count

    print(f"Total berhasil: {success_count}")
    print(f"Total gagal   : {failed_count}")

    if success_count == 1 and failed_count == 1:
        print("\nPENGUJIAN BERHASIL: saldo tidak terpakai dua kali.")
    else:
        print("\nHASIL TIDAK SESUAI HARAPAN. Periksa kembali.")
