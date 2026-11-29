# B11 E10 提交与验收

实验范围：B 轨道候选验证、接受与失败回滚。三人的个人实现、运行记录和组级交叉复核已整合到 PR #14；该 PR 包含 #16 的原始提交，#18 已先合入 main。以最终 PR 检查及合并提交为交付版本。

## 分工与原始交付

| 学号 | 本人交付 | 证据 |
|---|---|---|
| 241276007 | 三次事务；只因残余 MD 拒绝的独立反例；整合及跨分支复核 | `hu-e10-server.tar.gz`；`group-20261129/evidence.tar.gz` |
| 241250110 | 三次事务、编译失败及残余 MD 两个自主反例；新增两项回归测试 | `241250110-20261129/evidence.tar.gz`，原 PR #16 head `97a2f68bc455ae93677b917d8bf84fc48720fe8b` |
| 241250112 | 三次事务、接受后再拒绝的字节对照及独立编译失败测试 | `241250112-20261129/evidence.tar.gz`，PR #18 |

上述文件均位于 `e10/evidence/`。原始记录保留原运行源码 SHA、样例内部 SHA 与镜像 ID，不将后来的归档提交写成原始运行版本。

## 2026-11-29 组级复核

复核者为 **241276007**。从学院服务器取得 241250110 的原 OUT `work/e10-B-manual.HvrsJq`、`work/e10-B-self.tM9m8u` 和测试日志，完整归档后用 `e10/review.py` 在新副本重放。此项由组长补做，不记为 241250112 已执行原候选交叉复核。

服务器受测源码：`f21612a69cf43fa3d30c29efc4fa42762724e509`。
镜像：`course-e8e10:241276007`，ID `sha256:fe4f9564f5856532361da04a9f11073fb093bd6dc2a5fa138725a190a3aa3653`。
目录：`/home/duscwalk/DevOps/lab10/integrated-20261129`，普通用户 duscwalk，学院 2 GB 服务器。

- `bash e10/run.sh`：全部 **29 项测试通过**；三次事务全部符合预期；自主反例只有 `no_missing=False`，拒绝写回。
- 组级 OUT：`work/e10-B-241276007.YqH88Oce`。
- `work/hu-cross-review/review.json`：错误测试拒绝、正常接受、坏补丁拒绝、编译失败拒绝、修正候选后接受、残余 MD 拒绝、真实 BuildChecker 零 MD，共七项通过。
- 复核使用原项目、原候选及原版本字节副本；复核前后对全部输入文件计算摘要，原始证据未改变。
- 同一复核入口加入 E8–E10 CI，每次从原始归档提取输入并重新执行。

| 归档 | SHA256 |
|---|---|
| `241250110-20261129/evidence.tar.gz` | `182cb326f43d25e28dd9e1d612212915cb2ec29472ad216f164415bae02d55eb` |
| `group-20261129/evidence.tar.gz` | `c4138840b1d905ae3862bf3708c9b45445f7cea8c1c1ec28821a2aa714092b3c` |

## 复跑

在个人学号配置、镜像准备好的服务器仓库运行 `bash e10/run.sh`。复核原始输入：

```bash
mkdir -p work/e10-review-input
tar -xzf e10/evidence/241250110-20261129/evidence.tar.gz -C work/e10-review-input
docker run --rm --network none --cap-add SYS_PTRACE --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -v "$PWD:/course" -w /course course-e8e10:241276007 \
  python3 e10/review.py --inputs work/e10-review-input/work --out work/e10-cross-review
```

`--out` 必须是新目录。提交包包含源码、三人报告、原始及复核证据、SHA256 清单与对应最终提交的 CI 记录。E11–E12 的真实项目和 A11 联调独立验收。
