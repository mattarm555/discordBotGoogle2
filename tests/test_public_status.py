r"""Checks the public status endpoint without Discord or the game server.

From the bot folder: venv\Scripts\python.exe tests/test_public_status.py
"""
import asyncio, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import aiohttp
from cogs.server_status import ServerStatus, PUBLIC_PATH

async def main():
    cog = ServerStatus(bot=None)
    p = cog._public_payload
    assert p(None)["server"] == "offline" and p(None)["players"] == []
    assert p({"online": False})["server"] == "offline"
    assert p({"online": True})["players"] is None
    got = p({"online": True, "players": ["amy", "  bob  smith ", "x\x00y", "", "z" * 50]})
    assert got["server"] == "online" and got["players"] == ["amy", "bob smith", "xy", "z" * 32], got
    assert len(p({"online": True, "players": [str(i) for i in range(100)]})["players"]) == 60

    await cog._start_public_server(8791)
    try:
        async with aiohttp.ClientSession() as http:
            async with http.get(f"http://127.0.0.1:8791{PUBLIC_PATH}") as r:
                assert r.status == 503, r.status
            cog.public_status = got
            async with http.get(f"http://127.0.0.1:8791{PUBLIC_PATH}") as r:
                assert r.status == 200
                assert r.headers["Access-Control-Allow-Origin"] == "https://mattarm555.github.io"
                assert r.headers["Cache-Control"] == "no-store"
                assert (await r.json())["players"] == got["players"]
            async with http.get("http://127.0.0.1:8791/") as r:
                assert r.status == 404
            async with http.post(f"http://127.0.0.1:8791{PUBLIC_PATH}") as r:
                assert r.status == 405
    finally:
        await cog.public_runner.cleanup()
    print("PUBLIC STATUS PASS")

asyncio.run(main())
