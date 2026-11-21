# deploy/README.md — FactoryAgent Demo 私有化部署手册（A M5）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 授权链：specs/a-m5-privatization-poc specs.md S1/design §1；F-12 验收口径=变更单①
> 降级形态（非容器安装脚本+离线依赖清单+出网白名单+出厂审计报表四件举证）。

## 1. 定位与边界节（先读）

- **轻量私有化=非容器单机单进程形态**（OQ-A3 卖点：中小企业非容器部署友好）——
  一个 Python venv + 一个 uvicorn 进程 + SQLite 文件库，无任何容器运行时依赖。
- **Docker Compose=生产参考（本批未交付容器）**：Docker 降级口径（用户 2026-11-21
  拍板）=本批零容器交付物；Compose 编排（多机/镜像/持久卷）作为生产部署的参考
  形态登记于诚实矩阵 F-12 行，本仓库不含 Dockerfile/compose.yaml，未来容器化
  属生产设计范围，不得"顺手"实现。
- **单机单进程 Demo 口径**：代码与数据（`data/tenants/*.db`、logs/）留在仓库根；
  安装目标目录只承载 `.venv` 与服务说明文件。无 HTTPS/无多租户网络隔离加固
  （生产边界=诚实矩阵 F-01 行）；凭据为合成演示值，生产禁用。
- 全链路规则替身（非模型判定，铁律 9）；断网可演示（出网白名单=check_network
  用例 9 门禁，部署态验证=安装后全量 gate 通过）。

## 2. 前置

1. 仓库完整拷贝（含 `wheelhouse/`——不入 git，见 deploy/OFFLINE.md 拷贝步骤；
   跨平台须在目标机重建 wheelhouse）。
2. Python 3（本批验证=CPython 3.15.2，macOS arm64）：`python3 --version`。
3. 无需 Docker/容器运行时（非容器口径）；无外部数据库/无消息队列——SQLite 文件库。

## 3. 步骤（install.sh 四步）

```bash
bash deploy/install.sh --target <安装目录>
```

| 步骤 | 动作 | 说明 |
|---|---|---|
| 1 | `python3 -m venv <target>/.venv` | 目标目录虚拟环境 |
| 2 | `.venv pip install --no-index --find-links wheelhouse/ -r requirements.txt` | 离线安装（`--no-index` 零索引出站） |
| 3 | `python data/synthetic/seed.py` | 合成种子（幂等重建；写入仓库根 `data/tenants/`） |
| 4 | 生成服务说明 | `launchd.factoryagent.demo.plist`（macOS）+`factoryagent-demo.service`（systemd/Linux）落到安装目录 |

演练不落盘：`bash deploy/install.sh --target <dir> --dry-run`（零写仅打印步骤）。

**启动服务**：

```bash
cd <仓库根> && <安装目录>/.venv/bin/python -m uvicorn apps.service.main:app \
  --host 127.0.0.1 --port 8000
```

**服务说明装载（模板，生产自担）**：launchd=
`launchctl load <安装目录>/launchd.factoryagent.demo.plist`；systemd=
`cp <安装目录>/factoryagent-demo.service /etc/systemd/system/ && systemctl enable --now factoryagent-demo`。

## 4. 回滚

- 安装回滚=**删目录**：删除安装目标目录（`.venv` 与服务说明同生共死）；
- 数据回滚=重建种子：重跑 `python data/synthetic/seed.py`（幂等删旧重建；
  运行期业务数据一并在重建中清零——Demo 口径无增量备份）；
- 服务卸载：launchd=`launchctl unload`；systemd=`systemctl disable --now` 后删 unit 文件。
- 无部分安装态：任一步失败脚本即退（`set -euo pipefail`），已建目录可整体删除重装。

## 5. 离线依赖

见 `deploy/OFFLINE.md`（构建→拷贝→离线安装三步；lock 权威声明；网络一次诚实注记）。
wheelhouse 两次构建 diff=0 + 离线核验：`python scripts/build_wheelhouse.py --verify`。

## 6. 出厂审计报表（FR-A10 平台增量）

部署交付/验收前生成数据出厂清单（schema/数量/seed+文件 checksum+合成标注核对，
FIXED_TS 注入钟两次导出 diff=0）：

```bash
python scripts/export_factory_manifest.py   # → reports/factory_manifest_<seed>.json
```

导出物含"合成演示数据"标注（铁律 1：导出物全覆盖）。
