# 在线服务 API 文档

## 服务概述

签名练习画板在线服务，接收点阵坐标数据，基于 HTML 模板生成独立的签名练习页面，并返回在线访问地址。

**基础URL**: `https://signcreator.wedigitals.cn`

## 接口列表

### POST /api/generate

生成签名练习画板 HTML 文件。

#### 请求

- **Content-Type**: `application/json`

##### 请求体

```json
{
  "strokes": {
    "version": "1.0",
    "name": "王磊",
    "style": "飘逸",
    "brush": "钢笔",
    "strokes": [
      {
        "id": 0,
        "character": "王",
        "points": [{"x": 0.12, "y": 0.15, "t": 0}]
      }
    ]
  },
  "name": "王磊",
  "style": "飘逸",
  "brush": "钢笔"
}
```

##### 参数说明

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :--- | :--- |
| `strokes` | Object | Yes | 完整的点阵坐标数据，遵循 stroke_format.md 规范 |
| `name` | String | No | 签名名称，用于页面标题显示，默认从 strokes.name 获取 |
| `style` | String | No | 签名风格，默认从 strokes.style 获取 |
| `brush` | String | No | 笔触类型，默认从 strokes.brush 获取 |

#### 响应

##### 成功响应 (200)

```json
{
  "status": "success",
  "url": "https://signcreator.wedigitals.cn/signpad/1735298400123456.html",
  "filename": "1735298400123456.html"
}
```

| 字段 | 类型 | 说明 |
| :--- | :--- | :--- |
| `status` | String | 状态码，成功为 "success" |
| `url` | String | 在线练习画板的完整访问地址 |
| `filename` | String | 生成的 HTML 文件名 |

##### 错误响应

**400 Bad Request** - 请求参数错误

```json
{
  "status": "error",
  "code": "INVALID_STROKES",
  "message": "strokes 数据格式无效，缺少 strokes 字段"
}
```

**500 Internal Server Error** - 服务器内部错误

```json
{
  "status": "error",
  "code": "TEMPLATE_ERROR",
  "message": "模板文件读取失败"
}
```

#### 错误码

| 错误码 | HTTP 状态码 | 说明 |
| :--- | :--- | :--- |
| `MISSING_STROKES` | 400 | 请求体中缺少 strokes 字段 |
| `INVALID_STROKES` | 400 | strokes 数据格式不符合规范 |
| `TEMPLATE_ERROR` | 500 | HTML 模板文件读取或替换失败 |
| `WRITE_ERROR` | 500 | 生成文件写入 signpad 目录失败 |
| `DIR_ERROR` | 500 | signpad 目录不存在或无写入权限 |

### GET /api/health

健康检查接口。

#### 响应

```json
{
  "status": "ok",
  "uptime": 86400,
  "signpadCount": 42
}
```

## 文件命名规则

生成的 HTML 文件名格式：`<unix_timestamp><6位随机数字>.html`

- unix_timestamp：当前时间的 Unix 时间戳（秒级，10位）
- 6位随机数字：000000-999999

示例：`1735298400473821.html`
- 时间戳：1735298400
- 随机数：473821

## 静态文件托管

生成的练习画板 HTML 文件通过 Nginx 直接提供静态文件服务：

- 访问路径：`https://<domain>/signpad/<filename>.html`
- Nginx 配置：`/signpad/` 路径 alias 到服务器上的 signpad 目录
- 建议启用 gzip 压缩以减小传输体积

## 环境变量

| 变量名 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `PORT` | 3000 | Express 服务监听端口 |
| `SIGNPAD_DIR` | ./signpad | 生成的 HTML 文件保存目录（相对于服务运行目录） |
| `TEMPLATE_PATH` | ./templates/signpad-template.html | HTML 模板文件路径 |
| `BASE_URL` | https://signcreator.wedigitals.cn | 生成的在线地址的基础 URL |
