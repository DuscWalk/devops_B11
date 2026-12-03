# E11–E12 个人报告

学号：241276007；小组 B11；轨道 B，负责接口、集成和证据。
仓库：DuscWalk/devops_B11；个人分支 `student/241276007/e11-e12`，目标 `e11-e12-integration`。

## 运行版本

2 GB 华为云实验服务器，普通用户 duscwalk。服务端受测源码 `49ecb0c15f9b53b87db160039ac48ee36ddf228e`；镜像 `course-e11e12:241276007`，ID `sha256:a3b28a83d189effc2f423aed3f2096b0bf7faf530cd226a8a95f37a2526ffb54`。后续提交包含报告、组员报告来源更正和 HTTP 客户端校验；不把后来的归档 SHA 写成原运行版本。服务器当次 19 项测试通过，后续增加代理回归测试并由最终 CI 验证。

## E11 轨道集成

保留原课程 `scan/patch/validate` 路线。fzy profile 单独扩展对象映射、真实编译参数、Make 数据库声明和模式规则补丁。DRAFT 缺 make 的基线实际失败，人工候选回放安装 build-essential 后构建和运行成功。E11-B 消费固定 MD；candidate.patch 增加 17 条 prerequisites，五项验证通过，最终真实 BuildChecker 重检 MD=0。

新增四项 fzy 回归测试：真实历史与缓存失效、动态图/GCC 一致及完整修复、部分修复被拒且源字节不变、旧提交及不安全路径拒绝。复用 241250112 的 DRAFT 独立复核器，扩展实际预期输出读取；241250110 的三项测试也参与整合验收。

## E12 联调

fzy 请求为 `e11e12/handoff/e12-fzy.json`。五阶段 draft/full-check/incremental-check/repair/recheck 全部成功；repair 输入来自本轮 incremental-check 的 URI/SHA256，而非固定 MD 文件。重检仍允许 RD，MD 必须为 0。

本机通过 SSH 转发访问华为云实验服务器：job_id `job-ca78f44e7830402fb2b2a6bf4b5fdb9d`，trace_id `trace-0bd6da2058bc446b9b6a2f98c134b37a`。重复键返回同一任务，改 target 复用键返回 409。客户端下载五份阶段报告，逐个核对 job/trace/commit、长度和摘要；补丁 514 字节，SHA256 `175143d88ed6d0c4ee8f573a9ebc064c69971fd748b2ddad00372f9590b61e52`。当次客户端文件 SHA256 `073393710af2407244e87c033e98ccf3d3a958c46d183d9cdcc9e2c1a7163e16`。

这是 B11 的分机自测；A11 本人的调用收据仍待返回，交接见 `docs/e11-e12/A11联调交接.md`。

## 真实数据

沿用 E2/E3 已选择的真实开源 fzy（上游 jhawthorn/fzy），不使用课堂生成样例或人工 mdfixer fixture 冒充真实项目。
C0 `04c342cd0bbff6f9a790ba1f3abc79517bbec096`；C1 `28195b3a709995354b6c33cec9bb7c9f81532eb6`。真实历史变更是 show-info 功能，涉及 options、tty_interface、默认配置及 acceptance 测试。上游 Git 历史原样保留在 bundle 中。

原项目 Makefile 使用六个对象和模式规则，缺失真实头文件依赖。补丁只追加 prerequisites；功能判据为上游 make check（31 项测试、99 项断言）和 alpha 筛选。sandbox 中修改 src/match.h，独立检查其实际依赖对象是否全部重编译。DRAFT Dockerfile 作为明确记录的隔离覆盖文件，不修改上游源码历史。完整 C0/C1、版本信息、数据来源和变化记录见 summary.json/inventory。

## 故障与处理

- 原课程 profile 只接受 main.c/helper.c、输出 1；新增 fzy 专用适配，保留原默认行为。
- GCC 输出含 src/../config.h；规范化为项目内相对路径后与动态追踪一致。17 条 MD 全部来自原项目，未注入故障。
- 本机 HTTP 代理曾拦截 SSH 回环端点；客户端对 localhost/127.0.0.1/::1 直连，新增带无效代理环境的回归测试。相同真实服务器经 SSH 重试成功。
- 原组员报告把课程样例克隆误标为真实数据、本人分机自测误标 A/B，已依据原日志更正，保留原始归档。

## 交付索引

| 任务 | 位置 | 结果 |
|---|---|---|
| E11-B、E12、E11-A 辅助对照 | e11e12/evidence/241276007-20261129/server.tar.gz | 全部 SUCCEEDED；不代表 A11 个人执行 |
| SSH HTTP 自测 | 同目录 ssh-client.tar.gz | 同任务、同轮报告摘要、补丁摘要及零 MD 全通过 |
| 真实来源与运行摘要 | 同目录 summary.json；e11e12/projects/fzy/upstream.bundle | 原上游历史与逐文件结果可复核 |
| A11 交接 | docs/e11-e12/A11联调交接.md | 客户端与服务端请求已准备；待 A11 本人运行 |

范围：fzy 六个对象和当前 Make 配置；保守失效，未覆盖任意 C/Make 项目。未执行依赖 Ruby 的 acceptance 测试。候选是人工回放，不声称调用模型 API。

## 2026-12-03 联合要求复核与补做

E11–E12 是同一份作业。复核 PPT 发现原编排器未复用 DRAFT image_id；现修复为原镜像执行全部检测与修复复验并保存实际容器 ID、Image 和工具版本。新增独立报告上传和消费契约，来源任务号保持原样，与消费任务区分。Lua 在 2 GB 华为云实验服务器上重新完成 E11-B 和 E12；外部报告接口用 B11 自己两个任务回归，不记为 A11 完成。完整日志见 runtime 证据目录。
