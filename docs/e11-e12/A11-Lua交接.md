# A11：领取 Lua 修复结果，完成一次 E12 分机验收

B11 已在 2 GB 华为云实验服务器上跑通你们的 Lua 5.4.6 项目。C0 `f01c405b6d46400925b35c5ace7759d27ece44f3`，C1 `51e7ef3ad8bf37a1a40f741e4e09f226b67aec0b`。回传包 `B11-result/` 内有补丁、修好的小写 `makefile` 和修改头文件前后的验证结果。C1 漏掉的唯一依赖是 `lauxlib.o` 对 `lbuild.h` 的依赖；修复后 `make a` 更新静态库，链接测试输出 `STAMP-2`。该目录的收据属于 B11。

**请 A11 一位成员在自己的电脑完成以下两步。** 需要一个已获授权、可以向 B11 主机做 SSH 本地转发的身份。没有可用 SSH 登录时请先联系 B11 安排访问；不用在本机安装 Docker 或编译 Lua。

1. 第一个终端建立隧道并保持打开（最后一个参数换成本机已有授权的 SSH 别名）。

```bash
ssh -N -o ExitOnForwardFailure=yes -L 18085:127.0.0.1:8085 <B11服务器SSH别名>
```

2. 将 A11 本人运行产生的 `incremental-check.json` 放到解压目录的 `A11-incremental-check.json`。报告应为 e11e12-1，目标为上述 C1，包含原任务号、trace、data.commit 和 findings。修复消费者会核对摘要与本轮结果，原报告随证据归档。

3. 第二个终端进入解压目录，用 Python 3 运行下面一行，把 `学号` 换成本人学号。Windows 可把 `python3` 改为 `python`。重试时使用新的编号和输出目录。

```bash
python3 labs/e11e12/b11_api_client.py --base http://127.0.0.1:18085 --request e11e12/handoff/e12-lua.json --key a11-学号-lua-01 --out A11-lua-01 --producer-report A11-incremental-check.json
```

程序退出码应为 0。它会下载五份阶段报告和补丁，验证同键重复提交、409 冲突、同轮输入摘要和最终 MD 为 0。下载补丁应有 558 字节，SHA256 为 `fbc71d9f5698249a1ce037b3027d6f3ecb720b5dd903672cd3d94949ddbe41c8`。

请把**自己新生成的 `A11-lua-01/` 整个目录**压缩发回 B11，附上“A11、执行人学号、日期及时区、是否通过”。不要发密钥。B11 将按该目录 `receipt.json` 里的任务编号与服务端原始记录核对。
