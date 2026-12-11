# rice-algorithms-server

Smart Rice 算法 **兼容与业务编排服务**（单进程、单端口 `:18088`）。

栽培、RGB、多光谱和卫星科学计算的唯一源码位于 canonical
`rice-algorithms` 仓库。本服务通过 thin compatibility adapter 调用 canonical
HTTP 契约，并继续负责 Smart Rice 的任务、产物、历史、报告、AOI/preview、
MinIO 与 GeoServer 集成；canonical 不可用时会 fail closed，不执行本地旧算法。

核心源码在 `src/`，可在 monorepo 外整包拷贝、本地 Python 运行。

---

## 运行

**Windows：**

```powershell
cd CODE\rice-algorithms-server
.\scripts\install.ps1   # 首次
.\scripts\run.ps1
```

**Linux / macOS：**

```bash
cd rice-algorithms-server
chmod +x scripts/*.sh
./scripts/install.sh && ./scripts/run.sh
```

探活：`curl http://127.0.0.1:18088/system/health`

> `uvicorn --workers` 必须为 **1**（内存任务状态不可跨进程共享）。

冒烟：

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest src\test\test_main_smoke.py -q
```

---

## 目录与分层（现行）

| 路径 | 说明 |
|------|------|
| `src/main.py` | **唯一** FastAPI 入口 |
| `src/api/*_algorithm_api.py` | 域 HTTP 薄层（rgb / satellite / uav / cultivation） |
| `src/api/system_api.py` | `/system/health`、`/system/version` |
| `src/service/*_service.py` | 域编排（扁平门面；无 `service/satellite/` 包目录） |
| `src/algorithm/{rgb_lib,satellite,uav,cultivation}/` | 保留的 Smart Rice report/AOI/preview/shared compatibility helper；不再作为四算法科学执行源 |
| `src/dao/` / `src/model/` | SQL 与 Entity/VO |
| `src/config/` | `deps`、`satellite_config`、`uav_config`、`agronomy_config`、GeoServer 等 |
| `src/client/geoserver_client.py` | GeoServer REST + SLD |
| `src/resources/{satellite,uav,rgb_fertilizer,cultivation_algorithm}/` | 输入/输出/Demo 资源 |
| `application.yml` | 唯一 YAML 配置源 |

挂载前缀：`/rgb` `/satellite` `/uav` `/cultivation` + `/system`。

Canonical 默认端点：cultivation `127.0.0.1:18001`、RGB `:18256`、
multispectral `:18255`、satellite `:24255`。本地完整启动应从仓库根目录执行
`SMART_RICE_START_LOCAL_SECURE.ps1`；它会先启动并验证 canonical 服务，再启动
`:18088` compatibility adapter。详细架构和退役边界见
`docs/ALGORITHM_ARCHITECTURE.md`。

```python
from config.deps import get_pg_db, get_redis_db
from service.satellite_progress_store import progress_manager  # 进度唯一入口
```

部署见仓库根目录 `DEPLOY/`。

---

## 常见问题

### Windows：PROJ / PostGIS 冲突

若机器安装了 PostgreSQL + PostGIS，启动时报：

`proj.db contains DATABASE.LAYOUT.VERSION.MINOR = 2 whereas a number >= 6 is expected`

原因是系统 `PROJ_LIB` 指向了 PostGIS 自带的旧 `proj.db`。请**务必用** `scripts\run.ps1` 启动（代码会自动改用 venv 内 pyproj 数据目录）。

临时手工修复（PowerShell，路径按实际 venv 调整）：

```powershell
$proj = ".\.venv\Lib\site-packages\rasterio\proj_data"
$env:PROJ_LIB = $proj
$env:PROJ_DATA = $proj
$env:GDAL_DATA = ".\.venv\Lib\site-packages\rasterio\gdal_data"
scripts\run.ps1
```
