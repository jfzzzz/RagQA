# RagQA Backend

这是 RagQA 的后端工程骨架，当前对应架构文档里的阶段 0。

## 当前已具备内容

- `FastAPI` 应用入口
- `/health` 健康检查接口
- `pydantic-settings` 配置加载
- `config/ai.yaml` 的 AI Provider / 模型注册表加载
- `Alembic` 初始化骨架
- 最小测试用例

## 目录说明

```text
backend/
  alembic/                 Alembic 脚本目录
  app/
    api/                   路由层
    core/                  全局配置
    db/                    数据库基础设施
    providers/             AI Provider 配置与解析
    main.py                FastAPI 入口
  tests/                   最小测试
  pyproject.toml           后端依赖与项目配置
```

## 环境要求

- Python `3.11+`
- Windows 环境建议在仓库根目录维护 `.env`
- AI 相关配置默认读取：
  - 根目录 [`.env.example`](/E:/person/RagQA/.env.example)
  - 根目录 [`config/ai.yaml`](/E:/person/RagQA/config/ai.yaml)

## 虚拟环境

后端虚拟环境已创建在：

```text
backend/.venv
```

### PowerShell 激活

```powershell
cd E:/person/RagQA/backend
.\.venv\Scripts\Activate.ps1
```

### Git Bash 激活

```bash
cd "E:/person/RagQA/backend"
source .venv/Scripts/activate
```

### 验证虚拟环境

```bash
python --version
python -m pip --version
```

## 安装依赖

激活虚拟环境后，在 `backend/` 目录执行：

```bash
python -m pip install -e ".[dev]"
```

如果你只安装运行依赖：

```bash
python -m pip install -e .
```

## 本地启动

在 `backend/` 目录执行：

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

启动后可访问：

- 健康检查：`http://127.0.0.1:8000/health`
- OpenAPI 文档：`http://127.0.0.1:8000/docs`

## 测试

在 `backend/` 目录执行：

```bash
python -m pytest tests -q -p no:cacheprovider
```

## Alembic

当前已建立 Alembic 初始化骨架，后续生成迁移可在 `backend/` 目录执行：

```bash
alembic revision -m "init"
alembic upgrade head
```

## 配置说明

### `.env`

后端运行时主要依赖这些配置：

- `APP_ENV`
- `APP_HOST`
- `APP_PORT`
- `DATABASE_URL`
- `REDIS_URL`
- `AI_CONFIG_FILE`
- `OPENAI_API_KEY`
- `COMPAT_LLM_API_KEY`
- `COMPAT_EMBED_API_KEY`

建议从仓库根目录复制一份：

```bash
cp "../.env.example" "../.env"
```

或手工创建根目录 `.env`。

### `config/ai.yaml`

AI 配置采用“Provider + 模型键”设计：

- `providers`：定义 `api_key_env`、`base_url`、支持端点
- `llm_models`：定义对话模型键
- `embedding_models`：定义 embedding 模型键
- `defaults`：定义默认选项

业务代码应使用：

- `provider_key`
- `model_key`

而不是在代码里直接硬编码模型名或密钥。

## 当前状态

阶段 0 当前已完成：

- 后端骨架创建
- 虚拟环境创建
- AI 配置文件创建
- 健康检查完成
- 最小测试通过

下一步建议：

1. 安装依赖到 `.venv`
2. 建立数据库连接和 Session 管理
3. 创建第一版 Alembic revision
4. 开始阶段 1 的表结构实现
