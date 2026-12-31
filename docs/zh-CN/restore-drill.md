# 恢复演练记录与方法

**Languages:** [简体中文](restore-drill.md) · [English](../en/restore-drill.md)






## 本地治理恢复演练

使用下面的命令验证治理工具自身能创建快照、回滚全部生成文件，并在回滚后检查临时项目为空。

```powershell
python scripts/recovery_drill.py --json
```

演练只使用本机临时目录和治理工具的本地快照，不上传项目、不访问百度网盘，也不需要真实密钥。输出中的 `snapshot` 和 `rollback_snapshot` 只用于本机复核。

## 外部备份恢复演练

使用下面的命令在临时本地 restic 仓库执行真实备份、`restic check`、恢复和内容哈希比对。

```powershell
python scripts/gov.py backup restic-drill --restic C:\path\to\restic.exe --json
```

The resolver checks the explicit `--restic` path, then `PATH`, then the private tool directory `~/.codex/tools/restic/<version>`. Missing binaries return an install hint without touching project data.

生产 restic 仓库仍需按季度单独执行 `backup drill`，并记录目标快照、恢复目录、校验结果和失败回滚结果。镜像比对或备份命令成功不能代替恢复演练。

## 通过条件

- 初始化和回滚退出码都是 0
- 快照清单校验通过
- 回滚后临时目录没有残留治理文件
- 失败时保留本机快照，不删除用户原始文件
