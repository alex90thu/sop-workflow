# SATO

[Paper reproduction, semantic splitting example, figure data and provenance](paper/README.md)

从成品 SOP 到每日工单的原型。工作流以带类型端口的节点 JSON 表达，画布参考 [ComfyUI 前端](https://github.com/Comfy-Org/ComfyUI_frontend) 的节点和连线组织方式。

| 环节 | 输入 → 输出 | 入口 |
|---|---|---|
| SOP 拆解 | 成品 SOP → 操作、对象、计量口径、前后依赖 | [节点规格](docs/node-spec.md) |
| 补齐参数 | 每个 Unit 的人工分钟、设备分钟、过夜许可 | [采集服务](collector/server.py)；过夜许可由流程节点的 overnightAfter 保存 |
| 工作组织 | 已核定的依赖、人员、设备与时长 → 分钟级计划与小时派单 | [排程原型](scheduler/scheduler.mjs) |
| 可视化 | 工作流 JSON → 节点画布；排程结果 → 甘特图、每日工单 | [节点画布](viewer/index.html)；[流程说明](docs/pipeline.md) |

## 快速试用

- 用浏览器打开 viewer/index.html，查看随仓库提供的虚构样品链，或载入自己的工作流 JSON。
- 运行 node scheduler/demo.mjs 生成模拟排程。运行 node --test scheduler/scheduler.test.mjs 检查前置关系、资源冲突及小时派单。
- 用 Python 3.10+ 运行 python collector/server.py --init-only，可初始化本地 SQLite 示例数据。去掉 --init-only 可启动填写服务。服务的访问凭据由本地数据目录生成。

这是原型汇总。节点画布和分钟排程是独立入口，尚未把节点 JSON 自动编译为周排程。五日过夜排程和工单是此前验证过的工作方式，其内部数据不随仓库发布。

## 项目演示

[HTML 幻灯片](presentation/index.html)包含交互甘特图、物料交接工单、节点画布及内嵌的 D1 打印样张。下载后在浏览器中打开。此演示含已验收的项目案例，不连接采集服务。


[可离线复现的单员工排班 harness、三种模型与 Figure 4](benchmark/setup_harness/README.md)
