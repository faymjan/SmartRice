"""跨 vendor 扁平 import 冲突清单（E4）。

原独立文件缺失时由此占位，避免 settings 导入失败。
有实际冲突项时在此维护，勿再散落硬编码。
"""

PRESCRIPTION_FLAT_CONFLICTS: tuple[str, ...] = ()
RGB_WORKER_FLAT_MODULES: tuple[str, ...] = ()
VENDOR_FLAT_CONFLICTS: tuple[str, ...] = ()
