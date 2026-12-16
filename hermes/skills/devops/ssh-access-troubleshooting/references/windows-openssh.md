# Windows OpenSSH 公钥路径与安全追加

## 先确定授权文件

通过现有授权连接执行只读命令：

    whoami
    whoami /groups
    type C:\ProgramData\ssh\sshd_config
    icacls C:\ProgramData\ssh\administrators_authorized_keys

不要仅凭账户名称推断管理员身份；`whoami /groups` 中管理员组 SID 为 `S-1-5-32-544`，不受系统显示语言影响。

当配置包含：

    Match Group administrators
        AuthorizedKeysFile __PROGRAMDATA__/ssh/administrators_authorized_keys

且账户属于该组时，应使用 `C:\ProgramData\ssh\administrators_authorized_keys`，不是用户目录下的 `.ssh\authorized_keys`。普通用户按实际 `AuthorizedKeysFile` 配置使用用户目录授权文件。配置被定制时以实际规则为准。

管理员共享授权文件可影响所有匹配管理员账户，不是账户专属文件；说明修改范围并取得授权，勿顺手更改 Match 规则。安装公钥不能解决 App 登录后不兼容 Windows shell 的问题，应另行排查。

## 已存在授权文件的追加配方

在具有相应权限的 PowerShell 执行以下配方。`PUBLIC_KEY_LINE` 必须替换为经验证的完整公钥，目标路径必须已通过配置确认。此配方只针对现有文件；文件缺失时应另行建立并配置严格 ACL，不能假定新建文件继承权限安全。

    $ErrorActionPreference='Stop'
    $p='C:\ProgramData\ssh\administrators_authorized_keys'
    $k='PUBLIC_KEY_LINE'
    $backup=$p+'.bak-'+(Get-Date -Format 'yyyyMMdd-HHmmss-ffff')
    Copy-Item -LiteralPath $p -Destination $backup
    $lines=[System.IO.File]::ReadAllLines($p)
    if ($lines -notcontains $k) {
        $text=[System.IO.File]::ReadAllText($p)
        $prefix=''
        if ($text.Length -gt 0 -and -not $text.EndsWith("`n")) {
            $prefix="`r`n"
        }
        [System.IO.File]::AppendAllText($p,$prefix+$k+"`r`n",[System.Text.Encoding]::ASCII)
    }
    Write-Output ('BACKUP='+$backup)
    icacls $p

检查原文件末尾是否已有换行再追加，避免两把密钥粘成一行。使用显式 ASCII 编码避免 Windows PowerShell 默认文本编码引入 BOM 或 UTF-16。原地追加现有文件可保留 ACL；不要用重建文件的方式意外放宽权限。管理员授权文件的典型严格 ACL 仅包含 SYSTEM 与 Administrators；现有 ACL 正常时不必修改。

跨 macOS SSH 传输多行 PowerShell 时，可将脚本以 UTF-16LE 编码后 Base64，传给 `powershell.exe -NoProfile -NonInteractive -EncodedCommand ...`，避免 cmd 与 shell 多层引号损坏；编码不是加密，仍须遵守命令审批。

完成后用新的只读 SSH 命令 `type` 回读目标文件，并再次检查 ACL。验证公钥按一整行存在且旧条目保留；无需重启 sshd。最终还需手机客户端持有对应私钥并重试，不能用原有 Mac 密钥的成功登录代替这一验证。
