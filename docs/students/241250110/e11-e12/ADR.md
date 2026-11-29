# 决策记录（E11–E12，王硕 241250110）

背景与约束：E11/E12 在 e11-e12-integration 基线（8f2fc8cc）上并行开工；B 轨道 MDFixer 消费固定报告（E11）或本轮真实增量报告（E12）；API 仅绑定服务器回环地址，A/B 双方经 SSH 转发联调；多人共用服务器，端口与 OUT 目录按学号隔离。

选择与替代方案：
1. 补丁位置策略（E11 自主任务）：对 macro 风格声明，MDFixer 修改 DEPS 变量定义行而非目标行，目标行 main.o: $(DEPS) 保持不变；对 mixed 风格，保留 $(HEADERS) 宏引用并在目标行追加依赖，HEADERS 定义不变。替代方案（一律展开宏后改目标行）会丢失声明的结构化信息并可能扩大共享变量作用范围；当前教学配置中变量仅被 main.o 引用，跨目标影响分析留待扩展。两种风格均以 style 字段写入 repair-plan.json 并逐条核对。
2. 固定报告版本绑定：E11-B 的 fixed-md.json envelope commit 与 data.commit 必须等于目标提交，否则抛 STALE_REPORT 并在写回之前停止修复。替代方案（信任报告内容不核对 commit）在并行开工场景会错误地把其他提交的发现应用到当前文件；stale 案例（e11-b-stale-01）验证了停止点。
3. E12 同轮输入绑定：repair 的 input_report 取自本轮 incremental-check 产物，消费前核对 artifact URI 与 sha256（c342c5f4… 与本地重算一致），并校验 job_id/trace_id 相同；替代方案（跨轮复用报告）无法保证目标提交与产物身份一致。
4. API 联调方式：服务只绑 127.0.0.1，本人使用独立端口 8081；分机访问用 SSH 隧道（18080→8081）而非开放公网端口。替代方案（0.0.0.0 开放）暴露未鉴权的编排接口，不符合最小暴露原则。
5. 真实项目接入：从 integration-sample 独立克隆为 data/real-project 并与生成样例分开目录、单独请求 JSON（real-request.json）与 inventory.json 记录来源；候选另存为 data/real-candidate.Dockerfile。替代方案（直接复用生成样例目录）无法区分"课程生成"与"真实数据"验收，且会污染固定样例的 dataset 标记。

代价与覆盖范围：macro/mixed 风格核对仅覆盖单一引用目标；真实项目沿用 E8–E10 显式规则接口，其他目录/构建参数需扩展 declarations/scan 映射。API 联调的失败路径（400/404/409/SERVER_RESTARTED）通过运行时 curl 与预置状态演示，重复执行的幂等断言由 b11_api_client.py 内置。

验证命令与实际证据：python3 run_e11e12.py build/test（14 项 OK，work/e11e12-tests.log）；prepare 生成固定样例；run_e11e12.py run 依次执行 e11-b-01、e11-b-macro-01、e11-b-mixed-01、e11-b-stale-01（预期 FAILED）、e12-01、e12-real-01（退出码 0，e12 两项的 verify receipt 断言零 MD 与摘要一致）；API 联调 api_flow.sh 与跨机 remote_client.py 全链路通过；日志 /root/e11e12_runs/*.log、/root/api_flow.log。
