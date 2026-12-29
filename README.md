# Hex Study · 六边形知识工作台

用自己的课件建立知识地图，写下解题思路，让 Codex 检查推理。每门课的讲义、笔记和答题记录都在自己的电脑上管理。

**[Windows 便携版](https://github.com/bolsheunion/hex-study-workbench/releases/latest)　·　[使用手册](docs/guide.md)　·　[课程格式与架构](docs/architecture.md)　·　[MITNC-1.1](LICENSE)**

![示例课的六边形知识地图与章目录示意](docs/preview.svg)

## 可以先试一道题

100 天里有 20 天下雨，14 天迟到，6 天既下雨又迟到。已知某天迟到，当天下雨的概率是多少？同学算出的 30% 又回答了什么问题？

示例课《概率与证据》把这个问题放在地图和练习室两处。地图可以沿着条件概率、乘法公式和贝叶斯公式查讲义。练习室让学生先写出选分母的依据，再提交给 Codex。解题篮里混有干扰项，选卡只辅助回忆。批阅会引用原答中的句子，学生可以追问、订正、申请复核或另做变式。

**1.1 新增后台处理。** 提交后可以切回地图查讲义、记笔记，或者继续写另一道题。右上角显示进度，点它回到原题。各门课分别保留地图位置、出题要求、题目与台账筛选。[切页与恢复](docs/guide.md#切页与恢复) 说明了取消、刷新和退出时的行为。

## 启动

**Windows x64** 可在 [Releases](https://github.com/bolsheunion/hex-study-workbench/releases) 下载便携包，完整解压后双击 `start.cmd`。便携版包含 Python、PDF 与图片组件。Codex 需要另行安装并登录。

**从源码运行** 需要 Python 3.10 及以上版本和现代浏览器。

```sh
git clone https://github.com/bolsheunion/hex-study-workbench.git
cd hex-study-workbench
python run.py
```

Windows 可用 `py -3 run.py`，macOS 或 Linux 可用 `python3 run.py`。源码版仅在需要 PDF 和图片时安装 [可选组件](docs/guide.md#源码版的可选文档组件)。示例课、文本导入、课程包、笔记和自测无需 Codex。自动建课、现场出题、主观题批阅、追问和复核需要登录 [Codex CLI](https://developers.openai.com/codex/cli/)。请求会消耗当前账户的额度。应用不会索取密钥。

## 把课程换成自己的

1. 进入 **课程**，选择 PDF、PPTX、DOCX、Markdown、TXT，或直接粘贴文字。也可以用 [回声与测距讲义](examples/echoes.md) 跑一遍流程。
2. 确认本章的原始页序、标题和可发送的文字。页图由使用者另行勾选。点击 **用 Codex 生成本章**。
3. 对照原文核对术语、公式、变量、推导、应用和边界。每次追加一章，草稿会保存在本机。完成后点 **加入我的课程**。
4. 进入 **练习室**，按章、词块、第四级细目、跨章勾选或复习状态出题。也可以导入自己的 [原题库](examples/questions.json)。
5. 在 **复习台账** 查看未测、待补漏、确信却失误和到期复习。自评、借助提示答对、独立作答和隔日换题是不同证据。

课程包 [demo.json](examples/demo.json) 展示了可复用的 4 级结构。它包含 2 章、9 节、18 个知识点和 38 个细目。内置 5 道原创题。项目没有绑定任何学校的课本、课程或题库。

## 数据和限制

- 这是单机个人工作台。服务只监听 `127.0.0.1`。启动链接和本机数据库均应保密。
- 建课请求发送所选摘录和明确勾选的图。练习使用相关讲义、题面、参考解或作答。具体范围见 [Codex 请求边界](docs/architecture.md#codex-请求边界)。
- 导出的课程包包含引用的正文和图片，答题记录留在本机。请只使用有权处理的材料。扫描件、复杂公式、PPT 分层和图形均需人工核对。模型可能误判。
- [验证清单](docs/verification.md) 说明了如何在没有账号的环境运行测试，以及如何单独验证真实 Codex。

## License

本项目源码按 [MIT + No Capture License, MITNC-1.1](LICENSE) 公开。协议包含适用对象限制，属于 **Source-Available**，不符合 OSI 的开源定义。使用、修改和再分发适用完整协议中的条件。协议上游为 [the-shop/mitnc v1.1](https://github.com/the-shop/mitnc/tree/v1.1)。第三方组件保留[各自的许可](THIRD_PARTY.md)。

## English

Hex Study is a local, Chinese-language study workbench. Bring your own slides or notes, review a four-level hex map, then use your own Codex CLI session to generate exercises and assess written reasoning. The demo works offline. Run `python run.py` with Python 3.10+ or use the Windows x64 bundle. See [course format](docs/architecture.md) for the reusable data model. This independent project is source-available under MITNC-1.1.
