# Pstack for Codex

将 Lauren Tan 的 [pstack](https://github.com/cursor/plugins/tree/3f7f415a493a0d5d42c8a178469f0146e8e7f6a1/pstack) 移植到 Codex。基于上游 0.15.51，沿用 [MIT 许可](plugins/pstack/LICENSE)。包含 60 个技能、22 个任务流程，以及两个供 Codex 子代理读取的角色说明。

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

- 默认继承当前会话的模型和推理预算。可用 `$pstack:setup-pstack` 配置角色偏好，保存在 Codex 主目录下的 `pstack-models.json`。多模型对比取决于会话可用的模型和子代理工具。
- [执行规则](plugins/pstack/CODEX.md) 说明子代理分工、会话历史范围、工具缺失时的处理方式。长任务依靠活动会话轮询。上游独立的 Benny 云自动化未打包。
- PR 监控脚本使用 Bun 和 GitHub CLI。缺少 Bun 时可用 GitHub CLI 检查。工作树审计使用 Bash 和 Python 3，读取 PR 数据还需要 jq。形式化验证所需的运行时见 [statechart](plugins/pstack/skills/statechart/SKILL.md)。

插件入口见[市场清单](.agents/plugins/marketplace.json)和[插件清单](plugins/pstack/.codex-plugin/plugin.json)。
