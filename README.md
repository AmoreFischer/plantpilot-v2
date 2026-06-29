# PlantPilot v2 — 边缘 AI 智能园艺系统

> 一个轻量、可扩展的庭院/农场智能设备管理系统。
> ESP32 + AI 视觉 + RAG 知识库，从单节点到多节点无缝扩展。

## 架构概览

```
PC 云端（你的服务器）
  ├── FastAPI 后端（API + WebSocket + MQTT 桥接）
  ├── PostgreSQL + pgvector（设备数据 + 向量检索）
  ├── RAG 知识库（植物养护手册）
  ├── LLM API 集成（Vision + 文本推理）
  └── 管理仪表盘

        ↕ MQTT / WiFi

ESP32 端侧节点
  ├── 传感器采集（温湿度/土壤/光照）
  ├── 执行器控制（水泵/遮阳/通风）
  ├── 摄像头（ESP32-CAM）拍照上传
  └── 本地极简推理（TFLite Micro，未来扩展）
```

## 项目结构

```
plantpilot-v2/
├── backend/          ← FastAPI 后端服务
├── firmware/         ← ESP32 固件（Arduino / PlatformIO）
├── mock/             ← 模拟设备脚本（无硬件也能跑）
├── docs/             ← 架构设计、API 文档
└── docker-compose.yml
```

## 当前阶段

- [x] 项目规划
- [ ] Phase 1：纯软件后端 + MQTT 通信
- [ ] Phase 2：ESP32 硬件接入
- [ ] Phase 3：AI 能力集成（RAG + 视觉）
- [ ] Phase 4：多节点 + 产品化