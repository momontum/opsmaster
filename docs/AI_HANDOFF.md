# OpsMaster Windows — AI 开发接手说明

> 文档基准：2026-12-14。仓库分支、Release、PR 和实际源代码会变化；每次工作前必须重新核对 GitHub。不要仅凭此文档认定某个功能已经集成到最终 Windows 应用。

## 1. 产品定位

Windows 10/11 x64 桌面 Linux 运维管理软件。目标是让运维人员在一个桌面端完成服务器连接、监控和常见远程管理操作。

用户明确的产品方向：
- 支持安装版和绿色免安装版；目标是不要求用户额外安装 Python 运行环境。
- 面向约 50 台服务器的管理规模。
- SSH 终端、SFTP、实时监控、Docker、Kubernetes。
- 本地 SQLite 数据存储。
- 监控采用混合采集方式。
- 历史图表保留时间可配置，初始目标约 6 个月；支持完整图表数据报告导出。
- Docker 日志查看、SFTP 上传/下载进度、专业运维 UI 和应用图标。
- 不需要 AI 运维助手。

技术方案历史上采用 Python + PySide6 + SQLite；接手时必须以当前仓库和实际应用源码核实，不得假设本仓库一定包含完整桌面应用。

## 2. 仓库和交付边界

仓库：https://github.com/momontum/opsmaster

本次核对发现：
- `main` 分支存在。
- v2.8 是当前已核实的正式 Release。
- 仓库包含多个功能分支和 v2.9-dev 分支。
- 本仓库 PR #2 的说明表明：这里的改动包含 patcher/补丁器逻辑；独立 OpsMaster 应用 checkout 不在该仓库中，因此 PR 中的补丁应用到外部 UI 的集成尚未验证。

因此，开始任何开发前必须先确认：
1. 当前仓库到底包含哪些应用源码、打包脚本和 patcher；
2. 外部应用源码的真实位置、版本和可访问性；
3. 补丁器生成的 UI 与实际应用包之间的集成方式；
4. 不能把 patcher CI 通过说成最终 Windows 应用已构建成功。

## 3. 版本和 Git 状态快照

### 正式版本
- Release：[`v2.8`](https://github.com/momontum/opsmaster/releases/tag/v2.8)
- Release 资产：`OpsMaster_v2.8.exe`、`OpsMaster_v2.8_Windows_x64.zip`。
- 用户此前反馈：程序左上角仍显示 2.5，且应用没有图标。后续版本必须把版本号和图标列入验收，不能假定已修复。

### 后续版本
- 开发分支：`v2.9-dev`。
- 本次核对记录的分支 HEAD：`4ec16246b313acd039c9e96cf47d2288bc70f747`。
- 其他功能分支包括 `feature/docker-k8s`、`feature/monitoring`、`feature/ssh-sftp`、`feature/ui-release` 和 SFTP 进度分支。每次接手请重新检查其 HEAD 和与 main/v2.9-dev 的差异。

### PR #2：SFTP 上传/下载进度
- PR：https://github.com/momontum/opsmaster/pull/2
- 分支：`feature/sftp-upload-download-progress`
- 本次核对时 PR 为 Open，尚未合并。
- PR 描述：更新 patcher 持久化最终 UI；通过进度适配器连接上传/下载 worker；使用 Qt Signal 将回调安全送回 UI；把共享 helper 复制到补丁应用包。
- PR 描述中的验证：现有 Actions 自动重新编译 patcher 并运行已有单元测试；本阶段未新增测试，也未手动运行测试。
- 明确限制：独立 OpsMaster 应用 checkout 不在此仓库，外部 UI 应用补丁未被实际验证。

## 4. 已知用户反馈和历史问题

以下为历史测试反馈，不代表当前版本仍必然存在：
- v2.8 界面左上角版本号显示为 2.5。
- 应用启动后没有显示应用图标。
- 曾出现服务器资源采集异常：SSH 22 端口可连通，但 Node Exporter 9100 不可用；SSH 登录成功。
- 曾出现磁盘指标解析异常：将类似 `13.7DISK|8` 的字符串转换为 float 失败。
- 曾出现局域网连接测试错误，而云服务器连接正常。

接手后应在真实代码中定位对应采集协议、输出解析和连接超时逻辑，不要只对症修改错误字符串。

## 5. 下一阶段建议顺序

1. 检查 PR #2 diff 和现有 Actions；按用户当前阶段约束，不新增测试、不手动运行测试，仅依赖既有 Actions。
2. 明确 patcher 仓库与完整 Windows 应用源码的边界，确认可复现的打包/补丁应用路径。
3. 验证 SFTP 上传、下载进度是否真正显示在最终应用 UI，覆盖取消、失败、零字节和大文件等边界（验证方式须遵守当期用户要求）。
4. 在 v2.9-dev 中核对 SSH/SFTP、监控、Docker/Kubernetes 的现状和依赖，不重复实现已有功能。
5. 修复并验收服务器资源采集解析、局域网连接和超时问题。
6. 完成版本号、应用图标、Windows x64 安装版和绿色版打包。
7. 形成正式 Release，必须同时具备 EXE 与 ZIP 资产及 Release 页面。

## 6. 开发与测试约束

- 用户曾明确要求：SFTP PR #2 当前阶段只做代码审查，不修改文件、不触碰其他仓库；后续用户指令可能调整范围，执行前核对当前任务。
- 当前已知的 SFTP 阶段约束：不新增测试、不手动运行测试，仅依赖既有 GitHub Actions。
- 不得声称已验证外部应用集成，除非确实完成。
- 不要把 Actions artifacts 或 GitHub Packages 当作正式 Release。
- 正式发布必须是非 Draft、非 prerelease 的 GitHub Release，并包含 EXE 和 ZIP。
- 不要恢复此前已放弃的 DevNode 自动化开发路线；正常基于 GitHub 分支和 PR 推进。
- 不擅自合并 PR、删除分支或覆盖用户数据。

## 7. 每次汇报格式

- 当前版本/目标版本：
- 当前仓库与代码边界：
- 当前分支及 HEAD SHA：
- 本次修改文件：
- 已完成内容：
- PR/Commit：
- Actions 状态及实际覆盖范围：
- 最终应用集成/打包是否验证：
- 遗留问题：
- 下一步任务：

只报告实际观察到的结果；未构建、未安装、未真机验证的事项必须明确标注。
