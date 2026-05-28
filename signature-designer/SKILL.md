---
name: signature-designer
description: 签名设计器 Skill。帮助用户设计并练习手写中文签名，支持多种风格和笔触，生成签名预览图、书写讲解视频、米字格练习图和在线练习画板。当用户想要设计签名、练习签名、生成手写签名样式时触发此技能。
---

## Skill Name: 签名设计器

### Description

帮助用户设计并练习手写中文签名的专属技能。通过多模态 AI 生成个性化签名设计，提供书写讲解视频、米字格练习图，并创建在线手指练习画板，让用户随时随地反复练习。"你可以没有一个好听的名字，但不能没有一个好看的签名"。

### User Intent Trigger (什么时候调用)

- 当用户想要：设计自己的中文签名、获得一个好看的签名样式
- 当用户询问：如何写好签名、帮我设计签名、签名怎么写好看
- 关键词参考：签名, 签名设计, 手写签名, 练字, 练习签名, 签名生成

### Input Parameters (输入参数)

| 参数名 | 类型 | 必填 | 默认值 | 参数说明与示例 |
| :--- | :--- | :--- | :--- | :--- |
| `name` | String | Yes | 无 | 用户的中文名，1-5个汉字，仅支持中文，不支持英文数字。如 "李明" |
| `style` | String | No | 飘逸 | 签名风格，可选值：飘逸、沉稳、可爱、娟秀，只能单选 |
| `brush` | String | No | 钢笔 | 笔触类型，可选值：钢笔、毛笔，只能单选 |

### Output Format (输出格式)

- **最终仅保留 3 项产出**，其余临时文件全部删除：
  - `result/{姓名}_设计稿.png` — 高清签名设计图
  - `result/{姓名}_练习纸.png` — A4 米字格签名练习纸
  - `result/{姓名}_在线练习.html` — 点击即打开的转跳文件，内容为 `<meta http-equiv="refresh" content="0;url=练习地址">`

### Error Handling & Constraints (约束与异常处理)

1. 如果用户输入的名字包含非中文字符（英文、数字、标点），提示用户"请输入1-5个纯中文字符的名字"，不要自动截取或替换。
2. 如果用户输入的汉字超过5个，提示用户"名字最多支持5个汉字，请缩减后重试"。
3. 如果用户未输入名字，主动追问用户，不要使用默认值。
4. 风格和笔触只能是给定选项之一，如用户提出其他选项，提示可选范围并请用户重新选择。
5. 如果 Step3 中2组预览用户全部不满意，重新调用多模态模型生成2组新预览，直到用户选定一组为止。
6. 如果服务端生成练习画板失败（网络错误或服务不可用），提示用户服务暂时不可用，可稍后重试，同时仍提供其他已生成的内容。

### Example Walkthrough (调用示例)

**User Input:**
"帮我设计一个签名，我叫王磊"

**Agent Action:**
1. 识别意图：设计签名。
2. 展示口号："你可以没有一个好听的名字，但不能没有一个好看的签名"。
3. 提取参数：`name="王磊"`。
4. 使用 `ask_followup_question` UI 引导用户选择风格和笔触（单选，默认飘逸+钢笔）。
5. 调用 `image_gen` 生成2组低清预览图（含标注版+纯净版），每张图上标注「方案一~二」。
6. 使用 `ask_followup_question` UI 让用户选择其中一组预览。
7. 用户选择后，生成高清设计图、书写讲解视频、米字格练习图、点阵坐标数据。
8. 调用服务端生成在线练习画板，返回练习地址并汇总展示所有内容。

---

## 完整工作流

### Step 1: 展示口号并收集名字

1. 展示口号："你可以没有一个好听的名字，但不能没有一个好看的签名"
2. 使用 `ask_followup_question` 工具展示 UI 表单，使用 `title: "签名设计器"`，提供文本输入框收集用户中文名：
   ```
   {
     "id": "name",
     "question": "请输入你的中文名字（1-5个汉字）",
     "options": [],
     "multiSelect": false
   }
   ```
3. 验证输入：
   - 仅包含中文字符（Unicode CJK 统一汉字区间）
   - 长度 1-5 个汉字
   - 不支持英文、数字、标点符号
4. 如果验证失败，提示用户重新输入

### Step 2: 收集风格与笔触选项

使用 `ask_followup_question` 工具展示 UI 表单，同时收集风格和笔触：

```
{
  "questions": [
    {
      "id": "style",
      "question": "请选择签名风格",
      "options": ["飘逸（草体连笔，潦草难以辨认，笔画肆意奔放）", "沉稳（工整宋体为主，少量连笔，结构严谨方正）", "娟秀（笔画纤细清秀如簪花小楷，精致优雅女性气质）", "可爱（娟秀基础+最多1个简笔装饰，如小爱心/蝴蝶结/星星）"],
      "multiSelect": false
    },
    {
      "id": "brush",
      "question": "请选择笔触类型",
      "options": ["钢笔（细线条清晰利落，0.5mm-0.7mm粗细变化分明）", "毛笔（粗线条浑厚饱满，浓淡枯润有致）"],
      "multiSelect": false
    }
  ]
}
```

使用 `title: "🎨 签名风格与笔触选择"`。

### Step 3: 生成预览（AI生成2张纯净版 → PIL复制加标注）

> **v4.3**：AI 只生成 2 张纯净版，display 版通过 PIL 复制加标注，保证一致性

#### 3.1 AI 生成 2 张纯净签名图

1. 调用 `image_gen`，生成 **2 张**纯净版：
   - `signature_1.png`：方案一纯签名
   - `signature_2.png`：方案二纯签名
2. prompt 规则（**风格差异必须明显**）：
   - **飘逸**：草体连笔、潦草难以辨认、笔画肆意奔放、狂草风格
   - **沉稳**：工整宋体为主、少量连笔、结构严谨方正、商务正式感
   - **娟秀**：笔画纤细清秀如簪花小楷、精致优雅女性气质、无大开大合动作
   - **可爱**：娟秀基础上加**最多1个简笔装饰**（小爱心/蝴蝶结/小星星等），圆润俏皮，装饰不能干扰签名可辨认性
   - **钢笔**：细线条、0.5mm左右、清晰利落
   - **毛笔**：粗线条、浑厚饱满、浓淡枯润有致
3. 通用要求：prompt 中必须包含"纯白色背景 #FFFFFF"、"不要任何水印或标注"
4. 参数：`size: "1024x512", quality: "low", style: "natural"`

#### 3.2 后处理：强制白底 + 生成标注版

1. **白底强制**：用 PIL 把像素 ≥200 的区域强制为纯白 255
2. **生成标注版**：复制纯净版，用 PIL 在左上角绘制红色文字「方案X」，保存为 `_display.png`
3. **保留纯净版**：原始文件重命名为 `_clean.png`
4. 最终输出：
   - `signature_方案一_display.png` / `signature_方案一_clean.png`（同源）
   - `signature_方案二_display.png` / `signature_方案二_clean.png`（同源）

#### 3.2 展示预览让用户选择

1. 展示 2 张标注版 PNG，`ask_followup_question`：
   ```
   options: ["方案一", "方案二", "全部不要，重新生成"]
   ```
2. 用户选择后：
   - 方案X → 取对应 clean.png 进入 Step 4
   - 全部不要 → 回到 3.1 重新生成
3. 用户选择后：
   - 选择方案 X → 进入 3.3 步（仅对选中图片矢量化）
   - 全部不要 → 重新生成 4 组预览，回到 3.1 步骤开头

#### 3.3 位图转 SVG 矢量化（仅在用户选定后执行）

1. **仅对用户选中的那张纯净版 PNG** 调用 `scripts/trace_svg.py` 转换为 SVG：
   ```bash
   python3 scripts/trace_svg.py signature_方案X_clean.png --server https://signcreator.wedigitals.cn
   ```
2. 转换参数：
   - 默认 viewBox: `"0 0 900 350"`
   - 输出路径：与输入 PNG 同目录，扩展名改为 `.svg`
3. 验证转换结果：
   - 检查 SVG 文件是否生成成功（文件存在且大小 > 100 字节）
   - 如果转换失败，重试一次；仍失败则提示用户重选或重新生成
4. 记录选中的 SVG 源文件路径，进入 Step 4

### Step 4: 生成完整设计内容

> **v4.0 更新**：基于 Step 3 选中的 SVG 源文件生成所有下游内容，保证风格一致性

用户选定一组后（假设选中「方案X」，对应 SVG 文件 `signature_方案X.svg`），生成以下5项内容：

1. **高清晰设计图片**：从选中的干净签名图直接反色处理
   - 对 `signature_方案X_clean.png` 做反色 + 强制白底处理：
     ```python
     if np.mean(arr) < 128: img = ImageOps.invert(img)
     arr[arr >= 200] = 255
     img.save('result/{姓名}_设计稿.png')
     ```
   - 保持 AI 原始尺寸（1408×704），不缩放不裁剪
   - 渲染参数：
     - `--scale 2`: 2 倍缩放（SVG 默认 900x350 → 输出 1800x700）
     - 不添加 `--watermark`（高清版本无水印）
   - **优势**：基于矢量图缩放，无失真，且与预览完全一致

2. **文字说明**：详细解释该签名的好处以及书写步骤和要点，包括：
   - 签名整体结构特点
   - 每个字的书写要点
   - 笔画连接技巧
   - 书写节奏建议
   - 常见错误提醒

3. **MP4书写过程影片**：调用 `buddy-cloud.py video` 生成一段签名书写过程视频
   - 按照用户选择的笔触（细钢笔/粗毛笔）详细播放书写过程
   - 画面内容：一支{钢笔/毛笔}在纯白纸上手写'{name}'的特写镜头
   - 视频要求：慢速展示每一笔的起笔、运笔、收笔
   - **注意**：当前文生视频技术不支持自动配音，视频为静音展示书写过程
   - **重要**：视频 URL 有效期为 24 小时，提醒用户及时下载保存

4. **A4米字格练习图**：用 PIL 合成，确保阴影与选中签名完全一致
   ```bash
   python3 scripts/compose_grid.py signature_方案X_clean.png \
     --name "{name}" --chars {n} --tips "写字要领文字" \
     -o result/{姓名}_练习纸.png
   ```
   - 内部流程：自动裁剪签名图白边 → 缩放至格子高度 98% → 降低透明度为浅灰阴影
   - 4 行居中，每行 {n} 个米字格连在一起无竖线隔开
   - 顶部居中标题：「签名练习 — {name}」（字号 72）
   - A4 下方约 1/5 处**居中**打印写字要领（标题 46px + 正文 38px）
   - 写字要领需包含：每个字要点 + 连接技巧 + 常见错误提醒

5. **点阵坐标序列**：生成签名的书写顺序点阵坐标数据
   - 格式遵循 `references/stroke_format.md` 中定义的规范
   - 归一化到 0-1 平面坐标系的 x,y 轴坐标序列
   - 包含时间戳信息，用于动画回放
   - **点阵数据必须准确反映真实签名的笔画轨迹和连笔关系**
   - 此数据将用于 Step 5 和 Step 6 的在线练习画板

### Step 5: 生成在线练习画板（三层 Canvas 刮刮卡）

1. 用 `scripts/sample_strokes.py` 从签名图中提取骨架笔画采样点（按笔顺）
   ```bash
   python3 scripts/sample_strokes.py signature_方案X_clean.png --name "{name}"
   ```
2. 调用 `scripts/submit_scratchpad.py` 提交签名图 + 笔画数据到在线服务：
   ```bash
   python3 scripts/submit_scratchpad.py signature_方案X_clean.png \
     --name "{name}" --chars {n} --server https://signcreator.wedigitals.cn
   ```
3. 内部流程：
   - 反色处理（黑底白字 → 白底黑字）+ 缩放至 750px 宽
   - 骨架提取（Zhang-Suen）+ 闭运算连接断笔 + 剪枝去毛刺
   - Douglas-Peucker 简化 + Catmull-Rom 平滑 → 保留笔顺的采样点数组
   - POST `signature_image`(base64) + `sample_strokes`(笔画数组) + `brush_radius` + `image_width/height`
4. 服务端替换模板占位符（`__SIGNATURE_IMAGE__`、`__SAMPLE_STROKES__`、`__IMG_WIDTH__`/`__IMG_HEIGHT__`）生成独立 HTML
5. 服务端返回在线访问地址

### Step 6: 展示结果 & 清理临时文件

> **最终仅保留 3 项产出物，其余临时文件全部删除**

#### 6.1 产出物清单

| # | 产出物 | 文件名 | 位置 |
|:--|:-----|:-----|:-----|
| 1 | 高清签名设计图 | `{姓名}_设计稿.png` | `result/` |
| 2 | A4 签名练习纸 | `{姓名}_练习纸.png` | `result/` |
| 3 | 在线练习快捷文件 | `{姓名}_在线练习.html` | `result/` |

#### 6.2 生成快捷文件

拿到在线练习地址后，创建 HTML 跳转文件，**任何设备点击即打开**：

```python
with open('result/{姓名}_在线练习.html', 'w') as f:
    f.write(f'<meta http-equiv="refresh" content="0;url={practice_url}">')
```

#### 6.3 展示方式

```
✅ 签名设计完成！

📸 高清设计稿 → open_result_view(result/{姓名}_设计稿.png)
📝 A4练习纸   → open_result_view(result/{姓名}_练习纸.png)
🎨 在线练习   → preview_url(练习URL)
                  💡 快捷文件在 result/{姓名}_在线练习.html
```

#### 6.4 清理临时文件

```bash
# 删除 generated-images/ 下所有临时文件
rm -f generated-images/signature_* generated-images/*.svg

# 删除 result/ 下除 3 项最终产出外的文件
# 只保留：{姓名}_设计稿.png、{姓名}_练习纸.png、{姓名}_在线练习.html
rm -f result/stroke_*.json result/hd_signature_*.png result/practice_grid_*.png
```

#### 6.5 提示用户

## Resources

### scripts/

- `trace_svg.py` - 位图转 SVG 矢量化脚本，调用服务器 /api/trace 接口（potrace），支持 `--tight` 自动裁剪 viewBox
- `svg_to_png.py` - SVG 渲染脚本，使用 Playwright 将 SVG 渲染为 PNG，支持缩放、预览模式、水印等参数
- `compose_grid.py` - A4 米字格合成脚本，自动裁剪签名图白边后用 PIL 合成 4 行米字格练习纸（顶部标题 + 底部居中写字要领）
- `sample_strokes.py` - 骨架笔画采样脚本，用 Zhang-Suen+闭运算+剪枝+DP简化+Catmull-Rom 平滑提取笔顺采样点
- `submit_scratchpad.py` - 刮刮卡画板提交脚本，反色处理签名图 + 调用 sample_strokes 采样 → POST 到服务端
- `submit_strokes.py` - 点阵坐标数据提交脚本（旧版，保留兼容）
- `generate_video.py` - 视频生成脚本，调用 buddy-cloud.py video 接口生成签名书写过程 MP4 视频

### references/

- `stroke_format.md` - 点阵坐标 JSON 格式规范，定义归一化规则、时间戳、笔画分组、示例数据
- `server_api.md` - 在线服务 API 文档，定义 POST /api/generate（signature_image + sample_strokes）和 POST /api/trace 接口的请求/响应格式和错误码

### assets/

- `signpad-template.html` - 签名练习画板 HTML 模板，包含 `__STROKE_DATA__` 占位符，支持演示模式、自由模式、跟画模式三种练习方式，所有 JS/CSS 内联无外部依赖
