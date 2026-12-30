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
