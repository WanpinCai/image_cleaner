# Image Cleaner

基于 FastAPI + Vue 3 的图片去水印 Web 应用。上传一张图片后，后端使用 EasyOCR 自动识别文字水印区域，再通过 OpenCV `cv2.inpaint` 修复，并在前端提供处理前后对比和结果下载。

## 功能

- 拖拽上传单张原图，无需手动制作掩膜
- 图片完整性校验（格式、损坏检测）
- EasyOCR 自动检测中英文文字区域
- OpenCV Telea inpaint 自动修复检测到的文字水印
- Before/After 滑块对比
- 下载处理后的图片

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python, FastAPI, EasyOCR, PyTorch, OpenCV, Pillow |
| 前端 | Vue 3, Vite, Tailwind CSS, img-comparison-slider |

## 本地运行

### 1. 后端

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```

首次启动后端时，EasyOCR 会下载检测模型和识别模型到本机缓存目录（通常是 `~/.EasyOCR/model`）。模型下载完成前，自动去水印接口会等待较久；后续启动会复用缓存。

开发时如果使用 `--reload`，建议不要让监听范围包含 `.venv`，否则安装依赖或模型文件变化可能触发大量重载。

### 2. 前端

```bash
cd frontend
npm install
npm run dev
```

浏览器打开：**http://127.0.0.1:5173**

API 文档：**http://127.0.0.1:8000/docs**

## API 简要

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/upload` 或 `/api/v1/images/upload` | 上传 `file`，自动去水印，返回 `image/jpeg` 图片流 |
| GET | `/api/v1/images/view/{folder}/{filename}` | 预览历史存储图片 |
| GET | `/api/v1/images/stream/{folder}/{filename}` | 流式获取历史存储图片 |
| GET | `/health` | 健康检查 |

上传示例：

```bash
curl -X POST \
  -F "file=@/path/to/image.png" \
  http://127.0.0.1:8000/api/v1/images/upload \
  --output result.jpg
```

## 环境变量

复制 `.env.example` 为 `.env` 并按需修改：

```bash
cp .env.example .env
```

## 项目结构

```
image_cleaner/
├── app/                 # FastAPI 应用
├── frontend/            # Vue 前端
├── scripts/             # 测试脚本
├── main.py              # 后端入口
└── requirements.txt
```

## 测试

后端快速检查：

```bash
.venv/bin/python scripts/test_api_errors.py
```

前端构建检查：

```bash
cd frontend
npm run build
```

## 注意事项

- 当前版本主要处理文字型水印；复杂图案、半透明大面积水印或非文字标识可能检测不完整。
- OCR 检测依赖模型效果，英文水印、中文水印都在语言配置内，但实际结果会受字体、透明度、旋转角度、背景复杂度影响。
- API 成功时直接返回图片二进制流；错误时返回统一 JSON 错误结构。

## License

MIT
