# 实现与课程格式

## 目录

| 入口 | 职责 |
| --- | --- |
| [run.py](../run.py) | 选择独立数据目录，启动本地服务与窗口 |
| [web/map.js](../web/map.js) | 六边形外轮廓、层级、联想和讲义 |
| [web/library.js](../web/library.js) | 资料预览、范围选择、分章生成和课程包 |
| [web/practice.js](../web/practice.js) | 出题、原答、提示、批阅和复核 |
| [web/workspace.js](../web/workspace.js) | 分课程的页面位置、右上角任务进度、轮询及结果定位 |
| [workbench/tasks.py](../workbench/tasks.py) | 在本机服务中运行单个后台任务，处理取消、重新连接与写入 |
| [workbench/materials.py](../workbench/materials.py) | 在本机读取用户指定的文档 |
| [workbench/model.py](../workbench/model.py) | 结构化响应、字段约束和来源编号校验 |
| [workbench/codex.py](../workbench/codex.py) | Codex CLI 适配器与五种提示词 |
| [workbench/service.py](../workbench/service.py) | 课程及练习操作，对模型返回内容二次校验 |
| [workbench/store.py](../workbench/store.py) | 本机存储、独立课本版本与乐观并发检查 |
| [workbench/records.py](../workbench/records.py) | 从有效批阅事件重新推算记录 |
| [workbench/server.py](../workbench/server.py) | 回环地址、会话校验和静态资源清单 |

六边形使用轴坐标。每个词块由同心范围内的小格合并而成。绘制程序舍去相邻小格共用的边，再沿外边界生成闭合 SVG 路径。第一层中心、第二层主题、第三层细点分别用 19、7、1 格。进入细目层时，知识点成为新的中心。一个视图展示至多六个外圈词块，可分页或使用完整目录。地图表达联想，词块相邻不自动建立逻辑蕴含、先修关系或评分权重。

## 课程包

[完整示例](../examples/demo.json) 是一个可在“课程 → 导入课程包”中安装的 UTF-8 JSON 文件。手写或自行生成都可以。安装时保留数据，分配独立课程编号。课程中的所有正文按纯文字显示。公式使用 Unicode，原始 HTML 与脚本不会作为讲义执行。

| 位置 | 字段和含义 |
| --- | --- |
| 根 | `format` 固定为 `hex-study/v1`，`title` 是课程名，`chapters` 和 `sources` 均为数组 |
| 章 | `title`、`summary`、`topics` |
| 节 | `title`、`summary`、`points` |
| 知识点 | `title`、`explanation`、`formula`、`symbols`、`derivation`、`example`、`limits`、`question`、`answer`、`terms`、`refs`、`links` |
| 细目 | `terms` 中每项为 `title` 与 `definition`，支持术语、步骤和判据 |
| 引用 | `refs` 为从 1 开始的资料页编号。一个知识点可跨多页，编号需要在来源范围内 |
| 联想 | `links` 填入同门课其他知识点的完整标题。双方同名术语也能形成联想。更换标题后应核对联想关系 |
| 原资料 | `sources` 每页含 `label`、`text` 以及 `images`。图片仅接收 base64 JPEG 或 PNG 的 data URL，每页至多 4 张 |

没有公式时 `formula` 和 `symbols` 均为空字符串。没有联想或图例时对应字段为空数组。其余讲义内容应具备明确含义。开发者可运行 `python tools/check.py examples/demo.json --bank examples/questions.json`。运行 `python tools/check.py --schema` 可查看结构约束。长度、引用范围、必填内容等额外检查在 Python 中执行。

## 题库

学习地图和练习题独立存放。题库文件是 UTF-8 JSON 数组，可参照 [questions.json](../examples/questions.json)。

```json
[
  {
    "stem": "一组记录中有 20 个雨天，其中有 6 天迟到。给定当天有雨，迟到比例是多少？",
    "hint": "分母取决于已知条件。",
    "solution": "分母为 20。6/20 等于 30%。",
    "targets": ["0.1.0"]
  }
]
```

知识点地址使用从 0 开始的“章.节.点”，例如 `0.1.0` 表示第一章第二节第一个点。第四级地址另加细目下标。题库的 `targets` 长度为 1 至 3，第一项为主考点，其余为关联点。界面的“管理原题库”可导出当前课程的编号表。相同课内两端去空白后题干完全相同的原题只录一次。一次最多 500 题。

## 切页与任务

页面先保存当前课程的笔记、练习或建课草稿，再保存该课程的标签位置。SQLite 的 `meta` 表用 `tabs:<课程编号>` 存放页面、出题表单和近期滚动位置。作答、追问和选卡与题目版本一同保存。删除课程时同时移除该课的标签位置。导出的课程包不含这些记录。

前端通过 `task-start` 提交，在 `task-state` 查询进度，读完用 `task-seen` 确认。任务号在当前任务有效期间去重。后端记录课程、题号和状态，在工作线程中调用原有的校验与保存逻辑。取消发生在进入写入阶段之前时，即便模型随后返回，结果也不入库。任务期间，其他题目的草稿与地图笔记可独立保存。建课使用共享草稿，写入前核对版本。

浏览器刷新后可以重新查询尚在运行的服务。服务重启后，已保存的课程、题目、笔记与草稿仍在，运行中的任务和未读提示不会重建。多窗口同时改写同一题会触发版本检查，同一课程的标签位置以最近一次成功写入为准。

## Codex 请求边界

本机应用通过 [Codex 非交互模式](https://developers.openai.com/codex/noninteractive/) 调用使用者自己安装的 CLI。每次请求都有临时工作目录、标准输入、结构化结果约束和超时。课程材料和原答不拼接进命令行。应用不读取登录令牌。工作台关闭 CLI 的网页搜索、命令执行、记忆读取、子代理等能力并指定只读模式，参数不受支持时请求失败。命令行工具本身及其服务仍按用户的登录方式与服务设置运行。使用者应当信任本机可执行文件并了解其数据处理方式。

| 操作 | 提交给 Codex 的学习内容 |
| --- | --- |
| 建课 | 课程和章节标题、补充要求、勾选资料的序号和文字、明确选择发送的图片 |
| 出题 | 选定范围内至多 16 个候选点的核心讲义、难度、题型、要求、指定的细目。变式还包含原题、是否作废和最近反馈 |
| 批阅 | 题干、参考解、本次手打思路。不会附加选卡、历史成绩或置信度 |
| 追问 | 题干、参考解、当前草稿、最近两次答题与反馈、五轮对话、本次追问 |
| 复核 | 题干、参考解、最近原答、原判、复核理由 |

引用需要能在原答中逐字找到。原始批阅、复核和纠正后的参考解保留在本机。返回的题目必须落在本次候选范围。以上都是可自动检查的条件，仍需要人工判断论证是否正确、引用是否切题。

## 开发与发布

```sh
python -m unittest discover -s tests -v
python tools/check.py examples/demo.json --bank examples/questions.json
python run.py --no-browser --data-dir .local/test
```

单元测试不使用真实的 Codex 账户。适配器可通过 `Service(store, engine=...)` 注入测试替身。运行 [本机验证清单](verification.md) 可以另行检查实际模型、界面和打包内容。

[Windows 打包脚本](../tools/portable.py) 从 Python 官方站和 PyPI 获取固定版本的存档并校验 SHA-256。默认缓存位于 `build/vendor/`，可使用 `--cache` 指向已有的离线缓存。脚本按文件清单构建 ZIP，不扫描用户数据库目录。依赖包的许可信息在 [THIRD_PARTY.md](../THIRD_PARTY.md)。

```sh
python tools/portable.py
```

工具只监听本机回环地址，限制允许的静态路径，请求同时校验 Host、Origin 和本次启动的密钥。程序没有面向网络用户的登录与分权系统，不能直接作为学校的公网服务部署。请勿把运行中的地址、数据库、原始课件、答卷、带个人信息的截图或凭证提交到仓库或 issue。
