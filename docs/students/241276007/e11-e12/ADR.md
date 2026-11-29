# ADR E11E12-241276007-02：真实历史与分机证据

日期：2026-11-29；作者：241276007。
问题：课程样例被克隆后不具备真实来源；教学 profile 无法处理原 fzy 的目标、模式规则和输出。
候选方案：改名复用样例；改写 fzy 以符合教学限制；扩展独立 profile。
采用：保留上游原历史，加入 fzy profile；GNU Make 数据库解析声明，GCC 局部依赖和 strace 图对照；只追加显式 prerequisites，保留 recipe。真实源码修改与 DRAFT 环境覆盖分别记录。
输入输出：新增可选 profile=fzy；默认教学请求兼容。客户端新增五阶段身份及摘要核验，receipt 附 same_round_repair_input 和 final_missing_count。
测试：真实项目正例、残余 MD 拒绝、旧提交/路径拒绝、缓存失效、HTTP/SSH 实跑及代理回归。A11 参与以其本人收据为准，B11 自测单独记录。
