# Pstack for Codex

将 Lauren Tan 的 [pstack](https://github.com/cursor/plugins/tree/3f7f415a493a0d5d42c8a178469f0146e8e7f6a1/pstack) 移植到 Codex。移植版 0.15.52 基于上游 0.15.51，沿用 [MIT 许可](plugins/pstack/LICENSE)。包含 60 个技能、22 个任务流程，以及两个供 Codex 子代理读取的角色说明。

## 从 GitHub 在线安装

安装 Git 和支持 `codex plugin` 的 Codex CLI 后，在任意目录运行以下两条命令。Codex 会自行从 GitHub 下载插件市场和插件文件。以下命令使用 Codex CLI 0.180.0 验证。

```sh
codex plugin marketplace add wangzhankun/pstack4codex
codex plugin add pstack@pstack4codex
```

在目标项目中新开 Codex 会话，输入 `$` 选择技能，或直接试用以下提示词。

```text
$pstack:poteto-help 介绍这个项目适合使用的三个工作流。
```

运行以下命令检查安装状态。确认 `pstack@pstack4codex` 的 `installed` 和 `enabled` 均为 `true`。

```sh
codex plugin list --marketplace pstack4codex --json
```

### 更新与卸载

更新到 GitHub 默认分支的最新版本后，新开会话加载。

```sh
codex plugin marketplace upgrade pstack4codex
codex plugin add pstack@pstack4codex
```

卸载插件并移除市场时执行以下命令。如果之前用 `marketplace add .` 注册了本地版本，也可以先执行这两条命令，再按上面的步骤切换到 GitHub 安装。

```sh
codex plugin remove pstack@pstack4codex
codex plugin marketplace remove pstack4codex
```

## 用法

日常开发从 [poteto-mode](plugins/pstack/skills/poteto-mode/SKILL.md) 开始。说明目标、可复现的现象和验收条件，Codex 会选择对应的[任务流程](plugins/pstack/skills/poteto-mode/playbooks)。

```text
$pstack:poteto-mode 列表滚动后偶尔重复加载。先复现，再修复并用回归测试验证。
$pstack:interrogate 审查当前分支，列出能用命令复现的问题和证据。
$pstack:arena 比较两种缓存失效方案，分别验证并说明取舍。
$pstack:recall 总结这个项目近一周的进展和未完成事项。
$pstack:poteto-help 怎样选择适合性能排查的工作流？
```

更多示例见[提示词示例](plugins/pstack/skills/poteto-help/references/recipes.md)。技能正文主要沿用英文，默认使用提问语言回复。

## Codex 适配

- 只有 `setup-pstack` 允许隐式调用，其余技能请用 `$pstack:技能名` 显式选择。通过 `$pstack:reflect` 定制技能时，确认后会创建独立入口，例如 `$pstack-poteto-mode-local`。它依赖已启用的原插件，升级后仍从当前版本读取脚本和角色。
- 默认继承当前会话的模型和推理预算。`$pstack:setup-pstack` 把角色偏好保存在 Codex 主目录的 `pstack-models.json`。[执行规则](plugins/pstack/CODEX.md) 规定角色优先级和历史访问范围。多模型比较取决于宿主支持。Arena 和 Eval 要求空白历史和独立输入，无法确认隔离时需标为非盲测。
- 长任务依靠活动会话轮询。启动时保存[运行记录](plugins/pstack/skills/poteto-mode/references/checkpoint.md)，在新会话提供记录目录即可核对进度和权限。栈模式始终禁止合并。上游独立的 Benny 云自动化未打包。
- [PR 监控器](plugins/pstack/skills/poteto-mode/scripts/watch-pr/watch-pr) 使用 GitHub CLI 和支持直接运行 TypeScript 的 Node（22.18 至 22.x 或 23.6 以上）或 Bun。启动时无需安装依赖。队列模式须指定 `--queued-stack --trunk main --stack-prs 12,13`，按实际主干名称和从底到顶的 PR 编号替换。状态查询不执行合并，审批、检查或目标分支无法确认时停止交付。
- [工作树审计](plugins/pstack/skills/poteto-mode/playbooks/worktree-cleanup.md) 使用 Bash、Git 和 Python 3，通过 Origin 或 GitHub CLI 获取 PR 数据，无需 jq。证据不完整时保留工作树，删除前需单独授权。形式化验证的运行时见 [statechart](plugins/pstack/skills/statechart/SKILL.md)。

插件入口见[市场清单](.agents/plugins/marketplace.json)和[插件清单](plugins/pstack/.codex-plugin/plugin.json)。

## 跟踪上游 pstack

[Sync pstack for Codex](.github/workflows/sync-upstream.yml) 每周一北京时间 08:17 左右检查一次。也可以在 GitHub Actions 中选择该工作流，在 `main` 上点击 **Run workflow**。

同步器从 [cursor/plugins](https://github.com/cursor/plugins/tree/main/pstack) 读取 Git 树，按需下载变化的文件。只导入 `pstack/skills/`、`agents/`、`assets/` 和 `LICENSE`。上游清单只提供版本号。其他插件、Benny 自动化、上游 README 和独立文档的变更不会触发更新。

1. 根据 [upstream.lock.json](upstream.lock.json) 获取旧版和新版，分别转换技能调用、目录引用和技能说明，再与本仓库做三方合并。新技能默认要求显式调用。保留 Codex 清单、执行规则、已有的调用策略和本地补丁。
2. 有实现更新时，移植版取本地补丁号加一与上游版本中的较高者。同步器更新 README 和锁文件，检查新旧技能、流程索引及实际安装结果。测试使用只读权限。发布任务在独立环境中按相同提交重新生成候选，Git 树必须与测试对象一致。
3. 测试通过后，机器人从 `automation/sync-pstack` 创建或更新一个面向 `main` 的 PR。请审核差异和测试结果。只有人工合并后，主干的同步基线才会前进。本地插件仍按[更新与卸载](#更新与卸载)操作。

**发生冲突时**，打开失败运行的 Summary 查看文件和提交。重叠修改、未支持的 Cursor 指令或元数据需要人工适配。用下面的预览命令复现，在独立分支调整适配规则或移植冲突文件后重跑。不要单独提前更新锁文件。如果维护者已修改机器人分支或 PR 正文，自动更新会停下，保留人工修改。

工作流只使用 GitHub 每次运行签发的临时令牌。不需要个人访问令牌。仓库须在 **Settings → Actions → General → Workflow permissions** 启用 **Allow GitHub Actions to create and approve pull requests**。只有发布任务请求代码和 PR 写权限，脚本不批准或合并 PR。GitHub 可能要求维护者点击 **Approve workflows to run**，以运行机器人 PR 上的额外检查。提 PR 前的回归已经独立运行。

### 本地预览与历史回放

从仓库根目录运行。默认预览不写入仓库。加 `--apply` 会在干净的检出中暂存候选改动，不提交、不推送。用 `--target <完整上游提交号>` 固定版本，用 `--source <本地上游仓库目录>` 读取本地 Git 对象。

```bash
python3 -B scripts/sync-upstream/sync.py
python3 -B tests/replay_upstream.py
```

回放在临时 Git 仓库中验证真实历史更新、重复运行、冲突及无关插件变更。默认从 GitHub 读取固定提交。也可在回放命令后指定包含这些提交和文件的本地 `cursor/plugins` 仓库。

## 回归测试

在 Linux 或 WSL 的仓库根目录运行。需要 Python 3.10 以上、Git、Codex CLI、Node 26、npm 和 Bun。安装与发现测试使用临时主目录，无需登录。GitHub 状态由本地命令替身提供。

```bash
python3 -B -m unittest discover -s tests -v
(
  cd plugins/pstack/skills/poteto-mode/scripts &&
  bun install --frozen-lockfile --ignore-scripts &&
  bun run typecheck && bun run test
)
(
  cd plugins/pstack/skills/statechart/scripts &&
  npm install --ignore-scripts --no-package-lock --no-audit --no-fund &&
  node --disable-warning=ExperimentalWarning --test --test-concurrency=2 test/*.test.ts
)
```

首次安装开发依赖和渲染器需要联网。默认跳过缺少工具链的实测。运行最后一组前，可设置 `TLA2TOOLS` 指向 TLC 1.7.4 的 `tla2tools.jar` 并提供 Java，设置 `LEAN_SYSROOT` 指向 Lean 4.34.1 安装根目录。完整测试需要允许创建子进程以及 TLC 的本地监听。受限沙箱可先运行 `node plugins/pstack/skills/statechart/scripts/test/sandbox.test.ts` 检验离线回放。
