## 1.5.3.1 (2026-12-13)

### 🐛 Bug修复

- 修复 1.5.3 发布包 Agent 连不上：包内 Agent 运行时（MaaFw 5.12.3，protocol 7）与配套定制 GUI 加载的 MaaFramework 5.14.3（protocol 8）跨协议代，AgentClient 直接拒连并循环重启 AgentServer。根因是 install.yml 每次发版拉取 GUI 的 latest release，而 `requirements.txt` 仍钉 5.12.3；现改为 `MaaFw==5.14.3` 与 GUI 逐版本对齐 @quietlysnow

### 🔧 优化

- AGENTS.md 同步 MaaFw 版本说明（§2.4 / §7.3 / §9）@quietlysnow

## 1.5.3 (2026-12-13)

### ✨ 新增

- 新增「暗域自动重开」任务（官服，`暗域自动重开.json` 97 节点）：导航进暗域，三处情报各打 4 次，增益按编号卡成对选满，三类开战弹窗统一识别；agent 新增 AnyuMondayGate / AnyuWeeklyGate / AnyuClaimGate / AnyuMarkRun 四个自定义动作，运行记录写 `config/anyu_weekly.json`；interface 增加「运行门闩」选项（一期一次 / 每次都跑）@jie200598
- 新增「助手待办（官服试验）」任务：`助手待办.json` / `助手快捷领取.json` / `助手扩展事务.json`，按夜莺助手列出的已适配待办逐条处理；option「助手体力处理」默认保留体力 @murongshan

### 🐛 Bug修复

- 领取体力：给「返回按钮」补 post_wait_freezes（30 → 500ms、间隔 300ms），「管理局入口」等画面静止后再判体力，修复慢机过场淡入被误判后跳个人名片、与主菜单反复互开的问题 @quietlysnow
- 暗域自动重开：行动开始 timeout 8000 → 30000、打开队伍 6000 → 10000，on_error 重试打开队伍 / 作战开始；新增「暗域_兜底返回」连按 3 次返回键退回主菜单，门闩改按 ISO 周判定 @jie200598
- 暗域自动重开：AnyuMarkRun 补写 last_run_ts / last_run，与门闩读取的键对齐；写盘失败只记日志，不影响任务 @quietlysnow
- 暗域自动重开：期数 OCR 的 roi 放宽，避免「第 N 期」被框掉 @jie200598
- 秘盟兑换：新增采购办 / 玩法兑换 / 秘盟兑换三个入口节点与侧栏上滑，入口超时 8s；已在兑换页时直接开跑 @quietlysnow
- 破碎防线：调整 max_hit 与滑动坐标，补充非周一、奖励与预览分支 @quietlysnow

### 🔧 优化

- 新增 CONTRIBUTING.md 贡献指南与 tools/recognition_probe.py 离线识别工具 @quietlysnow
- 文档：本地 MaaFW 文档副本取消跟踪，协议链接改指官网；问题反馈模板去掉日志面板导出与 config 附件提示 @quietlysnow
- 删除已失效的 `global/pipeline/破碎防线.json` overlay，交回 base 接管 @quietlysnow

## 1.5.2 (2026-10-20)

### ✨ 新增

- 新增「秘盟兑换」任务：在采购办 → 玩法兑换 → 秘盟兑换页按本月限购买满勾选物资，初阶 / 中阶 / 高阶三档自动依次切换，每档横滑一屏覆盖完整列表；换空的物资自动收尾 @quietlysnow

### 🐛 Bug修复

- 抽卡记录：页码读不出时改用行内容判停，修复发布安装第 10 页起记录被静默截断的问题——发布包解释器没有 cv2，放大静默失效；现改用纯 numpy 放大，并以行内容比对作为第二判据 @quietlysnow
- 抽卡记录：补装 openpyxl，修复 xlsx 导出被静默跳过、只拿到 md 摘要的问题 @quietlysnow

### 🔧 优化

- 问题反馈模板：日志收集改为上传整个 logs 与 debug 文件夹，并去掉脚手架遗留的「MXX」占位文本 @quietlysnow
- AGENTS.md 补 §14 秘盟兑换与 §2.5 页号识别，修正选项组数量 @quietlysnow

## 1.5.1 (2026-10-11)

### 🐛 Bug修复

- 修复发布安装（1.5.0 及更早）启动即报「Agent 启动失败」、任务连不上设备的问题：打包漏带 agent 脚本、又要求用户自备 Python，现改为包内自带便携解释器与 MaaFw 依赖 @quietlysnow
- 登录前处理新增「安装包检查中」等待轮询，timeout 30s → 90s（官服 / B服），修复冷启动较慢时任务抢跑 @quietlysnow

### 🔧 优化

- 程序图标重打：16/24/32 用「脸 + 护目镜」裁切、48 以上用原画；新增 tools/build-icon.py 与 AGENTS.md §13 维护说明 @quietlysnow
- 配套 GUI 更新到定制版 v1.1：窗口图标保住 .ico 原始字节（不再被缩成单帧 512），活动提醒的启动采集按安装根解析脚本路径 @quietlysnow
- 打包链路：四条腿各自在目标平台 runner 构建、包内运行时按平台现备；发版说明末尾的 Mirror酱 链接排版修正 @quietlysnow

## 1.5.0 (2026-10-10)

### ✨ 新增

- 新增「抽卡记录」任务：自动翻查游戏内抽卡记录页，逐条落档时间 / 卡池 / 稀有度 / 角色 @quietlysnow
- 配套 GUI 更新到定制版 v1.0，新增「抽卡记录」「活动提醒」两个页面 @quietlysnow
- 新增多账号轮换生成器与队列尾「收工」脚本（tools/）@jie200598

### 🐛 Bug修复

- 破碎防线：修复内海地图进不去，改为复位 + 分步拖动重新识别，并新增周一门闩 @jie200598
- 浊暗之阱：重写扫荡流程，修复进不去与卡死问题，新增「助手模式」兜底入口 @jie200598
- 启动流程：移除刮刮乐遗留的滑动跳转，「首页」改为弹窗链末尾（B服 / 国际服 同步）
- 破碎防线：去掉 next 与 on_error 指向同一节点的重复项
- 国际服 overlay：被新流程取代的旧节点交给 base 接管

### 🔧 优化

- 抽卡记录：档案按追踪类型分文件存放，新增「识别方式」选项（完整识别 / 识别到已知停止）
- 公告新增「抽卡记录使用说明」并顺延编号，鸣谢补充 4 位贡献者；图标改用 logo.ico / logo.png
- 全仓 pipeline 统一 v2 对象式写法；README 与 AGENTS 文档补充
- 打包链路：GUI 下载源改为定制版 MFAAvalonia-MBCC，修复 configure.py 缺 MaaCommonAssets 时中断打包

## 1.4.7 (2026-09-14)

### 🐛 Bug修复

- 采购办节点「精选推荐」改名为「追踪特典」 @quietlysnow

## 1.4.6 (2026-08-04)

### ✨ 新增

- 增加管理局活动月卡领取 @quietlysnow

## 1.4.5 (2026-07-30)

### 🐛 Bug修复

- 修复扫荡记忆风暴时，第二次执行可能弹出"锈河调令不足，是否购买锈河调令"导致任务卡住的问题
- 新增"扫荡调令不足"节点，识别"调令不足"弹窗并点击"取消"返回主菜单
- 在"记忆风暴"入口和"记忆风暴扫荡"流程中加入该处理分支

[已有 Mirror酱 CDK？点击前往高速下载](https://mirrorchyan.com/zh/projects?rid=MBCCtools)
