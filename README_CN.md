# 零售销售预测系统

本项目实现了一个基于大语言模型（LLM）的综合零售销售预测系统。它采用现代Web应用架构，包含React前端和FastAPI后端，支持单次预测功能和用于历史数据模型验证的高级回测功能。

## 功能特性

- **🚀 现代Web界面**：基于React的前端，使用Ant Design组件
- **⚡ REST API后端**：FastAPI后端，支持异步和实时作业监控
- **🤖 基于LLM的预测**：利用大语言模型进行智能销售预测
- **📊 全面回测**：跨历史时期的滑动窗口验证
- **🔄 并行处理**：高效大规模测试的多线程执行
- **📈 丰富的可视化**：交互式图表、报告和性能指标
- **💾 作业持久化**：后台任务管理和状态跟踪
- **🌐 跨平台支持**：支持Windows、macOS和Linux

## 系统要求

- **后端**：
  - Python 3.9+
  - pip（Python包安装器）
  - 支持中文字体的Matplotlib（用于可视化）
- **前端**：
  - Node.js 16+ 和 npm
  - 现代网页浏览器

## 架构概览

系统采用现代Web应用架构，前后端清晰分离：

```mermaid
graph TB
    subgraph "前端层"
        UI[React Web界面<br/>Ant Design组件]
        CHART[交互式图表<br/>Recharts可视化]
    end
    
    subgraph "后端层"
        API[FastAPI REST API<br/>异步端点]
        JOBS[作业管理<br/>后台任务]
        PERSIST[作业持久化<br/>状态跟踪]
    end
    
    subgraph "核心处理"
        FORECAST[预测引擎<br/>forecasting_system.py]
        BACKTEST[回测引擎<br/>ForecastBackTester]
        SHOPTEST[店铺回测<br/>ShopPercentageForecaster]
    end
    
    subgraph "输入数据"
        CSV[历史销售数据<br/>CSV格式]
        JSON[产品配置<br/>JSON格式]
        LOGS[日志文件<br/>可选分析]
    end
    
    subgraph "LLM集成"
        PROMPT[提示构建]
        LLM[Azure OpenAI API]
        PARSE[响应解析]
        RETRY[重试逻辑]
    end
    
    subgraph "输出生成"
        METRICS[性能指标]
        VIZ[可视化]
        REPORTS[HTML报告]
        EXPORT[CSV/JSON导出]
    end
    
    UI --> API
    CHART --> API
    API --> JOBS
    JOBS --> PERSIST
    API --> FORECAST
    API --> BACKTEST
    API --> SHOPTEST
    
    CSV --> FORECAST
    JSON --> FORECAST
    LOGS --> BACKTEST
    
    FORECAST --> PROMPT
    BACKTEST --> PROMPT
    PROMPT --> LLM
    LLM --> PARSE
    PARSE --> RETRY
    
    FORECAST --> METRICS
    BACKTEST --> METRICS
    METRICS --> VIZ
    METRICS --> REPORTS
    METRICS --> EXPORT
    VIZ --> UI
    
    style UI fill:#e1f5fe
    style API fill:#f3e5f5
    style LLM fill:#fff3e0
    style METRICS fill:#e8f5e8
```

## 回测工作流程

回测系统实现了用于模型验证的复杂滑动窗口方法：

```mermaid
flowchart TD
    Start([开始回测]) --> LoadData[加载历史数据]
    LoadData --> CreateWindows[创建滑动时间窗口]
    
    subgraph "窗口创建"
        CreateWindows --> W1["窗口1:<br/>历史: 第1-365天<br/>测试: 第366-379天"]
        W1 --> W2["窗口2:<br/>历史: 第1-379天<br/>测试: 第380-393天"]
        W2 --> W3["窗口N:<br/>历史: 第1-(N+364)天<br/>测试: 第(N+365)-(N+378)天"]
    end
    
    CreateWindows --> ParallelExec{并行执行}
    
    subgraph "单窗口处理"
        ParallelExec --> ConstructPrompt[构建LLM提示<br/>包含历史上下文]
        ConstructPrompt --> CallLLM[调用LLM API<br/>带重试逻辑]
        CallLLM --> ParseResponse[解析LLM响应<br/>提取预测]
        ParseResponse --> CalcMetrics[计算误差指标<br/>MAE, MSE, MAPE]
    end
    
    CalcMetrics --> AggregateResults[聚合所有结果]
    AggregateResults --> GenerateReports[生成报告和可视化]
    GenerateReports --> End([完成])
    
    style ParallelExec fill:#e8f5e8
    style CallLLM fill:#fff3e0
    style GenerateReports fill:#f3e5f5
```

## 基于日志的分析流程

用于成本效益的重新处理，无需LLM调用：

```mermaid
sequenceDiagram
    participant U as 用户
    participant FB as ForecastBackTester
    participant LP as 日志解析器
    participant VG as 可视化生成器
    
    U->>FB: run_backtest(log_file_path="logs/...")
    FB->>LP: parse_backtest_from_log()
    
    Note over LP: 解析日志部分:<br/>1. 窗口上下文<br/>2. LLM响应<br/>3. 回测结果
    
    LP->>LP: 从日志部分提取JSON
    LP->>LP: 匹配上下文与结果
    LP->>FB: 返回解析的DataFrame
    
    FB->>FB: 计算误差指标
    FB->>VG: 生成可视化
    VG->>VG: 创建图表和报告
    VG-->>U: HTML报告 + PNG文件
```

## 安装配置

### 快速开始

1.  **克隆仓库（如适用）**
    ```bash
    # git clone <repository_url>
    # cd <repository_directory>
    ```

2.  **安装后端依赖**：
    ```bash
    # 创建并激活虚拟环境（推荐）
    python -m venv venv
    source venv/bin/activate  # Windows使用 `venv\Scripts\activate`
    
    # 安装Python依赖
    pip install -r backend/requirements.txt
    ```

3.  **安装前端依赖**：
    ```bash
    cd frontend
    npm install
    cd ..
    ```

4.  **配置环境**：
```bash
# 创建环境文件并配置Azure OpenAI凭据
cat > .env << 'EOF'
AZURE_OPENAI_API_KEY=your_api_key_here
AZURE_OPENAI_ENDPOINT=your_endpoint_here
AZURE_OPENAI_API_VERSION=2024-02-15-preview
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4
EOF
# 编辑.env文件配置您的实际Azure OpenAI凭据
```

### 开发环境配置

用于开发的热重载配置：

```bash
# 终端1：启动后端API服务器
python start_api.py

# 终端2：启动前端开发服务器
./start_frontend.sh
```

系统将在以下地址可用：
- **前端**: http://localhost:3000 (React开发服务器)
- **后端API**: http://localhost:8000 (FastAPI服务器)
- **API文档**: http://localhost:8000/docs (Swagger UI)

### 生产环境配置

```bash
# 构建前端生产版本
cd frontend
npm run build
cd ..

# 启动后端生产设置
cd backend
uvicorn api.main:app --host 0.0.0.0 --port 8000
```

## 运行系统

### Web界面（推荐）

使用系统的最简单方法是通过Web界面：

1. **启动后端服务器**：
    ```bash
    python start_api.py
    ```

2. **启动前端**（新终端）：
    ```bash
    ./start_frontend.sh
    ```

3. **访问应用程序**：
    - 在浏览器中打开 http://localhost:3000
    - 使用直观的Web界面：
      - 配置预测参数
      - 上传数据文件
      - 监控作业进度
      - 查看结果和可视化

### API使用

您也可以通过REST API以编程方式与系统交互：

```bash
# 健康检查
curl http://localhost:8000/health

# 提交预测作业
curl -X POST "http://localhost:8000/forecast" \
  -H "Content-Type: application/json" \
  -d '{"product_name": "示例产品", "data_file": "data.csv"}'

# 检查作业状态
curl http://localhost:8000/jobs/{job_id}/status

# 获取作业结果
curl http://localhost:8000/jobs/{job_id}/results
```

### 命令行界面

对于高级用户和自动化，CLI工具仍然可用：

#### 单次预测

```bash
cd backend
python forecasting_system.py
```

#### 回测

##### 带LLM调用的实时回测

```bash
cd backend
# 基础回测
python forecast_backtester.py --data ../wm_microsoft_poc_0610.csv --products-json input_data/products/test_products.json

# 自定义参数
python forecast_backtester.py \
    --data ../wm_microsoft_poc_0610.csv \
    --products-json input_data/products/test_products.json \
    --lookback 365 \
    --window 14 \
    --output ../backtest_results
```

##### 基于日志的分析（无LLM调用）

```bash
cd backend
# 从现有日志文件生成结果
python forecast_backtester.py \
    --from-log logs/backtest_prompts_responses_20240115_143022.log \
    --output ../reprocessed_results
```

### 命令行参数

| 参数 | 描述 | 默认值 |
|----------|-------------|---------|
| `--data` | 历史数据CSV文件路径 | `../wm_microsoft_poc_0610.csv` |
| `--products-json` | 产品配置JSON路径 | `input_data/products/test_products.json` |
| `--lookback` | 每次预测使用的历史数据天数 | `365` |
| `--window` | 测试窗口大小（天） | `14` |
| `--output` | 结果输出目录 | `../backtest_results` |
| `--from-log` | 现有日志文件路径（跳过LLM调用） | `None` |

## 开发

### 项目结构

```
retail_forecasting_with_reasoning_model/
├── backend/                 # Python后端
│   ├── api/                # FastAPI应用程序
│   │   ├── main.py         # API端点
│   │   └── __init__.py
│   ├── core/               # 核心业务逻辑
│   │   ├── integrated_shop_backtester.py
│   │   ├── integrated_backtest_reporter.py
│   │   ├── job_persistence.py
│   │   └── ...
│   ├── services/           # 服务层
│   ├── utils/              # 实用功能
│   ├── tests/              # 测试用例
│   ├── forecasting_system.py
│   ├── forecast_backtester.py
│   ├── requirements.txt
│   └── start_api.py
├── frontend/               # React前端
│   ├── src/
│   │   ├── components/     # React组件
│   │   ├── pages/          # 页面组件
│   │   ├── services/       # API服务层
│   │   └── App.js
│   ├── public/
│   ├── package.json
│   └── tsconfig.json
├── start_api.py           # 后端启动脚本
├── start_frontend.sh      # 前端启动脚本
├── Makefile              # 开发命令
└── README.md
```

### 可用的Make命令

```bash
make help           # 显示所有可用命令
make install        # 安装所有依赖
make test           # 运行测试
make lint           # 运行代码检查
make format         # 格式化代码
make clean          # 清理构建文件
```

### API端点

FastAPI后端提供以下关键端点：

| 端点 | 方法 | 描述 |
|----------|--------|-------------|
| `/health` | GET | 系统健康检查 |
| `/forecast` | POST | 提交预测作业 |
| `/jobs/{job_id}/status` | GET | 获取作业状态 |
| `/jobs/{job_id}/results` | GET | 获取作业结果 |
| `/jobs/{job_id}/cancel` | POST | 取消运行中的作业 |
| `/backtest` | POST | 提交回测作业 |
| `/docs` | GET | API文档（Swagger） |

## 输出生成

回测系统生成全面的报告和可视化：

### 性能指标
- **MAE（平均绝对误差）**：预测值与实际销售额之间的平均绝对差异
- **MSE（均方误差）**：预测值与实际销售额之间的平均平方差异
- **MAPE（平均绝对百分比误差）**：相对于实际销售额的平均百分比误差
- **R²分数**：决定系数（相关强度）

### 可视化类型

```mermaid
graph LR
    subgraph "生成的可视化"
        A[汇总对比<br/>实际vs预测总计]
        B[产品性能<br/>按产品时间序列]
        C[准确性时间线<br/>MAPE趋势随时间变化]
        D[散点图<br/>实际vs预测]
        E[误差分布<br/>MAPE直方图]
        F[产品排名<br/>按产品MAPE]
    end
    
    subgraph "报告格式"
        G[HTML报告<br/>交互式仪表板]
        H[CSV导出<br/>详细结果]
        I[JSON摘要<br/>聚合指标]
        J[PNG图表<br/>高质量图像]
    end
    
    A --> G
    B --> G
    C --> G
    D --> J
    E --> J
    F --> J
    G --> H
    G --> I
```

### 日志结构

回测日志采用结构化设计便于解析：

```mermaid
flowchart TD
    LogFile[回测日志文件] --> ContextSection[窗口上下文<br/>产品、日期、数据计数]
    LogFile --> ResponseSection[原始LLM响应<br/>原始API响应]
    LogFile --> ParsedSection[解析响应<br/>结构化预测数据]
    LogFile --> ResultSection[回测结果<br/>实际vs预测+指标]
    
    ContextSection --> Parser[日志解析器]
    ResponseSection --> Parser
    ParsedSection --> Parser
    ResultSection --> Parser
    
    Parser --> DataFrame[结果DataFrame]
    DataFrame --> Visualizations[图表和报告]
    
    style ContextSection fill:#e8f5e8
    style ResponseSection fill:#fff3e0
    style ParsedSection fill:#e1f5fe
    style ResultSection fill:#f3e5f5
```

## ForecastBackTester类架构

`ForecastBackTester`类是协调整个回测过程的核心组件：

```mermaid
classDiagram
    class ForecastBackTester {
        -data_path: str
        -lookback_period: int
        -test_window_days: int
        -max_workers: int
        -max_retries: int
        -log_file_path: Optional[str]
        -full_data: DataFrame
        -results: DataFrame
        -_lock: threading.Lock
        
        +__init__(data_path, lookback_period, test_window_days, max_workers, max_retries, retry_delay, log_file_path)
        +create_sliding_windows(product_info) List[Dict]
        +run_backtest_for_window(window) Dict
        +run_backtest(products) DataFrame
        +run_backtest_from_log() DataFrame
        +parse_backtest_from_log(log_file_path) DataFrame
        +generate_summary_report() Dict
        +visualize_results(output_dir)
        -_call_llm_with_retry(prompt, prediction_task) str|dict
        -_extract_predicted_sales(parsed_response) float
        -_extract_daily_predictions(parsed_response) Dict
        -_calculate_error_metrics(actual, predicted) Dict
        -_configure_visual_fonts()
        -_create_summary_comparison_chart(output_dir)
        -_create_product_performance_chart(output_dir)
        -_create_accuracy_timeline_chart(output_dir)
        -_generate_html_report(output_dir)
    }
    
    class ThreadPoolExecutor {
        +submit(fn, *args) Future
        +as_completed(futures) Iterator
    }
    
    class Logger {
        +info(msg)
        +warning(msg)
        +error(msg)
        +debug(msg)
    }
    
    ForecastBackTester --> ThreadPoolExecutor : 用于并行处理
    ForecastBackTester --> Logger : 记录进度和结果
```

### 核心方法描述

| 方法 | 目的 | 关键特性 |
|--------|---------|--------------|
| `create_sliding_windows()` | 生成基于时间的测试窗口 | • 验证数据可用性<br/>• 创建非重叠窗口<br/>• 确保足够历史数据 |
| `run_backtest_for_window()` | 执行单窗口测试 | • 构建LLM提示<br/>• 处理带重试的API调用<br/>• 计算误差指标 |
| `run_backtest()` | 协调完整回测 | • 并行处理<br/>• 线程安全结果收集<br/>• 进度跟踪 |
| `parse_backtest_from_log()` | 从日志提取结果 | • JSON解析<br/>• 上下文匹配<br/>• 错误恢复 |
| `visualize_results()` | 生成所有可视化 | • 多图表生成<br/>• 中文字体支持<br/>• HTML报告创建 |

## 核心系统组件

### 后端组件

- **`api/main.py`**：FastAPI应用程序和REST端点
- **`forecasting_system.py`**：核心预测逻辑和LLM集成
- **`forecast_backtester.py`**：综合回测框架
- **`core/job_persistence.py`**：后台作业管理和持久化
- **`core/integrated_shop_backtester.py`**：店铺级回测功能
- **`services/`**：业务逻辑和服务层组件
- **`utils/`**：实用功能和辅助模块

### 前端组件

- **React应用程序**：使用Create React App构建的现代SPA
- **Ant Design**：专业的UI组件库
- **Recharts**：交互式图表可视化
- **Axios**：用于API通信的HTTP客户端

### LLM集成

系统与Azure OpenAI服务集成以进行智能预测。LLM交互包括：
- 带历史上下文的动态提示构建
- 结构化响应解析和验证
- 强大API通信的重试逻辑
- 支持多个模型版本和配置

直接运行核心预测系统：
```bash
cd backend
python forecasting_system.py
```

## 预期输出

脚本将向控制台打印包含销售预测的JSON对象。此JSON包括：
- `requestId`：请求的唯一标识符。
- `forecast`：包含以下内容的对象：
    - `productDetails`：被预测产品的信息。
    - `predictedSalesUnits`：未来两周的预测销售单位。
    - `forecastHorizon`：固定为"2周"。
    - `confidenceLevel`：定性置信度水平（如"中等"）。
    - `summary`：预测的自然语言摘要。
    - `explanation`：影响预测的因素、历史比较和潜在风险/机会。
    - `modelVersion`：使用的（模拟）模型标识符。

示例输出片段：
```json
{
  "requestId": "...",
  "forecast": {
    "productDetails": {
      "category": "饮料",
      "productName": "清爽柠檬味苏打水 500ml",
      // ... 其他详细信息
    },
    "predictedSalesUnits": 1250,
    // ... 其他字段
  }
}
```
此输出将正确格式化中文字符。

## 未来开发路线图

**⚠️ 当前状态：MVP（最小可行产品）**

此预测系统目前处于MVP状态，用于演示和测试目的。对于生产部署，建议进行以下增强：

### 🗄️ 1. 数据库集成

**当前状态**：作业和结果存储在本地JSON文件中（`backend/job_storage/jobs.json`）

**生产增强**：
```mermaid
graph LR
    A[当前: JSON文件] --> B[生产: 数据库]
    B --> C[PostgreSQL/MySQL]
    B --> D[MongoDB/NoSQL]
    B --> E[Redis缓存层]
```

**实现选项**：

#### **选项A：关系型数据库（PostgreSQL/MySQL）**
```sql
-- 推荐的模式结构
CREATE TABLE forecast_jobs (
    job_id UUID PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    forecast_type VARCHAR(50) NOT NULL,
    goods_code VARCHAR(100),
    goods_name TEXT,
    promotion_period VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    request_data JSONB,
    result_data JSONB,
    error_message TEXT
);

CREATE INDEX idx_jobs_status ON forecast_jobs(status);
CREATE INDEX idx_jobs_created ON forecast_jobs(created_at);
CREATE INDEX idx_jobs_goods_code ON forecast_jobs(goods_code);
```

**所需依赖**：
```bash
pip install sqlalchemy psycopg2-binary  # PostgreSQL
pip install sqlalchemy pymysql          # MySQL
pip install alembic                     # 数据库迁移
```

#### **选项B：NoSQL数据库（MongoDB）**
```python
# 文档结构
{
    "_id": "job_id_uuid",
    "status": "completed",
    "forecast_type": "product",
    "goods_code": "128347",
    "goods_name": "商品名称",
    "promotion_period": "2025-07-01 ~ 2025-07-14",
    "timestamps": {
        "created_at": "2025-01-15T10:30:00Z",
        "started_at": "2025-01-15T10:30:05Z",
        "completed_at": "2025-01-15T10:32:15Z"
    },
    "request_data": { ... },
    "result_data": { ... }
}
```

**所需依赖**：
```bash
pip install pymongo motor  # MongoDB异步支持
```

### 🔐 2. 身份验证与授权

**当前状态**：无身份验证 - 所有端点开放访问

**生产增强**：
```mermaid
graph TB
    A[用户登录] --> B{身份验证}
    B -->|有效| C[JWT令牌]
    B -->|无效| D[访问拒绝]
    C --> E[基于角色的访问]
    E --> F[管理员: 完全访问]
    E --> G[用户: 有限访问]
    E --> H[查看者: 只读]
```

**实现组件**：

#### **后端身份验证**
```python
# 所需依赖
pip install python-jose[cryptography] passlib[bcrypt] python-multipart

# FastAPI身份验证结构
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext

# 用户角色
class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user" 
    VIEWER = "viewer"

# 受保护的端点
@app.post("/forecast")
async def create_forecast(
    request: ForecastRequest,
    current_user: User = Depends(get_current_active_user)
):
    # 只有管理员和用户可以创建预测
    if current_user.role not in [UserRole.ADMIN, UserRole.USER]:
        raise HTTPException(status_code=403, detail="权限不足")
```

#### **前端身份验证**
```typescript
// 身份验证上下文
interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

// 受保护的路由
<Route path="/forecast" element={
  <ProtectedRoute requiredRole="user">
    <ForecastPage />
  </ProtectedRoute>
} />
```

**所需前端依赖**：
```bash
npm install @auth0/auth0-react  # Auth0集成
# 或
npm install axios jwt-decode    # 自定义JWT实现
```

### 📊 3. 分析仪表板

**当前状态**：基本作业状态显示和单个结果查看

**生产增强**：
```mermaid
graph TB
    A[分析仪表板] --> B[系统指标]
    A --> C[预测性能]
    A --> D[用户活动]
    A --> E[资源使用]
    
    B --> B1[API响应时间]
    B --> B2[成功/失败率]
    B --> B3[活跃作业数]
    
    C --> C1[预测准确性]
    C --> C2[模型性能趋势]
    C --> C3[热门产品]
    
    D --> D1[用户登录频率]
    D --> D2[最活跃用户]
    D --> D3[功能使用统计]
    
    E --> E1[CPU/内存使用]
    E --> E2[LLM API成本]
    E --> E3[存储消耗]
```

**要实现的仪表板组件**：

#### **系统健康监控**
```typescript
interface SystemMetrics {
  activeJobs: number;
  completedToday: number;
  failureRate: number;
  averageProcessingTime: number;
  apiResponseTime: number;
  llmApiCosts: number;
}

// 仪表板小部件
<Row gutter={16}>
  <Col span={6}>
    <Card>
      <Statistic title="活跃作业" value={metrics.activeJobs} />
    </Card>
  </Col>
  <Col span={6}>
    <Card>
      <Statistic title="成功率" value={100 - metrics.failureRate} suffix="%" />
    </Card>
  </Col>
</Row>
```

#### **预测性能分析**
```python
# 后端分析端点
@app.get("/analytics/performance")
async def get_forecast_performance():
    return {
        "accuracy_by_product": calculate_accuracy_by_product(),
        "prediction_trends": get_prediction_trends(),
        "popular_products": get_most_forecasted_products(),
        "seasonal_patterns": analyze_seasonal_patterns()
    }
```

**所需依赖**：
```bash
# 后端分析
pip install pandas numpy matplotlib seaborn plotly

# 前端图表
npm install @ant-design/charts recharts d3
```

### ☁️ 4. 云部署

**当前状态**：本地开发设置，手动启动

**生产增强**：
```mermaid
graph TB
    A[本地开发] --> B[云生产]
    B --> C[容器编排]
    B --> D[负载均衡]
    B --> E[自动扩展]
    B --> F[监控和日志]
    
    C --> C1[Docker容器]
    C --> C2[Kubernetes/ECS]
    
    D --> D1[API负载均衡器]
    D --> D2[数据库连接池]
    
    E --> E1[水平Pod自动扩展]
    E --> E2[基于资源的扩展]
    
    F --> F1[应用程序日志]
    F --> F2[性能指标]
    F --> F3[错误跟踪]
```

### 🛠️ 实施优先级

**第一阶段（基础）**：
1. 数据库集成（2-3周）
2. 基本身份验证（1-2周）

**第二阶段（增强）**：
3. 分析仪表板（3-4周）
4. 高级身份验证和角色（1-2周）

**第三阶段（生产）**：
5. 云部署设置（2-3周）
6. 监控和日志（1-2周）

### 📋 迁移检查清单

- [ ] **数据库设置**
  - [ ] 选择数据库技术（PostgreSQL/MongoDB）
  - [ ] 设计模式/文档结构
  - [ ] 实现数据迁移脚本
  - [ ] 更新作业持久化层
  - [ ] 添加连接池和重试逻辑

- [ ] **身份验证实现**
  - [ ] 选择认证提供商（Auth0/自定义JWT）
  - [ ] 实现用户管理系统
  - [ ] 添加基于角色的访问控制
  - [ ] 创建登录/登出流程
  - [ ] 保护API端点

- [ ] **仪表板开发**
  - [ ] 设计分析数据模型
  - [ ] 实现指标收集
  - [ ] 创建仪表板组件
  - [ ] 添加实时更新
  - [ ] 实现数据导出功能

- [ ] **云准备**
  - [ ] 容器化应用程序
  - [ ] 设置CI/CD流水线
  - [ ] 配置环境变量
  - [ ] 实现健康检查
  - [ ] 设置监控和告警

### 💡 开始生产开发

1. **分叉/克隆**此仓库
2. **选择增强重点**从上述路线图中
3. **设置开发环境**使用选定的技术
4. **遵循实现指南**在每个部分中提供
5. **回馈改进**给社区

有关详细的实现指南和代码示例，请参考`/docs/production-guide/`目录（在开发期间创建）。
