# ✍️ Signature Designer — AI 中文签名设计器

AI 驱动的中文手写签名设计 + 在线练习完整工作流工具。输入你的名字，选择风格和笔触，AI 自动生成签名设计稿、书写讲解视频、米字格练习纸和在线互动练习画板。

## 🎯 功能亮点

- **AI 签名生成** — 根据姓名、风格（飘逸/沉稳/可爱/娟秀）和笔触（钢笔/毛笔）智能生成多组签名方案
- **矢量转换** — PNG 位图自动转 SVG 矢量图，支持高清无损缩放
- **书写讲解视频** — 生成签名书写过程的动画视频
- **A4 米字格练习纸** — 自动合成带签名阴影的练习纸，可直接打印
- **在线练习画板** — 三层 Canvas「刮刮卡」交互模式，支持跟画练习
- **完整部署方案** — Node.js + Express 后端服务，Nginx + pm2 生产部署

## 📁 项目结构

```
signature-designer/
├── signature-designer/         # 核心 Skill 定义与脚本
│   ├── SKILL.md                # Skill 工作流定义（6步完整流程）
│   ├── references/             # API 文档 & 格式规范
│   └── scripts/                # Python 工具脚本
│       ├── trace_svg.py        # PNG → SVG 矢量化
│       ├── svg_to_png.py       # SVG → PNG 高清渲染
│       ├── compose_grid.py     # A4 米字格合成
│       ├── skeleton_trace.py   # 骨架提取 & 笔画追踪
│       ├── sample_strokes.py   # 笔画采样封装
│       ├── submit_scratchpad.py # 刮刮卡提交
│       ├── local_render.py     # 本地渲染（含书写视频）
│       ├── render_hq.py        # 高清直连渲染
│       └── sample_signature.py # 简单像素采样
├── server/                     # Node.js 在线服务
│   ├── src/index.ts            # Express 服务入口（3个API端点）
│   ├── templates/              # 练习画板 HTML 模板
│   ├── ecosystem.config.js     # pm2 进程管理
│   ├── nginx/                  # Nginx 参考配置
│   ├── DEPLOY.md               # 部署文档
│   └── package.json            # Node.js 依赖
├── generate_video.py           # 视频生成入口
├── CHANGELOG.md                # 更新日志
└── LICENSE                     # 开源协议
```

## 🚀 快速开始

### 环境要求

- **Python 3.8+** — 图像处理 & 脚本执行
- **Node.js 18+** (仅服务端) — 在线 API 服务
- **potrace** — 系统级矢量化工序（服务端依赖）
- **Playwright Chromium** — SVG 渲染

### Python 依赖安装

```bash
pip install pillow numpy requests opencv-python playwright
playwright install chromium
```

### Node.js 服务启动（可选，仅需在线练习功能）

```bash
cd server
npm install
npm run build
npm start        # 或使用 pm2 start ecosystem.config.js
```

### 系统依赖（服务端）

```bash
# CentOS / RHEL
yum install potrace

# macOS
brew install potrace

# Ubuntu / Debian
apt install potrace
```

## 📖 完整工作流

1. **收集信息** — 输入姓名（1-5个汉字）、风格、笔触
2. **AI 生成预览** — 多模态 AI 生成 2 组签名预览图
3. **矢量化** — 选定方案后，potrace 将 PNG 转为 SVG
4. **内容生成** — 生成高清设计稿、视频、米字格、点阵数据
5. **在线练习** — 骨架提取 + 笔画采样 → 生成交互式练习画板
6. **输出结果** — 设计稿.png + 练习纸.png + 在线练习.html

### 在线练习画板功能

- 🖊️ **演示模式** — 自动播放书写过程
- ✏️ **自由模式** — 自由书写练习
- 👣 **跟画模式** — 跟随轨迹描红
- 💡 **提示/隐藏** — 随时切换参考线

## 🔧 API 端点（服务端）

| 端点 | 方法 | 功能 |
|------|------|------|
| `/api/health` | GET | 健康检查 |
| `/api/generate` | POST | 生成在线练习画板 HTML |
| `/api/trace` | POST | PNG 位图 → SVG 矢量图转换 |
| `/signpad/` | GET | 静态文件服务（托管练习页面） |

## 📦 部署

完整部署方案见 [server/DEPLOY.md](server/DEPLOY.md)，推荐架构：

```
Nginx (HTTPS) → pm2 → Express (:3000) → signpad/ 静态文件
```

- 服务器：腾讯云 CentOS + 宝塔面板
- 进程管理：pm2
- 反向代理：Nginx + SSL

## 🛠️ 技术栈

| 层次 | 技术 | 用途 |
|------|------|------|
| 后端服务 | Node.js + Express (TypeScript) | API 服务 & 模板替换 |
| AI 生成 | 多模态大模型 | 签名 PNG 位图生成 |
| 矢量化 | potrace (C) | PNG → SVG 转换 |
| 图像处理 | Python (Pillow + NumPy + OpenCV) | 后处理、米字格、骨架提取 |
| 浏览器渲染 | Playwright (Chromium) | SVG → PNG 高清渲染 |
| 前端练习 | 原生 HTML/CSS/JS (Canvas) | 三层画板交互 |

## 📄 License

MIT License — 详见 [LICENSE](LICENSE)
