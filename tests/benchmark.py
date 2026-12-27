"""Benchmark serial vs paralel. Jalankan saat gRPC server aktif:  python -m tests.benchmark"""
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import grpc

from grpc_service import transfer_pb2, transfer_pb2_grpc

N = 200          # jumlah request per percobaan
ULANG = 5        # diambil median


def main():
    with grpc.insecure_channel("localhost:50051") as channel:
        stub = transfer_pb2_grpc.TransferServiceStub(channel)

        def baca(_):
            stub.GetAccounts(transfer_pb2.Empty())

        def transfer(i):
            # bolak-balik A001 <-> A002 supaya saldo akhir tidak berubah
            a, b = ("A001", "A002") if i % 2 == 0 else ("A002", "A001")
            r = stub.Transfer(transfer_pb2.TransferRequest(
                sender_id=a, receiver_id=b, amount=1,
                idempotency_key=f"BENCH-{uuid.uuid4()}"))
            assert r.success, r.message

        for nama, fungsi in (("GetAccounts", baca), ("Transfer", transfer)):
            dasar = None
            for p in (1, 2, 5, 10):
                waktu = []
                for _ in range(ULANG):
                    mulai = time.perf_counter()
                    with ThreadPoolExecutor(max_workers=p) as ex:
                        list(ex.map(fungsi, range(N)))
                    waktu.append(time.perf_counter() - mulai)
                t = statistics.median(waktu)
                dasar = dasar or t
                s = dasar / t
                print(f"{nama:12s} p={p:2d}  T={t:.3f} s  speedup={s:.2f}x  efisiensi={s / p:.1%}")


if __name__ == "__main__":
    main()
