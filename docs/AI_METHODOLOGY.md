# NexusERP Local AI & Decision Intelligence Methodology

All 8 AI-powered intelligence features in NexusERP run **100% locally** inside Python (`NumPy`, `Pandas`, `Scikit-learn`, `Matplotlib`) with **zero paid external LLM/API keys or outbound telemetry**.

---

## 1. AI Business Intelligence Assistant (`bi_assistant.py`)
- **Intent Classification**: Trains an in-memory `TfidfVectorizer` (1-2 n-grams, English stop words) over domain exemplar corpora (`FINANCE_PERFORMANCE`, `SALES_PIPELINE`, `INVENTORY_HEALTH`, `HR_WORKFORCE`, `PROCUREMENT_VENDORS`, `EXECUTIVE_OVERVIEW`) and selects intent by cosine similarity (threshold `0.08`).
- **RBAC Data Redaction**: Before executing queries against ORM tables, the assistant verifies `TenantContext` permissions (`finance.coa:read`, `sales.crm:read`, `inventory:read`, `hrm.employee:read`, `procurement.pr:create`). Unauthorized domains are omitted explicitly in the returned summary.

## 2. Intelligent Demand Forecasting (`forecasting_service.py`)
- Aggregates historical `SalesOrderLine` demand per SKU into monthly time series (or synthetic history when evaluating cold-start simulation).
- Fits linear time-trend + month-of-year seasonal decomposition via NumPy/Scikit-learn (`Ridge` / linear regression + residuals) to output forward demand horizons, confidence bounds, reorder urgency, and MAE/RMSE backtest error vs actuals.

## 3. Predictive Financial Analytics (`intelligence_service.py`)
- Fits linear cash-flow trajectory regression over posted AR/AP and net ledger inflows/outflows to project future cash runway.
- Flags expense spikes (`z-score`) and checks active department/account `BudgetAllocation` burn rates against elapsed fiscal year progress to warn on projected budget overruns.

## 4. Smart Inventory Optimization (`forecasting_service.py`)
- Cross-references `StockLevel`, recent outward `StockMovement` velocity, warehouse capacity limits, and `reorder_level` thresholds.
- Classifies SKUs into **Shortage Risk**, **Overstocked**, **Slow-Moving** (zero recent issues despite positive stock), and **Healthy** cohorts with recommended safety stock and reorder quantities.

## 5. Employee Performance Intelligence (`intelligence_service.py`)
- Evaluates objective, auditable indicators (`AttendanceRecord` hours/overtime, `PerformanceReview` historical ratings, `ProjectTask` workload allocation, `Employee.skills_json` vs active training programs).
- Designed strictly as **decision-support recommendations** (training programs and workload balancing suggestions) rather than automated adverse employment decisions.

## 6. Intelligent Vendor Risk Analysis (`intelligence_service.py`)
- Scores each supplier transparently on on-time delivery ratio across PO/GRN timestamps, QC defect rejection rate, reliability score trends, and spend concentration.

## 7. Business Anomaly Detection (`anomaly_executive_service.py`)
- Applies a hybrid detector combining **Median Absolute Deviation (MAD) modified Z-score** (`threshold = 3.0`) with **Scikit-learn `IsolationForest`** (`contamination = 0.15`, `random_state = 42`) across:
  - Posted Journal Entry totals
  - Inventory Stock Movement quantity swings
  - Purchase Order & Sales Order value outliers
- Persists verifiable evidence JSON into `ai_anomaly_alerts`.

## 8. Executive Decision Intelligence (`anomaly_executive_service.py`)
- Consolidates 90-day P&L margins, multi-branch staffing and warehouse comparisons, anomaly counts, and optionally renders base64 Matplotlib executive performance PNG charts directly in-process.
