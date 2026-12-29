# 敏感信息管理

敏感信息入口只展示索引，不保存或输出真实值。

查看已登记项目：

```powershell
python scripts/gov.py security secrets . --json
```

索引文件是 `.agents/secrets.index.yaml`，只能填写名称、来源、用途、状态和轮换时间。真实密钥放在 Windows Credential Manager、Git Credential Manager、`gh auth`、密码管理器或 GitHub Secrets 中。

禁止把 Token、密码、私钥、Cookie、真实 `.env` 文件写入仓库或明文网盘。发现泄露后先撤销和轮换，再处理 Git 历史。
