# deploy/OFFLINE.md — 离线依赖清单与 wheelhouse 构建指引（A M5）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 授权链：specs/a-m5-privatization-poc specs.md S1/design §1 + CHANGE-PLAN-A5-PRIV-v1 ④（wheelhouse 网络豁免登记）。

## 1. 离线安装三步（构建 → 拷贝 → 离线安装）

1. **构建**（在有网机器，执行期需网络一次）：

   ```bash
   python scripts/build_wheelhouse.py
   ```

   脚本实际执行的命令（诚实注记=变更单④ 登记面）：

   ```bash
   pip download -r requirements.txt -c requirements.lock.txt -d <临时目录>
   # 随后对闭包内仅发 sdist 的包（T01 实测=jieba/PyYAML）逐个执行构建期转 wheel：
   pip wheel --no-deps -d <临时目录> <sdist 路径>   # 构建使能件经网络取件
   ```

   两次独立构建逐文件 sha256 比对 diff=0（版本锁定于 lock；本地转换 wheel 亦入
   断言集），通过后产物迁入 `wheelhouse/` 并把清单快照写入
   `deploy/wheelhouse_manifest.txt`（入库，`--verify` 离线核验比对面）。
   **wheelhouse=纯 wheel 闭包**（sdist 已于构建期转 wheel 后移除）——离线安装
   零构建零编译器（PyYAML 在 py≥3.13 装 sdist 硬需 Cython=C 编译器，构建期
   转换规避部署机 fragility）。**全项目唯一需要网络的操作=本构建**；离线安装、
   seed、服务、全量 gate（含 check_network 出站扫描）均零出站。

2. **拷贝**：把整仓（含 `wheelhouse/`）拷贝到目标机。`wheelhouse/` 不入 git
   （.gitignore 登记），跨机拷贝须连 wheelhouse 一起带；跨平台（不同 CPU 架构
   或 Python 次版本）须在目标机重建 wheelhouse（pip download 按当前解释器解析，
   工件平台专属）。

3. **离线安装**（目标机，零网络）：

   ```bash
   bash deploy/install.sh --target <安装目录>
   ```

   步骤 2 执行 `pip install --no-index --find-links wheelhouse/ -r requirements.txt`
   ——`--no-index` 关闭一切索引出站，只从 wheelhouse/ 取件（specs.md S1 离线安装
   逐字）。安装后运行态断网可用性=全量 gate 通过（除 check_network 白名单文件外
   零出站调用点，静态扫描门禁用例 9）。

## 2. lock 权威声明

- **依赖版本唯一权威源=`requirements.lock.txt`（79 项钉版）**；`pip freeze` 与
  lock 一致性由 gate 用例 8（check_deps）机器监督，漂移即红。
- 构建命令以 `-c requirements.lock.txt` 约束解析——两次构建解析到同一版本集，
  是"两次构建 diff=0"成立的前提（specs.md S1"版本锁定于 lock"）。
- 升级依赖走变更单（契约 §10）；本批零新依赖零 base 变更。

## 3. 网络需求一次性注记（诚实登记）

- `scripts/build_wheelhouse.py` 构建模式执行期需网络**一次**（pip download，
  变更单④ 豁免登记）；`--verify` 模式与 install.sh 全流程零网络。
- wheelhouse/ 为构建机平台+Python 次版本专属工件（本批验证=macOS arm64 +
  CPython 3.15.2）；fresh clone 无 wheelhouse（不入 git），须先构建再离线安装。
- 构建非确定性对账：两次构建 diff≠0 → 脚本非零退出（停止条件②），清单快照
  不落盘——不存在"半快照"状态。
