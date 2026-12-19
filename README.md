# warframe-wiki-rotation-nnm

独立验证四个 Warframe 英文 Wiki 页面能否在无人值守环境生成结构化观测。独立维护轮换观测，不改动 NnmBot 或官方静态数据源。

## 本地运行

使用 Python 3.12 和本机已安装的完整 Chrome/Chromium。Linux 图形模式需要 Xvfb、xauth 与可正常运行 Chromium 的普通用户。设置 CHROME_BIN 为浏览器可执行文件的绝对路径。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v
.venv/bin/python collect.py --browser "$CHROME_BIN"
```

Linux 无桌面时给最后一条命令加上 `xvfb-run -a`。用 `--pages descendia` 可单独检查某页。使用 `--fixtures 目录` 回放四份正文，文件名依次为 Acrithis.html、Descendia.html、Ergo_Glast.html、Eleanor_Nightingale.html。回放结果写入 replay/，时间为空，不能拿去发布。

## GitHub 托管验证

推送采集代码、依赖或工作流到 main 会触发 Ubuntu 采集。probe 工作流允许手动选择 Ubuntu 或 macOS。它使用运行机上的 Chrome，不调用 Playwright，不携带个人会话。仅在将仓库变量 ENABLE_WIKI_PROBE 设为 true 后执行计划任务，默认 Ubuntu。北京时间每天 09:13、12:24、17:19、23:11 检查全部页面。另在 02:37、05:37、08:37、10:37、14:37、19:37、21:37 检查已发布的终幕数据，仅在缺失或过期时单独采集埃莉诺。GitHub 调度可能延迟。遇到人机验证或限流停止本次任务。

采集任务无写权限，保留 7 天的 JSON 诊断产物。主分支独立发布任务将有变化的业务数据和 rotation-UTC时间戳 标签原子推送。42 表示限流，43 表示正文过大，44 表示拒绝访问，45 表示正文缺失，46 表示非预期跳转，47 表示验证未完成，48 表示未获得成功文档。部分失败会标记任务失败，仍可检查已成功的页面。

## 数据边界

每个成功页面单独原子替换 out/ 下同名 JSON。status.json 只记录本次尝试。旧文件可能仍在，必须同时检查状态和 fetchedAt。抓取时间不代表上报时间。dateLabel 原样保留，武器没有可靠上报日期，batch 仅表示页面所示批次。数据仅为玩家上报。验证阶段要求完整表格，不能把缺行、验证页或错误响应写成空奖励。

发布文件位于 data/latest/rotations.json。客户端通过 GitHub tags 查找最新 rotation- 标签的提交 SHA，再读取 https://cdn.jsdelivr.net/gh/RC31RC/warframe-wiki-rotation-nnm@<SHA>/data/latest/rotations.json 。每个报告独立过期，旧记录保留用于比较，不能跨轮展示。武器加成为本轮观察值，无法证明玩家的提交时间。未变化的表不延长有效期。人工确认优先。

数据来自 [Warframe Wiki](https://wiki.warframe.com/)，每组保留来源链接，仅提取玩家上报的物品和数值。
