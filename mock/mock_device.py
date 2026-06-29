"""
PlantPilot v2 — Mock Device Simulator
模拟一个 ESP32 设备，通过 MQTT 上报传感器数据、接收指令
无硬件也能跑通全链路

用法：
    python mock/mock_device.py --device-id plant-001

需要先启动 Mosquitto：
    docker compose up -d mosquitto postgres
"""

import argparse
import json
import random
import time
from datetime import datetime

import paho.mqtt.client as mqtt

MQTT_BROKER = "localhost"
MQTT_PORT = 1883
TOPIC_PREFIX = "plantpilot/"


class MockDevice:
    """模拟一个 ESP32 园艺设备节点"""

    def __init__(self, device_id: str, interval: float = 5.0):
        self.device_id = device_id
        self.interval = interval  # 上报间隔（秒）
        self.temperature = 25.0
        self.humidity = 60.0
        self.soil_moisture = 45.0
        self.light = 800.0
        self.water_pump = False  # 水泵状态
        self.running = True

        # MQTT 客户端
        self.client = mqtt.Client(client_id=f"mock-{device_id}")
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            print(f"[{self.device_id}] MQTT connected")
            # 订阅本设备的指令 topic
            client.subscribe(f"{TOPIC_PREFIX}commands/{self.device_id}")
        else:
            print(f"[{self.device_id}] MQTT connection failed: {rc}")

    def _on_message(self, client, userdata, msg):
        """收到控制指令"""
        try:
            command = json.loads(msg.payload)
            action = command.get("action", "")
            print(f"[{self.device_id}] Received command: {action}")

            if action == "water":
                self.water_pump = True
                print(f"  → Starting water pump")
            elif action == "stop_water":
                self.water_pump = False
                print(f"  → Stopping water pump")
            elif action == "light_on":
                print(f"  → Turning light ON")
            elif action == "light_off":
                print(f"  → Turning light OFF")
            else:
                print(f"  → Unknown command: {action}")

        except json.JSONDecodeError:
            print(f"[{self.device_id}] Invalid command payload")

    def _simulate_sensors(self):
        """模拟传感器数据变化"""
        self.temperature += random.uniform(-0.5, 0.5)
        self.temperature = max(15, min(40, self.temperature))

        self.humidity += random.uniform(-2, 2)
        self.humidity = max(30, min(95, self.humidity))

        if self.water_pump:
            self.soil_moisture += random.uniform(0.5, 2)
        else:
            self.soil_moisture -= random.uniform(0.1, 0.5)
        self.soil_moisture = max(10, min(100, self.soil_moisture))

        self.light += random.uniform(-50, 50)
        self.light = max(0, min(2000, self.light))

    def publish_telemetry(self):
        """上报传感器数据"""
        self._simulate_sensors()
        payload = {
            "device_id": self.device_id,
            "temperature": round(self.temperature, 1),
            "humidity": round(self.humidity, 1),
            "soil_moisture": round(self.soil_moisture, 1),
            "light": round(self.light, 1),
            "water_pump": self.water_pump,
            "timestamp": datetime.now().isoformat(),
        }
        topic = f"{TOPIC_PREFIX}telemetry/{self.device_id}"
        self.client.publish(topic, json.dumps(payload))
        status = "🌿" if not self.water_pump else "💧"
        print(
            f"[{self.device_id}] {status} "
            f"T={payload['temperature']:.1f}°C "
            f"H={payload['humidity']:.0f}% "
            f"S={payload['soil_moisture']:.0f}% "
            f"L={payload['light']:.0f} lux"
        )

    def run(self):
        """主循环"""
        self.client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
        self.client.loop_start()

        try:
            while self.running:
                self.publish_telemetry()
                time.sleep(self.interval)
        except KeyboardInterrupt:
            print(f"\n[{self.device_id}] Stopping...")
        finally:
            self.client.loop_stop()
            self.client.disconnect()
            print(f"[{self.device_id}] Disconnected")


def main():
    parser = argparse.ArgumentParser(description="PlantPilot Mock Device")
    parser.add_argument("--device-id", default="plant-001", help="设备 ID")
    parser.add_argument("--interval", type=float, default=5.0, help="上报间隔（秒）")
    args = parser.parse_args()

    device = MockDevice(device_id=args.device_id, interval=args.interval)
    device.run()


if __name__ == "__main__":
    main()