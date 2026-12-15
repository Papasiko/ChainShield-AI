from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/v1/chains", tags=["chains"])


@router.get("", summary="List supported screening chains")
async def list_chains(request: Request) -> dict[str, object]:
    pool = request.app.state.db_pool
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT chain_id, chain_key, display_name, network_family, native_asset, is_enabled
            FROM supported_chains
            WHERE is_enabled = TRUE
            ORDER BY chain_id
            """
        )
    return {
        "items": [
            {
                "chain_id": row["chain_id"],
                "key": row["chain_key"],
                "name": row["display_name"],
                "network_family": row["network_family"],
                "native_asset": row["native_asset"],
                "enabled": row["is_enabled"],
            }
            for row in rows
        ],
        "count": len(rows),
    }
