import asyncio
import json
import time
from typing import Dict, Any

import websockets
from websockets.server import WebSocketServerProtocol

from server.playerHandler import PlayerHandler

PORT = 8989

PLAYER_HANDLER = PlayerHandler()
PLAYER_HANDLER.start()

# ws -> pid
CLIENTS: Dict[WebSocketServerProtocol, int] = {}

CHAT_ID = 0


def players_payload() -> dict[str, Any]:
    return {
        "type": "players_update",
        "players": PLAYER_HANDLER.list_players(),
    }


async def broadcast(payload: dict[str, Any]) -> None:
    if not CLIENTS:
        return
    msg = json.dumps(payload)
    dead: list[WebSocketServerProtocol] = []
    for ws in list(CLIENTS.keys()):
        try:
            await ws.send(msg)
        except Exception:
            dead.append(ws)

    # cleanup
    for ws in dead:
        pid = CLIENTS.pop(ws, None)
        if pid is not None:
            try:
                PLAYER_HANDLER.unregister(pid)
            except Exception:
                pass


async def handler(ws: WebSocketServerProtocol):
    global CHAT_ID

    # 1) Register
    pid = PLAYER_HANDLER.register()
    CLIENTS[ws] = pid
    print(f"[Server] client connected pid={pid}")

    # tell client its id
    await ws.send(json.dumps({"type": "registered", "id": pid}))

    # broadcast current players
    await broadcast(players_payload())

    try:
        async for message in ws:
            try:
                data = json.loads(message)
            except Exception:
                await ws.send(json.dumps({"type": "error", "message": "invalid json"}))
                continue

            t = data.get("type")

            # 2) Player update
            if t == "player_update":
                x = float(data.get("x", 0))
                y = float(data.get("y", 0))
                map_name = str(data.get("map", ""))

                # optional fields for your 2 pts
                dir_ = str(data.get("dir", "down"))
                moving = bool(data.get("moving", False))

                # If your playerHandler.update supports (dir,moving), use it; otherwise fallback
                try:
                    ok = PLAYER_HANDLER.update(pid, x, y, map_name, dir_, moving)
                except TypeError:
                    ok = PLAYER_HANDLER.update(pid, x, y, map_name)

                if not ok:
                    await ws.send(json.dumps({"type": "error", "message": "update failed"}))
                    continue

                await broadcast(players_payload())

            # 3) Chat
            elif t == "chat_send":
                text = str(data.get("text", "")).strip()
                if text:
                    CHAT_ID += 1
                    chat_msg = {
                        "id": CHAT_ID,
                        "from": f"Player{pid}",
                        "pid": pid,
                        "text": text,
                        "time": time.time(),
                    }
                    await broadcast({"type": "chat_update", "messages": [chat_msg]})

            else:
                await ws.send(json.dumps({"type": "error", "message": f"unknown type: {t}"}))

    except Exception as e:
        print(f"[Server] ws error pid={pid}: {e}")

    finally:
        # disconnect
        CLIENTS.pop(ws, None)
        try:
            PLAYER_HANDLER.unregister(pid)
        except Exception:
            pass
        print(f"[Server] client disconnected pid={pid}")
        await broadcast(players_payload())


async def main():
    print(f"[Server] WebSocket running on localhost:{PORT}")
    async with websockets.serve(handler, "localhost", PORT):
        await asyncio.Future()  # run forever


if __name__ == "__main__":
    asyncio.run(main())
