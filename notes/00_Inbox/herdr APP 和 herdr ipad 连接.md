---
date: 2026-11-15
tags: []
aliases: []
id: 20261115071730
---
当前电脑ip 192.168.26.7
Username / 用户名：填 liangzhu
连接信息保持：
  地址：192.168.26.7
  用户名：liangzhu
  端口：22

默认连接不上，在Mac 上开启“远程登录”：
1. 打开“系统设置”→“通用”→“共享”。
2. 找到“远程登录”，打开开关。
3. 点击旁边的信息按钮，确认“允许访问”的用户中包含 liangzhu。建议只允许你的账户，不必选“所有用户”。
4. iPad 和 Mac 连到同一个局域网，然后在 App 中点击“Try again”。



mkdir -p ~/.ssh && echo 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIL4pKfF1HOklkDIuH556uC9L2WE/uEV/13yrsOalGzYh herdr-mobile' >> ~/.ssh/authorized_keys