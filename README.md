# Image Cleaner

基于 FastAPI + Vue 3 的图片去水印 Web 应用。上传原图与掩膜（白色区域为水印），使用 OpenCV `cv2.inpaint` 修复，并支持处理前后对比与结果下载。

## 功能

- 拖拽上传原图与掩膜
- 图片完整性校验（格式、损坏检测）
- 去水印处理（Navier-Stokes / Telea 算法）
- Before/After 滑块对比
- 下载处理后的图片

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python, FastAPI, OpenCV, Pillow |
| 前端 | Vue 3, Vite, Tailwind CSS, img-comparison-slider |

## 本地运行

### 1. 后端

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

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
| POST | `/upload` 或 `/api/v1/images/upload` | 上传 `file` + `mask`，返回处理结果链接 |
| GET | `/api/v1/images/view/{folder}/{filename}` | 预览图片 |
| GET | `/api/v1/images/stream/{folder}/{filename}` | 流式获取（下载） |
| GET | `/health` | 健康检查 |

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

## 掩膜说明

- 与原图同尺寸（或会自动缩放）
- **白色 (255)** = 需要去除的水印区域
- **黑色 (0)** = 保留区域

## License

MIT
