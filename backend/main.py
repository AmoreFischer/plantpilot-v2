"""
PlantPilot v2 — Backend API
FastAPI 后端：设备管理 + MQTT 桥接 + RAG 知识库
"""

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Optional

import paho.mqtt.client as mqtt
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# --- 配置 ---
MQTT_BROKER = "localhost"  # docker-compose 中为 mosquitto
MQTT_PORT = 1883
MQTT_TOPIC_PREFIX = "plantpilot/"

logger = logging.getLogger("plantpilot")


# --- MQTT 客户端 ---
class MQTTManager:
    """管理 MQTT 连接和消息分发"""

    def __init__(self):
        self.client = mqtt.Client()
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.connected = False
        self.ws_clients: list[WebSocket] = []

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            logger.info("MQTT connected successfully")
            self.connected = True
            # 订阅所有设备上报
            client.subscribe(f"{MQTT_TOPIC_PREFIX}telemetry/#")
        else:
            logger.error(f"MQTT connection failed: rc={rc}")

    def _on_message(self, client, userdata, msg):
        """收到设备上报，广播到所有 WebSocket 客户端"""
        payload = msg.payload.decode()
        logger.debug(f"MQTT received [{msg.topic}]: {payload[:100]}")
        # 这里后续会存入数据库
        asyncio.create_task(self._broadcast_ws({
            "topic": msg.topic,
            "payload": json.loads(payload) if payload.startswith("{") else payload,
        }))

    async def _broadcast_ws(self, data: dict):
        """广播到所有连接的 WebSocket 客户端"""
        disconnected = []
        for ws in self.ws_clients:
            try:
                await ws.send_json(data)
            except Exception:
                disconnected.append(ws)
        for ws in disconnected:
            self.ws_clients.remove(ws)

    def start(self):
        self.client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
        self.client.loop_start()

    def stop(self):
        self.client.loop_stop()
        self.client.disconnect()

    def publish(self, topic: str, payload: dict):
        """发送指令到设备"""
        self.client.publish(
            f"{MQTT_TOPIC_PREFIX}commands/{topic}",
            json.dumps(payload),
        )


mqtt_manager = MQTTManager()


# --- 应用生命周期 ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时连接 MQTT
    mqtt_manager.start()
    logger.info("PlantPilot v2 started")
    yield
    # 关闭时断开
    mqtt_manager.stop()
    logger.info("PlantPilot v2 stopped")


app = FastAPI(title="PlantPilot v2", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- 数据模型 ---
class CommandRequest(BaseModel):
    device_id: str
    action: str  # "water", "light_on", "light_off", etc.
    params: Optional[dict] = None


class DeviceTelemetry(BaseModel):
    device_id: str
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    soil_moisture: Optional[float] = None
    light: Optional[float] = None


# --- API 路由 ---
@app.get("/")
async def root():
    return {"service": "PlantPilot v2", "status": "running"}


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "mqtt_connected": mqtt_manager.connected,
    }


@app.post("/devices/{device_id}/command")
async def send_command(device_id: str, cmd: CommandRequest):
    """向指定设备发送控制指令"""
    mqtt_manager.publish(device_id, cmd.model_dump())
    return {"status": "sent", "device_id": device_id, "command": cmd.action}


@app.post("/telemetry")
async def receive_telemetry(data: DeviceTelemetry):
    """HTTP 方式接收设备上报（备用方案，主用 MQTT）"""
    logger.info(f"Telemetry from {data.device_id}: {data.model_dump()}")
    return {"status": "received"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 实时推送设备数据到前端"""
    await websocket.accept()
    mqtt_manager.ws_clients.append(websocket)
    try:
        while True:
            # 保持连接，接收心跳
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        mqtt_manager.ws_clients.remove(websocket)