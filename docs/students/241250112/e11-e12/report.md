# E11–E12 个人报告：241250112 孙静怡

负责 B11 的 DRAFT 构建与交叉验证。本次从 `e11-e12-integration` 提交 `87e7ce6` 建立个人分支；服务器使用从该提交导出的代码副本，服务器本地实验提交为 `1170428ea3b5aeae997794d6c7a3e197aa2983ab`，两者不是同一 Git 提交。

## 受控样例运行

个人服务器目录：`/home/duscwalk/devops-students/241250112/e11e12`；镜像 `course-e11e12:241250112`，ID `sha256:a882610e8249f5098e575e3f2ea16de6fbbe1caed84f8a95f09bf1ab90744122`。受控数据集由课程 `prepare.py` 生成，C0 为 `e4743a959e7bdc07c0606842ba3744415b4e9c62`，C1 为 `33a7a1c1bd47a954ac0d17675c0ac87b6c9e7002`；不是本组既有真实项目。

执行 `run_e11e12.py build`、`prepare`、`test`，再运行 `e11-b.json` 和 `e12.json`。E11-B 与 E12 的 `result.json` 均为 `SUCCEEDED`。DRAFT 第一次用缺少 make 的原 Dockerfile 构建失败，分类 `MISSING_MAKE`；第二次候选构建成功，镜像运行输出 `1`。候选 SHA256 为 `c2f7a9f70caf44bbf4852a1c61e262203de9f28cd6fbe3aa2dec5adf6d34c6da`，来源是课程记录的人工候选回放，本次没有调用模型 API。E11-B 候选镜像 ID 为 `sha256:b889eefb174e5796150ad5b039eeb96648261573a2260d785a08856374a0309f`。

新增 `labs/e11e12/draft_review.py`，独立复核任务身份、候选文件哈希、两次构建结果及程序输出；同一检查分别用于 E11-B 和 E12 实际 OUT。新增负例测试篡改候选摘要，必须返回 `CANDIDATE_MISMATCH`。镜像内 12 项单元测试通过。

本机 API 在服务器回环端口 8082 完成健康检查、E12 任务提交和轮询。相同幂等键重试返回同一 job_id，改变 target 时返回 `IDEMPOTENCY_CONFLICT`，下载的补丁 SHA256 与清单、响应头相同。该任务 job_id 为 `job-7b60ab1afd0c451a912430a65b7e4c9e`，trace_id 为 `trace-966d6140dbb142029aabab29bb44c5d3`。

证据包：`e11e12/evidence/241250112-20261129/evidence.tar.gz`，SHA256 `1eb03d406a149bbd7941b404f9f137c9f8d6dadc46b26eb0e92fa4e22aa71b8c`。内含独立运行 OUT、DRAFT 审核收据、原始 Docker 构建日志、测试日志、API 请求/轮询/下载收据及课程受控数据集。受测源码、C0/C1、job_id、trace_id 与哈希都可由这些 JSON 和日志复核。

## 尚待组级联调

本次没有把课程生成的 C/Make 样例冒充本组既有真实项目。现有本组 `fixtures/mdfixer-project` 使用单目标 `app.o`、输出 `7`，而当前教学编排器限制为 `main.o/helper.o`、输出 `1`；接入它需要单独实现并验证项目适配。A11 分机通过 SSH 转发访问同一任务 API 的双方收据也尚未取得。因此本报告证明受控样例的 E11-B/E12 流程和本机 API，不能代替真实项目及跨组最终验收。
