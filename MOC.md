# 知识库总览

本文件是知识库的全局入口，只负责导航，不重复保存各主题的正文。

## 规则与说明

- [[AI_CONTEXT|知识库 AI 使用说明]]：目录职责、内容类型和维护原则。
- [[ADR_RULES|ADR 记录规则]]：长期架构决策的格式与状态约束。
- [[GIT_COMMIT_RULES|Git 提交规则]]：知识库和项目提交规范。
- [[LOG|知识库修改日志]]：知识库内容变更的增量记录。

## 内容入口

- [[Projects/README|项目资料]]：项目设计、方案和架构决策。
- [[Worklog/README|工作记录]]：按日和按月维护的开发工作记录。
- [[AI/README|AI 资源]]：可复用的提示词、技能和专题知识资料。

## 技术指南

- [[Guides/Backend/消息队列Worker与异步任务进度机制|消息队列、Worker与异步任务进度机制]]：消费者与执行进程、回调分工、业务进度、重试幂等及前端状态恢复。
- [[Guides/WSL/WSL备份与迁移操作指南|WSL 备份与迁移操作指南]]：个人环境的具体路径、备份步骤、恢复验证和测试副本清理。
- [[Guides/WSL/WSL环境备份与迁移-技术博客|WSL 环境备份与迁移技术博客]]：适合分享的通用文章，使用示例名称和路径说明完整迁移流程。

- [[Guides/WSL/Caddy多实例监控与WSL本机网络访问|Caddy 多实例监控与 WSL 本机网络访问]]：管理端口复用排查、按 PID 采集、服务运维及回环与防火墙边界。
- [[Guides/Docker/Windows家庭相册与影视库部署手册|Windows 家庭相册与影视库部署手册]]：Docker Desktop + WSL2 部署 Immich 与 Jellyfin、手机访问、NVIDIA 转码及备份恢复；待实机验收。

## 项目知识地图

- [[Projects/ICCE/MOC|ICCE 项目知识地图]]：画布、详情页、协作、视口、性能和架构决策。
- [[Projects/LowCode/MOC|LowCode 项目知识地图]]：低代码项目的技术选型、架构和目录设计。
- [[Projects/fastapi-skeleton/MOC|FastAPI 骨架项目知识地图]]：FastAPI 骨架项目的分层架构、质量门禁和 ADR 记录。
- [[Projects/DistShip/MOC|DistShip 项目知识地图]]：静态前端项目本地构建、SSH 增量部署与开源计划。
- [[Projects/Expo/MOC|Expo 学习项目知识地图]]：Expo 启动连接、iOS 真机调试、版本兼容性排查和开发构建学习计划。
- [[Projects/jd-ui/MOC|jd-ui 项目知识地图]]：通用前端 UI、工具库及关系树选择组件设计资料。
- [[Projects/jdec-platform-v1/MOC|jdec-platform-v1 项目知识地图]]：JDEC 模块化平台的项目概览、数据引擎和参与开发资料。

- [[Projects/jd-yw-bigscreen/MOC|jd-yw-bigscreen 项目知识地图]]：运维中心大屏功能优化需求分析、源码线索和待确认事项。

- [[Projects/jd-hr/MOC|jd-hr 项目知识地图]]：员工信息登记单字段取值与离职原因规则。

## 新增内容流程

```text
外部资料 → 来源摘要与知识整理 → 项目设计或 AI 资源 → 已确认的长期决策
```

新增内容前先搜索已有文档；外部观点、实验和待核实信息不能直接写成已接受的架构决策。
