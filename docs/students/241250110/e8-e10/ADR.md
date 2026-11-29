# 决策记录

背景与约束：E8/E9/E10 B轨道与A组接口解耦，使用scan()生成的固定报告作为输入；候选补丁不得直接写回源项目，先经git apply --check核对；每个样例project内部有独立Git提交身份（C0），外层仓库另保存学生源码SHA，两者用途不同。E10把"候选生成"与"接受"分离：同一候选在三种判定下各验证一次，成功才写回。

选择与替代方案：
- B（共享变量怎样处理）：macro风格下patch选择修改DEPS变量定义而非目标行；与direct（目标行追加）、mixed（保留宏引用、目标行追加）构成三种策略。代价：共享变量被其他目标引用时可能扩大作用范围，当前教学配置仅覆盖单一引用目标，跨目标影响留待扩展分析（E9结论.txt已记录）。
- 身份绑定：报告commit必须等于样例HEAD，否则抛出ValueError('STALE_REPORT')直接拒绝，避免用其他提交的发现改当前文件。
- B（失败怎样保证原目录不变）：拒绝路径（STALE_REPORT/UNSAFE_PATH/UNSUPPORTED_*）均不修改源Makefile，以字节比对（SOURCE_BYTES_UNCHANGED）确认。
- E10验证门禁：validate()在独立sandbox中依次做patch_applies/build/test/header_change/no_missing五项检查；任何一项为False或出现异常（COMMAND_FAILED）即accepted=False；只有当所有检查通过才把sandbox中的Makefile字节写回源目录。代价：多一次复制与构建，但换取"拒绝案例零写入"的强保证。rollback定义为"拒绝且源字节不变"，三次案例（错误测试预期、正常接受、坏Patch）分别覆盖检查失败、全通过、Patch不可用三种路径，results.csv/gate.json固化判定。

代价与覆盖范围：仅支持main.o/helper.o两个显式目标、变量展开上限8层、CFLAGS仅-O0/-O1/-O0 -DMODE=1；不覆盖隐式规则、多目标共享变量与复杂Make语法。自主任务补充的两条拒绝路径（编译失败、构建成功但MD残留）属于validate()既有检查的自然覆盖，无需修改实现。

验证命令与实际证据：e8_steps.sh（8步）与e9_steps.sh（6步）逐步执行，各步STEP_EXIT_CODE=0；e10_run.sh（10步lab_python + 自主任务1步）执行，8+1步STEP_EXIT_CODE=0，三次validation与cmp（SOURCE_CMP_EXIT=0、AFTER_REJECTION_CMP_EXIT=0）；单元测试Ran 12 tests OK（日志work/unit-tests-e10.log）；证据目录work/e8-B-manual.h5ydgq、work/e9-B-manual.NVbSf2、work/e10-B-manual.HvrsJq、work/e10-B-self.tM9m8u。
