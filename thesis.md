% 多模态行为感知的在线课程异常检测平台
% 朱晨
% 2026年6月

# Abstract
With the rapid expansion of remote learning, safeguarding online course integrity has become critical. This paper presents an anomaly detection platform tailored for online learning environments. It adopts a software engineering lifecycle approach, from requirement analysis through deployment, ensuring traceability and maintainability. The platform captures multi-modal interaction data, transforms sequences of operations into normalized features, and employs a lightweight LSTM-attention model for scoring behavioral anomalies. The system prioritizes modularity, leveraging API gateway services and a centralized orchestration of observability components. Experimental validation demonstrates the model's effectiveness on synthesized user logs, while the operational pipeline supports alerting and reporting for teaching administrators.

# Keywords
Online learning; anomaly detection; software engineering lifecycle; LSTM attention; observability

# 1 Introduction
The globalization of education and the accelerating adoption of MOOCs have brought significant flexibility, but also new integrity challenges. Malicious or accidental deviations in learner behavior can distort performance evaluation and resource allocation. This project, titled "Multi-modal Behavior-aware Anomaly Detection Platform for Online Courses," responds to that demand by combining data engineering, machine learning, and software architecture best practices. Inspired by the software engineering lifecycle, the platform is articulated across requirements, architecture, implementation, testing, and deployment, providing a coherent artifact for both academic purposes and future productization.

# 2 Requirements Analysis
## 2.1 Functional Requirements
1. Real-time collection of interaction events (page views, clicks, video play, focus shifts) from learners.
2. Configuration-based transformation to turn raw logs into sequences suitable for learning.
3. Anomaly scoring service that rates sessions using a neural architecture and exposes REST endpoints.
4. Role-based dashboards for administrators to monitor flagged sessions and adjust rules.
5. Export capabilities for reports in Excel or PDF.

## 2.2 Non-functional & Quality Requirements
- Scalability: support at least 500 concurrent sessions.
- Latency: scoring API response latency under 400 ms.
- Observability: retain logs in Elasticsearch/InfluxDB, feed alerts into PagerDuty/email.
- Security: JWT authentication and RBAC enforced on all APIs.
- Maintainability: layered codebase (frontend, API gateway, services, data pipelines).

# 3 System Architecture
Figure 3-1 illustrates the overall solution: a Vue-powered front end, a FastAPI gateway, backend services (ingestion, orchestration, model inference, reporting), and persistent storage (MySQL, Redis, object storage). Authentication flows via LDAP/JWT with RBAC enforcement.

# 4 Design and Implementation
## 4.1 Data Engineering
The platform ingests JSON-formatted activity logs, normalizes timestamps, and maps each event to a vector using a configurable schema. A Redis-based queue buffers tasks before they are consumed by GPU-friendly processors. Data is split by session and aggregated into fixed-length sequences, padded or truncated to maintain batch consistency.

## 4.2 Machine Learning Module
An LSTM-attention net consumes the generated sequences. The attention layer highlights unusual spikes in keystroke intervals or rapid navigation. Output anomaly scores are calibrated using historical averages; scores above a threshold trigger alerts that persist in Elasticsearch for auditing.

## 4.3 API and Service Layer
FastAPI exposes endpoints such as `/api/login`, `/api/tasks`, `/api/anomalies`, `/api/exports`. Background worker services subscribe to Redis to process tasks, call the ML module, and persist results into MySQL. Monitoring services aggregate logs through Prometheus exporters.

## 4.4 Front-end and User Roles
Vue + Element Plus provide dashboards for config admins, operation staff, business users, and auditors. Super admins can adjust rules; ops users review pipeline health; auditors download reports.

# 5 Testing Strategy
Unit tests cover data normalization, transformer mapping, and API permissions. Integration tests simulate user submission flows; anomaly scoring is verified via synthetic sequences. Load testing uses Locust to target the scoring API with 1000 concurrent sessions.

# 6 Deployment and Operations
The system is containerized (Docker Compose) with Nginx reverse proxy. Tasks run in Kubernetes CronJobs; logs ship to Elasticsearch and alerts are delivered through webhook integrations. Exported files land in `exports/` and are retained for 90 days.

# 7 Discussion and Future Work
The current design supports extensibility: new sensors (webcam gaze, mic sentiment) can join the preprocessor, and the attention-based detector can be replaced with a transformer if latency budgets allow. A planned addition is multi-tenancy controls for different institutions.

# References
[1] G. Zhang, et al., "Anomaly Detection for MOOCs," IEEE Transactions on Learning Technologies, 2022.
[2] F. Chollet, *Deep Learning with Python*, Manning, 2018.
[3] FastAPI documentation, https://fastapi.tiangolo.com
