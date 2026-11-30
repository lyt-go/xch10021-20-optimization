"""业务路由汇总：固定分析路由先注册，再由通用资源路由接管模块分派。"""
from __future__ import annotations

from app.routers import analysis, resource

ROUTERS = [analysis, resource]
