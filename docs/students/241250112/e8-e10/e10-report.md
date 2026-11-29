# E10 B 组个人实验：241250112 孙静怡

本次在个人服务器目录 `/home/duscwalk/devops-students/241250112/draft` 使用镜像 `course-e8e10:241250112` 运行 B 组候选验证。课程入口 `run_lab.py e10 --track B` 的独立 OUT 为 `work/e10-B-241250112-20261129`；镜像 ID、服务器实验源码提交、完整日志见 `e10/evidence/241250112-20261129/evidence.tar.gz`。该服务器目录是此前从 GitHub 课程代码导出的个人实验副本，不将它的本地提交号冒充 GitHub `main` 提交。

| 场景 | 实际结果 |
|---|---|
| 故意错误的测试预期 | 补丁可应用、构建成功，测试失败；`accepted=false`，原 Makefile 字节保持 |
| 正常候选 | 补丁、构建、运行、头文件增量重编译和重检全部通过；`accepted=true`，仅接受后的 Makefile 写回 |
| 无效补丁 | `git apply` 拒绝；`accepted=false`，接受后的 Makefile 字节保持 |

`gate.json` 为 `passed=true, rows=3`。另新增 `labs/e8e10/test_e10_cross_review.py`，构造能够应用但引用不存在的 `missing.c` 的补丁，独立验证构建失败时不会写回源 Makefile。容器内共 10 项测试通过。证据包 SHA256：`1f01e6949abdc015d54d6b5bd745a5fb921e29be28fafb67233dc83f8153145d`。

验证只覆盖课程的 C/Make 样例与显式依赖规则；E11–E12 的 DRAFT 构建及跨组件联调单独留证。
