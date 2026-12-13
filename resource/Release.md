## 1.5.3.1 (2026-12-13)

### 🐛 Bug修复

- 修复 1.5.3 更新后 Agent 连不上、日志反复出现「Protocol version mismatch / Please update AgentServer」的问题：包内 Agent 运行时仍是 MaaFw 5.12.3（protocol 7），而配套 GUI 已带 MaaFramework 5.14.3（protocol 8）；现把 Agent 运行时同步到 MaaFw 5.14.3 @quietlysnow

### 🔧 优化

- AGENTS.md 同步 MaaFw 版本说明（§2.4 / §7.3 / §9），避免下次发版再出现包内绑定与 GUI 跨代 @quietlysnow

[已有 Mirror酱 CDK？点击前往高速下载](https://mirrorchyan.com/zh/projects?rid=MBCCtools)
