from contextlib import asynccontextmanager
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


class FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakeConnection:
    def __init__(self, *, matches=None, chain_exists=True, snapshot_count=0, network_family="EVM", chain_enabled=True):
        self.matches = matches or []
        self.chain_exists = chain_exists
        self.snapshot_count = snapshot_count
        # Constructor parameters for chain configuration
        self.network_family = network_family
        self.chain_enabled = chain_enabled
        self.coverage_snapshots = [
            {
                "snapshot_id": index + 1,
                "source_code": "TEST-SOURCE",
                "source_version": f"test-v{index + 1}",
                "snapshot_sha256": None,
                "imported_at": datetime(2026, 12, 1, tzinfo=UTC),
            }
            for index in range(snapshot_count)
        ]
        self.inserted = []

    def transaction(self, isolation=None):
        assert isolation == "repeatable_read"
        return FakeTransaction()

    async def fetchrow(self, query, *args):
        if "FROM supported_chains" in query:
            # Return chain record with configured fields
            if self.chain_exists:
                return {
                    "chain_id": args[0],
                    "network_family": self.network_family,
                    "is_enabled": self.chain_enabled,
                }
            return None
        if "FROM sanctions_snapshots AS snap" in query:
            return {
                "snapshot_count": self.snapshot_count,
                "latest_imported_at": None,
            }
        raise AssertionError(f"Unexpected fetchrow query: {query}")

    async def fetch(self, query, *args):
        if "SELECT DISTINCT snap.id AS snapshot_id" in query:
            return self.coverage_snapshots
        if "FROM sanctioned_wallet_addresses AS wa" in query:
            return self.matches
        if "FROM supported_chains" in query:
            return [
                {
                    "chain_id": 1,
                    "chain_key": "ethereum-mainnet",
                    "display_name": "Ethereum Mainnet",
                    "network_family": "EVM",
                    "native_asset": "ETH",
                    "is_enabled": True,
                }
            ]
        raise AssertionError(f"Unexpected fetch query: {query}")

    async def execute(self, query, *args):
        self.inserted.append((query, args))
        return "INSERT 0 1"


class FakePool:
    def __init__(self, connection=None):
        self.connection = connection or FakeConnection()

    @asynccontextmanager
    async def acquire(self):
        yield self.connection


def make_client(connection=None):
    settings = Settings(_env_file=None, app_env="test", app_version="test-version")
    return TestClient(create_app(settings, db_pool=FakePool(connection)))


def test_supported_chains_returns_ethereum_mainnet():
    with make_client() as client:
        response = client.get("/v1/chains")

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["items"][0]["chain_id"] == 1


def test_wallet_screening_no_match_without_loaded_official_snapshots_is_explicit():
    connection = FakeConnection(snapshot_count=0)
    with make_client(connection) as client:
        response = client.post(
            "/v1/screening/wallet",
            json={"chain_id": 1, "address": "0x0000000000000000000000000000000000000000"},
        )

    payload = response.json()
    assert response.status_code == 200
    assert payload["result"] == "NO_KNOWN_MATCH"
    assert payload["coverage"]["official_snapshots_loaded"] == 0
    assert "not a clean-wallet determination" in payload["interpretation"]
    assert len(connection.inserted) == 1


def test_wallet_screening_normalizes_address_for_exact_lookup():
    connection = FakeConnection(snapshot_count=1)
    with make_client(connection) as client:
        response = client.post(
            "/v1/screening/wallet",
            json={"chain_id": 1, "address": "0x000000000000000000000000000000000000AbCd"},
        )

    assert response.status_code == 200
    assert response.json()["normalized_address"] == "0x000000000000000000000000000000000000abcd"
    query, args = connection.inserted[0]
    assert args[3] == "0x000000000000000000000000000000000000abcd"


def test_wallet_screening_returns_official_match_with_provenance():
    imported_at = datetime(2026, 12, 1, tzinfo=UTC)
    match = {
        "source_code": "TEST-OFFICIAL",
        "source_name": "Synthetic Official Test List",
        "jurisdiction": "TEST",
        "source_version": "test-2026-12-01",
        "official_url": "https://example.invalid/test-list",
        "snapshot_sha256": "a" * 64,
        "entity_name": "Synthetic Test Entity",
        "entity_type": "ORGANIZATION",
        "program": "TEST-PROGRAM",
        "source_entry_id": "TEST-001",
        "imported_at": imported_at,
    }
    connection = FakeConnection(matches=[match], snapshot_count=1)
    with make_client(connection) as client:
        response = client.post(
            "/v1/screening/wallet",
            json={"chain_id": 1, "address": "0x0000000000000000000000000000000000000001"},
        )

    payload = response.json()
    assert response.status_code == 200
    assert payload["result"] == "OFFICIAL_SANCTIONS_MATCH"
    assert payload["matched_records"][0]["source_code"] == "TEST-OFFICIAL"
    assert payload["matched_records"][0]["source_version"] == "test-2026-12-01"
    assert payload["matched_records"][0]["snapshot_sha256"] == "a" * 64
    assert payload["coverage"]["snapshots"][0]["source_version"] == "test-v1"
    assert connection.inserted[0][1][6] == [1]


def test_unsupported_chain_returns_404():
    connection = FakeConnection(chain_exists=False)
    with make_client(connection) as client:
        response = client.post(
            "/v1/screening/wallet",
            json={"chain_id": 137, "address": "0x0000000000000000000000000000000000000001"},
        )
    assert response.status_code == 404


@pytest.mark.parametrize(
    "address",
    ["not-an-address", "0x1234", "0x00000000000000000000000000000000000000gg"],
)
def test_invalid_evm_address_is_rejected(address):
    with make_client() as client:
        response = client.post("/v1/screening/wallet", json={"chain_id": 1, "address": address})
    assert response.status_code == 422


def test_supported_chains_includes_tron_mainnet():
    connection = FakeConnection()
    async def fetch_chains(query, *args):
        if "FROM supported_chains" in query:
            return [
                {
                    "chain_id": 1,
                    "chain_key": "ethereum-mainnet",
                    "display_name": "Ethereum Mainnet",
                    "network_family": "EVM",
                    "native_asset": "ETH",
                    "is_enabled": True,
                },
                {
                    "chain_id": 728126428,
                    "chain_key": "tron-mainnet",
                    "display_name": "TRON Mainnet",
                    "network_family": "TRON",
                    "native_asset": "TRX",
                    "is_enabled": True,
                },
            ]
        raise AssertionError(f"Unexpected fetch query: {query}")
    connection.fetch = fetch_chains
    with make_client(connection) as client:
        response = client.get("/v1/chains")
    assert response.status_code == 200
    assert {item["key"] for item in response.json()["items"]} == {"ethereum-mainnet", "tron-mainnet"}


def test_tron_mainnet_rejected_for_evm_wallet_screening():
    """TRON chain ID should be rejected with HTTP 400 for wallet screening."""
    connection = FakeConnection(
        chain_exists=True,
        network_family="TRON",
        chain_enabled=True
    )

    with make_client(connection) as client:
        response = client.post(
            "/v1/screening/wallet",
            json={
                "chain_id": 728126428,
                "address": "0x0000000000000000000000000000000000000000"
            },
        )

    assert response.status_code == 400
    data = response.json()
    assert "EVM network family" in data["detail"]
    assert "TRON" in data["detail"]

    assert connection.inserted == []


def test_disabled_chain_rejected_with_404():
    """Disabled chain should return HTTP 404 (not proceed to screening)."""
    connection = FakeConnection(
        chain_exists=True,
        network_family="EVM",
        chain_enabled=False
    )

    with make_client(connection) as client:
        response = client.post(
            "/v1/screening/wallet",
            json={
                "chain_id": 999,
                "address": "0x0000000000000000000000000000000000000000"
            },
        )

    assert response.status_code == 404
    data = response.json()
    assert "Unsupported or disabled chain_id" in data["detail"]

    assert connection.inserted == []


def test_unknown_chain_id_rejected_with_404():
    """Unknown chain ID should return HTTP 404."""
    connection = FakeConnection(
        chain_exists=False,
        network_family="EVM",  # Default value used but not returned since chain_exists=False
        chain_enabled=True      # Default value used but not returned since chain_exists=False
    )

    with make_client(connection) as client:
        response = client.post(
            "/v1/screening/wallet",
            json={
                "chain_id": 999,
                "address": "0x0000000000000000000000000000000000000000"
            },
        )

    assert response.status_code == 404
    data = response.json()
    assert "Unsupported or disabled chain_id" in data["detail"]

    assert connection.inserted == []


def test_ethereum_mainnet_still_accepted():
    """Ethereum Mainnet (chain_id=1) should continue to work normally."""
    connection = FakeConnection(
        chain_exists=True,
        network_family="EVM",
        chain_enabled=True
    )

    with make_client(connection) as client:
        response = client.post(
            "/v1/screening/wallet",
            json={
                "chain_id": 1,
                "address": "0x0000000000000000000000000000000000000000"
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["result"] == "NO_KNOWN_MATCH"
    assert data["coverage"]["official_snapshots_loaded"] == 0
