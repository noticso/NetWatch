from fastapi import WebSocket, WebSocketDisconnect

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            
    async def send_personal_message(
        self,
        message: dict,
        websocket: WebSocket
    ) -> None:
        if websocket in self.active_connections:
            await websocket.send_json(message)

    async def broadcast(self, message: dict) -> None:
        for websocket in self.active_connections.copy():
            try:
                await self.send_personal_message(message, websocket)
            except (WebSocketDisconnect, OSError):
                self.disconnect(websocket)