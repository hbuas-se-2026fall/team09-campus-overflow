"""把 D8 个人贡献声明 Markdown 转成 A4 PDF（正文小四、微软雅黑、表格带边框）。

用法：python _make_pdf.py            # 转换同目录下所有 "学号-姓名-个人贡献声明.md"
依赖：markdown；Edge（headless 打印）
"""

import pathlib
import subprocess

import markdown

HERE = pathlib.Path(__file__).resolve().parent
EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: "Microsoft YaHei", "微软雅黑", sans-serif; font-size: 12pt;
       line-height: 1.65; color: #1a1a1a; }
h1 { font-size: 18pt; text-align: center; margin: 0 0 10pt; letter-spacing: 2px; }
h2 { font-size: 13pt; margin: 16pt 0 6pt; padding-left: 6pt;
     border-left: 4px solid #2b5c8a; }
h3 { font-size: 12pt; margin: 10pt 0 4pt; color: #2b5c8a; }
p { margin: 4pt 0; text-align: justify; }
blockquote { margin: 8pt 0; padding: 6pt 10pt; background: #f5f8fb;
             border-left: 3px solid #9fb3c8; font-size: 10.5pt; color: #444; }
blockquote p { margin: 0; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 10.5pt; }
th, td { border: 1px solid #b9c6d4; padding: 4pt 5pt; vertical-align: top;
          font-size: 9.5pt; overflow-wrap: anywhere; }
th { background: #eef3f8; font-weight: 600; white-space: nowrap; }
td:last-child { white-space: nowrap; }
td:first-child { white-space: nowrap; }
tr { page-break-inside: avoid; }
strong { font-weight: 600; }
code { font-family: Consolas, monospace; font-size: 10pt; background: #f2f4f6;
       padding: 0 2pt; }
"""


def find_edge():
    for p in EDGE_CANDIDATES:
        if pathlib.Path(p).exists():
            return p
    raise SystemExit("找不到 msedge.exe")


def main():
    edge = find_edge()
    md_files = sorted(HERE.glob("*-个人贡献声明.md"))
    if not md_files:
        raise SystemExit("没有找到待转换的 md 文件")
    for md in md_files:
        html_body = markdown.markdown(
            md.read_text(encoding="utf-8"), extensions=["tables", "fenced_code", "sane_lists"]
        )
        html = (
            '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            f"<style>{CSS}</style></head><body>{html_body}</body></html>"
        )
        html_path = md.with_suffix(".html")
        html_path.write_text(html, encoding="utf-8")
        pdf_path = md.with_suffix(".pdf")
        subprocess.run(
            [
                edge,
                "--headless=new",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--print-to-pdf={pdf_path}",
                html_path.as_uri(),
            ],
            check=True,
            capture_output=True,
        )
        html_path.unlink()
        print(f"{pdf_path.name}  {pdf_path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
