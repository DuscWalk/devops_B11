# E11–E12 环境复用与接口补充

2026-12-03，B11 在原 2 GB 华为云实验服务器执行。源码核心实现为提交 5a9efc6；运行源码摘要在 server.tar.gz 的 runtime-source-manifest.json。client 包使用本次增强后的客户端，核验 image-runtime.json、runtime-tools.json 和生产者原报告。

server.tar.gz 包含实际请求、阶段报告、构建日志、strace、make 数据库、补丁、验证记录、实际容器 Image 及工具版本；省略构建副本、二进制和 .git。源码通过原 A11 Git bundle/ZIP 复现。25 项本地测试见 regression.txt。

client.tar.gz 是 B11 SSH/API 完整调用；import-client.tar.gz 是 B11 用另一个 B11 任务报告进行上传与消费的自测，不是 A11 本人执行。报告按原字节保存、源 job/trace 保留。所有模式成功，修复后 0 MD。剩余联合验收事项见 docs/e11-e12/验收状态.md。
