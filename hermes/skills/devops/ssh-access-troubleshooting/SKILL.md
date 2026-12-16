---
name: ssh-access-troubleshooting
description: Use when SSH login or mobile remote access fails.
---

# SSH 连接与公钥认证排障

适用于 Mac、Windows OpenSSH、WSL 以及手机/iPad SSH 客户端的连接与密钥安装。

## 执行顺序

1. 读取实际报错；有截图先查看截图。区分网络不可达、端口拒绝、认证失败和登录后的应用启动失败，不要将它们都归因于密码。
2. 确认用户名、目标地址、端口和实际 SSH 服务端。Mac 用 `whoami`、`ifconfig`；用 `nc -vz -w 3 HOST PORT` 检查端口。`Connection refused` 通常表示没有监听或被主动拒绝，不能据此断言密码错误；超时再查路由、网络隔离及防火墙。
3. Mac 未监听时，指导用户到“系统设置 → 通用 → 共享 → 远程登录”开启 SSH，并只允许需要的账户。不要为了访问局域网机器先关闭防火墙或开放公网 22 端口。
4. 若已有授权 SSH 通道，先只读检查目标。使用 `ssh -o BatchMode=yes -o ConnectTimeout=8 USER@HOST ...`，避免无人值守等待密码。Windows 可运行 `whoami`、`whoami /groups`，读取 `C:\ProgramData\ssh\sshd_config` 并检查目标文件 ACL。
5. 依据配置和用户组决定公钥路径。Windows 原生 OpenSSH 与 WSL 是不同认证边界：即使目的是运行 WSL 中的程序，也应给实际接收连接的 SSH 服务安装公钥。
6. 客户端提示“未接受此设备的密钥”时，请用户复制完整公钥或安装命令；只提取公钥，不在 Windows 直接运行 App 生成的 POSIX shell 命令。不要依赖截图 OCR 写入密钥，字符大小写或 O/0/l/I 的差异都会改变密钥。
7. 校验公钥格式，不修改、猜测或“修复”用户提交的值。对于 Ed25519，验证 Base64 解码后的 SSH 二进制结构包含 `ssh-ed25519` 和 32 字节公钥。只请求公钥，不请求私钥或密码。
8. 安装公钥前确认修改目标和授权范围，备份原文件，再幂等追加，保留所有旧公钥和安全权限。Windows 具体配方见 references/windows-openssh.md。
9. 修改后重新通过 SSH 读取确切目标文件，确认目标公钥完整存在、旧密钥保留、ACL 未放宽。已有 SSH 通道仍能登录仅证明旧通道正常，不证明新客户端私钥可用。
10. 让客户端点击 Check again / Try again 完成端到端验证。正常 authorized_keys 内容更新不需要重启 sshd。

## 交付

中文先给结论，再给一两个实际操作步骤。明确区分“公钥已安装并回读验证”和“新设备已成功登录”；没有客户端验证时不可宣称登录成功。提供修改路径及备份路径，不在最终回复复述整份授权文件。局域网 IP 外出通常不可直接访问，优先说明 VPN，而不是建议暴露 SSH 到公网。
