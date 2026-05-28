#!/usr/bin/env python3
"""
签名骨架提取 → 笔画轨迹 转换脚本
使用 Zhang-Suen 细化算法从二值签名图提取单像素宽骨架线，
然后追踪为 (x, y, t) 笔画轨迹数据。

不需要额外依赖（仅 PIL + numpy）。

用法:
  python3 skeleton_trace.py <input.png> --name "周长兴" --style "娟秀" --brush "钢笔"
"""
import argparse
import json
import sys
import numpy as np
from PIL import Image


# ========== Zhang-Suen 细化算法 ==========

def neighbours(x, y, image):
    """返回像素 (x,y) 的 8 邻域 (P2~P9)，0 或 1"""
    return [image[x-1][y], image[x-1][y+1],
            image[x][y+1], image[x+1][y+1],
            image[x+1][y], image[x+1][y-1],
            image[x][y-1], image[x-1][y-1]]


def transitions(neighbours):
    """计算 0→1 转换次数"""
    n = neighbours + neighbours[:1]
    return sum((n1, n2) == (0, 1) for n1, n2 in zip(n, n[1:]))


def zhang_suen_thin(image):
    """
    Zhang-Suen 骨架提取算法。
    输入: 二值 numpy 数组，1=前景(黑字)，0=背景(白底)
    返回: 细化后的二值数组
    """
    # 边界扩展避免越界
    h, w = image.shape
    img = np.zeros((h + 2, w + 2), dtype=np.uint8)
    img[1:-1, 1:-1] = image

    changing1 = changing2 = [1]
    while changing1 or changing2:
        # Step 1
        changing1 = []
        rows, cols = img.shape
        for i in range(1, rows - 1):
            for j in range(1, cols - 1):
                if img[i][j] != 1:
                    continue
                P = neighbours(i, j, img)
                P_sum = sum(P)
                if not (2 <= P_sum <= 6):
                    continue
                if transitions(P) != 1:
                    continue
                if P[0] * P[2] * P[4] != 0:
                    continue
                if P[2] * P[4] * P[6] != 0:
                    continue
                changing1.append((i, j))
        for i, j in changing1:
            img[i][j] = 0

        # Step 2
        changing2 = []
        for i in range(1, rows - 1):
            for j in range(1, cols - 1):
                if img[i][j] != 1:
                    continue
                P = neighbours(i, j, img)
                P_sum = sum(P)
                if not (2 <= P_sum <= 6):
                    continue
                if transitions(P) != 1:
                    continue
                if P[0] * P[2] * P[6] != 0:
                    continue
                if P[0] * P[4] * P[6] != 0:
                    continue
                changing2.append((i, j))
        for i, j in changing2:
            img[i][j] = 0

    return img[1:-1, 1:-1]


# ========== 骨架追踪 ==========

def trace_skeleton(skel):
    """
    从骨架图中追踪连续笔画，每笔是单一路径（端点→端点）。
    返回: [[(x, y, t), ...]] 笔画片段列表
    """
    h, w = skel.shape
    visited = np.zeros_like(skel, dtype=bool)
    strokes = []

    def count_neighbors(y, x):
        """返回未访问前景邻居数和邻居列表"""
        neighbors = []
        for dy in [-1, 0, 1]:
            for dx in [-1, 0, 1]:
                if dy == 0 and dx == 0:
                    continue
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and skel[ny, nx]:
                    if not visited[ny, nx]:
                        neighbors.append((ny, nx))
        return neighbors

    def get_all_neighbors(y, x):
        """返回所有前景邻居（含已访问）"""
        nb = []
        for dy in [-1, 0, 1]:
            for dx in [-1, 0, 1]:
                if dy == 0 and dx == 0:
                    continue
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and skel[ny, nx]:
                    nb.append((ny, nx))
        return nb

    def count_all_neighbors(y, x):
        return len(get_all_neighbors(y, x))

    def trace_single_path(start_y, start_x):
        """
        从起始点出发，沿骨架线走到端点。
        每次只走唯一方向，遇到分叉停止，创建新片段。
        """
        points = [(start_x, start_y, 0)]
        visited[start_y, start_x] = True
        t = 4
        cy, cx = start_y, start_x

        while True:
            # 找未访问邻居
            nbs = count_neighbors(cy, cx)
            if not nbs:
                break  # 到达端点

            if len(nbs) > 1:
                # 到达分叉点：选择一个方向继续，其余作为新起点
                # 选最接近前进方向的
                if len(points) >= 2:
                    prev_py, prev_px = points[-2][1], points[-2][0]
                    dir_y, dir_x = cy - prev_py, cx - prev_px
                    nbs.sort(key=lambda nb: (nb[0] - cy) * dir_y + (nb[1] - cx) * dir_x,
                             reverse=True)
                ny, nx = nbs[0]
            else:
                ny, nx = nbs[0]

            # 走一步
            visited[ny, nx] = True
            points.append((nx, ny, t))
            t += 4
            cy, cx = ny, nx

        return points, (cy, cx)

    # 持续追踪直到所有骨架像素都访问过
    while True:
        # 找未访问端点（优先）或任意未访问点
        start = None
        for y in range(h):
            for x in range(w):
                if skel[y, x] and not visited[y, x]:
                    if count_all_neighbors(y, x) == 1:  # 端点优先
                        start = (y, x)
                        break
            if start:
                break

        if start is None:
            for y in range(h):
                for x in range(w):
                    if skel[y, x] and not visited[y, x]:
                        start = (y, x)
                        break
                if start:
                    break

        if start is None:
            break

        points, _ = trace_single_path(start[0], start[1])
        if len(points) >= 2:
            strokes.append(points)

    # 按 x 坐标排序（近似书写顺序：左→右）
    strokes.sort(key=lambda pts: sum(p[0] for p in pts) / len(pts))

    return strokes


# ========== 骨架剪枝 ==========

def prune_skeleton(skel, min_branch_length=8):
    """
    移除骨架中的短毛刺（spurs）。
    反复删除端点直到所有分支长度 ≥ min_branch_length。
    """
    h, w = skel.shape
    result = skel.copy()

    def count_neighbors(y, x):
        cnt = 0
        for dy in [-1, 0, 1]:
            for dx in [-1, 0, 1]:
                if dy == 0 and dx == 0:
                    continue
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and result[ny, nx]:
                    cnt += 1
        return cnt

    changed = True
    while changed:
        changed = False
        to_remove = []
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                if result[y, x] and count_neighbors(y, x) == 1:
                    # 追踪这个分支的长度
                    branch = [(y, x)]
                    cy, cx = y, x
                    while True:
                        nbs = []
                        for dy in [-1, 0, 1]:
                            for dx in [-1, 0, 1]:
                                if dy == 0 and dx == 0:
                                    continue
                                ny, nx = cy + dy, cx + dx
                                if 0 <= ny < h and 0 <= nx < w and result[ny, nx] and (ny, nx) not in branch:
                                    nbs.append((ny, nx))
                        if not nbs:
                            break
                        cy, cx = nbs[0]
                        branch.append((cy, cx))
                        if count_neighbors(cy, cx) > 2:
                            break  # 到达分叉点
                    if len(branch) < min_branch_length:
                        for by, bx in branch:
                            to_remove.append((by, bx))
                        changed = True

        # 只删除确定是毛刺的像素
        for by, bx in to_remove:
            result[by, bx] = 0

        if to_remove:
            print(f"  ✂️ 剪掉 {len(to_remove)} 个毛刺像素")

    return result


# ========== 路径平滑 ==========

def douglas_peucker(points, epsilon):
    """Douglas-Peucker 简化：保留关键拐点"""
    if len(points) <= 2:
        return points

    # 找距首尾连线最远的点
    start, end = points[0], points[-1]
    max_dist = 0
    max_idx = 0

    for i in range(1, len(points) - 1):
        dist = point_line_distance(points[i], start, end)
        if dist > max_dist:
            max_dist = dist
            max_idx = i

    if max_dist > epsilon:
        left = douglas_peucker(points[:max_idx + 1], epsilon)
        right = douglas_peucker(points[max_idx:], epsilon)
        return left[:-1] + right
    else:
        return [start, end]


def point_line_distance(point, line_start, line_end):
    """点到线段距离"""
    px, py = point[0], point[1]
    x1, y1 = line_start[0], line_start[1]
    x2, y2 = line_end[0], line_end[1]

    dx = x2 - x1
    dy = y2 - y1
    if dx == 0 and dy == 0:
        return ((px - x1) ** 2 + (py - y1) ** 2) ** 0.5

    t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
    proj_x = x1 + t * dx
    proj_y = y1 + t * dy
    return ((px - proj_x) ** 2 + (py - proj_y) ** 2) ** 0.5


def catmull_rom_smooth(points, num_samples=None):
    """Catmull-Rom 样条平滑插值"""
    if len(points) < 2:
        return points

    n = len(points)
    # 两端各复制一个点做边界处理
    pts = [points[0]] + list(points) + [points[-1]]

    if num_samples is None:
        num_samples = n * 3  # 3x 插值密度

    result = []
    for i in range(n - 1):
        p0 = pts[i]
        p1 = pts[i + 1]
        p2 = pts[i + 2]
        p3 = pts[i + 3] if i + 3 < len(pts) else pts[i + 2]

        seg_samples = max(int(num_samples / (n - 1)), 3)
        for s in range(seg_samples):
            t = s / seg_samples
            t2 = t * t
            t3 = t2 * t

            x = 0.5 * ((2 * p1[0]) +
                       (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) +
                       (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)

            result.append((x, y, 0))

    return result


# ========== Main ==========

def png_to_strokes(png_path: str, name: str, style: str, brush: str) -> dict:
    """从 PNG 图片提取骨架笔画轨迹"""

    # 加载图片，转灰度
    img = Image.open(png_path).convert('L')
    w, h = img.size

    # 如果图片太大，先缩小到 ~2000px 宽以加速骨架提取
    max_dim = max(w, h)
    scale = 1.0
    if max_dim > 2000:
        scale = 2000 / max_dim
        new_w = int(w * scale)
        new_h = int(h * scale)
        img = img.resize((new_w, new_h), Image.LANCZOS)
        w, h = new_w, new_h
        print(f"📐 缩小图片: {new_w}x{new_h} (scale={scale:.2f})")

    # 二值化：阈值128
    img_array = np.array(img)
    binary = (img_array < 128).astype(np.uint8)  # 黑字=1，白底=0

    # 形态学闭运算：连接断笔（膨胀+腐蚀）
    print("🔗 闭运算连接断笔...")
    binary = morphological_close(binary, radius=4)
    closed_pixels = np.sum(binary)
    print(f"📏 闭运算后前景像素: {closed_pixels}")

    # Zhang-Suen 骨架提取
    print(f"🦴 Zhang-Suen 骨架提取中... (图像 {w}x{h})")
    skeleton = zhang_suen_thin(binary)

    # 统计骨架像素
    skel_count = np.sum(skeleton)
    print(f"📏 骨架像素数: {skel_count}")

    if skel_count < 5:
        print("❌ 骨架太少，无法提取")
        return None

    # 剪枝：去掉短毛刺
    print("✂️  骨架剪枝...")
    skeleton = prune_skeleton(skeleton, min_branch_length=20)
    skel_count = np.sum(skeleton)
    print(f"📏 剪枝后骨架像素: {skel_count}")

    # 追踪骨架
    print("🔍 追踪笔画路径...")
    strokes_raw = trace_skeleton(skeleton)
    print(f"✅ 追踪到 {len(strokes_raw)} 个笔画片段")

    # 合并短片段到相邻长片段
    strokes_raw = merge_short_strokes(strokes_raw, threshold=40)
    print(f"🔗 合并后 {len(strokes_raw)} 个笔画")

    # Douglas-Peucker 简化 + Catmull-Rom 平滑
    print("🔧 路径简化 + 平滑...")
    strokes_smoothed = []
    for pts in strokes_raw:
        if len(pts) < 4:
            strokes_smoothed.append(pts)
            continue
        # 提取 (x, y) 坐标
        xy_pts = [(p[0], p[1]) for p in pts]
        # Douglas-Peucker 简化（epsilon=3.5 像素）
        simplified = douglas_peucker(xy_pts, epsilon=3.5)
        if len(simplified) < 2:
            strokes_smoothed.append(pts)
            continue
        # Catmull-Rom 平滑
        smoothed = catmull_rom_smooth(simplified)
        # 加回时间戳
        result = []
        for i, (sx, sy, _) in enumerate(smoothed):
            result.append((round(sx, 1), round(sy, 1), i * 8))
        strokes_smoothed.append(result)
    print(f"✨ 平滑完成: {len(strokes_smoothed)} 个笔画")

    # 归一化坐标
    all_x = [p[0] for s in strokes_smoothed for p in s]
    all_y = [p[1] for s in strokes_smoothed for p in s]
    min_x, max_x = min(all_x), max(all_x)
    min_y, max_y = min(all_y), max(all_y)
    range_x = max_x - min_x or 1
    range_y = max_y - min_y or 1

    result_strokes = []
    for si, pts in enumerate(strokes_smoothed):
        stroke_pts = []
        for pi, (px, py, pt) in enumerate(pts):
            nx = 0.05 + 0.90 * (px - min_x) / range_x
            ny = 0.05 + 0.90 * (py - min_y) / range_y
            stroke_pts.append({"x": round(nx, 4), "y": round(ny, 4), "t": pt})

        result_strokes.append({
            "id": si,
            "character": "",
            "points": stroke_pts
        })

    total_points = sum(len(s["points"]) for s in result_strokes)
    print(f"📊 总点数: {total_points}")

    return {
        "version": "1.0",
        "name": name,
        "style": style,
        "brush": brush,
        "strokes": result_strokes
    }


def morphological_close(binary, radius=3):
    """形态学闭运算：膨胀+腐蚀，连接笔画断点"""
    h, w = binary.shape
    result = binary.copy()

    # 膨胀
    dilated = np.zeros_like(result)
    for y in range(h):
        for x in range(w):
            if result[y, x]:
                y_min = max(0, y - radius)
                y_max = min(h, y + radius + 1)
                x_min = max(0, x - radius)
                x_max = min(w, x + radius + 1)
                dilated[y_min:y_max, x_min:x_max] = 1

    # 腐蚀
    eroded = np.zeros_like(dilated)
    for y in range(h):
        for x in range(w):
            if dilated[y, x]:
                region = dilated[max(0, y-radius):min(h, y+radius+1), max(0, x-radius):min(w, x+radius+1)]
                if np.all(region):
                    eroded[y, x] = 1

    return eroded


def merge_short_strokes(strokes, threshold=30):
    """合并短笔画到最近的长笔画，并连接端点相近的相邻笔画"""
    if len(strokes) <= 1:
        return strokes

    # Round 1: 合并短片段
    long_strokes = [s for s in strokes if len(s) >= threshold]
    short_strokes = [s for s in strokes if len(s) < threshold]

    if not long_strokes:
        return strokes

    result = list(long_strokes)
    for short in short_strokes:
        sx = sum(p[0] for p in short) / len(short)
        sy = sum(p[1] for p in short) / len(short)
        best_dist, best_idx = float('inf'), 0
        for li, long in enumerate(result):
            lx = sum(p[0] for p in long) / len(long)
            ly = sum(p[1] for p in long) / len(long)
            dist = (sx - lx) ** 2 + (sy - ly) ** 2
            if dist < best_dist:
                best_dist = dist
                best_idx = li
        last_t = result[best_idx][-1][2] if result[best_idx] else 0
        offset_short = [(x, y, t + last_t + 200) for x, y, t in short]
        result[best_idx] = result[best_idx] + offset_short

    # Round 2: 连接端点接近的相邻笔画（端点距离 < 30px）
    merged = True
    while merged:
        merged = False
        for i in range(len(result)):
            for j in range(i + 1, len(result)):
                if j >= len(result):
                    break
                # 检查笔画 i 尾部和 j 头部是否接近
                i_end = result[i][-1]
                j_start = result[j][0]
                dist = ((i_end[0] - j_start[0]) ** 2 + (i_end[1] - j_start[1]) ** 2) ** 0.5
                if dist < 60:  # 60px 内的端点连接
                    last_t = i_end[2]
                    offset_j = [(x, y, t + last_t + 300) for x, y, t in result[j]]
                    result[i] = result[i] + offset_j
                    result.pop(j)
                    merged = True
                    break
            if merged:
                break

    return result


def main():
    parser = argparse.ArgumentParser(description='签名骨架提取 → 笔画轨迹')
    parser.add_argument('input', help='输入签名 PNG 文件')
    parser.add_argument('-o', '--output', default=None, help='输出 JSON 路径')
    parser.add_argument('--name', default='未命名', help='签名名称')
    parser.add_argument('--style', default='飘逸', help='签名风格')
    parser.add_argument('--brush', default='钢笔', help='笔触类型')
    args = parser.parse_args()

    result = png_to_strokes(args.input, args.name, args.style, args.brush)
    if not result:
        sys.exit(1)

    output_path = args.output or args.input.replace('.png', '_strokes.json')
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"💾 已保存: {output_path}")


if __name__ == '__main__':
    main()
