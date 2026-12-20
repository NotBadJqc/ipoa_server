# IPOA 赛事系统

IPOA（Infinite PowerPoint OS Awards）是一个面向 PPT OS 设计领域的公益在线赛事平台，支持作品提交、AI 初评、人工评审、结果公示、站内通知与全站主题配色管理。

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Vue 3、Vite 5、Nuxt UI v4、Tailwind CSS v4、Vue Router、Axios |
| 后端 | Python 3、Flask 3、Flask-Sock（WebSocket）、SQLite |
| 账号体系 | WARFR OAuth2 |
| AI 初评 | DeepSeek API |

## 目录结构

```
ipoa/
├── backend/                 # Flask 后端
│   ├── blueprints/          # API 蓝图（auth、works、review、admin、public、notifications）
│   ├── services/            # 邮件、WebSocket、WACLOS 安全头等
│   ├── data/                # SQLite 数据库与上传文件（运行时生成）
│   ├── app.py               # 应用入口
│   ├── config.py            # 配置
│   ├── requirements.txt     # Python 依赖
│   └── .env                 # 环境变量（需自行配置）
├── frontend/                # Vue 3 前端
│   ├── src/
│   │   ├── views/           # 页面（首页、登录、个人中心、审核中心、管理后台等）
│   │   ├── components/      # 组件
│   │   ├── stores/          # Pinia 状态
│   │   ├── composables/     # 组合式函数
│   │   ├── constants/       # 主题令牌等常量
│   │   └── styles/          # 全局样式
│   ├── package.json
│   └── vite.config.js
├── start.sh                 # Linux/macOS 一键启动脚本
└── .gitignore
```

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- npm 9+

### 1. 配置后端环境变量

在 `backend/.env` 中配置 WARFR OAuth 凭证：

```env
WARFR_BASE_URL=https://your-warfr-instance.com
WARFR_CLIENT_ID=your_client_id
WARFR_CLIENT_SECRET=your_client_secret
```

> 凭证来自 WARFR 管理后台 → OAuth 应用管理。未配置时登录入口不可用。

### 2. 启动后端

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

默认监听 `http://0.0.0.0:5002`。

### 3. 构建并启动前端

```bash
cd frontend
npm install
npm run build
```

后端会自动托管 `frontend/dist` 构建产物，访问 `http://localhost:5002` 即可。

开发模式可另开终端运行：

```bash
cd frontend
npm run dev
```

### 一键启动（Linux/macOS）

```bash
./start.sh
```

支持的环境变量：

| 变量 | 说明 |
|------|------|
| `PORT` | 监听端口，默认 `5002` |
| `HOST` | 监听地址，默认 `0.0.0.0` |
| `DEBUG=1` | Flask 调试模式 |
| `NO_VENV=1` | 不创建虚拟环境 |
| `SKIP_FRONTEND=1` | 跳过前端构建 |
| `SKIP_INSTALL=1` | 跳过依赖安装 |

## 功能特性

- **WARFR OAuth 登录**：统一通过 WARFR 账号体系登录，支持绑定/解绑。
- **作品提交**：支持上传 PPT/PPTM/PPSM/POTX/KEY/ZIP/7Z 等格式，或填写下载链接；可填写作品介绍、截图、创作软件、VBA 高级功能选项等。
- **AI 初评**：提交后自动调用 DeepSeek 进行作品初评。
- **人工评审**：评审分配、初评/复评流程、评分与评语管理。
- **结果公示**：获奖结果与作品展示。
- **站内通知**：WebSocket 实时推送通知，支持通知弹窗与通知中心。
- **主题配色编辑器**：可视化调整全站浅色/深色令牌，支持导入/导出 `.nbjcp` 方案文件。
- **邮件群发**：后台邮件模板与批量发送。

## 注意事项

- 运行时会生成 `backend/data/` 目录，包含 SQLite 数据库、上传文件和 `ipoa_secret.key`。这些敏感文件**不应提交到 Git**，如需清理历史请使用 `git filter-repo` 或 BFG。
- WebSocket 通知依赖 Flask 内置 threaded 服务器，请勿使用 waitress/gunicorn 等不支持 WebSocket 的 WSGI 服务器。
- 生产部署建议配置 HTTPS、反向代理和进程守护（如 systemd、pm2）。

## License

MIT
