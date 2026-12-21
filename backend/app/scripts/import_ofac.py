"""Command-line entry point for importing the official OFAC SDN publication."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict

from app.core.config import get_settings
from app.db.pool import create_postgres_pool
from app.ingesters.ofac_sdn_connector import download_ofac_xml_streaming
from app.ingesters.ofac_sdn_importer import (
    activate_ofac_sdn_snapshot,
    inspect_ofac_sdn_file,
    stage_ofac_sdn_snapshot,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download, validate, and import the official OFAC SDN list."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Download and validate the publication without database changes.",
    )
    mode.add_argument(
        "--activate",
        action="store_true",
        help="Stage the publication and activate it after successful validation.",
    )
    return parser.parse_args()


async def run_import(args: argparse.Namespace) -> int:
    async with download_ofac_xml_streaming() as download:
        preview = inspect_ofac_sdn_file(
            download.path,
            expected_sha256=download.sha256,
        )

        print("OFAC publication validated:")
        print(json.dumps(asdict(preview), indent=2))

        if args.dry_run:
            print("Dry run complete. No database changes were made.")
            return 0

        pool = await create_postgres_pool(get_settings())
        try:
            staged = await stage_ofac_sdn_snapshot(
                pool,
                download.path,
                expected_sha256=download.sha256,
            )

            print("OFAC snapshot staged:")
            print(json.dumps(asdict(staged), indent=2))

            if args.activate:
                if staged.snapshot_id is None:
                    raise RuntimeError("Importer returned no snapshot ID.")

                activation = await activate_ofac_sdn_snapshot(
                    pool,
                    staged.snapshot_id,
                )
                print("OFAC snapshot activation result:")
                print(json.dumps(asdict(activation), indent=2))
            else:
                print(
                    "Snapshot is staged but not active. "
                    "Run again with --activate when ready."
                )
        finally:
            await pool.close()

    return 0


def main() -> int:
    args = parse_args()
    try:
        return asyncio.run(run_import(args))
    except Exception as exc:
        print(f"OFAC import failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
