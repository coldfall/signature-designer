# 签名练习画板服务 - 部署说明

## 环境要求

| 组件 | 版本要求 | 验证命令 |
| :--- | :--- | :--- |
| Node.js | v24.11.1 | `node -v` |
| Nginx | 1.26.1 | `nginx -v` |
| pm2 | 最新版 | `pm2 -v` |

## 服务器信息

| 项目 | 值 |
| :--- | :--- |
| 部署目录 | `/www/wwwroot/signcreator.wedigitals.cn` |
| 域名 | `signcreator.wedigitals.cn` |
| 访问地址 | `https://signcreator.wedigitals.cn` |
| 面板 | 宝塔面板（BT Panel） |
| SSL | 已配置（宝塔面板自动管理） |

## 1. 上传文件

将 `server/` 目录下的以下文件上传到服务器 `/www/wwwroot/signcreator.wedigitals.cn/`：

```
需要上传的文件：
├── package.json
├── tsconfig.json
├── ecosystem.config.js
├── src/
│   └── index.ts
└── templates/
    └── signpad-template.html

不需要上传：
├── nginx/           # Nginx 配置仅作参考，通过宝塔面板操作
└── DEPLOY.md        # 本文件
```

上传后服务器目录结构：

```
/www/wwwroot/signcreator.wedigitals.cn/
├── package.json
├── tsconfig.json
├── ecosystem.config.js
├── src/
│   └── index.ts
├── templates/
│   └── signpad-template.html
├── signpad/              # 运行后自动创建，存放生成的 HTML 文件
└── logs/                 # 运行后自动创建，存放日志
```

可通过宝塔面板的文件管理器上传，或使用 scp：

```bash
scp -r server/package.json server/tsconfig.json server/ecosystem.config.js \
    user@your-server:/www/wwwroot/signcreator.wedigitals.cn/
scp -r server/src server/templates \
    user@your-server:/www/wwwroot/signcreator.wedigitals.cn/
```

## 2. 安装依赖

```bash
cd /www/wwwroot/signcreator.wedigitals.cn
npm install
```

也可通过宝塔面板 → 终端执行。

## 3. 确认模板文件

确保 `templates/signpad-template.html` 已到位：

```bash
ls -la /www/wwwroot/signcreator.wedigitals.cn/templates/signpad-template.html
```

## 4. 编译 TypeScript

```bash
cd /www/wwwroot/signcreator.wedigitals.cn
npx tsc
```

编译产物输出到 `dist/index.js`。

## 5. 配置环境变量

`ecosystem.config.js` 已预配置好，关键参数如下：

| 变量 | 值 | 说明 |
| :--- | :--- | :--- |
| `PORT` | 3000 | Express 服务监听端口（仅本地） |
| `SIGNPAD_DIR` | `/www/wwwroot/signcreator.wedigitals.cn/signpad` | 生成的 HTML 存放目录 |
| `TEMPLATE_PATH` | `/www/wwwroot/signcreator.wedigitals.cn/templates/signpad-template.html` | 模板文件路径 |
| `BASE_URL` | `https://signcreator.wedigitals.cn` | 生成地址的基础 URL |

如需修改，编辑 `ecosystem.config.js` 中的 `env` 部分。

## 6. 启动服务

### 使用 pm2（推荐）

```bash
# 安装 pm2（如未安装）
npm install -g pm2

# 创建必要目录
mkdir -p /www/wwwroot/signcreator.wedigitals.cn/logs
mkdir -p /www/wwwroot/signcreator.wedigitals.cn/signpad

# 启动服务
cd /www/wwwroot/signcreator.wedigitals.cn
pm2 start ecosystem.config.js

# 查看状态
pm2 status

# 查看日志
pm2 logs signpad-server
```

> 宝塔面板也可以通过 **软件商店 → PM2管理器** 进行可视化管理。

### 开发模式（直接运行）

```bash
cd /www/wwwroot/signcreator.wedigitals.cn
npx tsx src/index.ts
```

### 直接运行编译后代码

```bash
cd /www/wwwroot/signcreator.wedigitals.cn
node dist/index.js
```

## 7. 配置 Nginx（宝塔面板操作）

> ⚠️ **不要直接修改 `/etc/nginx/` 下的配置文件**，宝塔面板会覆盖你的修改。
> 所有 Nginx 配置通过宝塔面板界面操作。

### 操作步骤

1. 登录宝塔面板
2. 进入 **网站** → 找到 `signcreator.wedigitals.cn` → 点击 **设置**
3. 点击左侧 **配置文件**
4. 在配置文件中找到 `#PHP-INFO-END` 这一行，在其**之后**、`#REWRITE-START` **之前**，添加以下两个 location 块：

```nginx
    # ---------- 签名练习画板静态文件 ----------
    location /signpad/ {
        alias /www/wwwroot/signcreator.wedigitals.cn/signpad/;
        index index.html;

        location ~ \.html$ {
            add_header Content-Type "text/html; charset=utf-8";
            add_header Cache-Control "public, max-age=86400";
            gzip on;
            gzip_min_length 500;
        }

        location ~ \.(?!html$) {
            deny all;
        }
    }

    # ---------- API 反向代理 ----------
    location /api/ {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 10s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
```

5. 点击 **保存**，宝塔面板会自动重载 Nginx

### 添加位置示意

```
    ...
    #PHP-INFO-START  PHP引用配置，可以注释或修改
    include enable-php-00.conf;
    #PHP-INFO-END

    # ====== 在这里添加上面的两个 location 块 ======

    #REWRITE-START URL重写规则引用,修改后将导致面板设置的伪静态规则失效
    include /www/server/panel/vhost/rewrite/signcreator.wedigitals.cn.conf;
    #REWRITE-END
    ...
```

### 验证 Nginx 配置

```bash
sudo nginx -t
# 应输出: syntax is ok / test is successful

# 如果宝塔面板未自动重载，手动执行：
sudo nginx -s reload
```

## 8. SSL 证书

SSL 证书已通过宝塔面板配置完成，证书路径：

- 证书文件：`/www/server/panel/vhost/cert/signcreator.wedigitals.cn/fullchain.pem`
- 私钥文件：`/www/server/panel/vhost/cert/signcreator.wedigitals.cn/privkey.pem`

HTTP 到 HTTPS 的自动跳转也已配置好，**无需额外操作**。

证书续期也由宝塔面板自动处理。

## 9. 设置开机自启

```bash
# pm2 开机自启
pm2 startup
pm2 save

# 验证
systemctl status pm2-root  # 或对应的 systemd 服务名
```

## 10. 防火墙设置

宝塔面板通常已自动配置防火墙。如需手动确认：

```bash
# 检查端口是否开放
sudo ufw status
# 或通过宝塔面板 → 安全 → 查看 80/443 端口是否放行
```

Node.js 3000 端口**不需要对外开放**，Nginx 反向代理会处理外部请求。

## 验证部署

```bash
# 1. 健康检查
curl http://localhost:3000/api/health
# 预期返回: {"status":"ok","uptime":123.456,"signpadCount":0}

# 2. 通过 Nginx 检查（确认反向代理正常）
curl https://signcreator.wedigitals.cn/api/health
# 预期返回同上

# 3. 测试生成（使用示例数据）
curl -X POST https://signcreator.wedigitals.cn/api/generate \
  -H "Content-Type: application/json" \
  -d '{
    "strokes": {
      "version": "1.0",
      "name": "测试",
      "style": "飘逸",
      "brush": "钢笔",
      "strokes": [
        {
          "id": 0,
          "character": "测",
          "points": [{"x": 0.1, "y": 0.2, "t": 0}, {"x": 0.5, "y": 0.2, "t": 100}]
        }
      ]
    }
  }'
# 预期返回: {"status":"success","url":"https://signcreator.wedigitals.cn/signpad/xxxxx.html","filename":"xxxxx.html"}

# 4. 通过浏览器访问返回的 URL，确认页面正常
```

## 常见问题

### Q: npm install 失败
确保 Node.js 版本正确：`node -v` 应输出 v24.11.1。如版本不对：
- 宝塔面板方式：**软件商店 → Node.js版本管理器** 切换版本
- 命令行方式：`nvm install 24.11.1 && nvm use 24.11.1`

### Q: pm2 启动失败
检查日志：`pm2 logs signpad-server --err`。常见原因：
- `dist/index.js` 不存在：先运行 `npx tsc` 编译
- 端口 3000 被占用：修改 `ecosystem.config.js` 中的 PORT

### Q: Nginx 502 Bad Gateway
- 确认 Node 服务正在运行：`pm2 status`
- 确认端口匹配：Nginx 配置中的 `proxy_pass` 端口与 Node 监听端口一致
- 宝塔面板 → 网站 → 查看站点日志

### Q: 生成页面无法访问 (404)
- 确认 `signpad/` 目录存在且有写入权限：`ls -la /www/wwwroot/signcreator.wedigitals.cn/signpad/`
- 确认 Nginx 配置中 `alias` 路径正确，末尾必须有 `/`
- 检查 Nginx 错误日志：`tail -f /www/wwwlogs/signcreator.wedigitals.cn.error.log`

### Q: 宝塔面板覆盖了 Nginx 配置
- 所有修改必须通过宝塔面板界面操作，不要直接编辑 `/etc/nginx/` 下的文件
- 宝塔面板会在操作时自动重载 Nginx

### Q: 生成的页面笔迹不显示
- 检查点阵数据格式是否符合 `stroke_format.md` 规范
- 确认模板中 `__STROKE_DATA__` 被正确替换：查看生成的 HTML 源码

### Q: 更新模板文件
替换 `templates/signpad-template.html` 后无需重启，下次生成请求会自动使用新模板。

---

## 新增：位图转矢量图 API（`/api/trace`）

### 功能说明

接收黑白签名位图（PNG/JPG），调用 `potrace` 转换为高质量 SVG 矢量图。

- **接口路径**：`POST /api/trace`
- **请求格式**：`multipart/form-data`（字段名 `image`，图片文件）或 JSON（`{"image": "base64..."}`）
- **返回**：`{ status: "success", svg: "<svg>...</svg>" }`

### 服务器环境准备

`potrace` 是系统级工具，**必须在服务器上手动安装**：

```bash
# CentOS / RHEL / Tencent Cloud (yum)
yum install -y potrace

# Ubuntu / Debian (apt)
apt install -y potrace

# 验证安装
potrace --version
# 预期输出: potrace version 1.16 或类似版本号
```

### 安装 Node.js 依赖

```bash
cd /www/wwwroot/signcreator.wedigitals.cn
npm install   # 会自动安装 multer, sharp 等新依赖
npx tsc       # 重新编译 TypeScript
pm2 restart signpad-server
```

### 调用示例

**方式一：form-data 上传文件**

```bash
curl -X POST https://signcreator.wedigitals.cn/api/trace \
  -F "image=@/path/to/signature.png" \
  -F "viewBox=0 0 900 350" \
  -F "save=true"
```

**方式二：JSON base64**

```bash
curl -X POST https://signcreator.wedigitals.cn/api/trace \
  -H "Content-Type: application/json" \
  -d '{
    "image": "iVBORw0KGgoAAAANSUhEUgAA...（base64 数据）",
    "viewBox": "0 0 900 350",
    "save": true
  }'
```

### 返回示例

```json
{
  "status": "success",
  "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 900 350\">...",
  "svg_base64": "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy4...",
  "saved_path": "/www/wwwroot/signcreator.wedigitals.cn/signpad/trace_xxx.svg",
  "saved_url": "https://signcreator.wedigitals.cn/signpad/trace_xxx.svg"
}
```

### 故障排查

| 问题 | 原因 | 解决方案 |
|------|------|----------|
| `potrace 执行失败` | 未安装 potrace | `yum install potrace` 或 `apt install potrace` |
| `potrace: command not found` | PATH 问题 | 用绝对路径调用，或检查 `which potrace` |
| 生成的 SVG 为空 | 输入图片不是纯黑白 | 用 PS/在线工具先转为纯黑白二值图 |
| SVG 路径不连贯 | 图片分辨率太低 | 建议输入分辨率 ≥ 800px 宽度 |

### potrace 参数说明

可在请求 JSON 体中传入以下可选参数调整追踪效果：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `alphamax` | `1.0` | 曲线平滑度（0–1.33，越大越平滑） |
| `turnpolicy` | `black` | 转角处理策略：`black`/`white`/`right`/`left` |
| `opticurve` | `true` | 是否启用曲线优化（建议开启） |
