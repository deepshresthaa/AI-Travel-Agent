import asyncio
import os
import httpx
from dotenv import load_dotenv
load_dotenv()

API_KEY = os.getenv("AVIATIONSTACK_API_KEY")
BASE_URL = "https://api.aviationstack.com/v1"


async def fetch_flight_page(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    params: dict,
    offset: int,
    limit: int = 100,
) -> dict:
    query = {
        "access_key": API_KEY,
        "limit": limit,
        "offset": offset,
        **params,
    }
    async with semaphore:
        resp = await client.get(f"{BASE_URL}/flights", params=query)
        resp.raise_for_status()
        return resp.json()


async def fetch_flights_async(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    params: dict,
    max_pages: int = 3,
    limit: int = 100,
) -> list[dict]:
    # Fetch page 0 first to inspect pagination.total before spawning remaining pages
    first_payload = await fetch_flight_page(client, semaphore, params, offset=0, limit=limit)
    if "error" in first_payload:
        err = first_payload["error"]
        raise RuntimeError(f"Aviationstack error ({err.get('code')}): {err.get('message')}")

    rows = list(first_payload.get("data", []))
    total = first_payload.get("pagination", {}).get("total", len(rows))

    remaining_offsets = [
        page * limit
        for page in range(1, max_pages)
        if page * limit < total
    ]

    if remaining_offsets:
        page_tasks = [
            fetch_flight_page(client, semaphore, params, offset=off, limit=limit)
            for off in remaining_offsets
        ]
        extra_payloads = await asyncio.gather(*page_tasks, return_exceptions=True)
        for payload in extra_payloads:
            if isinstance(payload, Exception):
                raise payload
            if "error" in payload:
                err = payload["error"]
                raise RuntimeError(f"Aviationstack error ({err.get('code')}): {err.get('message')}")
            rows.extend(payload.get("data", []))

    return rows


async def find_connecting_airports_async(
    origin_iata: str,
    dest_iata_list: list[str],
    max_concurrent: int = 3,
) -> set[str]:
    if not API_KEY:
        raise ValueError("Set AVIATIONSTACK_API_KEY in your environment first.")

    semaphore = asyncio.Semaphore(max_concurrent)
    timeout = httpx.Timeout(20.0, connect=10.0)

    async with httpx.AsyncClient(timeout=timeout) as client:
        # Run origin outbound lookup and all destination inbound lookups concurrently
        outbound_task = fetch_flights_async(
            client, semaphore, {"dep_iata": origin_iata.upper()}, max_pages=2
        )
        inbound_tasks = [
            fetch_flights_async(
                client, semaphore, {"arr_iata": dest.upper()}, max_pages=3
            )
            for dest in dest_iata_list
        ]

        results = await asyncio.gather(outbound_task, *inbound_tasks)

    outbound_rows = results[0]
    inbound_rows_all = [row for batch in results[1:] for row in batch]

    reachable_from_origin = {
        f["arrival"]["iata"]
        for f in outbound_rows
        if f.get("arrival") and f["arrival"].get("iata")
    }

    feeds_into_dest = {
        f["departure"]["iata"]
        for f in inbound_rows_all
        if f.get("departure") and f["departure"].get("iata")
    }

    return reachable_from_origin & feeds_into_dest


async def main():
    # Supports one or multiple destination IATA codes (e.g., ["JFK", "EWR", "LGA"])
    hubs = await find_connecting_airports_async("KTM", ["JFK", "EWR"])
    print("Valid 1-stop connecting airports:", sorted(hubs))


if __name__ == "__main__":
    asyncio.run(main())