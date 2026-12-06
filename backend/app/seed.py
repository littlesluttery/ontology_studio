"""建模配置初始化（不含任何业务数据）。

只写入：本体空间、对象类型/属性/链接、接口、函数、操作、约束、CQ 定义、登录用户。
实例、事实、指标、执行记录、通知、活动、装配对话、知识文档等业务数据一律不写，
全部由真实数据源经「连接 → 映射 → 构建」链路产生；没有数据源时页面显示空态。
"""
from __future__ import annotations

import json
from typing import Any, Dict, List

from . import db

SPACE_ID = "supply-chain"
POLICE_SPACE_ID = "police-case"

BUSINESS_TABLES = (
    "object_instance", "fact", "metric", "zone_item", "ontology_version", "gate_check",
    "datasource", "field_mapping", "knowledge_doc", "source_ref", "knowledge_message",
    "execution_record", "idempotency", "assembly_message", "activity",
    "notification", "audit_log", "validation_run",
)

# 旧版种子数据的特征：inst-1 实例或 1.2 亿指标，仅用于识别并清理历史假数据
LEGACY_SIGNATURES = (
    "SELECT 1 FROM object_instance WHERE id='inst-1'",
    "SELECT 1 FROM metric WHERE key='instances' AND value='1.2亿'",
)


def _j(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _ins(table: str, **data: Any) -> None:
    db.insert(table, data)


def _props(type_id: str, items: List[Dict[str, Any]]) -> None:
    for index, item in enumerate(items):
        _ins(
            "property_def",
            id=item.get("id") or "{t}-{a}".format(t=type_id, a=item["api_name"]),
            object_type_id=type_id,
            api_name=item["api_name"],
            display_name=item.get("display_name", item["api_name"]),
            base_type=item.get("base_type", "string"),
            required=1 if item.get("required") else 0,
            is_shared=1 if item.get("is_shared") else 0,
            is_primary_key=1 if item.get("is_primary_key") else 0,
            is_title_key=1 if item.get("is_title_key") else 0,
            source_column=item.get("source_column"),
            enum_values=_j(item["enum_values"]) if item.get("enum_values") else None,
            min_value=item.get("min_value"),
            max_value=item.get("max_value"),
            description=item.get("description"),
            sort_order=item.get("sort_order", index),
        )


OBJECT_TYPES = [
    {
        "id": "contract", "api_name": "Contract", "display_name": "合同", "plural_name": "合同列表",
        "description": "采购合同主数据，是违约、交付与付款的语义锚点。",
        "icon": "contract", "groups": ["采购域", "核心主数据"],
        "primary_key_id": "contract-contract_id", "title_key_id": "contract-title",
        "backing_datasource_id": None, "status": "production", "x": 80, "y": 240,
    },
    {
        "id": "supplier", "api_name": "Supplier", "display_name": "供应商", "plural_name": "供应商列表",
        "description": "合格供应商名录，含信用评级与地区。",
        "icon": "supplier", "groups": ["采购域"],
        "primary_key_id": "supplier-supplier_id", "title_key_id": "supplier-name",
        "backing_datasource_id": None, "status": "production", "x": 400, "y": 90,
    },
    {
        "id": "purchase-order", "api_name": "PurchaseOrder", "display_name": "采购订单", "plural_name": "采购订单列表",
        "description": "合同驱动的采购订单，关联物料与交付记录。",
        "icon": "order", "groups": ["采购域"],
        "primary_key_id": "purchase-order-order_id", "title_key_id": "purchase-order-order_id",
        "backing_datasource_id": None, "status": "production", "x": 400, "y": 360,
    },
    {
        "id": "material", "api_name": "Material", "display_name": "物料", "plural_name": "物料列表",
        "description": "物料主数据，支撑多供应商比价与缺货分析。",
        "icon": "material", "groups": ["采购域", "主数据"],
        "primary_key_id": "material-material_id", "title_key_id": "material-name",
        "backing_datasource_id": None, "status": "production", "x": 720, "y": 60,
    },
    {
        "id": "delivery-record", "api_name": "DeliveryRecord", "display_name": "交付记录", "plural_name": "交付记录列表",
        "description": "订单交付事实，含交付时间与数量，用于履约率统计。",
        "icon": "delivery", "groups": ["履约域"],
        "primary_key_id": "delivery-record-delivery_id", "title_key_id": "delivery-record-delivery_id",
        "backing_datasource_id": None, "status": "production", "x": 720, "y": 330,
    },
    {
        "id": "breach-event", "api_name": "BreachEvent", "display_name": "违约事件", "plural_name": "违约事件列表",
        "description": "合同违约事实，来源采购管理办法 3.2 与供应商管理办法 5.1。",
        "icon": "breach", "groups": ["履约域", "风险域"],
        "primary_key_id": "breach-event-breach_id", "title_key_id": "breach-event-breach_id",
        "backing_datasource_id": None, "status": "production", "x": 720, "y": 520,
    },
]

CANDIDATE_TYPES = [
    {
        "id": "payment-term", "api_name": "PaymentTerm", "display_name": "付款条件", "plural_name": "付款条件列表",
        "description": "AI 依据《采购管理办法》3.2 抽取的候选对象类型，待人工确认。",
        "icon": "candidate", "groups": ["AI 候选"],
        "primary_key_id": "payment-term-term_id", "title_key_id": "payment-term-term_id",
        "backing_datasource_id": None, "status": "candidate", "x": 400, "y": 540,
    },
    {
        "id": "owner", "api_name": "Owner", "display_name": "责任人", "plural_name": "责任人列表",
        "description": "CQ「违约合同由谁负责」驱动产生的候选对象类型。",
        "icon": "candidate", "groups": ["AI 候选"],
        "primary_key_id": "owner-owner_id", "title_key_id": "owner-owner_name",
        "backing_datasource_id": None, "status": "candidate", "x": 720, "y": 200,
    },
]

PROPERTIES = {
    "contract": [
        {"api_name": "contractId", "display_name": "合同编号", "base_type": "string", "required": True, "is_primary_key": True, "source_column": "contract_no"},
        {"api_name": "title", "display_name": "合同名称", "base_type": "string", "required": True, "is_title_key": True, "source_column": "contract_name"},
        {"api_name": "amount", "display_name": "合同金额", "base_type": "decimal", "min_value": 0, "source_column": "total_amount"},
        {"api_name": "status", "display_name": "合同状态", "base_type": "enum", "required": True, "enum_values": ["履行中", "待审批", "已违约", "已归档", "已终止"], "source_column": "status"},
        {"api_name": "signDate", "display_name": "签订日期", "base_type": "date", "source_column": "sign_dt"},
        {"api_name": "effectivePeriod", "display_name": "有效期", "base_type": "date", "is_shared": True, "description": "共享属性：合同/供应商/订单复用"},
        {"api_name": "supplierFk", "display_name": "供应商外键", "base_type": "ref", "source_column": "supplier_id"},
        {"api_name": "paymentTerm", "display_name": "付款条件", "base_type": "string", "description": "账期与付款比例，候选属性待确认"},
    ],
    "supplier": [
        {"api_name": "supplierId", "display_name": "供应商编号", "base_type": "string", "required": True, "is_primary_key": True, "source_column": "supplier_id"},
        {"api_name": "name", "display_name": "供应商名称", "base_type": "string", "required": True, "is_title_key": True, "source_column": "supplier_name"},
        {"api_name": "creditRating", "display_name": "信用评级", "base_type": "enum", "enum_values": ["A", "B", "C"], "source_column": "credit_rating"},
        {"api_name": "region", "display_name": "所在地区", "base_type": "string", "source_column": "region"},
        {"api_name": "effectivePeriod", "display_name": "合作有效期", "base_type": "date", "is_shared": True},
    ],
    "purchase-order": [
        {"api_name": "orderId", "display_name": "订单编号", "base_type": "string", "required": True, "is_primary_key": True, "source_column": "order_no"},
        {"api_name": "qty", "display_name": "采购数量", "base_type": "int", "min_value": 1, "source_column": "qty"},
        {"api_name": "deliveryDate", "display_name": "交付日期", "base_type": "date", "source_column": "delivery_dt"},
        {"api_name": "contractFk", "display_name": "合同外键", "base_type": "ref", "source_column": "contract_no"},
        {"api_name": "materialFk", "display_name": "物料外键", "base_type": "ref", "source_column": "material_id"},
    ],
    "material": [
        {"api_name": "materialId", "display_name": "物料编号", "base_type": "string", "required": True, "is_primary_key": True, "source_column": "material_id"},
        {"api_name": "name", "display_name": "物料名称", "base_type": "string", "required": True, "is_title_key": True, "source_column": "material_name"},
        {"api_name": "spec", "display_name": "规格型号", "base_type": "string", "source_column": "spec"},
        {"api_name": "unit", "display_name": "计量单位", "base_type": "enum", "enum_values": ["件", "吨", "箱"], "source_column": "unit"},
    ],
    "delivery-record": [
        {"api_name": "deliveryId", "display_name": "交付单号", "base_type": "string", "required": True, "is_primary_key": True, "source_column": "delivery_no"},
        {"api_name": "deliveredAt", "display_name": "交付时间", "base_type": "date", "source_column": "delivered_at"},
        {"api_name": "qty", "display_name": "交付数量", "base_type": "int", "min_value": 1, "source_column": "qty"},
        {"api_name": "status", "display_name": "交付状态", "base_type": "enum", "enum_values": ["准时", "逾期", "部分交付"], "source_column": "status"},
        {"api_name": "orderFk", "display_name": "订单外键", "base_type": "ref", "source_column": "order_no"},
    ],
    "breach-event": [
        {"api_name": "breachId", "display_name": "违约事件编号", "base_type": "string", "required": True, "is_primary_key": True, "source_column": "breach_no"},
        {"api_name": "occurredAt", "display_name": "发生时间", "base_type": "date", "source_column": "occurred_at"},
        {"api_name": "reason", "display_name": "违约原因", "base_type": "string", "source_column": "reason"},
        {"api_name": "status", "display_name": "处理状态", "base_type": "enum", "enum_values": ["待认定", "处理中", "已关闭"], "source_column": "status"},
        {"api_name": "contractFk", "display_name": "合同外键", "base_type": "ref", "source_column": "contract_no"},
    ],
    "payment-term": [
        {"api_name": "termId", "display_name": "付款条件编号", "base_type": "string", "required": True, "is_primary_key": True},
        {"api_name": "termDays", "display_name": "账期天数", "base_type": "int", "min_value": 0},
        {"api_name": "ratio", "display_name": "付款比例", "base_type": "decimal", "min_value": 0, "max_value": 100},
        {"api_name": "trigger", "display_name": "触发条件", "base_type": "enum", "enum_values": ["验收后", "预付", "交付后"]},
    ],
    "owner": [
        {"api_name": "ownerId", "display_name": "责任人编号", "base_type": "string", "required": True, "is_primary_key": True},
        {"api_name": "ownerName", "display_name": "责任人姓名", "base_type": "string", "required": True, "is_title_key": True},
        {"api_name": "department", "display_name": "所属部门", "base_type": "string"},
    ],
}

LINKS = [
    {"id": "link-contracts-with", "api_name": "contractsWith", "display_name": "签约供应商", "plural_name": "关联合同",
     "source_type_id": "contract", "target_type_id": "supplier", "cardinality": "MANY_ONE",
     "source_key": "supplierFk", "target_key": "supplierId", "inverse_api_name": "contracts",
     "description": "合同 → 供应商，外键 supplier_id 闭环", "status": "production"},
    {"id": "link-places", "api_name": "places", "display_name": "采购订单", "plural_name": "所属合同",
     "source_type_id": "contract", "target_type_id": "purchase-order", "cardinality": "ONE_MANY",
     "source_key": "contractId", "target_key": "contractFk", "inverse_api_name": None,
     "description": "合同 → 采购订单", "status": "production"},
    {"id": "link-supplies", "api_name": "supplies", "display_name": "供应物料", "plural_name": "供应商",
     "source_type_id": "supplier", "target_type_id": "material", "cardinality": "MANY_MANY",
     "source_key": "supplierId", "target_key": "materialId", "mapping_table_id": "t_supplier_material",
     "inverse_api_name": "suppliedBy", "description": "供应商 ↔ 物料，多对多需数据源中间表支撑", "status": "production"},
    {"id": "link-has-breach", "api_name": "hasBreach", "display_name": "关联违约事件", "plural_name": "所属合同",
     "source_type_id": "contract", "target_type_id": "breach-event", "cardinality": "ONE_MANY",
     "source_key": "contractId", "target_key": "contractFk", "inverse_api_name": "breachOfContract",
     "description": "合同 → 违约事件", "status": "review"},
    {"id": "link-fulfills", "api_name": "fulfills", "display_name": "交付记录", "plural_name": "所属订单",
     "source_type_id": "purchase-order", "target_type_id": "delivery-record", "cardinality": "ONE_MANY",
     "source_key": "orderId", "target_key": "orderFk", "inverse_api_name": None,
     "description": "采购订单 → 交付记录", "status": "production"},
    {"id": "link-has-owner", "api_name": "hasOwner", "display_name": "责任人", "plural_name": "负责的违约事件",
     "source_type_id": "breach-event", "target_type_id": "owner", "cardinality": "MANY_ONE",
     "source_key": "breachId", "target_key": "ownerId", "inverse_api_name": "ownsBreach",
     "description": "违约事件 → 责任人，CQ 覆盖缺口补齐，评审中", "status": "review"},
]

INTERFACES = [
    {"id": "iface-reviewable", "api_name": "ReviewableEntity", "display_name": "可评审实体",
     "description": "抽象对象接口：具备评审状态与评审时间的对象类型可多态复用。",
     "shared_properties": ["reviewStatus", "reviewedAt"], "interface_links": [],
     "implementations": ["contract", "breach-event"], "status": "review"},
    {"id": "iface-effective", "api_name": "EffectivePeriodOwner", "display_name": "有效期实体",
     "description": "功能接口：统一有效期语义，便于跨类型时间查询。",
     "shared_properties": ["effectivePeriod"], "interface_links": [],
     "implementations": ["contract", "supplier"], "status": "production"},
]

FUNCTIONS = [
    {"id": "fn-calc-sla", "api_name": "calcSLA", "display_name": "calcSLA", "language": "typescript",
     "signature": "calcSLA(order: PurchaseOrder): number", "dependencies": ["@foundry/functions-api"],
     "timeout_seconds": 60, "deployment_mode": "serverless",
     "description": "按交付记录计算订单 SLA 达标签比例，供视图派生列使用。", "status": "production"},
    {"id": "fn-contract-risk", "api_name": "computeContractRisk", "display_name": "computeContractRisk",
     "language": "python", "signature": "compute_contract_risk(contract_id: str) -> RiskScore",
     "dependencies": [], "timeout_seconds": 60, "deployment_mode": "deployed",
     "description": "组合合同金额、违约事件与供应商信用评级计算风险分。", "status": "production"},
]

ACTION_TYPES = [
    {"id": "action-change-priority", "api_name": "changeWorkOrderPriority", "display_name": "更改工单优先级",
     "description": "修改工单优先级并通知负责人；仅 pending 状态允许提交。",
     "params": [{"name": "workOrderId", "type": "string", "required": True},
                {"name": "priority", "type": "enum", "options": ["P0", "P1", "P2", "P3"], "required": True}],
     "rules": [{"kind": "modify", "objectType": "work-order", "properties": ["priority"]}],
     "submission_criteria": [{"template": "parameter", "field": "status", "operator": "equals", "value": "pending",
                              "message": "仅 pending 状态工单可修改优先级"}],
     "side_effects": ["通知负责人", "写执行日志"], "permissions": {"execute": ["operations", "agent-service"]},
     "confirmation_required": 0, "risk_level": "medium",
     "binding": {"kind": "http", "method": "POST", "url": ""}, "status": "production"},
    {"id": "action-terminate-contract", "api_name": "terminateContract", "display_name": "发起合同终止",
     "description": "高风险动作：终止违约合同，需二次确认与审批人签核。",
     "params": [{"name": "contractId", "type": "string", "required": True},
                {"name": "reason", "type": "string", "required": True},
                {"name": "approver", "type": "string", "required": True}],
     "rules": [{"kind": "modify", "objectType": "contract", "properties": ["status"]}],
     "submission_criteria": [{"template": "parameter", "field": "status", "operator": "equals", "value": "已违约",
                              "message": "仅违约状态合同可发起终止"}],
     "side_effects": ["通知法务", "同步合同系统", "写审计日志"],
     "permissions": {"execute": ["contract-admin"], "approve": ["legal-reviewer"]},
     "confirmation_required": 1, "risk_level": "high",
     "binding": {"kind": "http", "method": "POST", "url": ""}, "status": "production"},
]

CQS = [
    {"id": "cq-01", "question_text": "违约合同有哪些？分别由谁负责？", "cq_type": "MULTI",
     "linked_elements": ["contract", "breach-event", "owner", "link-has-breach", "link-has-owner"],
     "sparql": "SELECT ?c ?o WHERE { ?c :hasBreach ?b . ?b :hasOwner ?o }",
     "source_requirement": "《采购管理办法》3.2 / 供应商管理办法 5.1"},
    {"id": "cq-02", "question_text": "某供应商近一年履约金额合计？", "cq_type": "AGGREGATE",
     "linked_elements": ["supplier", "contract", "link-contracts-with"],
     "sparql": "SELECT ?s (SUM(?amount) AS ?total) WHERE { ?c :contractsWith ?s . ?c :amount ?amount } GROUP BY ?s",
     "source_requirement": "供应商管理办法 6.3 履约统计"},
    {"id": "cq-03", "question_text": "某个合同的状态是什么？", "cq_type": "SINGLE",
     "linked_elements": ["contract"],
     "sparql": "SELECT ?status WHERE { ?c :status ?status }",
     "source_requirement": "合同管理需求 2.1"},
    {"id": "cq-04", "question_text": "账期超过 90 天的合同是否被禁止？", "cq_type": "CONSTRAINT",
     "linked_elements": ["contract", "payment-term"],
     "sparql": "ASK { ?c :paymentTerm ?p . ?p :termDays ?d . FILTER(?d > 90) }",
     "source_requirement": "采购管理办法 3.2"},
    {"id": "cq-05", "question_text": "哪些物料存在多家供应商？", "cq_type": "AGGREGATE",
     "linked_elements": ["material", "supplier", "link-supplies"],
     "sparql": "SELECT ?m (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s :supplies ?m } GROUP BY ?m HAVING(?n > 1)",
     "source_requirement": "物料主数据管理规范 4.2"},
    {"id": "cq-06", "question_text": "已归档合同能否修改金额？", "cq_type": "CONSTRAINT",
     "linked_elements": ["contract"],
     "sparql": "ASK { ?c :status \"已归档\" . ?c :amount ?a }",
     "source_requirement": "合同管理需求 5.4"},
    {"id": "cq-07", "question_text": "采购订单对应的合同金额是多少？", "cq_type": "SINGLE",
     "linked_elements": ["purchase-order", "contract", "link-places"],
     "sparql": "SELECT ?amount WHERE { ?o :belongsToContract ?c . ?c :amount ?amount }",
     "source_requirement": "采购执行规范 2.2"},
    {"id": "cq-08", "question_text": "某合同下有哪些交付记录？", "cq_type": "MULTI",
     "linked_elements": ["contract", "purchase-order", "delivery-record", "link-places", "link-fulfills"],
     "sparql": "SELECT ?d WHERE { ?c :places ?o . ?o :fulfills ?d }",
     "source_requirement": "履约管理办法 3.1"},
    {"id": "cq-09", "question_text": "交付逾期的订单有哪些？", "cq_type": "MULTI",
     "linked_elements": ["purchase-order", "delivery-record", "link-fulfills"],
     "sparql": "SELECT ?o WHERE { ?o :fulfills ?d . ?d :status \"逾期\" }",
     "source_requirement": "履约管理办法 4.3"},
    {"id": "cq-10", "question_text": "供应商信用评级为 C 的合同总额？", "cq_type": "AGGREGATE",
     "linked_elements": ["supplier", "contract", "link-contracts-with"],
     "sparql": "SELECT (SUM(?a) AS ?total) WHERE { ?s :creditRating \"C\" . ?c :contractsWith ?s . ?c :amount ?a }",
     "source_requirement": "供应商管理办法 6.1"},
    {"id": "cq-11", "question_text": "违约事件平均处理时长？", "cq_type": "AGGREGATE",
     "linked_elements": ["breach-event"],
     "sparql": "SELECT AVG(?d) WHERE { ?b :occurredAt ?s . ?b :closedAt ?e . BIND(?e - ?s AS ?d) }",
     "source_requirement": "季度复盘模板 归档要求"},
    {"id": "cq-12", "question_text": "物料缺货时能否自动触发补货？", "cq_type": "CONSTRAINT",
     "linked_elements": ["material", "purchase-order"],
     "sparql": "ASK { ?m :stockQty ?q . FILTER(?q < 0) }",
     "source_requirement": "库存联动需求 1.4"},
    {"id": "cq-13", "question_text": "合同状态变更是否需要审批？", "cq_type": "CONSTRAINT",
     "linked_elements": ["contract", "action-terminate-contract"],
     "sparql": "ASK { ?a a :ActionType ; :targets :contract }",
     "source_requirement": "合同管理需求 6.2"},
    {"id": "cq-14", "question_text": "哪些合同关联了同一份制度文件？", "cq_type": "MULTI",
     "linked_elements": ["contract"],
     "sparql": "SELECT ?c WHERE { ?c :governedBy ?policy }",
     "source_requirement": "采购管理办法 3.2"},
    {"id": "cq-15", "question_text": "近三年供应商数量变化趋势？", "cq_type": "AGGREGATE",
     "linked_elements": ["supplier"],
     "sparql": "SELECT ?y (COUNT(?s) AS ?n) WHERE { ?s :onboardAt ?d } GROUP BY YEAR(?d)",
     "source_requirement": "供应商管理办法 2.3"},
    {"id": "cq-16", "question_text": "采购订单金额是否超过合同金额？", "cq_type": "CONSTRAINT",
     "linked_elements": ["purchase-order", "contract", "link-places"],
     "sparql": "ASK { ?o :belongsToContract ?c . ?o :amount ?oa . ?c :amount ?ca . FILTER(?oa > ?ca) }",
     "source_requirement": "采购执行规范 4.1"},
    {"id": "cq-17", "question_text": "某个物料的所有供应商联系方式？", "cq_type": "MULTI",
     "linked_elements": ["material", "supplier", "link-supplies"],
     "sparql": "SELECT ?s ?phone WHERE { ?s :supplies ?m . ?s :contactPhone ?phone }",
     "source_requirement": "供应商管理办法 7.2"},
    {"id": "cq-18", "question_text": "合同终止后关联采购订单如何处置？", "cq_type": "MULTI",
     "linked_elements": ["contract", "purchase-order", "link-places"],
     "sparql": "SELECT ?o WHERE { ?c :status \"已终止\" . ?c :places ?o }",
     "source_requirement": "合同管理需求 6.5"},
]


def purge_legacy_business_data() -> bool:
    """清理历史版本写入的假业务数据（仅在检测到旧种子特征时执行）。"""
    if not any(db.row(sql) for sql in LEGACY_SIGNATURES):
        return False
    for table in BUSINESS_TABLES:
        db.execute("DELETE FROM {t}".format(t=table))
    # 旧版本植入的人为 disjoint 冲突不属于真实模型，一并清理
    db.execute("DELETE FROM constraint_def WHERE id='con-4' AND rule='disjoint'")
    return True


def _seed_model() -> None:
    _ins(
        "ontology_space",
        id=SPACE_ID,
        name="供应链协同本体",
        org_id="demo-org",
        visibility="private",
        owner_group="ontology-governance",
        current_version_id=None,
        production_version_no=None,
        description="采购合同、供应商、订单、物料、交付与违约的一体化语义底座，覆盖四大中心端到端链路。",
        created_at=db.now(),
        updated_at=db.now(),
    )

    for item in OBJECT_TYPES + CANDIDATE_TYPES:
        _ins(
            "object_type",
            id=item["id"],
            space_id=SPACE_ID,
            api_name=item["api_name"],
            display_name=item["display_name"],
            plural_name=item["plural_name"],
            description=item["description"],
            icon=item["icon"],
            groups=_j(item["groups"]),
            primary_key_id=item["primary_key_id"],
            title_key_id=item["title_key_id"],
            backing_datasource_id=item["backing_datasource_id"],
            status=item["status"],
            x=item["x"],
            y=item["y"],
            created_at=db.now(),
            updated_at=db.now(),
        )
        _props(item["id"], PROPERTIES[item["id"]])

    constraints = [
        ("con-1", "contract", "shacl", "amount", "min 0", "合同金额不得为负", "active", "error", None),
        ("con-2", "contract", "shacl", "status", "required", "合同状态必填", "active", "error", None),
        ("con-3", "contract", "shacl", "status", "enum-unconstrained", "枚举值域未约束（status 未绑定 sh:in 全集）",
         "active", "warning", {"enumValues": ["履行中", "待审批", "已违约", "已归档", "已终止"]}),
        ("con-5", "supplier", "shacl", "name", "required", "供应商名称必填", "active", "error", None),
        ("con-6", "breach-event", "shacl", "status", "required", "违约事件处理状态必填", "active", "error", None),
    ]
    for cid, ot, kind, target, rule, message, status, severity, meta in constraints:
        _ins(
            "constraint_def",
            id=cid,
            space_id=SPACE_ID,
            object_type_id=ot,
            kind=kind,
            target=target,
            rule=rule,
            message=message,
            status=status,
            severity=severity,
            meta=_j(meta) if meta else None,
        )

    for link in LINKS:
        _ins(
            "link_type",
            id=link["id"],
            space_id=SPACE_ID,
            api_name=link["api_name"],
            display_name=link["display_name"],
            plural_name=link.get("plural_name"),
            source_type_id=link["source_type_id"],
            target_type_id=link["target_type_id"],
            cardinality=link["cardinality"],
            source_key=link.get("source_key"),
            target_key=link.get("target_key"),
            mapping_table_id=link.get("mapping_table_id"),
            inverse_api_name=link.get("inverse_api_name"),
            description=link.get("description"),
            status=link.get("status", "production"),
        )

    for iface in INTERFACES:
        _ins(
            "interface_def",
            id=iface["id"],
            space_id=SPACE_ID,
            api_name=iface["api_name"],
            display_name=iface["display_name"],
            description=iface["description"],
            shared_properties=_j(iface["shared_properties"]),
            interface_links=_j(iface["interface_links"]),
            implementations=_j(iface["implementations"]),
            status=iface["status"],
        )

    for fn in FUNCTIONS:
        _ins(
            "function_def",
            id=fn["id"],
            space_id=SPACE_ID,
            api_name=fn["api_name"],
            display_name=fn["display_name"],
            language=fn["language"],
            signature=fn["signature"],
            dependencies=_j(fn["dependencies"]),
            timeout_seconds=fn["timeout_seconds"],
            deployment_mode=fn["deployment_mode"],
            description=fn["description"],
            status=fn["status"],
        )

    for act in ACTION_TYPES:
        _ins(
            "action_type",
            id=act["id"],
            space_id=SPACE_ID,
            api_name=act["api_name"],
            display_name=act["display_name"],
            description=act["description"],
            params=_j(act["params"]),
            rules=_j(act["rules"]),
            submission_criteria=_j(act["submission_criteria"]),
            side_effects=_j(act["side_effects"]),
            permissions=_j(act["permissions"]),
            confirmation_required=act["confirmation_required"],
            risk_level=act["risk_level"],
            binding=_j(act["binding"]),
            status=act["status"],
        )

    for cq in CQS:
        _ins(
            "competency_question",
            id=cq["id"],
            space_id=SPACE_ID,
            question_text=cq["question_text"],
            cq_type=cq["cq_type"],
            linked_elements=_j(cq["linked_elements"]),
            coverage_score=0,
            sparql=cq.get("sparql"),
            path=_j([]),
            suggestion=None,
            source_requirement=cq.get("source_requirement"),
            created_at=db.now(),
        )

    _ins(
        "user_account",
        id="u-1",
        name="本",
        title="本体工程师 · 治理委员会",
        avatar="本",
        roles=_j(["ontology-owner", "ontology-editor", "reviewer", "agent-engineer"]),
        permissions=_j([
            "edit:ontology", "edit:model", "approve:publish", "execute:action", "read:sensitive",
            "zone:write:candidate", "zone:write:review", "zone:write:production",
        ]),
    )


LAYERS = [
    ("layer-ui", 1, "UI / UE 规范", "企业组件库 · 布局 · 交互规范 · 主题令牌",
     "Vue 3 + Element Plus + Design Tokens", "ready", {"tokens": "tokens.css", "components": 16}),
    ("layer-ontology", 2, "本体模型", "对象类型 / 链接 / 接口 / 函数 / 操作 / CQ",
     "Ontology v2.x", "ready", {}),
    ("layer-base", 3, "技术底座", "FastAPI 控制平面 + 运行平面，SQLite 持久化",
     "FastAPI + Uvicorn + SQLite", "ready", {"replaceable": True}),
    ("layer-arch", 4, "技术架构", "分层架构 · RBAC · X-Trace-Id · 内网部署",
     "BFF + RBAC + Trace", "ready", {"deploy": "内网单机"}),
]

MCP_SERVICES = [
    ("mcp-modeling", "建模 MCP", "modeling", "running", "http://mcp-modeling.internal/sse", 8,
     "面向 AI 开发工具：本体发现、语义导航、受控编辑；写操作只进候选区。"),
    ("mcp-business", "业务本体 MCP", "business", "running", "http://mcp-business.internal/sse", 12,
     "面向智能体：真实对象查询、函数、预定义 Action；执行需授权与审计。"),
]

MCP_TOOLS = {
    "mcp-modeling": [
        ("listOntologies", "列出本体空间", "read"),
        ("getObjectTypes", "列出对象类型", "read"),
        ("getObjectTypeSchema", "获取对象类型 Schema", "read"),
        ("proposeProperty", "提议新增属性", "candidate-write"),
        ("proposeLink", "提议新增链接", "candidate-write"),
        ("propose_object_class", "提议新增对象类", "candidate-write"),
        ("validateModel", "运行三道校验闸", "read"),
        ("checkCqCoverage", "评估 CQ 覆盖度", "read"),
    ],
    "mcp-business": [
        ("search_objects", "对象搜索", "read"),
        ("get_object", "对象详情", "read"),
        ("traverse_links", "关系遍历", "read"),
        ("query_object_set", "对象集查询", "read"),
        ("invoke_function", "调用函数", "execute"),
        ("list_actions", "列出可用 Action", "read"),
        ("propose_action", "提出行动提议", "write"),
        ("execute_action", "执行 Action（需授权）", "execute"),
        ("get_operation_status", "查询 operation_id 状态", "read"),
        ("reconcile_operation", "对账未知行动", "execute"),
        ("extract_objects", "文档抽取候选对象", "candidate-write"),
        ("semantic_search", "向量语义检索", "read"),
    ],
}


def ensure_config() -> None:
    """补齐结构性配置（装配层/MCP 契约），与业务数据无关，可重复执行。"""
    if db.row("SELECT id FROM constraint_def WHERE id='con-4' AND rule='disjoint'"):
        db.execute("DELETE FROM constraint_def WHERE id='con-4'")
    if db.counts("assembly_layer") == 0:
        for lid, seq, name, desc, tech, status, config in LAYERS:
            payload = dict(config)
            if lid == "layer-ontology":
                payload = {
                    "objectTypes": db.counts("object_type", "status<>'candidate'"),
                    "links": db.counts("link_type"),
                    "actions": db.counts("action_type"),
                    "functions": db.counts("function_def"),
                    "cqs": db.counts("competency_question"),
                }
            _ins("assembly_layer", id=lid, seq=seq, name=name, description=desc, tech=tech,
                 status=status, config=_j(payload))
    if db.counts("mcp_service") == 0:
        for sid, name, scope, status, endpoint, tool_count, note in MCP_SERVICES:
            _ins("mcp_service", id=sid, name=name, scope=scope, status=status, endpoint=endpoint,
                 note=note, tool_count=tool_count)
        for service_id, tools in MCP_TOOLS.items():
            for index, (tool_name, display, permission) in enumerate(tools):
                _ins("mcp_tool", id="tool-%s-%02d" % (service_id.split("-")[1][:1], index),
                     service_id=service_id, name=tool_name, display_name=display,
                     input_schema=_j({"type": "object", "properties": {"ontologyId": {"type": "string"}}}),
                     output_schema=_j({"type": "object"}), permission=permission, audited=1,
                     description="MCP 工具：%s" % display)


def ensure_police_space() -> None:
    """指南示例空间：预置空空间，模型由用户按指南步骤自行建立。"""
    if db.row("SELECT id FROM ontology_space WHERE id=? OR name LIKE '%公安案件侦查%'",
              (POLICE_SPACE_ID,)):
        return
    _ins(
        "ontology_space",
        id=POLICE_SPACE_ID,
        name="公安案件侦查本体",
        org_id="demo-org",
        visibility="private",
        owner_group="ontology-governance",
        current_version_id=None,
        production_version_no=None,
        description="案件 / 嫌疑人 / 警情 / 涉案物品的侦查语义底座，配合 sample-data/police 示例数据使用。",
        created_at=db.now(),
        updated_at=db.now(),
    )


def seed_if_empty() -> bool:
    db.get_conn()
    purged = purge_legacy_business_data()
    empty = db.counts("ontology_space") == 0
    with db._lock:
        if empty:
            _seed_model()
        ensure_police_space()
        ensure_config()
    return purged or empty
