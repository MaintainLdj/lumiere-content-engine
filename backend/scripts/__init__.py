# scripts 包初始化文件。
# 让 scripts 目录成为 Python 包，这样可以在 backend 目录下
# 用 `python -m scripts.init_kb` / `python -m scripts.crawl_articles` 方式运行脚本，
# 保证脚本里 `from app.xxx import ...` 能正确找到项目代码。
