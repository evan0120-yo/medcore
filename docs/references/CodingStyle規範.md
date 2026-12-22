# MedHub Coding Style 與架構規範

更新日期：2026-12-22
狀態：核心架構原則已定案（§5～§7 屬實務配套建議，隨時可依團隊偏好微調）

> 本文件為 MedHub 專案的獨立程式碼風格與架構守則，供 `dev-doc-workflow`（設計開發文件）與 `coding-loop`（實作與閉環自行 Code Review）強制遵循。
> 技術選型與全 Docker 啟動環境請見：[docs/references/技術棧與環境規範.md](./技術棧與環境規範.md)。

---

## 1. 核心架構哲學：體驗從簡，Domain Boundary 絕不寫死

- **臨床責任鏈與職責分離優先**：即使某期 PRD 為了讓小診所好上手，將流程描述得非常單純（例如「醫師開立醫囑 → 預設由當班護理師接單執行」），**在程式碼架構與資料模型中仍必須切開成乾淨獨立的 Domain Boundary**（例如 `order` 與 `execution` 兩個獨立 Boundary）。
- **用可替換策略承接預設簡化**：第一期透過預設策略（Default Strategy）達成零摩擦體驗；未來出現同事互助代執行、認領轉派、跨班交接等需求時，只需擴充或替換中間策略層，**絕不需推倒核心模型重構**。
- **反模式禁止**：禁止為了當下省幾行程式，把不同責任主體或不同生命週期的概念塞進同一張表、同一個 ORM Model 或同一個肥大 Service；亦嚴禁使用 SQLModel 將 ORM Entity 與 HTTP DTO 混為一體。

---

## 2. 後端（Python 3.12 + FastAPI）四層分層與讀寫分離（非重裝 DDD）

本專案採用務實清晰的**四層架構**（在傳統三層上單純抽出一層 `UseCase`，**不導入重裝 DDD 儀式**如 Aggregate Root / Value Object 過度抽象）：

```text
Controller (APIRouter) → UseCase (commands / queries) → Service (commands / queries) → Repository (SQLAlchemy 2.x)
```

### 2.1 目錄結構：先切 Boundary（模組），裡面再分層
每個 Boundary 對應一個獨立的 Python Package（`apps/api/src/medhub_api/modules/<boundary>/`），內部視實際需要建立以下標準資料夾：

```text
apps/api/src/medhub_api/
├─ main.py                      ← FastAPI App Factory、lifespan（DB/Redis 連線池）、Middleware、全域 Exception Handler
├─ modules/
│  └─ <boundary>/               ← 例：health、auth、clinic、staff、audit、registration、encounter、order、execution、pharmacy
│     ├─ controllers/           ← HTTP 入口（FastAPI APIRouter）：收參數、Pydantic DTO 驗證、權限 Depends、呼 UseCase、回傳 DTO
│     ├─ use_cases/             ← 業務流程編排層（活流程圖，強制讀寫分離）
│     │  ├─ commands/           ← 寫入／狀態變更流程（Create / Update / Cancel / Transition；控制 UnitOfWork 交易邊界）
│     │  └─ queries/            ← 查詢流程（Get / List / Search）
│     ├─ services/              ← 單一 Boundary 核心規則與計算（強制讀寫分離）
│     │  ├─ commands/           ← 寫入相關規則、驗證、狀態操作（僅限本 Boundary 內部呼叫）
│     │  └─ queries/            ← 查詢相關邏輯（可對外供其他 Boundary 查詢）
│     ├─ repositories/          ← 純資料存取層（封裝 SQLAlchemy 2.x 查詢／寫入，不含業務判斷、不自行 commit）
│     ├─ models/                ← 純 SQLAlchemy 2.x ORM Entity（對應 PostgreSQL 表結構，絕不直接暴露於 HTTP 邊界）
│     ├─ dto/                   ← Pydantic v2 HTTP Request / Response DTO（繼承共用 BaseDto，自動轉 camelCase）
│     ├─ events/                ← 對外發送事件層（Event 定義與 Publisher，未來無痛接 Outbox / MQ）
│     ├─ consumers/             ← 接收外部／MQ 事件層（Event Consumer / Listener）
│     ├─ enums/                 ← 本 Boundary 內部專用的 StrEnum 列舉型別
│     ├─ utils/                 ← 本 Boundary 專用純函式工具（若有）
│     └─ dependencies.py        ← 模組組裝層（以 FastAPI Depends 組裝 Repository → Service → UseCase）
└─ common/
   ├─ config.py                 ← pydantic-settings 強型別環境變數與 APP_ENV 安全守門
   ├─ db/                       ← SQLAlchemy Async Engine、Base、UnitOfWork（交易控制＋預留 Phase 2 RLS 掛載點）
   ├─ redis/                    ← Async Redis Client 封裝
   ├─ exceptions/               ← 統一 BusinessException、ErrorCode 與全域 Exception Handler
   ├─ events/                   ← 進程內 EventBus 抽象介面與預設實作
   ├─ dto/                      ← BaseDto（camelCase 轉換）、統一 ErrorResponseDto / HealthDto 等
   ├─ enums/                    ← 後端通用列舉（如 ErrorCode、AppEnv、Locale）
   └─ utils/                    ← 跨模組純函式工具
```

### 2.2 統一呼叫流鐵律（零例外）
- **所有對外 API 一律走完整四層**：`Controller → UseCase → Service → Repository`。即使是單純的單表查詢 API，也必須經過 `QueryUseCase`，確保全專案結構一致、不因「這支簡不簡單」產生分歧。
- **`Controller` 零業務邏輯**：只做輸入驗證、身分／權限 `Depends` 檢查、轉交 `UseCase` 與回傳 Pydantic Response DTO。
- **`Repository` 零業務邏輯**：只封裝 SQLAlchemy / 參數化原生 SQL 存取，不做業務規則判斷，也不自行 `commit()`（交由上層 `UnitOfWork` 統一提交或回滾）。
- **`ORM Model` 與 `DTO` 嚴格分離**：`models/` 只給 `repositories/`（與內部映射）使用，禁止把 SQLAlchemy Model 直接當 FastAPI Request / Response 回傳。

### 2.3 跨 Boundary 互動鐵律（核心護欄）

```text
跨 Boundary 寫入（Command）：只准透過 UseCase 之間串接，或透過 events/ → consumers/ 非同步傳遞
跨 Boundary 查詢（Query）  ：允許直接呼叫對方的 QueryService（不需多繞一層 UseCase）
```

- **架構契約靜態強制落地（`import-linter`）**：Python 原生沒有類似 NestJS `module.ts` 的封裝鎖，因此於 `apps/api/pyproject.toml` 透過 **`import-linter`** 宣告強制契約並納入每次 Lint / Build 必跑檢查：
  - **模組內單向分層**：禁止下層反向匯入上層（`controllers` → `use_cases` → `services` → `repositories` → `models`），禁止 `controllers` 跳過 `use_cases` 直接匯入 `services` / `repositories` / `models`。
  - **跨 Boundary 嚴格封裝**：嚴禁任何模組從其他 Boundary 匯入 `services.commands`、`repositories` 或 `models`；跨模組僅允許匯入對方的 `use_cases`、`services.queries`、`dto`、`enums`、`events`。
- **事件驅動預留**：跨 Boundary 屬於「副作用／通知／未來外掛（如批價、通知、稽核）」的協作，優先透過 `events/` 發送事件，由訂閱方在 `consumers/` 承接；第一期單體走進程內 `EventBus`，介面預留對接 Transactional Outbox / MQ（RabbitMQ / Kafka / SQS）的能力。

---

## 3. `UseCase`「活業務流程圖」規範（核心特色）

任何專案只要打開一個 `UseCase` 主方法，不點進底層實作就必須能一眼看懂完整業務邏輯：

1. **1:1 對應 `開發文件.md` 流程圖**：`UseCase` 的執行步驟順序必須與對應開發文件的流程圖完全吻合。
2. **強制步驟編號註解**：每個主步驟上方必須寫清楚編號註解（`# 1. ...`、`# 2. ...`、`# 3. ...`）。
3. **保持極致簡潔**：
   - 非常單純的防護判斷（例如單行 `if encounter.status != EncounterStatus.IN_PROGRESS: raise BusinessException(...)`）可直接寫在 `UseCase` 層。
   - 只要條件分支變多（多層 `if / else`、迴圈組裝、複雜規則計算），**一律抽進對應的 `xxx_service`**，絕不讓 `UseCase` 變成數百行長函式。

### 標準寫法範例（Python + FastAPI）
```python
class CreateOrderUseCase:
    def __init__(
        self,
        uow: UnitOfWork,
        encounter_query_service: EncounterQueryService,
        order_command_service: OrderCommandService,
        create_execution_task_use_case: CreateExecutionTaskUseCase,
        order_event_publisher: OrderEventPublisher,
    ) -> None:
        self._uow = uow
        self._encounter_query_service = encounter_query_service
        self._order_command_service = order_command_service
        self._create_execution_task_use_case = create_execution_task_use_case
        self._order_event_publisher = order_event_publisher

    async def execute(self, command: CreateOrderCommand) -> CreateOrderResult:
        async with self._uow.transaction() as session:
            # 1. 驗證就診紀錄與可開單狀態（跨 Boundary 查詢：直呼對方 QueryService）
            encounter = await self._encounter_query_service.find_active_or_throw(
                session, command.encounter_id
            )
            if encounter.status != EncounterStatus.IN_PROGRESS:
                raise BusinessException(ErrorCode.ENCOUNTER_NOT_IN_PROGRESS)

            # 2. 驗證醫囑規則（複雜驗證邏輯收在 Service，保持 UseCase 簡潔）
            await self._order_command_service.validate_order_items(session, command.items)

            # 3. 建立醫囑主檔與明細
            order = await self._order_command_service.create_order(session, command)

            # 4. 派發護理執行任務（跨 Boundary 寫入：透過對方 UseCase，共用同一個 transaction session）
            await self._create_execution_task_use_case.execute(
                CreateExecutionTaskCommand(order_id=order.id), session=session
            )

        # 5. 發送醫囑已開立事件（Transaction 提交後觸發，避免 Rollback 誤發假事件）
        await self._order_event_publisher.publish_order_created(order)

        return CreateOrderResult(order_id=order.id)
```

---

## 4. `enums/` 與前後端型別契約同步（`contracts/openapi.json`）

- **拒絕魔術字串（Magic Strings）**：後端所有狀態值、角色、操作類型、錯誤碼皆須定義為明確的 Python `StrEnum`（`enums/`）；前端一律使用由 OpenAPI 自動生成的嚴格型別與常數，禁止散落硬編碼字串。
- **前後端契約單一真相流程**：
  1. 後端 FastAPI + Pydantic v2 DTO 與 `StrEnum` 為唯一真相來源。
  2. 透過匯出腳本將最新 OpenAPI 3.1 規格寫入 `contracts/openapi.json`（不須啟動伺服器）。
  3. 前端透過 `@hey-api/openapi-ts` 讀取 `contracts/openapi.json`，單向生成嚴格 TypeScript 型別檔（`apps/web/src/lib/api/generated/`，禁止人工手改生成檔）。
  4. 驗證腳本會自動比對 `contracts/openapi.json` 與生成檔是否過期，避免前後端契約飄移。
- **JSON 欄位命名約定**：Python 內部一律使用 `snake_case`，所有 HTTP DTO 繼承 `common/dto/base_dto.py` 的 `BaseDto`（`alias_generator=to_camel`, `populate_by_name=True`），對外 JSON 統一輸出 **`camelCase`**，與前端 TypeScript 慣例零縫隙對齊。

---

## 5. Transaction、錯誤處理與 API 契約（實務配套）

### 5.1 Database Transaction 邊界與事件一致性
- **Transaction 由 `CommandUseCase` 控制**：透過共用 `UnitOfWork`（封裝 SQLAlchemy `AsyncSession` transaction）開啟交易並傳遞 `session` 給本模組 Service 或同步呼叫的其他 Boundary `UseCase`，確保原子性；單一 `Repository` 禁止自行 `commit()`。
- **未來多租戶 RLS 預留**：`UnitOfWork.transaction()` 預留可選 `clinic_id` 參數位置，未來大 Phase 2 上雲時可於交易開啟當下統一執行 PostgreSQL `SET LOCAL app.current_clinic_id = ...`，上層業務程式無須改寫。
- **事件發布分期策略（誠實區分「防誤發」與「防漏發」）**：
  - **第一期（單體／進程內事件）**：呼叫 `events/` 發布事件一律置於 `async with self._uow.transaction():` **成功提交退出之後**，確保資料庫 Rollback 時絕不會誤發假事件。
  - **關鍵不可漏發事件／未來接入外部 MQ（如 RabbitMQ / Kafka）**：升級採用 **Transactional Outbox Pattern**（於同一筆 PostgreSQL Transaction 寫入 `outbox_events` 表，再由背景 Worker 可靠投遞）；因發布動作已封裝於 `events/` 介面後，升級時上層 `UseCase` 步驟無須重寫。

### 5.2 統一錯誤處理與 API 回應
- 所有業務錯誤一律拋出統一 `BusinessException(code, message_key, status_code=400, details=None)`，由全域 Exception Handler 統一轉換為標準錯誤格式：
  ```json
  {
    "code": "ENCOUNTER_NOT_IN_PROGRESS",
    "messageKey": "errors.encounter.notInProgress",
    "details": null,
    "traceId": "req_..."
  }
  ```
- 前端依據 `messageKey` 對應目前語系（`en` / `zh-TW` / `zh-CN`）顯示友善提示；禁止在後端直接寫死單一語系的錯誤文案回傳給使用者。
- 每個請求皆由 Trace ID Middleware 產生（或沿用合法的 `X-Request-Id`）並注入回應 Header `X-Trace-Id` 與錯誤本文 `traceId`。
- 禁止在業務層亂丟裸 `Exception("...")` 或吞掉例外不處理。

### 5.3 輸入驗證（攔截 422 統一轉 400）
- 所有外部輸入皆須於 `Controller` 邊界透過 Pydantic v2 DTO 完成型別與格式驗證。
- 全域 Exception Handler 統一攔截 FastAPI 預設之 `RequestValidationError`（預設 `422`），轉換為 **`400 Bad Request`** 與標準錯誤格式（`code: "VALIDATION_ERROR"`、`messageKey: "errors.common.validationFailed"`、`details` 含欄位級錯誤清單）。

---

## 6. 前端（React 19 + Vite + Tailwind CSS v4 + shadcn/ui）慣例

### 6.1 目錄結構（同樣以 Feature / Boundary 切分）
```text
apps/web/src/
├─ app/                     ← Router、Providers（QueryClient / i18n / ErrorBoundary / Auth）
├─ features/                ← 依業務 Boundary 切分（對應後端模組概念）
│  └─ <feature>/
│     ├─ pages/             ← 頁面級元件
│     ├─ components/        ← 本功能專用元件
│     ├─ hooks/             ← 資料存取與業務互動 Hooks（封裝 TanStack Query）
│     ├─ api/               ← 對應後端 API 呼叫函式（引用 generated OpenAPI 型別）
│     └─ utils/             ← 本功能純工具函式
├─ components/
│  ├─ ui/                   ← shadcn/ui 基礎元件
│  └─ layout/               ← 側邊欄、頂部列、語系切換器、共用版型
├─ stores/                  ← 輕量全域 Client State（Zustand）
├─ locales/                 ← 多語系檔（en / zh-TW / zh-CN）
└─ lib/
   ├─ api/                  ← HTTP Client、統一錯誤解析、generated/（OpenAPI 自動生成型別）
   └─ utils/                ← 日期／格式化與共用工具
```

### 6.2 前端核心紀律
- **全面 Function Component + Hooks**：不寫 Class Component（前端幾乎不出現 `this`）。
- **狀態明確分家**：
  - **Server State（API 資料）**一律交給 **TanStack Query** 管理快取、Loading / Error 狀態與失效重抓，不把 API 列表塞進全域 Store。
  - **Client / UI State**（例如目前登入者工作站切換、側邊欄收合、語系偏好）使用 **Zustand** 或區域 `useState`。
- **多語系零寫死**：所有 UI 標籤、按鈕、提示、錯誤文案一律透過 `i18n` 鍵值取得（同步補齊 `en`、`zh-TW`、`zh-CN`）；臨床病歷原文（病人姓名、主訴、醫囑備註）則原樣保存與顯示。
- **醫療現場體驗友善**：表單與高頻清單操作（掛號、叫號、開單）保留清晰鍵盤導覽與明確操作回饋（Loading / Disabled 防重複送出）。

---

## 7. 型別嚴格度、命名、Lint、註解與測試紀律

### 7.1 靜態型別嚴格度
- **後端 Python**：所有函式參數、回傳值與類別屬性強制標註型別，並通過 **Pyright（`typeCheckingMode = "strict"`）**；嚴禁濫用 `Any`（僅極端第三方缺型別處允許並須加註說明）。
- **前端 TypeScript**：啟用 `strict: true`；嚴禁使用 `any`，面對未知結構一律使用 `unknown` 搭配 Type Guard。

### 7.2 統一命名慣例
| 項目 | 命名風格 | 範例 |
|---|---|---|
| 後端 Python 檔案與資料夾 | `snake_case`＋職責後綴（PEP 8 硬規範） | `create_order_use_case.py`、`order_query_service.py`、`order_repository.py`、`order_status.py` |
| 前端 TS 檔案與資料夾 | `kebab-case`（React 元件亦可用 `PascalCase`） | `http-client.ts`、`use-health-status.ts`、`LocaleSwitcher.tsx` |
| Class / Enum / Pydantic DTO / React 元件 | `PascalCase` | `CreateOrderUseCase`、`EncounterStatus`、`CreateOrderRequestDto` |
| Python 函式 / 方法 / 變數 | `snake_case` | `find_active_or_throw`、`order_id` |
| 前端 TS 函式 / 變數 / Hook & API JSON 欄位 | `camelCase` | `useHealthStatus`、`messageKey`、`traceId` |
| 常數與 Enum 成員鍵值 | `UPPER_SNAKE_CASE` | `MAX_RETRY_COUNT`、`EncounterStatus.IN_PROGRESS` |
| 資料庫 Table / Column（PostgreSQL） | `snake_case` | `clinic_visits`、`actual_executor_id` |

### 7.3 靜態檢查、格式化與套件管理紀律
- **後端（`apps/api`）**：統一僅使用 **`uv`**，靜態門檻包含 **`ruff check`**、**`ruff format --check`**、**`pyright`** 與 **`lint-imports`（`import-linter`）**。
- **前端（`apps/web`）**：統一僅使用 **`pnpm`**，靜態門檻包含 **ESLint**、**Prettier** 與 **`tsc --noEmit`**。
- **契約同步**：統一納入根目錄 `Makefile` 驗證指令（`coding-loop` 驗證必跑）。

### 7.4 註解規範
- 除專有名詞、識別字、API 與技術關鍵字外，註解一律使用**繁體中文**。
- `UseCase` 主方法強制標註 `# 1. 2. 3.` 業務步驟編號；一般程式碼只在「為什麼這樣寫（非顯而易見的業務規則或避坑原因）」加註解，不寫重複語法的廢話註解。

### 7.5 測試規範（對齊 `coding-loop`）
- **每個測試案例（`test_*` / `it` / `test`）上方必備兩項註解**：
  1. **測試原因／保護點**：這條測試在防什麼回歸？為什麼不能壞？
  2. **開發文件出處**：精確標明對應 `開發文件.md` 路徑與章節。
- **測試分層**：
  - 後端單元／整合測試（**`pytest` + `pytest-asyncio` + `httpx.AsyncClient`**）：重點驗證 `UseCase` 業務步驟（含跨 Boundary 呼叫契約）、`Service` 規則、全域例外／驗證格式與資料庫交易行為。
  - 前端測試（**`Vitest` + Testing Library**）：元件渲染、三語系切換、錯誤鍵對應與互動邏輯。
  - 提測階段 E2E（**`Playwright`** / AI 瀏覽器端對端驗證）：搭配 `deploy/docker-compose.test.yml` 隔離環境與一鍵重置 DB / Redis 執行完整臨床閉環。

### 7.6 Git Commit 訊息規範
- **一律使用簡短的繁體中文**（可搭配精簡前綴如 `feat:`、`fix:`、`docs:`、`chore:`），一句話講清重點、不寫冗長段落。
- 範例：`docs: 定案 Python FastAPI 技術棧與 Coding Style 規範`、`feat(01_01): 建立專案骨架與全 Docker 環境`、`fix(01_02): 修正停用帳號即時失效`。
