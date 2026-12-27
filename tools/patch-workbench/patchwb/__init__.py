"""FF14 版本更新工作台：版本差分、成图与发布记录关联、待办清单。只读外部数据，只写自己的运行目录。"""
import sys

# 会导入其他项目的脚本，不能在对方目录留下 __pycache__。
sys.dont_write_bytecode = True
