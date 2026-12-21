# writing —— 技术写作规范与审稿工具

本仓库保存技术中文写作的母本规范、六个场景的增量规范、句子级反例库，以及把规范落到日常写作的命令行工具 `ws`。规范覆盖技术研读、源码剖析、实验与交接报告、评审文档、汇报文案、代码注释、内核邮件七类产物。

`ws` 把规范拆成四个动作：动笔前取简纲（`ws brief`），写完做机械检查（`ws check`），交付前让独立模型按三层规范审稿（`ws review`），审稿通过后把成稿收进本机范文库（`ws sample`）。工具只用 Python 3 标准库，没有第三方依赖。

## 安装

`sigmanature/.agents` 用 git submodule 引用本仓库，路径固定为 `~/.agents/writing`。`AGENTS.md`、`text-style-registry.json`、`hooks/report-gate/hook.py` 与 `~/.local/bin/ws` 都按这个路径工作，所以安装位置不要改。

```bash
# 方式一：作为 .agents 的 submodule 取下来
git -C ~/.agents submodule update --init writing

# 方式二：单独 clone 到同一个路径
git clone https://github.com/sigmanature/writing.git ~/.agents/writing

# 命令行入口
ln -sfn ~/.agents/writing/tools/ws.py ~/.local/bin/ws

# 验证：能打印出简纲即安装成功
ws brief tech-study | head -20
```

## 审稿模型的配置

`ws review` 与 `ws natural` 把稿件、三层规范拼成提示词，发往一个 Gemini `generateContent` 兼容端点，模型密钥放在请求头 `x-goog-api-key`。端点、模型名、密钥按下面的顺序解析，先命中先用：

1. 环境变量；
2. 本机配置文件 `~/.config/agents/model-api.json`；
3. 公共默认端点 `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`。端点有默认值，密钥没有默认值，必须自己配。

环境变量共五个，审稿与复核各有一套思考预算：

| 变量 | 含义 | 默认 |
|---|---|---|
| `WRITING_REVIEW_MODEL` | 端点接收的模型名，替换 URL 里的 `{model}` | `gemini-3.8-flash` |
| `WRITING_REVIEW_URL` | 端点模板，`{model}` 会被替换 | 公共 Gemini 端点 |
| `WRITING_REVIEW_API_KEY` | 模型密钥 | 无 |
| `WRITING_REVIEW_THINKING` | 初审的思考预算（token），0 表示关闭 | `0` |
| `WRITING_VERIFY_THINKING` | 复核的思考预算，复核要核对理由与事实的先后，留一点预算 | `1024` |

环境变量在非交互 shell、cron 和 agent 子进程里经常拿不到，日常使用把配置写进文件更稳：

```json
{
  "gemini_url": "https://<你的网关>/gemini/models/{model}:generateContent",
  "gemini_auth_provider": "<auth.json 里的 provider 名>",
  "api_key_env": "<你的密钥环境变量名>"
}
```

- `gemini_url` 对应 `WRITING_REVIEW_URL`，写成含 `{model}` 占位符的完整 URL；
- `gemini_auth_provider` 取值为 opencode 认证文件 `~/.local/share/opencode/auth.json` 里的 provider 名，`ws` 从该条目读出 key；
- `api_key_env` 取值为一个环境变量名，`ws` 从环境里读出 key。它与 `gemini_auth_provider` 二选一，两者都配时环境变量优先；
- 端点必须接受 Gemini 的 `generateContent` 请求体与 `x-goog-api-key` 头。只讲 OpenAI 兼容协议（`/v1/chat/completions`）的网关不能直接填进 `WRITING_REVIEW_URL`。

改完配置做一次连通性验证，本文件本身就是用这条命令审的：

```bash
ws review handoff-doc README.md
```

返回码：`0` 无 blocker 与 major，`1` 有 major，`2` 有 blocker，`3` 调用失败（配置或网络问题）。

## 日常流程

四步走完一篇稿子，每一步都是一条 `ws` 命令，调用记录追加在 `~/.cache/writing/ws.log`，用 `ws log` 回看。

**动笔前取简纲**。`ws brief <场景>` 打印母本全文、该场景的增量规范、相关正反例，本地有范文时再附带范文：

```bash
ws brief handoff-doc
```

**写完做机械检查**。`ws check <file.md>` 只认固定句式，捕捉倒装补丁、后置理由、否定式对照、冒号拼接、标题设问与二次概括、配图未锚定、超长段落。它覆盖的是这些固定句式；判断稿件整体是否符合规范，要看下一步的审稿。

```bash
ws check /path/to/draft.md
```

**交付前审稿**。`ws review <场景> <file.md>` 让独立模型按母本、场景规范、反例库审一遍，再逐条复核：理由后置的条目先核对事实与理由谁在前，引不到原句的条目剔除。复核失败时保留初审意见，不吞问题。

```bash
ws review handoff-doc /path/to/draft.md
```

处理方式：blocker 与 major 逐条回原文核对，成立的改掉，最多复审两轮；minor 自行取舍。`ws natural` 是配套的语感审阅，按句、段、全文三级读，不引用规则，只回答哪里需要回读、哪里不像人话：

```bash
ws natural handoff-doc /path/to/draft.md --level all
```

**归档成稿**。稿子审干净、作者本人认可之后，收进本机范文库，供后续审稿做语感参照：

```bash
ws sample add /path/to/final.md --scene handoff-doc \
  --source "整机收益报告" \
  --note "标题给结论，段落按事实→判断起手"
```

本仓库自己的文档同样走这条路：`README.md`、`scenes/*.md` 改动后都执行 `ws review handoff-doc <file>`，规则文档与规范一起受检。

## 目录结构

```text
writing/
├── STANDARD.md          # 母本：叙事引擎、R1~R3、U6~U15 核查清单
├── EXAMPLES.tsv         # 句子级反例库，按规则 ID 索引
├── scenes/              # 六个场景的增量规范
├── eval/                # 带标签评测集，ws eval 用
├── lib/agent_api.py     # 端点与凭据解析（独立成仓后自带一份）
├── tools/
│   ├── ws.py            # 命令行入口
│   ├── review.py        # 审稿：拼提示词、初审、复核
│   ├── natural.py       # 语感审阅：句级、段级、全文级
│   └── samples.py       # 本机人写范文库
└── examples/            # 本机范文库（.gitignore 忽略，见下节）
```

## 本机人写范文库

反例库回答“这一句为什么坏”，答不了“整篇人写的报告长什么样”。`examples/` 补这一层：把审稿通过、作者认可的完整文档留在本地，审稿与语感审阅时作为参照层注入。

- **位置**：默认 `~/.agents/writing/examples/`，用环境变量 `WRITING_SAMPLES_DIR` 可以改到别处。
- **结构**：`examples/index.tsv` 记 `id / scene / file / source / note / date` 六列，正文按 `examples/<场景>/<日期>-<文件名>.md` 存放，由 `ws sample add` 复制生成。
- **隐私边界**：`examples/` 在 `.gitignore` 里，正文只在安装者自己的机器上，不进版本库、不随 clone 扩散。收自己的真实报告、收同事给的稿子都不构成泄露。
- **使用边界**：范文只作语感参照，审稿提示词明确要求不照抄内容、不把范文里的领域事实带进稿件，也不会升级成规则；同一类写法在范文里反复出现，才按 `STANDARD.md` 第 6 节的机制抽象成规则。
- **管理**：`ws sample list` 列出已收文档，`ws sample rm S001` 删掉编号与正文文件，`ws sample add` 时用 `--note` 写清为什么拿它当参照。

`git clean -xfd` 会连同 `examples/` 一起清掉。这个目录放的是不可再生的人工整理成果，值得单独备份，或者把 `WRITING_SAMPLES_DIR` 指到仓库之外的路径。

## 规则与例子的演进

规范按三层生长，每层都有明确的入库动作：

1. **句子级反例**。用户或评审指出任何一处文案问题时，提取 `before / why_bad / after / pattern` 四要素追进反例库：

   ```bash
   ws add --rule U15 --scene handoff-doc \
     --before "## zram 为什么能省内存？" \
     --why "标题设问，读者扫目录拿不到结论" \
     --after "## 同值页短路省下的内存" \
     --pattern "[标题 = 对象 + 机制/结论短语]" \
     --source "评审记录 2026-12-18"
   ```

2. **硬规则**。同一类失败模式累计出现三次以上，抽象成 `STANDARD.md` 里的一条 U 规则或场景增量，每条规则下最多保留五个对比例子。
3. **本机范文**。成稿进 `examples/`，只在本地生效，不直接参与规则升级。范文里同一类写法反复出现，才把共性提炼成规则。

改动提示词或规则后用评测集看效果，数字有波动，不要拿评测集里的句子做针对性修改：

```bash
ws eval tech-study          # 召回率、误报率、精确率，分初审与复核两段
ws stats                    # 规则与例子的覆盖情况
```

## 与 .agents 仓库的关系

本仓库原先位于 `sigmanature/.agents` 的 `writing/` 目录，2026-12 抽成独立仓库，`.agents` 用 submodule 引用，路径仍是 `~/.agents/writing`，历史提交随抽取一并保留。

- 在 `~/.agents/writing` 里的改动只属于本仓库，提交与推送都在这个目录内完成；
- `.agents` 记录的是一个 commit 指针，`writing/` 有新提交后要在 `.agents` 里 `git add writing && git commit`，指针才会跟上去；
- 换机器时用 `git -C ~/.agents submodule update --init --recursive` 一并取下来，漏掉这一步，`.agents` 里只会留下一个空目录。
