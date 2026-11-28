import argparse
import os
import sys
import json
from idempotency.store import FileStore, MemoryStore
from idempotency.middleware import IdempotencyMiddleware


def cmd_inspect(args):
    store = FileStore(args.store_dir)
    count = 0
    print(f"{'Key':<30} {'Status':<12} {'HTTP':>5} {'Expires'}")
    print(f"{'-'*30} {'-'*12} {'-'*5} {'-'*20}")
    for fname in os.listdir(args.store_dir):
        if fname.endswith(".json"):
            path = os.path.join(args.store_dir, fname)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                print(f"{data.get('key',''):<30} {data.get('status',''):<12} {data.get('response_status',0):>5} {data.get('expires_at',0)}")
                count += 1
            except Exception:
                pass
    print(f"\nTotal records: {count}")


def cmd_cleanup(args):
    store = FileStore(args.store_dir)
    removed = store.cleanup_expired()
    print(f"Cleaned up {removed} expired idempotency records.")


def cmd_demo(args):
    store = MemoryStore()
    middleware = IdempotencyMiddleware(store=store, ttl=3600)
    call_count = 0

    def charge_card(amount):
        nonlocal call_count
        call_count += 1
        return 200, json.dumps({"charge_id": f"ch_{call_count}", "amount": amount, "status": "paid"})

    key = "idem_key_payment_12345"
    print("Initial request with key:", key)
    s1, r1 = middleware.process(key, charge_card, 5000)
    print("Response 1:", s1, r1)
    print("Underlying handler call count:", call_count)

    print("\nDuplicate retry with identical key:", key)
    s2, r2 = middleware.process(key, charge_card, 5000)
    print("Response 2:", s2, r2)
    print("Underlying handler call count:", call_count)
    assert call_count == 1
    assert r1 == r2
    print("\nSuccess: Duplicate request safely deduplicated without executing handler twice.")


def main():
    parser = argparse.ArgumentParser(prog="idempotency", description="Idempotency key middleware and deduplication utility")
    subparsers = parser.add_subparsers(dest="command")

    inspect_p = subparsers.add_parser("inspect", help="Inspect stored idempotency keys in directory")
    inspect_p.add_argument("--store-dir", required=True)

    cleanup_p = subparsers.add_parser("cleanup", help="Remove expired keys from store")
    cleanup_p.add_argument("--store-dir", required=True)

    subparsers.add_parser("demo", help="Run local deduplication demo")

    args = parser.parse_args()
    if args.command == "inspect":
        cmd_inspect(args)
    elif args.command == "cleanup":
        cmd_cleanup(args)
    elif args.command == "demo":
        cmd_demo(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
