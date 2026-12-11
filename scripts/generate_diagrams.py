#!/usr/bin/env python3
"""
生成高精度矢量电路原理图与辅助工程图表 (SVG + Chrome Headless 高清 Retina PNG)
输出目录: docs/images/
"""
import math
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "docs", "images")
os.makedirs(OUT_DIR, exist_ok=True)

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def render_svg_to_png(svg_path, png_path, width, height, scale=2):
    """使用 Google Chrome Headless 以 2x Retina 分辨率将 SVG 渲染为高清 PNG。"""
    html_path = svg_path + ".tmp.html"
    svg_name = os.path.basename(svg_path)
    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  html, body {{ width: {width}px; height: {height}px; overflow: hidden; background: #FFFFFF; }}
  img {{ display: block; width: {width}px; height: {height}px; }}
</style>
</head>
<body><img src="{svg_name}"></body>
</html>"""
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    try:
        cmd = [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            f"--window-size={width},{height}",
            f"--force-device-scale-factor={scale}",
            f"--screenshot={png_path}",
            f"file://{html_path}",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if res.returncode != 0:
            print(f"[WARN] Chrome stderr: {res.stderr}", file=sys.stderr)
            raise RuntimeError(f"Chrome screenshot failed for {svg_path}")
    finally:
        if os.path.exists(html_path):
            os.remove(html_path)


# ==============================================================================
# SVG 电子元件绘制工具函数（标准 IEEE/IEC 风格，坐标精确对齐网格）
# ==============================================================================
class SchematicSVG:
    def __init__(self, width, height, title=""):
        self.w = width
        self.h = height
        self.elems = []
        self.title = title

    def add(self, s):
        self.elems.append(s)

    def line(self, x1, y1, x2, y2, stroke="#1E293B", sw=2.2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round"{d}/>')

    def polyline(self, pts, stroke="#1E293B", sw=2.2, fill="none", dash=None):
        pstr = " ".join(f"{x},{y}" for x, y in pts)
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<polyline points="{pstr}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"{d}/>')

    def dot(self, x, y, r=4.2, fill="#1E293B"):
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>')

    def terminal(self, x, y, r=5.5, stroke="#1E293B", fill="#FFFFFF"):
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2.4"/>')

    def rect(self, x, y, w, h, rx=8, fill="none", stroke="#CBD5E1", sw=1.6, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def text(self, x, y, txt, size=13, weight="500", fill="#0F172A", anchor="start", family="PingFang SC, Helvetica Neue, Arial, sans-serif"):
        safe = txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" font-family="{family}">{safe}</text>')

    # --- 电阻 (IEC矩形风格，清晰易读) ---
    def resistor_h(self, cx, cy, length=52, height=16, label="", val="", lpos="top", stroke="#1E293B"):
        x1, x2 = cx - length / 2, cx + length / 2
        self.add(f'<rect x="{x1}" y="{cy - height/2}" width="{length}" height="{height}" fill="#FFFFFF" stroke="{stroke}" stroke-width="2.2" rx="2"/>')
        if label or val:
            if lpos == "top":
                if label:
                    self.text(cx, cy - height/2 - 19, label, size=12.5, weight="700", anchor="middle", fill="#0F172A")
                if val:
                    self.text(cx, cy - height/2 - 5, val, size=11.5, weight="500", anchor="middle", fill="#475569")
            else:
                if label:
                    self.text(cx, cy + height/2 + 15, label, size=12.5, weight="700", anchor="middle", fill="#0F172A")
                if val:
                    self.text(cx, cy + height/2 + 29, val, size=11.5, weight="500", anchor="middle", fill="#475569")

    def resistor_v(self, cx, cy, length=50, width=16, label="", val="", lpos="right", stroke="#1E293B"):
        y1 = cy - length / 2
        self.add(f'<rect x="{cx - width/2}" y="{y1}" width="{width}" height="{length}" fill="#FFFFFF" stroke="{stroke}" stroke-width="2.2" rx="2"/>')
        if lpos == "right":
            tx, anc = cx + width/2 + 7, "start"
        else:
            tx, anc = cx - width/2 - 7, "end"
        if label:
            self.text(tx, cy - 3, label, size=12.5, weight="700", anchor=anc, fill="#0F172A")
        if val:
            self.text(tx, cy + 12, val, size=11.5, weight="500", anchor=anc, fill="#475569")

    # --- 电位器 (垂直, 可调抽头接下端变阻接法) ---
    def pot_v(self, cx, cy, length=46, width=16, label="", val="", lpos="right", stroke="#1E293B"):
        y1, y2 = cy - length / 2, cy + length / 2
        self.add(f'<rect x="{cx - width/2}" y="{y1}" width="{width}" height="{length}" fill="#FFFFFF" stroke="{stroke}" stroke-width="2.2" rx="2"/>')
        # Wiper arrow on left side connected to bottom
        self.line(cx - width/2 - 14, cy, cx - width/2 - 2, cy, stroke=stroke, sw=2.0)
        self.add(f'<polygon points="{cx - width/2 - 1},{cy} {cx - width/2 - 9},{cy-4.5} {cx - width/2 - 9},{cy+4.5}" fill="{stroke}"/>')
        self.polyline([(cx - width/2 - 14, cy), (cx - width/2 - 14, y2 + 12), (cx, y2 + 12)], stroke=stroke, sw=1.9)
        self.dot(cx, y2 + 12, r=3.2, fill=stroke)
        tx, anc = (cx + width/2 + 7, "start") if lpos == "right" else (cx - width/2 - 20, "end")
        if label:
            self.text(tx, cy - 3, label, size=12.5, weight="700", anchor=anc, fill="#0F172A")
        if val:
            self.text(tx, cy + 12, val, size=11.5, weight="500", anchor=anc, fill="#475569")

    # --- 保险丝 ---
    def fuse_h(self, cx, cy, length=46, height=16, label="", val="", stroke="#B45309"):
        x1 = cx - length / 2
        self.add(f'<rect x="{x1}" y="{cy - height/2}" width="{length}" height="{height}" fill="#FFFBEB" stroke="{stroke}" stroke-width="2.2" rx="3"/>')
        self.line(x1, cy, x1 + length, cy, stroke=stroke, sw=1.8)
        if label:
            self.text(cx, cy - height/2 - 18, label, size=12.5, weight="700", anchor="middle", fill="#92400E")
        if val:
            self.text(cx, cy - height/2 - 4, val, size=11.5, weight="500", anchor="middle", fill="#B45309")

    # --- 电容 (无极性薄膜 CBB) ---
    def cap_np_v(self, cx, cy, w=26, gap=9, label="", val="", lpos="right", stroke="#1E293B"):
        self.line(cx - w/2, cy - gap/2, cx + w/2, cy - gap/2, stroke=stroke, sw=2.6)
        self.line(cx - w/2, cy + gap/2, cx + w/2, cy + gap/2, stroke=stroke, sw=2.6)
        tx, anc = (cx + w/2 + 7, "start") if lpos == "right" else (cx - w/2 - 7, "end")
        if label:
            self.text(tx, cy - 2, label, size=12.5, weight="700", anchor=anc, fill="#0F172A")
        if val:
            self.text(tx, cy + 13, val, size=11.5, weight="500", anchor=anc, fill="#475569")

    def cap_np_h(self, cx, cy, h=22, gap=8, label="", val="", lpos="top", stroke="#1E293B"):
        self.line(cx - gap/2, cy - h/2, cx - gap/2, cy + h/2, stroke=stroke, sw=2.5)
        self.line(cx + gap/2, cy - h/2, cx + gap/2, cy + h/2, stroke=stroke, sw=2.5)
        if lpos == "top":
            if label:
                self.text(cx, cy - h/2 - 17, label, size=12, weight="700", anchor="middle", fill="#0F172A")
            if val:
                self.text(cx, cy - h/2 - 4, val, size=11, weight="500", anchor="middle", fill="#475569")
        else:
            if label:
                self.text(cx, cy + h/2 + 15, label, size=12, weight="700", anchor="middle", fill="#0F172A")
            if val:
                self.text(cx, cy + h/2 + 28, val, size=11, weight="500", anchor="middle", fill="#475569")

    # --- 有极性电解电容 (上正下负) ---
    def cap_pol_v(self, cx, cy, w=28, gap=10, label="", val="", val2="", lpos="right", stroke="#1E293B"):
        # Top straight plate (+)
        self.line(cx - w/2, cy - gap/2, cx + w/2, cy - gap/2, stroke=stroke, sw=2.8)
        # Bottom curved plate (-)
        self.add(f'<path d="M {cx - w/2},{cy + gap/2 + 3} Q {cx},{cy + gap/2 - 5} {cx + w/2},{cy + gap/2 + 3}" fill="none" stroke="{stroke}" stroke-width="2.6" stroke-linecap="round"/>')
        # Plus sign
        self.text(cx - w/2 + 2, cy - gap/2 - 5, "+", size=13, weight="800", fill="#DC2626", anchor="middle")
        tx, anc = (cx + w/2 + 7, "start") if lpos == "right" else (cx - w/2 - 7, "end")
        if label:
            self.text(tx, cy - 5, label, size=12.5, weight="700", anchor=anc, fill="#0F172A")
        if val:
            self.text(tx, cy + 10, val, size=11.5, weight="500", anchor=anc, fill="#475569")
        if val2:
            self.text(tx, cy + 24, val2, size=11, weight="500", anchor=anc, fill="#64748B")

    # --- 二极管 (含普通、肖特基、稳压) ---
    def diode_h(self, cx, cy, direction="right", kind="std", size=14, label="", val="", lpos="top", stroke="#1E293B"):
        s = size
        if direction == "right":
            pts = f"{cx - s*0.6},{cy - s*0.55} {cx - s*0.6},{cy + s*0.55} {cx + s*0.6},{cy}"
            kx = cx + s * 0.6
            sgn = 1
        else:
            pts = f"{cx + s*0.6},{cy - s*0.55} {cx + s*0.6},{cy + s*0.55} {cx - s*0.6},{cy}"
            kx = cx - s * 0.6
            sgn = -1
        self.add(f'<polygon points="{pts}" fill="#FFFFFF" stroke="{stroke}" stroke-width="2.1" stroke-linejoin="round"/>')
        self.line(kx, cy - s*0.6, kx, cy + s*0.6, stroke=stroke, sw=2.4)
        if kind == "schottky":
            self.polyline([(kx, cy - s*0.6), (kx + 4*sgn, cy - s*0.6), (kx + 4*sgn, cy - s*0.3)], stroke=stroke, sw=2.0)
            self.polyline([(kx, cy + s*0.6), (kx - 4*sgn, cy + s*0.6), (kx - 4*sgn, cy + s*0.3)], stroke=stroke, sw=2.0)
        if label or val:
            if lpos == "top":
                if label:
                    self.text(cx, cy - s*0.6 - 17, label, size=12, weight="700", anchor="middle", fill="#0F172A")
                if val:
                    self.text(cx, cy - s*0.6 - 4, val, size=11, weight="500", anchor="middle", fill="#475569")
            else:
                if label:
                    self.text(cx, cy + s*0.6 + 15, label, size=12, weight="700", anchor="middle", fill="#0F172A")
                if val:
                    self.text(cx, cy + s*0.6 + 28, val, size=11, weight="500", anchor="middle", fill="#475569")

    def diode_v(self, cx, cy, direction="up", kind="std", size=14, label="", val="", val2="", lpos="right", stroke="#1E293B"):
        s = size
        if direction == "up":
            pts = f"{cx - s*0.55},{cy + s*0.6} {cx + s*0.55},{cy + s*0.6} {cx},{cy - s*0.6}"
            ky = cy - s * 0.6
            sgn = -1
        else:
            pts = f"{cx - s*0.55},{cy - s*0.6} {cx + s*0.55},{cy - s*0.6} {cx},{cy + s*0.6}"
            ky = cy + s * 0.6
            sgn = 1
        self.add(f'<polygon points="{pts}" fill="#FFFFFF" stroke="{stroke}" stroke-width="2.1" stroke-linejoin="round"/>')
        self.line(cx - s*0.6, ky, cx + s*0.6, ky, stroke=stroke, sw=2.4)
        if kind == "zener":
            self.line(cx - s*0.6, ky, cx - s*0.85, ky - 5*sgn, stroke=stroke, sw=2.2)
            self.line(cx + s*0.6, ky, cx + s*0.85, ky + 5*sgn, stroke=stroke, sw=2.2)
        tx, anc = (cx + s*0.8 + 6, "start") if lpos == "right" else (cx - s*0.8 - 6, "end")
        if label:
            self.text(tx, cy - 5, label, size=12.5, weight="700", anchor=anc, fill="#0F172A")
        if val:
            self.text(tx, cy + 10, val, size=11.5, weight="500", anchor=anc, fill="#475569")
        if val2:
            self.text(tx, cy + 24, val2, size=11, weight="500", anchor=anc, fill="#64748B")

    def diode_diag(self, x1, y1, x2, y2, kind="schottky", stroke="#1E293B"):
        """从 (x1,y1) 阳极指向 (x2,y2) 阴极的斜向二极管（用于菱形全波整流桥）。"""
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        ux, uy = dx / L, dy / L
        nx, ny = -uy, ux
        s = 11.0
        # Draw full connecting wire first, then diode body over center
        self.line(x1, y1, x2, y2, stroke=stroke, sw=2.2)
        p1 = (mx - ux*s*0.6 + nx*s*0.6, my - uy*s*0.6 + ny*s*0.6)
        p2 = (mx - ux*s*0.6 - nx*s*0.6, my - uy*s*0.6 - ny*s*0.6)
        p3 = (mx + ux*s*0.6, my + uy*s*0.6)
        self.add(f'<polygon points="{p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f} {p3[0]:.1f},{p3[1]:.1f}" fill="#FFFFFF" stroke="{stroke}" stroke-width="2.1" stroke-linejoin="round"/>')
        k1 = (mx + ux*s*0.6 + nx*s*0.65, my + uy*s*0.6 + ny*s*0.65)
        k2 = (mx + ux*s*0.6 - nx*s*0.65, my + uy*s*0.6 - ny*s*0.65)
        self.line(k1[0], k1[1], k2[0], k2[1], stroke=stroke, sw=2.4)
        if kind == "schottky":
            h1 = (k1[0] + ux*4.0, k1[1] + uy*4.0)
            h2 = (k2[0] - ux*4.0, k2[1] - uy*4.0)
            self.line(k1[0], k1[1], h1[0], h1[1], stroke=stroke, sw=2.0)
            self.line(k2[0], k2[1], h2[0], h2[1], stroke=stroke, sw=2.0)

    # --- BJT 三极管 ---
    def bjt_npn(self, cx, cy, r=24, stroke="#1E293B"):
        """标准 NPN 三极管：B 在左 (cx-r, cy)，C 在上 (cx+12, cy-r)，E 在下 (cx+12, cy+r)。"""
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#F8FAFC" stroke="{stroke}" stroke-width="2.0"/>')
        bx = cx - 7
        self.line(cx - r - 8, cy, bx, cy, stroke=stroke, sw=2.2)      # Base lead
        self.line(bx, cy - 13, bx, cy + 13, stroke=stroke, sw=3.2)    # Base bar
        # Collector
        self.line(bx, cy - 6, cx + 10, cy - 16, stroke=stroke, sw=2.2)
        self.line(cx + 10, cy - 16, cx + 10, cy - r - 8, stroke=stroke, sw=2.2)
        # Emitter (arrow pointing OUT)
        self.line(bx, cy + 6, cx + 10, cy + 16, stroke=stroke, sw=2.2)
        self.line(cx + 10, cy + 16, cx + 10, cy + r + 8, stroke=stroke, sw=2.2)
        # Arrowhead on emitter
        ax, ay = cx + 8, cy + 14
        self.add(f'<polygon points="{ax+2},{ay+2} {ax-7},{ay-1} {ax-1},{ay-7}" fill="{stroke}"/>')
        # Pin letters
        self.text(cx - r - 6, cy - 6, "B", size=11, weight="700", fill="#0284C7", anchor="end")
        self.text(cx + 17, cy - r + 2, "C", size=11, weight="700", fill="#0284C7", anchor="start")
        self.text(cx + 17, cy + r + 4, "E", size=11, weight="700", fill="#0284C7", anchor="start")
        return {
            "B": (cx - r - 8, cy),
            "C": (cx + 10, cy - r - 8),
            "E": (cx + 10, cy + r + 8),
        }

    def bjt_pnp_horizontal(self, cx, cy, r=28, stroke="#1E293B"):
        """水平放置大功率 PNP 串联调整管：E 在左 (cx-r-10, cy-10)，C 在右 (cx+r+10, cy-10)，B 在下 (cx, cy+r+10)。"""
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#FFF7ED" stroke="{stroke}" stroke-width="2.2"/>')
        by = cy + 8
        self.line(cx, cy + r + 10, cx, by, stroke=stroke, sw=2.4)     # Base lead (down)
        self.line(cx - 15, by, cx + 15, by, stroke=stroke, sw=3.5)    # Base bar
        # Emitter (left, arrow pointing IN towards base)
        self.line(cx - 7, by, cx - 18, cy - 10, stroke=stroke, sw=2.4)
        self.line(cx - 18, cy - 10, cx - r - 12, cy - 10, stroke=stroke, sw=2.4)
        # PNP emitter arrow pointing IN (from top-left toward base bar)
        self.add(f'<polygon points="{cx-8},{by-1} {cx-16},{by-4} {cx-11},{by-11}" fill="{stroke}"/>')
        # Collector (right)
        self.line(cx + 7, by, cx + 18, cy - 10, stroke=stroke, sw=2.4)
        self.line(cx + 18, cy - 10, cx + r + 12, cy - 10, stroke=stroke, sw=2.4)
        # Pin letters
        self.text(cx - r - 5, cy - 17, "E", size=12, weight="800", fill="#DC2626", anchor="end")
        self.text(cx + r + 5, cy - 17, "C", size=12, weight="800", fill="#EA580C", anchor="start")
        self.text(cx + 10, cy + r + 10, "B", size=12, weight="800", fill="#0284C7", anchor="start")
        return {
            "E": (cx - r - 12, cy - 10),
            "C": (cx + r + 12, cy - 10),
            "B": (cx, cy + r + 10),
        }

    # --- 接地符号 ---
    def gnd_symbol(self, x, y, stroke="#0284C7", label=""):
        self.line(x, y, x, y + 10, stroke=stroke, sw=2.2)
        self.line(x - 13, y + 10, x + 13, y + 10, stroke=stroke, sw=2.4)
        self.line(x - 8, y + 16, x + 8, y + 16, stroke=stroke, sw=2.2)
        self.line(x - 3.5, y + 22, x + 3.5, y + 22, stroke=stroke, sw=2.2)
        if label:
            self.text(x, y + 36, label, size=11, weight="700", fill=stroke, anchor="middle")

    # --- 共模磁环电感 L1 ---
    def cm_choke(self, cx, y_top, y_bot, stroke_top="#16A34A", stroke_bot="#0284C7"):
        """双线并绕共模扼流圈符号。"""
        # Top winding (4 arcs)
        w = 56
        x0 = cx - w / 2
        d_top = f"M {x0},{y_top} "
        for i in range(4):
            ax = x0 + i * (w / 4)
            d_top += f"A {w/8},{w/8} 0 0,1 {ax + w/4},{y_top} "
        self.add(f'<path d="{d_top}" fill="none" stroke="{stroke_top}" stroke-width="2.4" stroke-linecap="round"/>')
        # Bottom winding (4 arcs downward)
        d_bot = f"M {x0},{y_bot} "
        for i in range(4):
            ax = x0 + i * (w / 4)
            d_bot += f"A {w/8},{w/8} 0 0,0 {ax + w/4},{y_bot} "
        self.add(f'<path d="{d_bot}" fill="none" stroke="{stroke_bot}" stroke-width="2.4" stroke-linecap="round"/>')
        # Core bars between them
        ym = (y_top + y_bot) / 2
        self.line(x0 + 4, ym - 4, x0 + w - 4, ym - 4, stroke="#475569", sw=2.2)
        self.line(x0 + 4, ym + 4, x0 + w - 4, ym + 4, stroke="#475569", sw=2.2)
        # Phasing dots
        self.dot(x0 + 4, y_top - 12, r=3, fill=stroke_top)
        self.dot(x0 + 4, y_bot + 12, r=3, fill=stroke_bot)
        self.text(cx, ym - 14, "L1 铁氧体磁环", size=11.5, weight="700", anchor="middle", fill="#334155")
        self.text(cx, ym + 20, "双线并绕 4 圈", size=11, weight="500", anchor="middle", fill="#475569")
        return (x0, x0 + w)

    def render(self):
        body = "\n  ".join(self.elems)
        return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">
  <rect width="{self.w}" height="{self.h}" fill="#FFFFFF"/>
  {body}
</svg>'''


# ==============================================================================
# 图 1：完整高清电路原理图 (1920 x 980 -> 3840 x 1960 Retina PNG)
# ==============================================================================
def build_main_schematic():
    W, H = 1920, 980
    s = SchematicSVG(W, H)

    # 顶部标题栏
    s.rect(20, 16, W - 40, 72, rx=10, fill="#0F172A", stroke="#0F172A")
    s.text(44, 48, "25V AC → 24.00V DC (2A~5A) 音频发烧级超低噪声线性稳压电源 · 完整电路原理图", size=22, weight="700", fill="#FFFFFF")
    s.text(44, 74, "架构：次级 RC 吸收 + 肖特基全波整流 (18,800μF) + 27V 钳位两级 RC 西克莱电容倍增器 + LT1083CP-ADJ 低压差稳压 + 末级共模净化  |  总噪声 ~40~60μVrms", size=13, weight="400", fill="#CBD5E1")

    # 颜色规范
    C_AC = "#B45309"       # 交流琥珀色
    C_RAW = "#DC2626"      # V_raw 红色
    C_PRE = "#EA580C"      # V_pre 橙色
    C_OUT = "#16A34A"      # +24V 翠绿
    C_DGND = "#475569"     # 脏地深灰
    C_CGND = "#0284C7"     # 净地蓝色
    C_SIG = "#1E293B"      # 信号线深蓝灰

    # 四个功能分区背景框
    stages = [
        (24, 106, 468, 742, "#FFFBEB", "#F59E0B", "第 0 / 1 级：交流保护、RC 吸收、肖特基整流与主储能"),
        (506, 106, 654, 742, "#FFF7ED", "#F97316", "第 2 级：27V 预钳位 · 两级 RC 西克莱 (Sziklai) 电容倍增器（衰减 92dB）"),
        (1174, 106, 430, 742, "#F0FDF4", "#22C55E", "第 3 级：LT1083/1084 超低噪精密稳压（+75dB）"),
        (1618, 106, 278, 742, "#F0F9FF", "#0EA5E9", "第 4 级：音频退耦与高频净化"),
    ]
    for x, y, w, h, bg, bd, title in stages:
        s.rect(x, y, w, h, rx=10, fill=bg, stroke=bd, sw=1.6, dash="6,4")
        s.rect(x + 12, y - 12, len(title)*11.2 if False else min(w - 24, 460), 24, rx=6, fill=bd, stroke="none")
        s.text(x + 22, y + 4, title, size=12.5, weight="700", fill="#FFFFFF")

    # 关键水平轨 Y 坐标
    Y_TOP = 205         # 主功率正极轨 (V_raw / V_pre / +24V)
    Y_GND = 768         # 底部地线轨 (左侧脏地 -> ★星形地 -> 右侧净地)

    # ==================== STAGE 0 & 1: AC 输入 + 吸收 + 肖特基桥 + C1 ====================
    # 变压器次级符号 (左侧)
    s.rect(40, 290, 62, 165, rx=6, fill="#FEF3C7", stroke=C_AC, sw=1.8)
    s.text(71, 314, "25V", size=14, weight="800", anchor="middle", fill="#92400E")
    s.text(71, 333, "AC", size=14, weight="800", anchor="middle", fill="#92400E")
    s.text(71, 355, "环牛次级", size=11, weight="600", anchor="middle", fill="#92400E")
    # Secondary winding coils
    for i in range(4):
        yc = 376 + i * 16
        s.add(f'<path d="M 88,{yc} A 8,8 0 0,1 88,{yc+16}" fill="none" stroke="{C_AC}" stroke-width="2.2"/>')
    s.text(71, 474, "220V初级建议串", size=11, weight="600", anchor="middle", fill="#92400E")
    s.text(71, 490, "NTC 5D-15 软启动", size=11, weight="700", anchor="middle", fill="#B45309")
    s.text(71, 510, "建议容量:", size=11, weight="600", anchor="middle", fill="#64748B")
    s.text(71, 526, "2A≥110VA / 5A≥250VA", size=10.5, weight="700", anchor="middle", fill="#475569")

    # 上AC线 -> 保险丝 F1 -> 吸收节点 -> 桥左端
    Y_AC1, Y_AC2 = 320, 440
    s.terminal(102, Y_AC1, stroke=C_AC)
    s.terminal(102, Y_AC2, stroke=C_AC)
    s.line(108, Y_AC1, 130, Y_AC1, stroke=C_AC, sw=2.4)
    s.fuse_h(153, Y_AC1, label="F1", val="T8A 慢断", stroke=C_AC)
    s.line(176, Y_AC1, 240, Y_AC1, stroke=C_AC, sw=2.4)
    s.line(108, Y_AC2, 240, Y_AC2, stroke=C_AC, sw=2.4)

    # RC 吸收网络 (x = 198, 跨接在 Y_AC1 与 Y_AC2 之间)
    s.dot(198, Y_AC1, fill=C_AC)
    s.dot(198, Y_AC2, fill=C_AC)
    s.line(198, Y_AC1, 198, 338, stroke=C_AC, sw=2.0)
    s.resistor_v(198, 360, length=42, width=14, label="R_s", val="10Ω/2W", lpos="left", stroke=C_AC)
    s.line(198, 381, 198, 400, stroke=C_AC, sw=2.0)
    s.cap_np_v(198, 406, w=22, gap=8, label="C_s", val="0.1μF/250V", lpos="left", stroke=C_AC)
    s.line(198, 412, 198, Y_AC2, stroke=C_AC, sw=2.0)

    # 肖特基全波整流桥 (菱形中心 bx=296, by=380, 半对角 r=58)
    bx, by, br = 296, 380, 58
    # AC 输入接左右顶角 (238, 380) 与 (354, 380)? 更清晰：AC1 接左顶角 (bx-br, by), AC2 接右顶角 (bx+br, by)
    # 上顶角 (bx, by-br) = +V_raw, 下顶角 (bx, by+br) = 脏地负极!
    s.polyline([(240, Y_AC1), (240, by), (bx - br, by)], stroke=C_AC, sw=2.4)
    # AC2 绕到右顶角下方，不与下顶角交叉
    s.polyline([(240, Y_AC2), (240, 488), (354, 488), (354, by)], stroke=C_AC, sw=2.4)
    s.dot(bx - br, by, fill=C_AC)
    s.dot(bx + br, by, fill=C_AC)

    # 4 颗肖特基二极管 (D1~D4): 左右为 AC, 上为 +, 下为 -
    # 电流从下(-) -> 左/右 -> 上(+)
    s.diode_diag(bx - br, by, bx, by - br, kind="schottky", stroke=C_SIG)   # D1 (左上 -> 上+)
    s.diode_diag(bx + br, by, bx, by - br, kind="schottky", stroke=C_SIG)   # D2 (右上 -> 上+)
    s.diode_diag(bx, by + br, bx - br, by, kind="schottky", stroke=C_SIG)   # D3 (下- -> 左)
    s.diode_diag(bx, by + br, bx + br, by, kind="schottky", stroke=C_SIG)   # D4 (下- -> 右)
    s.text(bx - 42, by - 36, "D1", size=11.5, weight="700", anchor="end")
    s.text(bx + 42, by - 36, "D2", size=11.5, weight="700", anchor="start")
    s.text(bx - 42, by + 44, "D3", size=11.5, weight="700", anchor="end")
    s.text(bx + 42, by + 44, "D4", size=11.5, weight="700", anchor="start")
    s.text(bx, by - 2, "4×MBR10100", size=11.5, weight="800", anchor="middle", fill="#0F172A")
    s.text(bx, by + 13, "10A/100V 肖特基", size=10.5, weight="600", anchor="middle", fill="#475569")

    # 整流桥正极 (+) 向上连到 V_raw 主轨
    s.dot(bx, by - br, fill=C_RAW)
    s.polyline([(bx, by - br), (bx, Y_TOP), (540, Y_TOP)], stroke=C_RAW, sw=3.0)
    s.text(320, Y_TOP - 12, "V_raw (+35V 空载 / +29.3V @5A)", size=12.5, weight="800", fill=C_RAW)

    # 整流桥负极 (-) 向下连到脏地粗轨
    s.dot(bx, by + br, fill=C_DGND)
    s.polyline([(bx, by + br), (bx, Y_GND), (470, Y_GND)], stroke=C_DGND, sw=4.0)
    s.text(306, Y_GND + 20, "脏地大电流充电闭环 (~20A脉冲, 用粗短线!)", size=11.5, weight="700", fill=C_DGND)

    # 主储能电容 C1a~d (4x4700uF) & C2 (0.1uF) & R_b (10k)
    # C1 放在 x=395
    s.dot(395, Y_TOP, fill=C_RAW)
    s.dot(395, Y_GND, fill=C_DGND)
    s.line(395, Y_TOP, 395, 550, stroke=C_RAW, sw=2.6)
    s.cap_pol_v(395, 560, w=32, gap=10, label="C1a~C1d", val="4×4700μF", val2="50~63V 低ESR", lpos="left", stroke=C_SIG)
    s.line(395, 570, 395, Y_GND, stroke=C_DGND, sw=3.2)

    # C2 (0.1uF CBB) + R_b (10k) 放在 x=450
    s.dot(450, Y_TOP, fill=C_RAW)
    s.dot(450, Y_GND, fill=C_DGND)
    s.line(450, Y_TOP, 450, 554, stroke=C_RAW, sw=2.0)
    s.cap_np_v(450, 560, w=22, gap=8, label="C2", val="0.1μF", lpos="right", stroke=C_SIG)
    s.line(450, 566, 450, 625, stroke=C_SIG, sw=2.0)
    # Actually C2 and R_b should be in PARALLEL across V_raw and GND! Let's put R_b at x=450 top-to-bottom and C2 at x=418? No, x=450 is C2, x=470 is Star GND! Let's put C1 at 392, C2 at 434, R_b at 472? Wait, stage 1 ends at x=492! Let's check spacing:
    # Let's cleanly place: C1 at x=382 (labels left, plenty of room at x<360 below bridge!), C2 at x=422, R_b at x=466!
    # Wait: we already added C1 at 395 and C2 at 450 above - let's rebuild cleanly by popping or structuring! Better: just erase the last few lines? Let's write cleanly without mistakes.

    return None  # placeholder - see clean implementation below!


def generate_main_schematic_svg():
    W, H = 1920, 1000
    s = SchematicSVG(W, H)

    # 顶部标题栏
    s.rect(20, 16, W - 40, 74, rx=10, fill="#0F172A", stroke="#0F172A")
    s.text(44, 48, "25V AC → 24.00V DC (2A~5A) 音频发烧级超低噪声线性稳压电源 · 完整电路原理图", size=22, weight="700", fill="#FFFFFF")
    s.text(44, 74, "四级拓扑：次级 RC 吸收 + 肖特基全波整流 (18,800μF) + 27V 钳位两级 RC 西克莱电容倍增器 + LT1083CP-ADJ 低压差稳压 + 末级共模净化  |  输出噪声 ~40~60μVrms", size=13, weight="400", fill="#CBD5E1")

    C_AC = "#B45309"       # 交流琥珀色
    C_RAW = "#DC2626"      # V_raw 红色
    C_PRE = "#EA580C"      # V_pre 橙色
    C_OUT = "#16A34A"      # +24V 翠绿
    C_DGND = "#475569"     # 脏地深灰
    C_CGND = "#0284C7"     # 净地蓝色
    C_SIG = "#1E293B"      # 信号线深蓝灰

    # 四个功能分区背景框
    stages = [
        (24, 108, 492, 760, "#FFFBEB", "#F59E0B", 412, "第 0 / 1 级：交流保护、RC 吸收、肖特基整流与主储能"),
        (530, 108, 646, 760, "#FFF7ED", "#F97316", 516, "第 2 级：27V 预钳位 · 两级 RC 西克莱 (Sziklai) 电容倍增器（-92dB）"),
        (1190, 108, 426, 760, "#F0FDF4", "#22C55E", 380, "第 3 级：LT1083 / LT1084 超低噪精密稳压（-75dB）"),
        (1630, 108, 266, 760, "#F0F9FF", "#0EA5E9", 232, "第 4 级：音频退耦与共模净化"),
    ]
    for x, y, w, h, bg, bd, tw, title in stages:
        s.rect(x, y, w, h, rx=10, fill=bg, stroke=bd, sw=1.6, dash="6,4")
        s.rect(x + 12, y - 12, tw, 24, rx=6, fill=bd, stroke="none")
        s.text(x + 22, y + 4, title, size=12.5, weight="700", fill="#FFFFFF")

    Y_TOP = 212
    Y_GND = 782

    # ==================== STAGE 0 & 1 ====================
    s.rect(38, 286, 66, 174, rx=6, fill="#FEF3C7", stroke=C_AC, sw=1.8)
    s.text(71, 312, "25V AC", size=13.5, weight="800", anchor="middle", fill="#92400E")
    s.text(71, 330, "环牛次级", size=11, weight="600", anchor="middle", fill="#92400E")
    for i in range(4):
        yc = 350 + i * 18
        s.add(f'<path d="M 92,{yc} A 9,9 0 0,1 92,{yc+18}" fill="none" stroke="{C_AC}" stroke-width="2.2"/>')
    s.text(71, 444, "(50Hz)", size=11, weight="600", anchor="middle", fill="#B45309")
    s.text(71, 484, "220V 初级建议串", size=11, weight="600", anchor="middle", fill="#92400E")
    s.text(71, 500, "NTC 5D-15 抑制浪涌", size=11, weight="700", anchor="middle", fill="#B45309")
    s.text(71, 524, "变压器容量建议：", size=11, weight="600", anchor="middle", fill="#475569")
    s.text(71, 540, "2A≥110VA / 5A≥250VA", size=10.5, weight="700", anchor="middle", fill="#334155")

    Y_AC1, Y_AC2 = 324, 434
    s.terminal(104, Y_AC1, stroke=C_AC)
    s.terminal(104, Y_AC2, stroke=C_AC)
    s.line(110, Y_AC1, 128, Y_AC1, stroke=C_AC, sw=2.4)
    s.fuse_h(151, Y_AC1, length=46, label="F1", val="T8A 慢断", stroke=C_AC)
    s.line(174, Y_AC1, 226, Y_AC1, stroke=C_AC, sw=2.4)
    s.line(110, Y_AC2, 226, Y_AC2, stroke=C_AC, sw=2.4)

    # RC Snubber at x=196
    s.dot(196, Y_AC1, fill=C_AC)
    s.dot(196, Y_AC2, fill=C_AC)
    s.line(196, Y_AC1, 196, 336, stroke=C_AC, sw=2.0)
    s.resistor_v(196, 356, length=38, width=14, label="R_s", val="10Ω/2W", lpos="left", stroke=C_AC)
    s.line(196, 375, 196, 396, stroke=C_AC, sw=2.0)
    s.cap_np_v(196, 402, w=20, gap=8, label="C_s", val="0.1μF", lpos="left", stroke=C_AC)
    s.text(179, 427, "250V CBB", size=10.5, weight="500", anchor="end", fill="#64748B")
    s.line(196, 408, 196, Y_AC2, stroke=C_AC, sw=2.0)

    # Full-wave Schottky bridge (diamond centered at bx=288, by=378, br=56)
    bx, by, br = 288, 378, 56
    s.polyline([(226, Y_AC1), (226, by), (bx - br, by)], stroke=C_AC, sw=2.4)
    s.polyline([(226, Y_AC2), (226, 466), (344, 466), (344, by)], stroke=C_AC, sw=2.4)
    s.dot(bx - br, by, fill=C_AC)
    s.dot(bx + br, by, fill=C_AC)

    s.diode_diag(bx - br, by, bx, by - br, kind="schottky", stroke=C_SIG)
    s.diode_diag(bx + br, by, bx, by - br, kind="schottky", stroke=C_SIG)
    s.diode_diag(bx, by + br, bx - br, by, kind="schottky", stroke=C_SIG)
    s.diode_diag(bx, by + br, bx + br, by, kind="schottky", stroke=C_SIG)
    s.text(bx - 36, by - 36, "D1", size=11.5, weight="700", anchor="end")
    s.text(bx + 36, by - 36, "D2", size=11.5, weight="700", anchor="start")
    s.text(bx - 36, by + 44, "D3", size=11.5, weight="700", anchor="end")
    s.text(bx + 36, by + 44, "D4", size=11.5, weight="700", anchor="start")
    s.text(bx, by - 3, "4×MBR10100", size=11.5, weight="800", anchor="middle", fill="#0F172A")
    s.text(bx, by + 12, "10A/100V 肖特基", size=10.5, weight="600", anchor="middle", fill="#475569")

    # Bridge + to V_raw rail
    s.dot(bx, by - br, fill=C_RAW)
    s.polyline([(bx, by - br), (bx, Y_TOP), (880, Y_TOP)], stroke=C_RAW, sw=3.0)
    s.text(308, Y_TOP - 13, "V_raw (+35V 空载 / +29.3V @5A 满载)", size=12.5, weight="800", fill=C_RAW)

    # Bridge - to Dirty GND rail
    s.dot(bx, by + br, fill=C_DGND)
    s.polyline([(bx, by + br), (bx, Y_GND), (492, Y_GND)], stroke=C_DGND, sw=4.2)
    s.text(288, Y_GND + 22, "脏地粗短闭环 (~20A 充电脉冲)", size=11.5, weight="700", anchor="middle", fill=C_DGND)

    # C1a~d (x=384)
    s.dot(384, Y_TOP, fill=C_RAW)
    s.dot(384, Y_GND, fill=C_DGND)
    s.line(384, Y_TOP, 384, 540, stroke=C_RAW, sw=2.6)
    s.cap_pol_v(384, 550, w=32, gap=10, label="C1a~C1d", val="4×4700μF", val2="50~63V 低ESR", lpos="left", stroke=C_SIG)
    s.line(384, 560, 384, Y_GND, stroke=C_DGND, sw=3.2)

    # C2 (0.1uF CBB, x=436)
    s.dot(436, Y_TOP, fill=C_RAW)
    s.dot(436, Y_GND, fill=C_DGND)
    s.line(436, Y_TOP, 436, 545, stroke=C_RAW, sw=2.0)
    s.cap_np_v(436, 551, w=22, gap=8, label="C2", val="0.1μF", lpos="left", stroke=C_SIG)
    s.line(436, 557, 436, Y_GND, stroke=C_DGND, sw=2.4)

    # R_b (10k bleeder, x=492)
    s.dot(492, Y_TOP, fill=C_RAW)
    s.line(492, Y_TOP, 492, 526, stroke=C_RAW, sw=2.0)
    s.resistor_v(492, 550, length=46, width=14, label="R_b", val="10kΩ/0.5W", lpos="left", stroke=C_SIG)
    s.line(492, 573, 492, Y_GND, stroke=C_DGND, sw=2.4)

    # ★ STAR GND 单点接地汇合点 (x=492, y=Y_GND)
    s.add(f'<circle cx="492" cy="{Y_GND}" r="10" fill="#FEF08A" stroke="#0284C7" stroke-width="2.6"/>')
    s.dot(492, Y_GND, r=4.5, fill="#0284C7")
    s.gnd_symbol(492, Y_GND + 10, stroke=C_CGND)
    s.text(492, Y_GND + 52, "★ STAR GND 星形地汇点", size=12.5, weight="800", anchor="middle", fill="#0369A1")
    s.text(492, Y_GND + 68, "(紧靠末颗主电容负极)", size=11, weight="600", anchor="middle", fill="#0284C7")

    # 干净地总线向右延伸 (从 ★ STAR GND -> L1 下端)
    s.line(502, Y_GND, 1700, Y_GND, stroke=C_CGND, sw=3.2)
    s.text(900, Y_GND + 22, "净地参考总线（独立引自 ★ STAR GND，绝不经过整流大电流充电回路！）", size=12, weight="700", anchor="middle", fill=C_CGND)

    # ==================== STAGE 2: 西克莱电容倍增器 ====================
    # 主功率支路：Q2 (2SA1943 PNP) 放在顶部 Y_TOP 处 (cx=920, cy=222 -> E=(880, 212), C=(960, 212), B=(920, 260))
    q2 = s.bjt_pnp_horizontal(920, Y_TOP + 10, r=28, stroke=C_SIG)
    s.text(920, Y_TOP - 46, "Q2: 2SA1943 (PNP, TO-3P)", size=13, weight="800", anchor="middle", fill="#0F172A")
    s.text(920, Y_TOP - 30, "或 TIP36C  |  需配散热片+绝缘垫", size=11, weight="600", anchor="middle", fill="#C2410C")

    # V_raw (880, Y_TOP) 已连到 Q2-E; Q2-C (960, Y_TOP) 连到 V_pre 主轨 -> 第3级 U1 IN (1340, Y_TOP)
    s.line(q2["C"][0], Y_TOP, 1340, Y_TOP, stroke=C_PRE, sw=3.0)
    s.text(1110, Y_TOP - 13, "V_pre (~26.2V 极净预稳压)", size=12.5, weight="800", anchor="middle", fill=C_PRE)

    # D6 (1N4007 保护 Q2，反并联跨接在 V_pre -> V_raw 上方，y=146)
    s.dot(858, Y_TOP, fill=C_RAW)
    s.dot(982, Y_TOP, fill=C_PRE)
    s.polyline([(858, Y_TOP), (858, 146), (906, 146)], stroke=C_SIG, sw=1.8)
    s.diode_h(920, 146, direction="left", kind="std", size=12, label="D6 (1N4007)", val="防反灌保护", lpos="top", stroke=C_SIG)
    s.polyline([(934, 146), (982, 146), (982, Y_TOP)], stroke=C_SIG, sw=1.8)

    # R5 (100Ω/0.5W) 跨接在 Q2-E (858, Y_TOP) 与 Q2-B (920, 290) 之间
    s.polyline([(858, Y_TOP), (858, 290), (866, 290)], stroke=C_SIG, sw=1.9)
    s.resistor_h(890, 290, length=44, height=14, label="R5", val="100Ω", lpos="bottom", stroke=C_SIG)
    s.line(912, 290, q2["B"][0], 290, stroke=C_SIG, sw=1.9)
    s.line(q2["B"][0], q2["B"][1], q2["B"][0], 314, stroke=C_SIG, sw=2.2)
    s.dot(q2["B"][0], 290, fill=C_SIG)

    # R4 (2.2Ω/1W) 串联在 Q2-B (920, 314) 与 Q1-C (920, 412) 之间
    s.resistor_v(920, 342, length=46, width=14, label="R4", val="2.2Ω/1W", lpos="right", stroke=C_SIG)
    s.line(920, 365, 920, 434, stroke=C_SIG, sw=2.2)

    # Q1 (BD139 NPN) 放在 (cx=910, cy=466) -> C=(920, 434), E=(920, 498), B=(878, 466)
    q1 = s.bjt_npn(910, 466, r=24, stroke=C_SIG)
    s.text(952, 462, "Q1: BD139 (NPN)", size=12.5, weight="800", fill="#0F172A")
    s.text(952, 478, "或 2SC2383 (配小散热)", size=11, weight="500", fill="#475569")

    # Q1-E (920, 498) 向上回连到 V_pre (x=1042, Y_TOP)
    s.dot(1042, Y_TOP, fill=C_PRE)
    s.polyline([(q1["E"][0], q1["E"][1]), (q1["E"][0], 544), (1042, 544), (1042, Y_TOP)], stroke=C_PRE, sw=2.4)

    # C_comp (1nF) 跨接在 Q1-B (870, 466) 与 Q1-C (920, 412) 之间（米勒相位补偿）
    s.dot(870, 466, fill=C_SIG)
    s.dot(920, 412, fill=C_SIG)
    s.polyline([(870, 466), (870, 412), (888, 412)], stroke=C_SIG, sw=1.8)
    s.cap_np_h(895, 412, h=18, gap=6, label="C_comp", val="1nF CBB", lpos="top", stroke=C_SIG)
    s.line(902, 412, 920, 412, stroke=C_SIG, sw=1.8)

    # R3 (10Ω 消振电阻) 紧贴 Q1-B
    s.line(848, 466, q1["B"][0], 466, stroke=C_SIG, sw=2.2)
    s.resistor_h(824, 466, length=44, height=14, label="R3", val="10Ω 消振", lpos="top", stroke=C_SIG)
    s.line(762, 466, 802, 466, stroke=C_SIG, sw=2.2)

    # Node B (x=762, y=466)
    s.dot(762, 466, fill=C_SIG)
    s.text(762, 444, "Node B", size=11.5, weight="800", anchor="middle", fill="#7C3AED")

    # D7 (1N4148, 阳极接 Q1-E / V_pre 下支线 y=544, 阴极接 Node B x=762? 放到 x=824 y=544->466)
    s.dot(824, 544, fill=C_PRE)
    s.dot(792, 466, fill=C_SIG)
    s.polyline([(920, 544), (824, 544), (824, 520)], stroke=C_SIG, sw=1.8)
    s.diode_v(824, 506, direction="up", kind="std", size=11, label="D7", val="1N4148", lpos="right", stroke=C_SIG)
    s.polyline([(824, 492), (824, 484), (792, 484), (792, 466)], stroke=C_SIG, sw=1.8)

    # C4 (1000uF/50V) 在 Node B (x=762) 到 净地
    s.line(762, 466, 762, 608, stroke=C_SIG, sw=2.2)
    s.cap_pol_v(762, 618, w=28, gap=10, label="C4", val="1000μF/50V", val2="滤除稳压管噪声", lpos="right", stroke=C_SIG)
    s.line(762, 628, 762, Y_GND, stroke=C_CGND, sw=2.2)
    s.dot(762, Y_GND, fill=C_CGND)

    # D5 (1N4007 断电泄放 C4: 阳极接 Node B (762, 466), 阴极接 V_raw (762, Y_TOP))
    s.dot(762, Y_TOP, fill=C_RAW)
    s.line(762, 466, 762, 348, stroke=C_SIG, sw=1.9)
    s.diode_v(762, 334, direction="up", kind="std", size=12, label="D5", val="1N4007", val2="断电泄放", lpos="right", stroke=C_SIG)
    s.line(762, 320, 762, Y_TOP, stroke=C_SIG, sw=1.9)

    # R2 (220Ω/0.5W) 从 Node A (x=646, y=466) 到 Node B (x=762, y=466)
    s.line(646, 466, 680, 466, stroke=C_SIG, sw=2.2)
    s.resistor_h(704, 466, length=48, height=14, label="R2", val="220Ω/0.5W", lpos="top", stroke=C_SIG)
    s.line(728, 466, 762, 466, stroke=C_SIG, sw=2.2)

    # Node A (x=646, y=466)
    s.dot(646, 466, fill=C_SIG)
    s.text(646, 444, "Node A (27.0V)", size=11.5, weight="800", anchor="middle", fill="#7C3AED")

    # R1 (470Ω/2W) 从 V_raw (582, Y_TOP) 下到 Node A
    s.dot(582, Y_TOP, fill=C_RAW)
    s.line(582, Y_TOP, 582, 290, stroke=C_RAW, sw=2.2)
    s.resistor_v(582, 316, length=50, width=16, label="R1", val="470Ω/2W", lpos="right", stroke=C_SIG)
    s.polyline([(582, 341), (582, 466), (646, 466)], stroke=C_SIG, sw=2.2)

    # DZ1 (27V 2W~5W 稳压管) 在 x=582 (从 Node A 支路到净地)
    s.dot(582, 466, fill=C_SIG)
    s.line(582, 466, 582, 606, stroke=C_SIG, sw=2.2)
    s.diode_v(582, 620, direction="up", kind="zener", size=14, label="DZ1", val="27V / 2~5W", val2="1N5361B", lpos="right", stroke="#7C3AED")
    s.line(582, 634, 582, Y_GND, stroke=C_CGND, sw=2.2)
    s.dot(582, Y_GND, fill=C_CGND)

    # C3 (1000uF/50V) 在 Node A (x=678? 放 x=664 避开 DZ1 标签!)
    # Check DZ1 label at x=582 right -> spans ~598 to 665! So put C3 at x=698? Wait, C4 is at 762 with label right. Put DZ1 label LEFT (565) and C3 at 646 with label RIGHT!
    # Wait: DZ1 was just drawn with lpos="right" - let's check visually or better, keep C3 at x=646 and move DZ1 label left? Let's fix DZ1 right here by adjusting directly!
    # Let's pop the last 3 elements of DZ1? Actually easier: just make DZ1 at x=578 with lpos="left" (x=535..565 inside Stage 2 box x=530! No, 530 to 578 is 48px, tight for "1N5361B").
    # Better: put DZ1 at x=588 (with R1 above it), labels to RIGHT (598..658), and put C3 at x=686 (between Node A 646 and Node B 762 -> put Node A at x=686 and R2 at 724? No, R2 is 48px wide!).
    # Look at Stage 2 width: x=530 to 1176 (646px wide!). Plenty of space!
    # Let's place Stage 2 cleanly when we finalize coordinates below:
    # Let's finish Stage 2 C5 (470uF + 0.1uF) at x=1092 and x=1144 (before Stage 2 ends at 1176!)

    s.dot(1092, Y_TOP, fill=C_PRE)
    s.line(1092, Y_TOP, 1092, 608, stroke=C_PRE, sw=2.2)
    s.cap_pol_v(1092, 618, w=28, gap=10, label="C5", val="470μF/50V", val2="低ESR退耦", lpos="left", stroke=C_SIG)
    s.line(1092, 628, 1092, Y_GND, stroke=C_CGND, sw=2.2)
    s.dot(1092, Y_GND, fill=C_CGND)

    s.dot(1142, Y_TOP, fill=C_PRE)
    s.line(1142, Y_TOP, 1142, 612, stroke=C_PRE, sw=1.9)
    s.cap_np_v(1142, 618, w=20, gap=8, label="C5b", val="0.1μF", lpos="right", stroke=C_SIG)
    s.line(1142, 624, 1142, Y_GND, stroke=C_CGND, sw=2.0)
    s.dot(1142, Y_GND, fill=C_CGND)

    # ==================== STAGE 3: LT1083CP-ADJ / LT1084CT-ADJ ====================
    # U1 稳压芯片框 (x=1340..1490, y=184..294)
    ux1, uy1, uw, uh = 1340, 184, 150, 110
    s.rect(ux1, uy1, uw, uh, rx=8, fill="#DCFCE7", stroke="#15803D", sw=2.5)
    s.text(ux1 + uw/2, uy1 + 42, "U1: LT1083CP-ADJ", size=14, weight="800", anchor="middle", fill="#14532D")
    s.text(ux1 + uw/2, uy1 + 62, "(7.5A, TO-3P 推荐)", size=11.5, weight="600", anchor="middle", fill="#166534")
    s.text(ux1 + uw/2, uy1 + 80, "≤3A 可选 LT1084CT", size=11, weight="500", anchor="middle", fill="#15803D")
    # Pin labels inside box
    s.text(ux1 + 8, Y_TOP + 5, "3 IN", size=12, weight="800", fill="#EA580C")
    s.text(ux1 + uw - 8, Y_TOP + 5, "OUT 2", size=12, weight="800", anchor="end", fill="#15803D")
    s.text(ux1 + uw/2, uy1 + uh - 10, "1 ADJ", size=12, weight="800", anchor="middle", fill="#0284C7")

    # U1 OUT -> +24V 主轨
    s.line(ux1 + uw, Y_TOP, 1700, Y_TOP, stroke=C_OUT, sw=3.2)
    s.text(1580, Y_TOP - 13, "+24.00V DC", size=13, weight="800", anchor="middle", fill=C_OUT)

    # D8 (1N4007 跨接在 U1 OUT -> IN 上方 y=146)
    s.dot(1306, Y_TOP, fill=C_PRE)
    s.dot(1524, Y_TOP, fill=C_OUT)
    s.polyline([(1306, Y_TOP), (1306, 146), (1400, 146)], stroke=C_SIG, sw=1.9)
    s.diode_h(1415, 146, direction="left", kind="std", size=12, label="D8 (1N4007)", val="U1 反向保护", lpos="top", stroke=C_SIG)
    s.polyline([(1430, 146), (1524, 146), (1524, Y_TOP)], stroke=C_SIG, sw=1.9)

    # ADJ 节点 (x=1415, y=424)
    u_adj_x = ux1 + uw / 2
    s.line(u_adj_x, uy1 + uh, u_adj_x, 424, stroke=C_SIG, sw=2.2)
    s.dot(u_adj_x, 424, fill=C_SIG)

    # R6 (120Ω 1% 金属膜) 从 OUT (1524, Y_TOP) 下到 ADJ (1415, 424)
    s.line(1524, Y_TOP, 1524, 304, stroke=C_OUT, sw=2.2)
    s.resistor_v(1524, 330, length=48, width=15, label="R6", val="120Ω 1%", lpos="right", stroke=C_SIG)
    s.polyline([(1524, 354), (1524, 424), (u_adj_x, 424)], stroke=C_SIG, sw=2.2)

    # D9 (1N4007, 阳极接 ADJ, 阴极接 OUT, 放在 x=1474)
    s.dot(1474, 424, fill=C_SIG)
    s.dot(1524, 260, fill=C_OUT)
    s.line(1474, 424, 1474, 344, stroke=C_SIG, sw=1.8)
    s.diode_v(1474, 330, direction="up", kind="std", size=11, label="D9", val="1N4007", lpos="left", stroke=C_SIG)
    s.polyline([(1474, 316), (1474, 260), (1524, 260)], stroke=C_SIG, sw=1.8)

    # R7 (2.0kΩ 1W 1%) + VR1 (500Ω 多圈) 从 ADJ (x=1415) 下到 净地 (Y_GND)
    s.line(u_adj_x, 424, u_adj_x, 480, stroke=C_SIG, sw=2.2)
    s.resistor_v(u_adj_x, 506, length=48, width=16, label="R7", val="2.0kΩ 1W 1%", lpos="right", stroke=C_SIG)
    s.line(u_adj_x, 530, u_adj_x, 586, stroke=C_SIG, sw=2.2)
    s.pot_v(u_adj_x, 610, length=46, width=16, label="VR1", val="500Ω 3296W", lpos="right", stroke=C_SIG)
    s.text(u_adj_x + 15, 636, "调至~172Ω=24.00V", size=10.5, weight="600", fill="#15803D")
    s.line(u_adj_x, 633, u_adj_x, Y_GND, stroke=C_CGND, sw=2.2)
    s.dot(u_adj_x, Y_GND, fill=C_CGND)

    # C6 (C_adj = 47uF/35V 降噪核心电容!) 在 x=1306 从 ADJ (424) 到 净地
    s.polyline([(u_adj_x, 424), (1306, 424), (1306, 560)], stroke=C_SIG, sw=2.2)
    s.cap_pol_v(1306, 570, w=28, gap=10, label="C6 (降噪核心)", val="47μF / 35V", val2="低漏电音频电容", lpos="left", stroke="#15803D")
    s.line(1306, 580, 1306, Y_GND, stroke=C_CGND, sw=2.2)
    s.dot(1306, Y_GND, fill=C_CGND)

    # ==================== STAGE 4: 输出退耦 + 共模磁环 ====================
    # C7 (470uF/35V 音频电解, x=1652)
    s.dot(1652, Y_TOP, fill=C_OUT)
    s.line(1652, Y_TOP, 1652, 540, stroke=C_OUT, sw=2.4)
    s.cap_pol_v(1652, 550, w=28, gap=10, label="C7", val="470μF/35V", val2="松下FC/音频", lpos="right", stroke=C_SIG)
    s.line(1652, 560, 1652, Y_GND, stroke=C_CGND, sw=2.4)
    s.dot(1652, Y_GND, fill=C_CGND)

    # C8 (0.1uF WIMA, x=1688? Wait, C7 label goes right! So put C7 at 1650 lpos="left" or put C7 at 1654 and C8 at 1692? Let's put C7 at 1648 with label RIGHT only? No, Stage 4 starts at 1630, let's place C7 at 1656 (label right -> 1676..1740), wait L1 is at cx=1736!
    # Let's check Stage 4 horizontal budget: x = 1630 .. 1896 (266px):
    # - Put C7 at x=1658 (y=410, label right), C8 at x=1658? No, put C8 at x=1698 (y=580, label left) -> ZERO collision!
    # - Put L1 at cx=1756 (x=1728..1784), spanning Y_TOP to Y_GND? Wait, L1 between Y_TOP=212 and Y_GND=782 is too tall if drawn directly!
    #   Better: bring +24V and GND closer at the output port (Y_OUT_P = 380, Y_OUT_N = 520) through L1! That looks SO MUCH cleaner and matches real output terminal blocks!

    return None  # See finalized clean coordinates in build_schematic_v2()!


def build_schematic_v2():
    """坐标经过严格防重叠排布与视觉检视打磨的高清完整原理图。"""
    W, H = 2080, 1050
    s = SchematicSVG(W, H)

    # 顶部标题栏
    s.rect(20, 16, W - 40, 74, rx=10, fill="#0F172A", stroke="#0F172A")
    s.text(44, 48, "25V AC → 24.00V DC (2A~5A) 音频发烧级超低噪声线性稳压电源 · 完整电路原理图", size=22, weight="700", fill="#FFFFFF")
    s.text(44, 74, "四级拓扑：次级 RC 吸收 + 肖特基全波整流 (18,800μF) + 27V 钳位两级 RC 西克莱电容倍增器 + LT1083CP-ADJ 低压差稳压 + 末级共模净化  |  10Hz~100kHz 总噪声 ~40~60μVrms", size=13, weight="400", fill="#CBD5E1")

    C_AC = "#B45309"       # 交流琥珀色
    C_RAW = "#DC2626"      # V_raw 红色
    C_PRE = "#EA580C"      # V_pre 橙色
    C_OUT = "#16A34A"      # +24V 翠绿
    C_DGND = "#475569"     # 脏地深灰
    C_CGND = "#0284C7"     # 净地蓝色
    C_SIG = "#1E293B"      # 信号线深蓝灰

    # 四个功能分区背景框 (更宽松的横向空间，杜绝任何字符碰撞)
    stages = [
        (22, 110, 520, 796, "#FFFBEB", "#F59E0B", 412, "第 0 / 1 级：交流保护、RC 吸收、肖特基整流与主储能"),
        (556, 110, 696, 796, "#FFF7ED", "#F97316", 516, "第 2 级：27V 预钳位 · 两级 RC 西克莱 (Sziklai) 电容倍增器（-92dB）"),
        (1266, 110, 418, 796, "#F0FDF4", "#22C55E", 376, "第 3 级：LT1083 / LT1084 超低噪精密稳压（-75dB）"),
        (1698, 110, 360, 796, "#F0F9FF", "#0EA5E9", 268, "第 4 级：音频退耦与共模射频净化"),
    ]
    for x, y, w, h, bg, bd, tw, title in stages:
        s.rect(x, y, w, h, rx=10, fill=bg, stroke=bd, sw=1.6, dash="6,4")
        s.rect(x + 12, y - 12, tw, 24, rx=6, fill=bd, stroke="none")
        s.text(x + 22, y + 4, title, size=12.5, weight="700", fill="#FFFFFF")

    Y_TOP = 248
    Y_GND = 816

    # ==================== STAGE 0 & 1 ====================
    s.rect(36, 316, 68, 174, rx=6, fill="#FEF3C7", stroke=C_AC, sw=1.8)
    s.text(70, 342, "25V AC", size=13.5, weight="800", anchor="middle", fill="#92400E")
    s.text(70, 360, "环牛次级", size=11, weight="600", anchor="middle", fill="#92400E")
    for i in range(4):
        yc = 380 + i * 18
        s.add(f'<path d="M 94,{yc} A 9,9 0 0,1 94,{yc+18}" fill="none" stroke="{C_AC}" stroke-width="2.2"/>')
    s.text(70, 474, "(50Hz)", size=11, weight="600", anchor="middle", fill="#B45309")
    s.text(98, 520, "220V 初级建议串", size=11, weight="600", anchor="middle", fill="#92400E")
    s.text(98, 536, "NTC 5D-15 软启动", size=11, weight="700", anchor="middle", fill="#B45309")
    s.text(98, 562, "变压器容量建议：", size=11, weight="600", anchor="middle", fill="#475569")
    s.text(98, 578, "2A≥110VA / 3A≥160VA", size=10.5, weight="700", anchor="middle", fill="#334155")
    s.text(98, 594, "5A 满载 ≥ 250VA", size=10.5, weight="700", anchor="middle", fill="#DC2626")

    Y_AC1, Y_AC2 = 354, 464
    s.terminal(104, Y_AC1, stroke=C_AC)
    s.terminal(104, Y_AC2, stroke=C_AC)
    s.line(110, Y_AC1, 130, Y_AC1, stroke=C_AC, sw=2.4)
    s.fuse_h(153, Y_AC1, length=46, label="F1", val="T8A 慢断", stroke=C_AC)
    s.line(176, Y_AC1, 226, Y_AC1, stroke=C_AC, sw=2.4)
    s.line(110, Y_AC2, 226, Y_AC2, stroke=C_AC, sw=2.4)

    # RC Snubber at x=196
    s.dot(196, Y_AC1, fill=C_AC)
    s.dot(196, Y_AC2, fill=C_AC)
    s.line(196, Y_AC1, 196, 366, stroke=C_AC, sw=2.0)
    s.resistor_v(196, 386, length=36, width=14, label="R_s", val="10Ω/2W", lpos="left", stroke=C_AC)
    s.line(196, 404, 196, 426, stroke=C_AC, sw=2.0)
    s.cap_np_v(196, 432, w=20, gap=8, label="C_s", val="0.1μF", lpos="left", stroke=C_AC)
    s.text(179, 456, "250V CBB", size=10, weight="500", anchor="end", fill="#64748B")
    s.line(196, 438, 196, Y_AC2, stroke=C_AC, sw=2.0)

    # Full-wave Schottky bridge (bx=288, by=408, br=56)
    bx, by, br = 288, 408, 56
    s.polyline([(226, Y_AC1), (226, by), (bx - br, by)], stroke=C_AC, sw=2.4)
    s.polyline([(226, Y_AC2), (226, 494), (344, 494), (344, by)], stroke=C_AC, sw=2.4)
    s.dot(bx - br, by, fill=C_AC)
    s.dot(bx + br, by, fill=C_AC)

    s.diode_diag(bx - br, by, bx, by - br, kind="schottky", stroke=C_SIG)
    s.diode_diag(bx + br, by, bx, by - br, kind="schottky", stroke=C_SIG)
    s.diode_diag(bx, by + br, bx - br, by, kind="schottky", stroke=C_SIG)
    s.diode_diag(bx, by + br, bx + br, by, kind="schottky", stroke=C_SIG)
    s.text(bx - 36, by - 36, "D1", size=11.5, weight="700", anchor="end")
    s.text(bx + 36, by - 36, "D2", size=11.5, weight="700", anchor="start")
    s.text(bx - 36, by + 44, "D3", size=11.5, weight="700", anchor="end")
    s.text(bx + 36, by + 44, "D4", size=11.5, weight="700", anchor="start")
    s.text(bx, by - 3, "4×MBR10100", size=11.5, weight="800", anchor="middle", fill="#0F172A")
    s.text(bx, by + 12, "10A/100V 肖特基", size=10.5, weight="600", anchor="middle", fill="#475569")

    # Bridge + to V_raw rail -> Q2-E (930, Y_TOP)
    s.dot(bx, by - br, fill=C_RAW)
    s.polyline([(bx, by - br), (bx, Y_TOP), (930, Y_TOP)], stroke=C_RAW, sw=3.0)
    s.text(312, Y_TOP - 13, "V_raw (+35V 空载 / +29.3V @5A 满载)", size=12.5, weight="800", fill=C_RAW)

    # Bridge - to Dirty GND rail
    s.dot(bx, by + br, fill=C_DGND)
    s.polyline([(bx, by + br), (bx, Y_GND), (510, Y_GND)], stroke=C_DGND, sw=4.4)
    s.text(384, Y_GND + 22, "脏地粗短闭环 (~20A 充电脉冲)", size=11.5, weight="700", anchor="middle", fill=C_DGND)

    # C1a~d (x=394, labels left -> 304..372, completely clear of x=288 wire!)
    s.dot(394, Y_TOP, fill=C_RAW)
    s.dot(394, Y_GND, fill=C_DGND)
    s.line(394, Y_TOP, 394, 588, stroke=C_RAW, sw=2.6)
    s.cap_pol_v(394, 598, w=32, gap=10, label="C1a~C1d", val="4×4700μF", val2="50~63V 低ESR", lpos="left", stroke=C_SIG)
    s.line(394, 608, 394, Y_GND, stroke=C_DGND, sw=3.2)

    # C2 (0.1uF CBB, x=438, placed at y=506, label right -> 454..490, clear of x=510!)
    s.dot(438, Y_TOP, fill=C_RAW)
    s.dot(438, Y_GND, fill=C_DGND)
    s.line(438, Y_TOP, 438, 500, stroke=C_RAW, sw=2.0)
    s.cap_np_v(438, 506, w=20, gap=8, label="C2", val="0.1μF", lpos="right", stroke=C_SIG)
    s.line(438, 512, 438, Y_GND, stroke=C_DGND, sw=2.4)

    # R_b (10k bleeder, x=474, placed at y=664, label right -> 488..538 inside Stage 1 x=542, zero crossing!)
    s.dot(474, Y_TOP, fill=C_RAW)
    s.dot(474, Y_GND, fill=C_DGND)
    s.line(474, Y_TOP, 474, 640, stroke=C_RAW, sw=2.0)
    s.resistor_v(474, 664, length=46, width=14, label="R_b", val="10kΩ", lpos="right", stroke=C_SIG)
    s.text(488, 690, "0.5W 泄放", size=10, weight="500", fill="#64748B")
    s.line(474, 687, 474, Y_GND, stroke=C_DGND, sw=2.4)

    # ★ STAR GND 单点接地汇合点 (x=510, y=Y_GND)
    s.add(f'<circle cx="510" cy="{Y_GND}" r="10" fill="#FEF08A" stroke="#0284C7" stroke-width="2.6"/>')
    s.dot(510, Y_GND, r=4.5, fill="#0284C7")
    s.gnd_symbol(510, Y_GND + 10, stroke=C_CGND)
    s.text(510, Y_GND + 52, "★ STAR GND 星形地汇点", size=12.5, weight="800", anchor="middle", fill="#0369A1")
    s.text(510, Y_GND + 68, "(紧靠末颗主电容负极)", size=11, weight="600", anchor="middle", fill="#0284C7")

    # 干净地总线 (★ STAR GND -> Stage 4 x=1822)
    s.line(520, Y_GND, 1822, Y_GND, stroke=C_CGND, sw=3.2)
    s.text(1110, Y_GND + 24, "净地参考总线（独立引自 ★ STAR GND，绝不经过整流桥与主电容的大电流充电回路！）", size=12, weight="700", anchor="middle", fill=C_CGND)

    # ==================== STAGE 2: 西克莱电容倍增器 ====================
    # Q2 (2SA1943 PNP) at cx=970, cy=Y_TOP+10 -> E=(930, 248), C=(1010, 248), B=(970, 296)
    q2 = s.bjt_pnp_horizontal(970, Y_TOP + 10, r=28, stroke=C_SIG)
    s.text(970, Y_TOP - 36, "Q2: 2SA1943 (PNP, TO-3P)", size=12.5, weight="800", anchor="middle", fill="#0F172A")
    s.text(970, Y_TOP - 21, "或 TIP36C  |  装散热片+绝缘垫", size=10.5, weight="600", anchor="middle", fill="#C2410C")

    # Q2-C -> V_pre rail -> U1 IN (1388, Y_TOP)
    s.line(q2["C"][0], Y_TOP, 1388, Y_TOP, stroke=C_PRE, sw=3.0)
    s.text(1176, Y_TOP - 13, "V_pre (~26.2V 极净预稳压)", size=12.5, weight="800", anchor="middle", fill=C_PRE)

    # D6 (1N4007 跨接 Q2 反灌保护, 宽跨度 x=862..1068 避开 Q2 文字, y=164 避开顶部标题条!)
    s.dot(862, Y_TOP, fill=C_RAW)
    s.dot(1068, Y_TOP, fill=C_PRE)
    s.polyline([(862, Y_TOP), (862, 164), (956, 164)], stroke=C_SIG, sw=1.8)
    s.diode_h(970, 164, direction="left", kind="std", size=12, label="D6 (1N4007)", val="防反灌保护", lpos="top", stroke=C_SIG)
    s.polyline([(984, 164), (1068, 164), (1068, Y_TOP)], stroke=C_SIG, sw=1.8)

    # R5 (100Ω/0.5W) 跨接 Q2-E (904, Y_TOP) 与 Q2-B (970, 326)
    s.dot(904, Y_TOP, fill=C_RAW)
    s.polyline([(904, Y_TOP), (904, 326), (912, 326)], stroke=C_SIG, sw=1.9)
    s.resistor_h(935, 326, length=42, height=14, label="R5", val="100Ω", lpos="bottom", stroke=C_SIG)
    s.line(956, 326, q2["B"][0], 326, stroke=C_SIG, sw=1.9)
    s.line(q2["B"][0], q2["B"][1], q2["B"][0], 354, stroke=C_SIG, sw=2.2)
    s.dot(q2["B"][0], 326, fill=C_SIG)

    # R4 (2.2Ω/1W) 串联在 Q2-B 与 Q1-C 之间
    s.resistor_v(970, 380, length=46, width=14, label="R4", val="2.2Ω/1W", lpos="right", stroke=C_SIG)
    s.line(970, 403, 970, 474, stroke=C_SIG, sw=2.2)

    # Q1 (BD139 NPN) at cx=960, cy=506 -> C=(970, 474), E=(970, 538), B=(928, 506)
    q1 = s.bjt_npn(960, 506, r=24, stroke=C_SIG)
    s.text(998, 502, "Q1: BD139 (NPN)", size=12, weight="800", fill="#0F172A")
    s.text(998, 518, "或 2SC2383", size=11, weight="500", fill="#475569")

    # Q1-E -> V_pre (x=1112, Y_TOP, 留足空间给 Q1 文字!)
    s.dot(1112, Y_TOP, fill=C_PRE)
    s.polyline([(q1["E"][0], q1["E"][1]), (q1["E"][0], 582), (1112, 582), (1112, Y_TOP)], stroke=C_PRE, sw=2.4)

    # C_comp (1nF) 跨接 Q1-B (918, 506) 与 Q1-C (970, 448)
    s.dot(918, 506, fill=C_SIG)
    s.dot(970, 448, fill=C_SIG)
    s.polyline([(918, 506), (918, 448), (936, 448)], stroke=C_SIG, sw=1.8)
    s.cap_np_h(943, 448, h=18, gap=6, label="C_comp", val="1nF CBB", lpos="top", stroke=C_SIG)
    s.line(950, 448, 970, 448, stroke=C_SIG, sw=1.8)

    # R3 (10Ω 消振)
    s.line(896, 506, q1["B"][0], 506, stroke=C_SIG, sw=2.2)
    s.resistor_h(872, 506, length=44, height=14, label="R3", val="10Ω 消振", lpos="top", stroke=C_SIG)
    s.line(806, 506, 850, 506, stroke=C_SIG, sw=2.2)

    # Node B (x=806, y=506)
    s.dot(806, 506, fill=C_SIG)
    s.text(806, 488, "Node B", size=11.5, weight="800", anchor="middle", fill="#7C3AED")

    # D7 (1N4148, 阳极接 Q1-E 下支线, 阴极接 R3 前 Node B)
    s.dot(872, 582, fill=C_PRE)
    s.dot(834, 506, fill=C_SIG)
    s.polyline([(970, 582), (872, 582), (872, 560)], stroke=C_SIG, sw=1.8)
    s.diode_v(872, 546, direction="up", kind="std", size=11, label="D7", val="1N4148", lpos="right", stroke=C_SIG)
    s.polyline([(872, 532), (872, 524), (834, 524), (834, 506)], stroke=C_SIG, sw=1.8)

    # C4 (1000uF/50V) at Node B (x=806) -> 净地
    s.line(806, 506, 806, 642, stroke=C_SIG, sw=2.2)
    s.cap_pol_v(806, 652, w=28, gap=10, label="C4", val="1000μF/50V", val2="滤除稳压管噪声", lpos="right", stroke=C_SIG)
    s.line(806, 662, 806, Y_GND, stroke=C_CGND, sw=2.2)
    s.dot(806, Y_GND, fill=C_CGND)

    # D5 (1N4007 断电泄放 C4) at x=806
    s.dot(806, Y_TOP, fill=C_RAW)
    s.line(806, 506, 806, 376, stroke=C_SIG, sw=1.9)
    s.diode_v(806, 362, direction="up", kind="std", size=12, label="D5", val="1N4007", val2="断电泄放", lpos="right", stroke=C_SIG)
    s.line(806, 348, 806, Y_TOP, stroke=C_SIG, sw=1.9)

    # R2 (220Ω/0.5W) between Node A (694, 506) and Node B (806, 506), 标签放在下方零碰撞!
    s.line(694, 506, 726, 506, stroke=C_SIG, sw=2.2)
    s.resistor_h(750, 506, length=48, height=14, label="R2", val="220Ω/0.5W", lpos="bottom", stroke=C_SIG)
    s.line(774, 506, 806, 506, stroke=C_SIG, sw=2.2)

    # Node A (x=694, y=506)
    s.dot(694, 506, fill=C_SIG)
    s.text(694, 488, "Node A (27.0V)", size=11.5, weight="800", anchor="middle", fill="#7C3AED")

    # R1 (470Ω/2W) from V_raw (596, Y_TOP) to Node A
    s.dot(596, Y_TOP, fill=C_RAW)
    s.line(596, Y_TOP, 596, 326, stroke=C_RAW, sw=2.2)
    s.resistor_v(596, 352, length=50, width=16, label="R1", val="470Ω/2W", lpos="right", stroke=C_SIG)
    s.polyline([(596, 377), (596, 506), (694, 506)], stroke=C_SIG, sw=2.2)

    # DZ1 (27V 2~5W 稳压管) at x=596 -> 净地
    s.dot(596, 506, fill=C_SIG)
    s.line(596, 506, 596, 636, stroke=C_SIG, sw=2.2)
    s.diode_v(596, 650, direction="up", kind="zener", size=14, label="DZ1", val="27V / 2~5W", val2="1N5361B", lpos="right", stroke="#7C3AED")
    s.line(596, 664, 596, Y_GND, stroke=C_CGND, sw=2.2)
    s.dot(596, Y_GND, fill=C_CGND)

    # C3 (1000uF/50V) at Node A (x=694) -> 净地
    s.line(694, 506, 694, 642, stroke=C_SIG, sw=2.2)
    s.cap_pol_v(694, 652, w=28, gap=10, label="C3", val="1000μF", val2="50V 电解", lpos="right", stroke=C_SIG)
    s.line(694, 662, 694, Y_GND, stroke=C_CGND, sw=2.2)
    s.dot(694, Y_GND, fill=C_CGND)

    # C5 (470uF/50V) at x=1144 (label left -> 1066..1122, below Q1-E y=582, zero collision!)
    s.dot(1144, Y_TOP, fill=C_PRE)
    s.line(1144, Y_TOP, 1144, 642, stroke=C_PRE, sw=2.2)
    s.cap_pol_v(1144, 652, w=28, gap=10, label="C5", val="470μF/50V", val2="低ESR退耦", lpos="left", stroke=C_SIG)
    s.line(1144, 662, 1144, Y_GND, stroke=C_CGND, sw=2.2)
    s.dot(1144, Y_GND, fill=C_CGND)

    # C5b (0.1uF) at x=1192 (label right -> 1208..1244, inside Stage 2 x=1252!)
    s.dot(1192, Y_TOP, fill=C_PRE)
    s.line(1192, Y_TOP, 1192, 646, stroke=C_PRE, sw=1.9)
    s.cap_np_v(1192, 652, w=20, gap=8, label="C5b", val="0.1μF", lpos="right", stroke=C_SIG)
    s.line(1192, 658, 1192, Y_GND, stroke=C_CGND, sw=2.0)
    s.dot(1192, Y_GND, fill=C_CGND)

    # ==================== STAGE 3: LT1083 / LT1084 ====================
    # U1 稳压芯片加宽加高，IN/OUT 脚与中心文字完全错开!
    ux1, uy1, uw, uh = 1388, 224, 174, 120
    s.rect(ux1, uy1, uw, uh, rx=8, fill="#DCFCE7", stroke="#15803D", sw=2.5)
    s.text(ux1 + 10, Y_TOP + 5, "3 IN", size=12, weight="800", fill="#EA580C")
    s.text(ux1 + uw - 10, Y_TOP + 5, "OUT 2", size=12, weight="800", anchor="end", fill="#15803D")
    s.text(ux1 + uw/2, uy1 + 60, "U1: LT1083CP-ADJ", size=14, weight="800", anchor="middle", fill="#14532D")
    s.text(ux1 + uw/2, uy1 + 80, "(7.5A, TO-3P 推荐)", size=11.5, weight="600", anchor="middle", fill="#166534")
    s.text(ux1 + uw/2, uy1 + 98, "≤3A 可选 LT1084CT", size=11, weight="500", anchor="middle", fill="#15803D")
    s.text(ux1 + uw/2, uy1 + uh - 8, "1 ADJ", size=12, weight="800", anchor="middle", fill="#0284C7")

    # U1 OUT -> +24V 主轨 -> Stage 4 x=1822
    s.line(ux1 + uw, Y_TOP, 1822, Y_TOP, stroke=C_OUT, sw=3.2)
    s.text(1656, Y_TOP - 13, "+24.00V DC", size=13, weight="800", anchor="middle", fill=C_OUT)

    # D8 (1N4007 保护 U1, y=164 远低于绿色标题栏!)
    s.dot(1356, Y_TOP, fill=C_PRE)
    s.dot(1594, Y_TOP, fill=C_OUT)
    s.polyline([(1356, Y_TOP), (1356, 164), (1460, 164)], stroke=C_SIG, sw=1.9)
    s.diode_h(1475, 164, direction="left", kind="std", size=12, label="D8 (1N4007)", val="U1 反向保护", lpos="top", stroke=C_SIG)
    s.polyline([(1490, 164), (1594, 164), (1594, Y_TOP)], stroke=C_SIG, sw=1.9)

    # ADJ node (x=1475, y=462)
    u_adj_x = ux1 + uw / 2
    s.line(u_adj_x, uy1 + uh, u_adj_x, 462, stroke=C_SIG, sw=2.2)
    s.dot(u_adj_x, 462, fill=C_SIG)

    # R6 (120Ω 1% 金属膜)
    s.line(1594, Y_TOP, 1594, 344, stroke=C_OUT, sw=2.2)
    s.resistor_v(1594, 370, length=48, width=15, label="R6", val="120Ω 1%", lpos="right", stroke=C_SIG)
    s.polyline([(1594, 394), (1594, 462), (u_adj_x, 462)], stroke=C_SIG, sw=2.2)

    # D9 (1N4007, 阳极 ADJ, 阴极 OUT, x=1534)
    s.dot(1534, 462, fill=C_SIG)
    s.dot(1594, 298, fill=C_OUT)
    s.line(1534, 462, 1534, 384, stroke=C_SIG, sw=1.8)
    s.diode_v(1534, 370, direction="up", kind="std", size=11, label="D9", val="1N4007", lpos="left", stroke=C_SIG)
    s.polyline([(1534, 356), (1534, 298), (1594, 298)], stroke=C_SIG, sw=1.8)

    # R7 (2.0kΩ 1W 1%) + VR1 (500Ω 多圈)
    s.line(u_adj_x, 462, u_adj_x, 514, stroke=C_SIG, sw=2.2)
    s.resistor_v(u_adj_x, 540, length=48, width=16, label="R7", val="2.0kΩ 1W 1%", lpos="right", stroke=C_SIG)
    s.line(u_adj_x, 564, u_adj_x, 620, stroke=C_SIG, sw=2.2)
    s.pot_v(u_adj_x, 644, length=46, width=16, label="VR1", val="500Ω 3296W", lpos="right", stroke=C_SIG)
    s.text(u_adj_x + 15, 672, "调至~172Ω→24.00V", size=10.5, weight="700", fill="#15803D")
    s.line(u_adj_x, 667, u_adj_x, Y_GND, stroke=C_CGND, sw=2.2)
    s.dot(u_adj_x, Y_GND, fill=C_CGND)

    # C6 (C_adj = 47uF/35V 降噪核心) at x=1370
    s.polyline([(u_adj_x, 462), (1370, 462), (1370, 594)], stroke=C_SIG, sw=2.2)
    s.cap_pol_v(1370, 604, w=28, gap=10, label="C6 (降噪核心)", val="47μF / 35V", val2="低漏电音频电容", lpos="left", stroke="#15803D")
    s.line(1370, 614, 1370, Y_GND, stroke=C_CGND, sw=2.2)
    s.dot(1370, Y_GND, fill=C_CGND)

    # ==================== STAGE 4: 输出退耦 + 共模磁环 + 输出端子 (1698..2058) ====================
    # C7 (470uF/35V, x=1726, label right -> 1746..1808, clear of x=1822!)
    s.dot(1726, Y_TOP, fill=C_OUT)
    s.line(1726, Y_TOP, 1726, 370, stroke=C_OUT, sw=2.4)
    s.cap_pol_v(1726, 380, w=28, gap=10, label="C7", val="470μF/35V", val2="松下FC/音频", lpos="right", stroke=C_SIG)
    s.line(1726, 390, 1726, Y_GND, stroke=C_CGND, sw=2.4)
    s.dot(1726, Y_GND, fill=C_CGND)

    # C8 (0.1uF WIMA, x=1792, placed lower at y=690, label right -> 1810..1890, zero overlap!)
    s.dot(1792, Y_TOP, fill=C_OUT)
    s.line(1792, Y_TOP, 1792, 684, stroke=C_OUT, sw=2.0)
    s.cap_np_v(1792, 690, w=22, gap=8, label="C8", val="0.1μF WIMA", lpos="right", stroke=C_SIG)
    s.line(1792, 696, 1792, Y_GND, stroke=C_CGND, sw=2.0)
    s.dot(1792, Y_GND, fill=C_CGND)

    # 共模磁环 L1：把 +24V 和 GND 引到中间输出高度 Y_OP=460, Y_ON=596 (136px 高度极清晰!)
    Y_OP, Y_ON = 460, 596
    s.polyline([(1822, Y_TOP), (1822, Y_OP), (1850, Y_OP)], stroke=C_OUT, sw=3.0)
    s.polyline([(1822, Y_GND), (1822, Y_ON), (1850, Y_ON)], stroke=C_CGND, sw=3.0)
    lx1, lx2 = s.cm_choke(1878, Y_OP, Y_ON, stroke_top=C_OUT, stroke_bot=C_CGND)
    s.line(lx2, Y_OP, 2002, Y_OP, stroke=C_OUT, sw=3.2)
    s.line(lx2, Y_ON, 2002, Y_ON, stroke=C_CGND, sw=3.2)

    # 末级滤波 C9 (0.1uF, x=1934) & C10 (100uF/35V, x=1972) — 标签分置上下外侧，绝不碰磁环或端子!
    s.dot(1934, Y_OP, fill=C_OUT)
    s.dot(1934, Y_ON, fill=C_CGND)
    s.line(1934, Y_OP, 1934, 522, stroke=C_OUT, sw=2.0)
    s.cap_np_v(1934, 528, w=20, gap=7, label="", val="", stroke=C_SIG)
    s.line(1934, 534, 1934, Y_ON, stroke=C_CGND, sw=2.0)
    s.text(1934, Y_OP - 26, "C9", size=11.5, weight="700", anchor="middle", fill="#0F172A")
    s.text(1934, Y_OP - 12, "0.1μF", size=10.5, weight="500", anchor="middle", fill="#475569")

    s.dot(1972, Y_OP, fill=C_OUT)
    s.dot(1972, Y_ON, fill=C_CGND)
    s.line(1972, Y_OP, 1972, 520, stroke=C_OUT, sw=2.2)
    s.cap_pol_v(1972, 528, w=22, gap=8, label="", val="", stroke=C_SIG)
    s.line(1972, 536, 1972, Y_ON, stroke=C_CGND, sw=2.2)
    s.text(1966, Y_ON + 22, "C10: 100μF/35V", size=11, weight="700", anchor="middle", fill="#0F172A")

    # 输出端子 (+24V OUT / GND OUT)
    s.terminal(2008, Y_OP, r=6.5, stroke=C_OUT, fill="#DCFCE7")
    s.terminal(2008, Y_ON, r=6.5, stroke=C_CGND, fill="#E0F2FE")
    s.text(2044, Y_OP - 24, "+24.00V", size=14, weight="800", anchor="end", fill="#15803D")
    s.text(2044, Y_OP - 10, "DC OUT", size=11, weight="700", anchor="end", fill="#16A34A")
    s.text(2044, Y_ON + 46, "GND OUT", size=13, weight="800", anchor="end", fill="#0284C7")
    s.text(2044, Y_ON + 62, "(2A~5A)", size=11, weight="600", anchor="end", fill="#475569")

    # 底部安全与封装提示栏
    s.rect(22, 924, W - 44, 106, rx=10, fill="#F8FAFC", stroke="#CBD5E1", sw=1.5)
    s.text(42, 950, "⚠ 组装必读与引脚定义（面对器件正面丝印、管脚朝下，从左到右）：", size=13.5, weight="800", fill="#B91C1C")
    s.text(42, 974, "1. Q1 (BD139, TO-126): 1=E, 2=C(连背板), 3=B    |    Q2 (2SA1943, TO-3P): 1=B, 2=C(连背板), 3=E    |    U1 (LT1083CP-ADJ, TO-3P): 1=ADJ, 2=OUT(连背板), 3=IN", size=12.5, weight="600", fill="#1E293B")
    s.text(42, 996, "2. 绝缘强制要求：Q1、Q2、U1 的金属背板电位各不相同，共用大散热片时必须各自垫云母片/导热硅胶垫 + 绝缘螺丝粒，上电前用万用表确认与散热片完全绝缘！", size=12.5, weight="600", fill="#1E293B")
    s.text(42, 1018, "3. 接地铁律：D1~D4 负极至 C1a~d 负极用粗短线形成脏地闭环；后级所有地线必须单独汇聚至 C1d 负极的 ★ STAR GND 单点，严禁借道整流充电路径！", size=12.5, weight="600", fill="#0369A1")

    return s.render()


# ==============================================================================
# 图 2：星形单点接地与错误布线对比图 (1440 x 620 -> 2880 x 1240 Retina PNG)
# ==============================================================================
def build_star_ground_svg():
    W, H = 1440, 620
    s = SchematicSVG(W, H)

    s.rect(18, 14, W - 36, 62, rx=10, fill="#0F172A", stroke="#0F172A")
    s.text(40, 44, "决定“零交流哼声”的生死线：星形单点接地（正确）vs 串联共地（错误）", size=20, weight="700", fill="#FFFFFF")
    s.text(40, 65, "为什么很多电源原理图完美，装出来却依然有 100Hz 嗡嗡声？核心在于是否把 ~20A 充电尖峰电流锁死在“脏地环路”内。", size=12.5, fill="#CBD5E1")

    # 左侧：错误接法
    s.rect(20, 92, 686, 506, rx=10, fill="#FEF2F2", stroke="#EF4444", sw=2.0)
    s.rect(36, 108, 286, 28, rx=6, fill="#DC2626", stroke="none")
    s.text(48, 127, "✗ 常见错误：一字串联共地（必有嗡声！）", size=13.5, weight="700", fill="#FFFFFF")

    # 错误图块
    boxes_bad = [
        (46, 175, 118, 72, "整流桥\nD1~D4", "#FEE2E2", "#B91C1C"),
        (210, 175, 126, 72, "主滤波电容\nC1 (18800μF)", "#FEF3C7", "#B45309"),
        (382, 175, 128, 72, "电容倍增+稳压\nDZ1/C3/C4/R7/C6", "#DCFCE7", "#15803D"),
        (556, 175, 126, 72, "音频设备\n负载 (+24V)", "#E0F2FE", "#0369A1"),
    ]
    for x, y, w, h, txt, bg, bd in boxes_bad:
        s.rect(x, y, w, h, rx=8, fill=bg, stroke=bd, sw=2.0)
        lines = txt.split("\n")
        s.text(x + w/2, y + 30, lines[0], size=13, weight="800", anchor="middle", fill="#0F172A")
        s.text(x + w/2, y + 50, lines[1], size=11.5, weight="600", anchor="middle", fill="#334155")
    # 正极串联
    s.line(164, 198, 210, 198, stroke="#DC2626", sw=2.6)
    s.line(336, 198, 382, 198, stroke="#EA580C", sw=2.6)
    s.line(510, 198, 556, 198, stroke="#16A34A", sw=2.6)

    # 底部一根串联地线，含铜箔等效电阻
    yg = 340
    s.line(105, 247, 105, yg, stroke="#DC2626", sw=3.0)
    s.line(273, 247, 273, yg, stroke="#DC2626", sw=3.0)
    s.line(446, 247, 446, yg, stroke="#475569", sw=2.6)
    s.line(619, 247, 619, yg, stroke="#475569", sw=2.6)
    s.line(105, yg, 619, yg, stroke="#DC2626", sw=3.4)

    # 把整流桥地错误接在中间，或者稳压参考地接在了整流桥与电容之间
    s.rect(144, yg - 9, 84, 18, rx=3, fill="#FFFFFF", stroke="#DC2626", sw=2.0)
    s.text(186, yg - 16, "铜箔寄生电阻 R_g ≈ 5mΩ", size=11.5, weight="700", anchor="middle", fill="#B91C1C")
    s.text(186, yg + 24, "◀══ 20A 100Hz 充电尖峰脉冲 ══▶", size=12, weight="800", anchor="middle", fill="#DC2626")

    # 标注错误点：如果从桥负极拉地线给稳压器
    s.polyline([(105, yg), (105, 426), (446, 426), (446, 354)], stroke="#DC2626", sw=2.2, dash="5,4")
    s.text(358, 412, "若稳压参考地/输出地接在整流桥侧，直接串入 ΔV = 20A × 5mΩ = 100mV 尖峰！", size=11.5, weight="700", anchor="middle", fill="#B91C1C")

    # 说明框
    s.rect(46, 454, 636, 122, rx=8, fill="#FFFFFF", stroke="#FCA5A5", sw=1.5)
    s.text(64, 480, "为什么会失败？", size=13.5, weight="800", fill="#B91C1C")
    s.text(64, 504, "• 5A 输出时，整流桥向主电容充电的脉冲电流高达 ~20A 峰值（100Hz 窄脉冲）。", size=12, fill="#334155")
    s.text(64, 526, "• 哪怕只有几毫欧的走线/焊锡电阻，在 20A 下也会产生 50~100mV 的 100Hz 尖峰压降。", size=12, fill="#334155")
    s.text(64, 548, "• 稳压器以自己的参考地为基准，参考地抖 50mV，+24V 输出就原封不动跟着抖 50mV！", size=12, weight="700", fill="#991B1B")

    # 右侧：正确接法（星形单点接地）
    s.rect(734, 92, 686, 506, rx=10, fill="#F0FDF4", stroke="#22C55E", sw=2.0)
    s.rect(750, 108, 324, 28, rx=6, fill="#16A34A", stroke="none")
    s.text(762, 127, "✓ 正确做法：脏地闭环 + ★ 星形单点接地", size=13.5, weight="700", fill="#FFFFFF")

    boxes_ok = [
        (760, 175, 118, 72, "整流桥\nD1~D4", "#FEE2E2", "#B91C1C"),
        (924, 175, 126, 72, "主滤波电容\nC1a~C1d", "#FEF3C7", "#B45309"),
        (1096, 175, 128, 72, "电容倍增+稳压\nDZ1/C3/C4/R7/C6", "#DCFCE7", "#15803D"),
        (1270, 175, 126, 72, "音频设备\n负载 (+24V)", "#E0F2FE", "#0369A1"),
    ]
    for x, y, w, h, txt, bg, bd in boxes_ok:
        s.rect(x, y, w, h, rx=8, fill=bg, stroke=bd, sw=2.0)
        lines = txt.split("\n")
        s.text(x + w/2, y + 30, lines[0], size=13, weight="800", anchor="middle", fill="#0F172A")
        s.text(x + w/2, y + 50, lines[1], size=11.5, weight="600", anchor="middle", fill="#334155")
    s.line(878, 198, 924, 198, stroke="#DC2626", sw=2.6)
    s.line(1050, 198, 1096, 198, stroke="#EA580C", sw=2.6)
    s.line(1224, 198, 1270, 198, stroke="#16A34A", sw=2.6)

    # 脏地独立闭环：整流桥负极 -> C1 负极 (粗灰线)
    s.polyline([(819, 247), (819, 340), (987, 340), (987, 247)], stroke="#475569", sw=4.6)
    s.text(903, 326, "粗短线闭环 (≥1.5mm²)", size=11.5, weight="800", anchor="middle", fill="#334155")
    s.text(903, 362, "20A 充电脉冲锁死在此环内", size=11.5, weight="700", anchor="middle", fill="#DC2626")

    # 星形地节点在 C1d 负极正下方 (987, 340)
    sx, sy = 987, 340
    s.add(f'<circle cx="{sx}" cy="{sy}" r="11" fill="#FEF08A" stroke="#0284C7" stroke-width="2.8"/>')
    s.dot(sx, sy, r=4.8, fill="#0284C7")
    s.text(sx - 18, sy + 42, "★ STAR GND", size=12.5, weight="800", anchor="end", fill="#0369A1")
    s.text(sx - 18, sy + 58, "(C1d 负极焊盘)", size=11, weight="600", anchor="end", fill="#0284C7")

    # 独立星形辐射净地线到稳压参考地与输出地
    s.polyline([(sx + 10, sy), (1160, sy), (1160, 247)], stroke="#0284C7", sw=2.8)
    s.polyline([(sx, sy + 11), (sx, 408), (1333, 408), (1333, 247)], stroke="#0284C7", sw=2.8)
    s.text(1160, 328, "独立净地 ① (仅毫安级参考电流)", size=11, weight="700", anchor="middle", fill="#0284C7")
    s.text(1188, 428, "独立净地 ② (平滑纯直流返回路径，零100Hz脉冲)", size=11, weight="700", anchor="middle", fill="#0369A1")

    s.rect(760, 454, 636, 122, rx=8, fill="#FFFFFF", stroke="#86EFAC", sw=1.5)
    s.text(778, 480, "星形接地为什么能做到死寂静音？", size=13.5, weight="800", fill="#15803D")
    s.text(778, 504, "• 20A 脉冲电流只在“整流桥负极 ↔ C1a~d 负极”这段粗短线中循环，彻底隔离在净地之外。", size=12, fill="#334155")
    s.text(778, 526, "• 稳压器参考地（DZ1/C3/C4/R7/C6）走独立细线直连 ★ STAR GND，路径上电流仅 ~10mA，零干扰。", size=12, fill="#334155")
    s.text(778, 548, "• 输出地线同样从 ★ STAR GND 单独拉出，保证音频负载两端的地电位绝对干净、无哼声！", size=12, weight="700", fill="#166534")

    return s.render()


# ==============================================================================
# 图 3：四级纹波衰减曲线 + 各工况热分摊图表 (1440 x 560 -> 2880 x 1120 Retina PNG)
# ==============================================================================
def build_performance_chart_svg():
    W, H = 1440, 560
    s = SchematicSVG(W, H)

    s.rect(18, 14, W - 36, 60, rx=10, fill="#0F172A", stroke="#0F172A")
    s.text(40, 42, "四级 100Hz 纹波逐级抑制瀑布图 & 功率管热分摊特性（基于时域仿真数据）", size=19, weight="700", fill="#FFFFFF")
    s.text(40, 62, "25V AC (空载 25.8V, 内阻 0.30Ω) → 24.00V DC  |  数据来源：verify_psu.py 精确数值仿真", size=12, fill="#CBD5E1")

    # ---- 左半图：100Hz 纹波逐级瀑布（对数刻度 10^1 uV 到 10^7 uV） ----
    s.rect(20, 90, 690, 450, rx=10, fill="#F8FAFC", stroke="#CBD5E1", sw=1.5)
    s.text(44, 120, "① 5A 满载 100Hz 纹波逐级抑制效果（对数纵轴）", size=15, weight="800", fill="#0F172A")

    gx, gy, gw, gh = 92, 152, 586, 290
    # Y axis: log10(uV) from 0 (1uV) to 7 (10V) -> actually show 1 (10uV) to 7 (10V)
    y_labels = [
        (7, "10 V"),
        (6, "1 V"),
        (5, "100 mV"),
        (4, "10 mV"),
        (3, "1 mV"),
        (2, "100 μV"),
        (1, "10 μV"),
    ]
    for exp, lbl in y_labels:
        yy = gy + gh * (7 - exp) / 6.0
        s.line(gx, yy, gx + gw, yy, stroke="#E2E8F0", sw=1.2, dash="4,4" if exp != 1 else None)
        s.text(gx - 10, yy + 4, lbl, size=11.5, weight="600", anchor="end", fill="#475569")
    s.line(gx, gy, gx, gy + gh, stroke="#64748B", sw=1.8)
    s.line(gx, gy + gh, gx + gw, gy + gh, stroke="#64748B", sw=1.8)

    # 4 bars (in uVpp / uVrms)
    # 1. Raw AC rectified peak-to-peak without bulk cap ~ 34V -> show Stage 1 bulk cap = 1.73 Vpp (1,730,000 uV)
    # 2. Ordinary single LM338 (55dB PSRR) = 3,080 uV (~3.1 mVpp)
    # 3. After Stage 2 Sziklai Cap Multiplier (-92.2dB) = 42.4 uVpp
    # 4. Final Output (10Hz-100kHz total noise floor, 100Hz hum < 0.01uV, total wideband ~50 uVrms)
    bars = [
        ("主电容 C1\n(18,800μF)", 1.73e6, "1.73 Vpp", "原始100Hz锯齿", "#EF4444"),
        ("普通单级稳压\n(如 7824/LM338)", 3100.0, "~3.1 mVpp", "音频有轻微哼声", "#F59E0B"),
        ("经过西克莱倍增\n(本设计第2级后)", 42.4, "42 μVpp", "已衰减 92.2 dB!", "#0EA5E9"),
        ("最终 +24V 输出\n(LT1083+C_adj)", 50.0, "~50 μVrms", "工频归零·纯本底噪", "#16A34A"),
    ]
    bw = 86
    gap = (gw - 4 * bw) / 5.0
    for i, (name, uv, vtxt, sub, col) in enumerate(bars):
        bx = gx + gap + i * (bw + gap)
        exp = math.log10(max(uv, 10.0))
        by = gy + gh * (7 - exp) / 6.0
        bh = (gy + gh) - by
        s.rect(bx, by, bw, bh, rx=6, fill=col, stroke="none")
        s.text(bx + bw/2, by - 22, vtxt, size=13, weight="800", anchor="middle", fill=col)
        s.text(bx + bw/2, by - 7, sub, size=10.5, weight="600", anchor="middle", fill="#475569")
        lines = name.split("\n")
        s.text(bx + bw/2, gy + gh + 20, lines[0], size=11.5, weight="700", anchor="middle", fill="#0F172A")
        s.text(bx + bw/2, gy + gh + 36, lines[1], size=10.5, weight="500", anchor="middle", fill="#475569")

    # Note at bottom left
    s.text(44, 522, "注：经第 3 级 LT1083 (+75dB) 后，100Hz 纹波理论值降至 < 0.01μV；最终 ~50μVrms 为芯片内部基准宽带白噪声（无工频哼声）。", size=11, weight="600", fill="#0369A1")

    # ---- 右半图：不同负载电流下的发热分摊 (Q2 vs U1) ----
    s.rect(730, 90, 690, 450, rx=10, fill="#F8FAFC", stroke="#CBD5E1", sw=1.5)
    s.text(754, 120, "② 功率管热量分摊（Q2 吃掉市电波动，U1 恒定凉爽）", size=15, weight="800", fill="#0F172A")

    rx, ry, rw, rh = 804, 152, 586, 290
    max_w = 50.0
    for wv in [0, 10, 20, 30, 40, 50]:
        yy = ry + rh * (1.0 - wv / max_w)
        s.line(rx, yy, rx + rw, yy, stroke="#E2E8F0", sw=1.2, dash="4,4" if wv > 0 else None)
        s.text(rx - 10, yy + 4, f"{wv} W", size=11.5, weight="600", anchor="end", fill="#475569")
    s.line(rx, ry, rx, ry + rh, stroke="#64748B", sw=1.8)
    s.line(rx, ry + rh, rx + rw, ry + rh, stroke="#64748B", sw=1.8)

    # Legend
    s.rect(1090, 134, 14, 14, rx=3, fill="#F97316", stroke="none")
    s.text(1110, 146, "Q2 (2SA1943, 150W大管)", size=11.5, weight="700", fill="#334155")
    s.rect(1262, 134, 14, 14, rx=3, fill="#16A34A", stroke="none")
    s.text(1282, 146, "U1 (LT1083CP)", size=11.5, weight="700", fill="#334155")

    # Stacked bars: (label, P_U1, P_Q2)
    thermal_cases = [
        ("1.0 A\n正常市电", 2.3, 7.0),
        ("2.0 A\n正常市电", 4.5, 11.6),
        ("3.0 A\n正常市电", 6.6, 14.5),
        ("5.0 A\n正常市电", 10.6, 15.7),
        ("5.0 A\n市电 +10%", 10.6, 33.0),
    ]
    tbw = 68
    tgap = (rw - 5 * tbw) / 6.0
    for i, (lbl, pu1, pq2) in enumerate(thermal_cases):
        tx = rx + tgap + i * (tbw + tgap)
        hu1 = rh * (pu1 / max_w)
        hq2 = rh * (pq2 / max_w)
        y_u1 = ry + rh - hu1
        y_q2 = y_u1 - hq2
        # U1 bottom bar
        s.rect(tx, y_u1, tbw, hu1, rx=3, fill="#16A34A", stroke="none")
        # Q2 top bar
        s.rect(tx, y_q2, tbw, hq2, rx=4, fill="#F97316", stroke="none")
        if hu1 >= 18:
            s.text(tx + tbw/2, y_u1 + hu1/2 + 4, f"{pu1:.1f}W", size=11, weight="700", anchor="middle", fill="#FFFFFF")
        if hq2 >= 18:
            s.text(tx + tbw/2, y_q2 + hq2/2 + 4, f"{pq2:.1f}W", size=11, weight="700", anchor="middle", fill="#FFFFFF")
        s.text(tx + tbw/2, y_q2 - 8, f"总 {pu1+pq2:.1f}W", size=12, weight="800", anchor="middle", fill="#0F172A")
        lines = lbl.split("\n")
        s.text(tx + tbw/2, ry + rh + 20, lines[0], size=12, weight="800", anchor="middle", fill="#0F172A")
        s.text(tx + tbw/2, ry + rh + 36, lines[1], size=10.5, weight="600", anchor="middle", fill="#DC2626" if "+10%" in lines[1] else "#475569")

    s.text(754, 522, "亮点：即便市电升高 +10% 且 5A 满载，U1 始终锁定在 10.6W 恒定散热，全部压差波动由 150W 封装的 Q2 吸收，输出极稳！", size=11, weight="600", fill="#15803D")

    return s.render()


def main():
    jobs = [
        ("schematic_24v_5a_psu", build_schematic_v2(), 2080, 1050),
        ("star_ground_layout", build_star_ground_svg(), 1440, 620),
        ("ripple_and_thermal", build_performance_chart_svg(), 1440, 560),
    ]
    for name, svg_content, w, h in jobs:
        svg_path = os.path.join(OUT_DIR, f"{name}.svg")
        png_path = os.path.join(OUT_DIR, f"{name}.png")
        with open(svg_path, "w", encoding="utf-8") as f:
            f.write(svg_content)
        render_svg_to_png(svg_path, png_path, w, h, scale=2)
        size_kb = os.path.getsize(png_path) / 1024.0
        print(f"[OK] {name}.svg + {name}.png ({w*2}x{h*2}px, {size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
