# A11 提供的 Lua 5.4.6 联调项目

A11 GitLab：`git@git.nju.edu.cn:devops-group11/devops-group11.git`，分支 `fixtures/lua5.4-md`，项目在同名子目录内。上游为 Lua `v5.4.6`，C1 的遗漏由 A11 注入。提交号、原 ZIP 摘要和逐文件校验结果见 `e11e12/evidence/241276007-20261203/inventory.json`。原 ZIP 和 A11 仓库从双方交接渠道取得。

在 B11 课程镜像中进入 `/course`，把原克隆和 ZIP 放入 `data/incoming/`，执行：

```bash
python3 labs/e11e12/prepare_lua.py --repo data/incoming/original --archive data/incoming/lua-md-for-B11.zip --out data/lua-a11
```

在宿主机执行 `python3 run_e11e12.py run --request data/lua-a11/e12.json --out work/lua-e12-01`；E11 单模式对应 `e11-a.json`、`e11-b.json`。准备脚本核对原 Git 树、补丁和实际工作目录，生成固定 MD。E12 另外从当轮增量报告取输入。

`make a` 包含 33 个对象。课程 BuildChecker 只支持一个 recipe 进程写同一产物，而 `ar` 和 `ranlib` 先后写同一静态库。动态检查覆盖实际入库的全部对象；归档、索引和链接由独立 `make a` 与 `stamp-probe.c` 实测。DRAFT 的两个 Dockerfile 和探针仅覆盖构建用副本，不改 A11 原提交。
