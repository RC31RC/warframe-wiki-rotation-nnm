# warframe-wiki-rotation-nnm

英文 Wiki 用 DrissionPage 采集，中文灰机 Wiki 用 Playwright 采集。两站串行使用本机的 Chrome。英文站提供轮换观测，中文站提供译名和独立诊断。采集项目不修改 NnmBot 或官方静态数据。

| 组别 | 英文观测 | 中文诊断 |
| --- | --- | --- |
| acrithis | [言录使当前五件商品及上报日期](https://wiki.warframe.com/w/Acrithis/Current_Offerings) | [言录使每周候选池](https://warframe.huijiwiki.com/wiki/言录使) |
| descendia | [沉沦之地当周楼层奖励](https://wiki.warframe.com/w/The_Descendia) | [普通和钢铁分层奖池](https://warframe.huijiwiki.com/wiki/沉沦之地) |
| tenet | [信条五件武器的元素与加成](https://wiki.warframe.com/w/Ergo_Glast) | [佩兰数列的武器清单](https://warframe.huijiwiki.com/wiki/佩兰数列) |
| coda | [终幕批次、七件武器的元素与加成](https://wiki.warframe.com/w/Eleanor) | [埃莉诺页面的批次和候选清单](https://warframe.huijiwiki.com/wiki/埃莉诺) |
| natahgasa | [娜塔喀萨更新日期、每周商品及各项材料](https://wiki.warframe.com/w/Natahgasa) | [材料名称、商品与英文页的差异](https://warframe.huijiwiki.com/wiki/娜塔喀萨) |

## 本地运行

使用 Python 3.12 和本机已安装的完整 Chrome/Chromium。Linux 图形模式需要 Xvfb、xauth 与可正常运行 Chromium 的普通用户。设置 CHROME_BIN 为浏览器可执行文件的绝对路径。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v
.venv/bin/python collect.py --browser "$CHROME_BIN"
```

Linux 无桌面时给最后一条命令加上 `xvfb-run -a`。用 `--pages natahgasa` 可单独检查两站的娜塔喀萨。用 `--fixtures 目录` 回放正文。文件名依次为 Acrithis、Descendia、Ergo_Glast、Eleanor_Nightingale、Natahgasa，英文文件加 `.html`，中文文件加 `.zh.html`。回放结果写入 replay/，时间为空，不能发布。

## GitHub 托管验证

推送采集代码、名称表、依赖或工作流到 main 会触发 Ubuntu 采集。probe 工作流允许手动选择 Ubuntu 或 macOS。它使用运行机上的 Chrome，不携带个人会话。仅在将仓库变量 ENABLE_WIKI_PROBE 设为 true 后执行计划任务，默认 Ubuntu。北京时间每天 09:13、12:24、17:19、23:11 串行检查两站各五页。另在 02:37、05:37、08:37、10:37、14:37、19:37、21:37 检查已发布的终幕数据，仅在缺失或过期时补采两站的埃莉诺。GitHub 调度可能延迟。

每页只发起一次导航，最多等 85 秒。若响应带有 `cf-mitigated: challenge`，日志记录站点和 HTTP 状态，继续等待浏览器在原导航中返回同一文章的正常响应。验证未完成、拒绝访问或限流时跳过本站剩余页面，另一站仍独立采集。42 表示限流，43 表示正文过大，44 表示拒绝访问，45 表示正文缺失，46 表示非预期跳转，47 表示验证未完成，48 表示未获得成功文档。

采集任务无写权限。每页成功后原子替换 out/ 下对应 JSON。status.json 只记录本轮尝试，必须同时检查状态和 fetchedAt，旧文件可能仍在。英文失败会标记任务失败，仍可发布其他有效页面。中文失败只记入摘要。中英文结果随 observations 产物保存 7 天，中文文件以 `.zh.json` 结尾，带 `diagnosticOnly: true`、页面倒计时和对照摘要。中文站先访问娜塔喀萨。候选池、定时器和商品表仅用于诊断，只有独立提取的中英文名称对可参与补译。

## 发布边界

主分支独立发布任务仅接受指定英文来源的当轮成功观测，将有变化的业务数据和 rotation-UTC时间戳 标签原子推送。客户端通过 GitHub tags 查找最新 rotation- 标签的提交 SHA，再读取 https://cdn.jsdelivr.net/gh/RC31RC/warframe-wiki-rotation-nnm@<SHA>/data/latest/rotations.json 。

观测来自玩家上报，抓取时间不代表上报时间。dateLabel 保留页面日期，武器没有可靠上报日期，batch 仅表示页面所示批次。每份报告独立过期，旧记录用于比较，不能跨轮展示。未变化的表不延长有效期。人工确认优先。

娜塔喀萨只读 Weekly Rotation 商品区，排除往期商品和候选资源。更新日期省略年份时只和抓取当周截至当天的 UTC 日期比对，下一个 UTC 周一 00:00 到期。最多 9 件，需包含常驻的 Vosfor Cache、Kuva 和至少一件轮换商品。商品重复、卡片解析失败、材料重复或数量异常时整组跳过。

`data.offers` 按页面顺序保存商品名 `name`、单份数量 `count`、页面标注的倍数 `multiplier` 和材料列表 `costs`。每项材料独立记录 `name` 和 `count`。未标注数量或倍数时对应值为 1。例如 `5 X 20000 Kuva` 保留倍数 5 和单份数量 20000，材料按页面原值记录，不乘倍数。加成天数保留在商品名中。

## 娜塔喀萨中文名称

[离线名称表](data/natahgasa.zh-CN.json) 分开记录商品和兑换材料。以[中文 Wiki 的当期、往期商品和候选资源](https://warframe.huijiwiki.com/wiki/娜塔喀萨)核对英文键与材料中文名，商品区仍用英文的名称按[游戏语言数据](https://github.com/RC31RC/warframe-datasource-nnm/blob/5fb937ced0d3e6b51ea4a7e38227843c351fd515/data/latest/reference/language-strings.json.gz)核对，空格沿用游戏文本。初始表包含 22 个商品名和 8 个材料名，含普通与 Tau 融造源力石的不同颜色。词表只描述名称，不表示这些物品都会上架。

每次发布先校验英文页的来源、周次、商品和材料。只为本次英文商品以及实际列出的材料补充 zhName，保留原始英文 name。

1. 已存名称优先。中文页根据商品图标和材料链接的英文键提取中文名，同一键出现冲突时不采信。仅使用本次采集成功、来源正确且在一小时以内的中文观测。
2. 仍有缺项时，按需读取一次固定版本的游戏语言表，经 SHA-256 校验后只接受完整英文名唯一对应的译名。更新语言表版本时同步核对 localization.py 中的提交和文件摘要。
3. 新译名与快照一起提交，后续轮换可直接复用。两处都没有可靠译名时保留英文、数量和全部材料，zhName 为 null，工作流发出警告。人工修订直接修改名称表，翻译变化不会更新 observedAt 或 expiry。
