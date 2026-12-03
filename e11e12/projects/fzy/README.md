# 原有 fzy 项目接入

本组从 E2 起使用的真实开源 C/Make 项目，原记录为 `draft/PROJECT.md` 和 `draft/e3-fzy/README.md`。来源 `https://github.com/jhawthorn/fzy`；作者及许可证保留在 upstream.bundle 的原始 Git 历史中。

- C0：`04c342cd0bbff6f9a790ba1f3abc79517bbec096`。
- C1：`28195b3a709995354b6c33cec9bb7c9f81532eb6`，即先前固定的 fzy 版本。C0 是其第一父提交。
- 真实变更：合并 show-info 功能，修改 options、tty_interface、config 默认项和 acceptance 测试；不是临时生成的课程 C0/C1。
- bundle SHA256：`a8b482cd5da8753e0ba34df8d1f075622d5d8947f6a9450b8c98e5c9abde5dda`。记录完整祖先历史，离线也可复现。
- C1 动态检测与 GCC 观察均发现 17 条 MD。以追加显式 prerequisites 的方式修复，保留原模式规则和全部 recipe；RD 保留。

新增 `fzy_profile.py` 支持六个真实对象目标、Make 数据库声明、实际编译参数、头文件路径规范化及保守缓存失效。校验运行 `make check` 和输入 alpha/beta 的筛选输出；在验证 sandbox 修改 `src/match.h` 并检查全部实际依赖对象重编译。只将通过的 Makefile 写回隔离工作副本。

`Dockerfile.broken` 是本次 DRAFT 环境适配文件，明确不属于上游历史：只加到隔离的 `draft-input`，在 `draft-overlay.json` 留痕。候选以同一基础镜像摘要安装构建工具；候选来源是人工回放，不声称调用模型服务。上游原始文件及提交保持不变。

在课程容器内执行 `python3 labs/e11e12/prepare_fzy.py`，在新的 `data/fzy-real` 生成真实仓库、完整数据清单、固定 MD 及三个请求。随后分别使用 `run_e11e12.py run --request data/fzy-real/e11-a.json`、`e11-b.json`、`e12.json`，每次指定新的 `--out work/...`。E12 使用本轮动态增量报告；E11-B 单独使用固定报告。

本项目适配和 B11 自测不代替 A11 的独立客户端参与。双方联调步骤见 `docs/e11-e12/A11联调交接.md`。
