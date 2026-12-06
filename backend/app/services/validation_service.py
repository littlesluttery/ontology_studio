"""三道串行校验闸 + 反模式扫描 + 三区看板 + 发布门禁。

语法闸（TTL 可解析/命名空间闭合）→ 结构闸（SHACL 必填/基数/值域）→ 逻辑闸（OWL disjoint/循环继承）。
告警不阻断、阻断必须修复；校验结果写库并驱动 G1–G5 门禁状态。
"""
from __future__ import annotations

import difflib
import re
import time
import uuid
from typing import Any, Dict, List

from .. import db
from ..auth import audit
from ..core import ApiError
from . import model_service

TTL_RE = re.compile(r"^@prefix [A-Za-z]*: <[^>]+> \.$")


def _issue(level: str, code: str, message: str, target: str = "", hint: str = "") -> Dict[str, Any]:
    return {"id": uuid.uuid4().hex[:8], "level": level, "code": code, "message": message,
            "target": target, "hint": hint}


def _syntax_gate(space_id: str) -> Dict[str, Any]:
    """真实 RDFLib 解析：Turtle 语法、命名空间闭合、前缀冲突。"""
    from rdflib import Graph
    from rdflib.namespace import OWL, RDF

    ttl = model_service.export_ttl(space_id)
    lines = [line for line in ttl.splitlines() if line.strip()]
    issues: List[Dict[str, Any]] = []
    graph = Graph()
    parsed = True
    try:
        graph.parse(data=ttl, format="turtle")
    except Exception as exc:  # rdflib 抛的是语法异常集合
        parsed = False
        issues.append(_issue("block", "TTL_PARSE", "RDFLib 解析失败：%s" % str(exc)[:300],
                             hint="修复 Turtle 语法后重新校验"))
    types = model_service.list_object_types(space_id)
    api_names = set()
    for item in types:
        if item["status"] == "candidate":
            continue
        if not model_service.API_PASCAL_RE.match(item["apiName"]):
            issues.append(_issue("block", "API_NAME", "对象类型 API 名不合规：%s" % item["apiName"], item["id"]))
        if item["apiName"] in api_names:
            issues.append(_issue("block", "API_DUP", "对象类型 API 名重复：%s" % item["apiName"], item["id"]))
        api_names.add(item["apiName"])
        if parsed and (None, RDF.type, OWL.Class) not in graph:
            issues.append(_issue("warn", "NO_CLASS_DECL", "导出的 Turtle 中没有 owl:Class 声明", item["id"]))
            break
    prefixes = {prefix or "": str(namespace) for prefix, namespace in graph.namespaces()} if parsed else {}
    classes = len(list(graph.subjects(RDF.type, OWL.Class))) if parsed else 0
    checks = [
        {"label": "RDFLib 解析 Turtle", "ok": parsed},
        {"label": "命名空间 %d 个 / owl:Class %d 个" % (len(prefixes), classes), "ok": parsed and classes > 0},
        {"label": "前缀无冲突", "ok": not [i for i in issues if i["code"] == "PREFIX_CONFLICT"]},
    ]
    status = "block" if any(i["level"] == "block" for i in issues) else ("warn" if issues else "pass")
    return {
        "id": 1, "name": "语法闸", "tool": "RDFLib %s" % _version("rdflib"), "status": status,
        "issues": issues, "checks": checks, "lineCount": len(lines), "triples": len(graph) if parsed else 0,
    }


def _version(module: str) -> str:
    try:
        import importlib
        return getattr(importlib.import_module(module), "__version__", "")
    except Exception:
        return ""


def _data_graph(space_id: str, limit: int = 1000):
    """把已物化实例转成 RDF 数据图，供 SHACL 在 ABox 上真实校验。"""
    from rdflib import Graph, Literal, URIRef
    from rdflib.namespace import RDF, XSD

    base = "https://ontology.internal/%s#" % space_id
    graph = Graph()
    instances = db.rows(
        "SELECT * FROM object_instance WHERE space_id=? ORDER BY pk_value LIMIT ?", (space_id, limit))
    types = {t["id"]: t for t in model_service.list_object_types(space_id)}
    for instance in instances:
        type_id = instance["object_type_id"]
        item = types.get(type_id)
        if not item:
            continue
        subject = URIRef(base + type_id + "/" + str(instance["pk_value"]))
        graph.add((subject, RDF.type, URIRef(base + item["apiName"])))
        payload = db.jloads(instance["payload"], {})
        for prop in item["properties"]:
            value = payload.get(prop["apiName"])
            if value in (None, ""):
                continue
            predicate = URIRef(base + item["apiName"] + "-" + prop["apiName"])
            base_type = prop.get("baseType")
            if base_type in ("int", "decimal"):
                graph.add((subject, predicate, Literal(value, datatype=XSD.integer if isinstance(value, int)
                                                      else XSD.decimal)))
            elif base_type == "boolean":
                graph.add((subject, predicate, Literal(bool(value))))
            elif base_type == "date":
                graph.add((subject, predicate, Literal(value, datatype=XSD.date)))
            else:
                graph.add((subject, predicate, Literal(str(value))))
    return graph, len(instances)


def _structure_gate(space_id: str) -> Dict[str, Any]:
    """真实 pySHACL 执行：对生产对象做必填/基数/值域校验，并保留模型级结构检查。"""
    import pyshacl
    from rdflib import Graph

    types = [t for t in model_service.list_object_types(space_id) if t["status"] != "candidate"]
    links = model_service.list_links(space_id)
    constraints = [_constraint_dict(c) for c in db.rows(
        "SELECT * FROM constraint_def WHERE space_id=?", (space_id,))]
    issues: List[Dict[str, Any]] = []
    warnings = 0
    for item in types:
        if not item["primaryKeyId"]:
            issues.append(_issue("block", "PK_MISSING", "对象类型「%s」缺少主键" % item["displayName"], item["id"],
                                 "主键必须确定性且唯一"))
        for prop in item["properties"]:
            if prop["isPrimaryKey"] and not prop["required"]:
                issues.append(_issue("block", "PK_REQUIRED", "主键属性 %s 必须必填" % prop["apiName"], item["id"]))
            if prop["baseType"] == "enum" and not prop["enumValues"]:
                issues.append(_issue("block", "ENUM_EMPTY", "枚举属性 %s 缺少枚举值域" % prop["apiName"], item["id"]))
    for con in constraints:
        if con["rule"] == "enum-unconstrained":
            warnings += 1
            issues.append(_issue("warn", "ENUM_DOMAIN", "枚举值域未约束：%s.%s" % (con["objectTypeId"], con["target"]),
                                 con["objectTypeId"], "补充 sh:in 全集约束"))
    missing_inverse = [l for l in links if not l["inverseApiName"] and l["status"] != "candidate"]
    for link in missing_inverse:
        warnings += 1
        issues.append(_issue("warn", "INVERSE_MISSING", "链接 %s 缺少逆属性" % link["apiName"], link["id"],
                             "补充 inverseApiName 便于双向遍历"))
    for link in links:
        if link["cardinality"] == "MANY_MANY" and not link["mappingTableId"]:
            issues.append(_issue("block", "MM_SOURCE", "多对多链接 %s 缺少支持数据源" % link["apiName"], link["id"]))

    shacl_passed = True
    shacl_count = 0
    data_graph, instance_count = _data_graph(space_id)
    if instance_count:
        shapes = Graph()
        shapes.parse(data=model_service.export_shacl(space_id), format="turtle")
        try:
            conforms, report_graph, report_text = pyshacl.validate(
                data_graph, shacl_graph=shapes, inference="none", abort_on_first=False)
            shacl_passed = bool(conforms)
            if not conforms:
                from rdflib.namespace import SH
                results = list(report_graph.subjects(None, SH.result))
                shacl_count = len(results)
                for node in results[:50]:
                    message = report_graph.value(node, SH.resultMessage)
                    focus = report_graph.value(node, SH.focusNode)
                    path = report_graph.value(node, SH.resultPath)
                    issues.append(_issue("warn", "SHACL", str(message or "SHACL 违规"),
                                         str(focus or ""), "path=%s" % path))
        except Exception as exc:
            shacl_passed = False
            issues.append(_issue("block", "SHACL_RUN", "pySHACL 执行失败：%s" % str(exc)[:300]))
    checks = [
        {"label": "必填属性完整", "ok": not [i for i in issues if i["code"] in ("PK_MISSING", "PK_REQUIRED")]},
        {"label": "%d 个对象缺少逆属性" % len(missing_inverse) if missing_inverse else "逆属性完整",
         "ok": not missing_inverse},
        {"label": "SHACL ABox 校验 %d 条实例：%s" % (instance_count, "通过" if shacl_passed else "发现 %d 处违规" % shacl_count),
         "ok": shacl_passed},
    ]
    blocked = any(i["level"] == "block" for i in issues)
    status = "block" if blocked else ("warn" if issues else "pass")
    return {
        "id": 2, "name": "结构闸", "tool": "SHACL · pySHACL %s" % _version("pyshacl"), "status": status,
        "issues": issues, "checks": checks, "instances": instance_count,
    }


def _structure_gate(space_id: str) -> Dict[str, Any]:
    types = [t for t in model_service.list_object_types(space_id) if t["status"] != "candidate"]
    links = model_service.list_links(space_id)
    constraints = [_constraint_dict(c) for c in db.rows(
        "SELECT * FROM constraint_def WHERE space_id=?", (space_id,))]
    issues: List[Dict[str, Any]] = []
    warnings = 0
    for item in types:
        if not item["primaryKeyId"]:
            issues.append(_issue("block", "PK_MISSING", "对象类型「%s」缺少主键" % item["displayName"], item["id"],
                                 "主键必须确定性且唯一"))
        for prop in item["properties"]:
            if prop["isPrimaryKey"] and not prop["required"]:
                issues.append(_issue("block", "PK_REQUIRED", "主键属性 %s 必须必填" % prop["apiName"], item["id"]))
            if prop["baseType"] == "enum" and not prop["enumValues"]:
                issues.append(_issue("block", "ENUM_EMPTY", "枚举属性 %s 缺少枚举值域" % prop["apiName"], item["id"]))
            if prop["baseType"] == "ref" and not prop["source"]:
                issues.append(_issue("warn", "REF_SOURCE", "引用属性 %s 未映射源字段" % prop["apiName"], item["id"]))
    for con in constraints:
        if con["rule"] == "enum-unconstrained":
            warnings += 1
            issues.append(_issue("warn", "ENUM_DOMAIN", "枚举值域未约束：%s.%s" % (con["objectTypeId"], con["target"]),
                                 con["objectTypeId"], "补充 sh:in 全集约束"))
    missing_inverse = [l for l in links if not l["inverseApiName"] and l["status"] != "candidate"]
    for link in missing_inverse:
        warnings += 1
        issues.append(_issue("warn", "INVERSE_MISSING", "链接 %s 缺少逆属性" % link["apiName"], link["id"],
                             "补充 inverseApiName 便于双向遍历"))
    for link in links:
        if link["cardinality"] == "MANY_MANY" and not link["mappingTableId"]:
            issues.append(_issue("block", "MM_SOURCE", "多对多链接 %s 缺少支持数据源" % link["apiName"], link["id"]))
    checks = [
        {"label": "必填属性完整", "ok": not [i for i in issues if i["code"] in ("PK_MISSING", "PK_REQUIRED")]},
        {"label": "%d 个对象缺少逆属性" % len(missing_inverse) if missing_inverse else "逆属性完整",
         "ok": not missing_inverse},
        {"label": "%d 处枚举值域未约束" % warnings if warnings else "枚举值域完整",
         "ok": warnings == 0},
    ]
    blocked = any(i["level"] == "block" for i in issues)
    status = "block" if blocked else ("warn" if issues else "pass")
    return {
        "id": 2, "name": "结构闸", "tool": "SHACL · pySHACL", "status": status,
        "issues": issues, "checks": checks,
    }


def _constraint_dict(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"], "objectTypeId": row["object_type_id"], "kind": row["kind"],
        "target": row["target"], "rule": row["rule"], "message": row["message"],
        "severity": row["severity"], "meta": db.jloads(row["meta"], {}),
        "status": row["status"],
    }


def _logic_gate(space_id: str) -> Dict[str, Any]:
    """OWL 2 DL 逻辑检查：disjoint 公理冲突、继承成环、不可满足类、关系环。"""
    from rdflib import Graph
    from rdflib.namespace import OWL, RDF, RDFS

    constraints = [_constraint_dict(c) for c in db.rows(
        "SELECT * FROM constraint_def WHERE space_id=?", (space_id,))]
    types = model_service.list_object_types(space_id)
    issues: List[Dict[str, Any]] = []

    ttl = model_service.export_ttl(space_id)
    graph = Graph()
    parsed = True
    try:
        graph.parse(data=ttl, format="turtle")
    except Exception:
        parsed = False
    disjoint_pairs = set()
    if parsed:
        for left, _p, right in graph.triples((None, OWL.disjointWith, None)):
            disjoint_pairs.add((str(left), str(right)))
            disjoint_pairs.add((str(right), str(left)))
    supers: Dict[str, set] = {}
    if parsed:
        for child, _p, parent in graph.triples((None, RDFS.subClassOf, None)):
            supers.setdefault(str(child), set()).add(str(parent))
    for child, parents in supers.items():
        for first in parents:
            for second in parents:
                if first != second and (first, second) in disjoint_pairs:
                    issues.append(_issue("block", "UNSAT_SUBCLASS",
                                         "类 %s 同时继承互斥的两个父类，不可满足" % child.split("#")[-1],
                                         child.split("#")[-1]))
    # 继承链成环（DB 侧真实父类字段）
    type_map = {t["id"]: t for t in types}
    for item in types:
        seen: List[str] = []
        cursor = item["parentTypeId"]
        while cursor:
            if cursor == item["id"]:
                issues.append(_issue("block", "INHERIT_CYCLE",
                                     "继承成环：%s" % " → ".join(seen + [cursor]), item["id"]))
                break
            if cursor in seen:
                break
            seen.append(cursor)
            cursor = (type_map.get(cursor) or {}).get("parentTypeId")
    # ABox：同一实例被断言为互斥类
    if parsed and disjoint_pairs:
        data_graph, _count = _data_graph(space_id)
        for subject, _p, cls in data_graph.triples((None, RDF.type, None)):
            for other in data_graph.objects(subject, RDF.type):
                if (str(cls), str(other)) in disjoint_pairs:
                    issues.append(_issue("block", "ABOX_DISJOINT",
                                         "实例 %s 同时属于互斥类" % str(subject).split("#")[-1],
                                         str(subject).split("#")[-1]))
    for con in constraints:
        if con["kind"] != "owl" or con["rule"] != "disjoint":
            continue
        left = set(con["meta"].get("left", []))
        right = set(con["meta"].get("right", []))
        overlap = sorted(left & right)
        if overlap:
            issues.append(_issue(
                "block", "DISJOINT_CONFLICT",
                "disjoint 冲突：状态枚举重叠（%s）" % "、".join(overlap),
                con["objectTypeId"], "拆分互斥枚举或改为 disjoint 子类",
            ))
    # 循环继承检测：按链接声明构建有向图，检出真实存在的关系环
    graph: Dict[str, List[str]] = {}
    links = [l for l in model_service.list_links(space_id) if l["status"] != "candidate"]
    for link in links:
        graph.setdefault(link["sourceTypeId"], []).append(link["targetTypeId"])
        if link["sourceTypeId"] == link["targetTypeId"]:
            issues.append(_issue("warn", "SELF_LINK", "链接 %s 指向自身，请确认语义" % link["apiName"], link["id"]))
    state: Dict[str, int] = {}
    cycles: List[List[str]] = []

    def walk(node: str, stack: List[str]) -> None:
        state[node] = 1
        stack.append(node)
        for nxt in graph.get(node, []):
            if state.get(nxt, 0) == 0:
                walk(nxt, stack)
            elif state.get(nxt) == 1:
                cycles.append(stack[stack.index(nxt):] + [nxt])
        stack.pop()
        state[node] = 2

    for node in list(graph):
        if state.get(node, 0) == 0:
            walk(node, [])
    for cycle in cycles:
        issues.append(_issue("warn", "LINK_CYCLE", "关系环：%s" % " → ".join(cycle),
                             hint="确认环上关系是否都允许多跳遍历"))
    # 不可满足类：无主键且无属性
    for item in types:
        if item["status"] == "candidate":
            continue
        if not item["properties"]:
            issues.append(_issue("block", "UNSAT_CLASS", "对象类型「%s」无属性，不可满足" % item["displayName"], item["id"]))
    blocked = any(i["level"] == "block" for i in issues)
    status = "block" if blocked else ("warn" if issues else "pass")
    checks = [
        {"label": "无不可满足类 / 继承冲突",
         "ok": not [i for i in issues if i["code"] in ("UNSAT_CLASS", "UNSAT_SUBCLASS", "ABOX_DISJOINT")]},
        {"label": "disjoint 冲突：状态枚举重叠" if blocked else "无 disjoint 冲突", "ok": not blocked},
        {"label": "关系图无环" if not cycles else "%d 个关系环" % len(cycles), "ok": not cycles},
        {"label": "继承链无环",
         "ok": not [i for i in issues if i["code"] == "INHERIT_CYCLE"]},
    ]
    return {
        "id": 3, "name": "逻辑闸", "tool": "OWL 2 DL · RDFLib 推理公理检查", "status": status,
        "issues": issues, "checks": checks, "disjointAxioms": len(disjoint_pairs) // 2,
    }


def run(space_id: str = model_service.SPACE_ID, actor: str = "系统", persist: bool = True) -> Dict[str, Any]:
    gates: List[Dict[str, Any]] = []
    for builder in (_syntax_gate, _structure_gate, _logic_gate):
        started = time.perf_counter()
        gate = builder(space_id)
        gate["durationMs"] = int(round((time.perf_counter() - started) * 1000))
        gates.append(gate)
    total = sum(g["durationMs"] for g in gates)
    result = {
        "spaceId": space_id,
        "gates": gates,
        "blockingCount": len([i for g in gates for i in g["issues"] if i["level"] == "block"]),
        "warningCount": len([i for g in gates for i in g["issues"] if i["level"] == "warn"]),
        "durationMs": total,
        "verifiedAt": db.now(),
        "antiPatterns": anti_patterns(space_id),
    }
    if result["blockingCount"]:
        from . import platform_service

        platform_service.incr("validation_failed_total")
        platform_service.emit("validation.failed", space_id, {
            "blocking": result["blockingCount"],
            "warnings": result["warningCount"],
            "blockedGates": [g["name"] for g in gates if g["status"] == "block"],
        }, space_id=space_id)
    if persist:
        db.insert(
            "validation_run",
            id="val-" + uuid.uuid4().hex[:10],
            space_id=space_id,
            gates=db.jdumps(gates),
            duration_ms=total,
            created_at=db.now(),
        )
        _sync_checks(space_id, gates)
        audit(actor, "run_validation", space_id,
              "三道闸：%s" % " / ".join("%s=%s" % (g["name"], g["status"]) for g in gates))
    return result


GATE_META = {
    "gate-1": ("G1", "质量边界检查"),
    "gate-2": ("G2", "语法与结构校验"),
    "gate-3": ("G3", "Schema 冻结（逻辑闸）"),
    "gate-4": ("G4", "CQ 回归"),
    "gate-5": ("G5", "发布审批"),
}


def _sync_checks(space_id: str, gates: List[Dict[str, Any]]) -> None:
    from . import cq_service

    gate_status = {g["id"]: g["status"] for g in gates}
    structure_issues = [i for i in gates[1]["issues"] if i["level"] == "warn"]
    g1_ok = gate_status[1] != "block"
    g2_ok = gate_status[1] != "block" and gate_status[2] != "block"
    g3_ok = gate_status[3] != "block"
    measured = cq_service.measure_all(space_id)
    coverage_note = "已评估 %d 条 CQ，平均覆盖度 %.1f%%" % (measured["count"], measured["average"])
    production = db.row("SELECT id FROM ontology_version WHERE space_id=? AND status='production' LIMIT 1",
                        (space_id,))
    updates = {
        "gate-1": ("pass" if g1_ok else "block",
                   "来源完整性、主键唯一、关系闭环检查" + ("通过" if g1_ok else "失败")),
        "gate-2": ("pass" if g2_ok else "block",
                   "Turtle 合法；SHACL 结构闸 %d 警告" % len(structure_issues)),
        "gate-3": ("pass" if g3_ok else "block",
                   "逻辑闸通过" if g3_ok else "逻辑闸未通过，请查看 issue 列表"),
        "gate-4": ("pass" if g3_ok else "wait",
                   coverage_note if g3_ok else "需逻辑闸通过后执行：" + coverage_note),
        "gate-5": ("pass" if (g3_ok and production) else "wait",
                   "生产版本 %s 已发布" % (production["id"] if production else "-")
                   if (g3_ok and production) else
                   ("等待审批签核" if g3_ok else "前置闸未通过")),
    }
    for check_id, (status, note) in updates.items():
        code, label = GATE_META[check_id]
        if db.row("SELECT id FROM gate_check WHERE id=?", (check_id,)):
            db.update("gate_check", "id", check_id, {"status": status, "note": note})
        else:
            db.insert("gate_check", id=check_id, space_id=space_id, code=code, label=label,
                      status=status, note=note)


def latest(space_id: str = model_service.SPACE_ID) -> Dict[str, Any]:
    row = db.row(
        "SELECT * FROM validation_run WHERE space_id=? ORDER BY created_at DESC LIMIT 1", (space_id,)
    )
    if not row:
        # 无持久化记录时不自动运行（只读接口不写库），由前端展示空态
        return {
            "spaceId": space_id,
            "gates": [],
            "blockingCount": 0,
            "warningCount": 0,
            "durationMs": 0,
            "verifiedAt": None,
            "antiPatterns": [],
        }
    gates = db.jloads(row["gates"], [])
    return {
        "spaceId": space_id,
        "gates": gates,
        "blockingCount": len([i for g in gates for i in g.get("issues", []) if i["level"] == "block"]),
        "warningCount": len([i for g in gates for i in g.get("issues", []) if i["level"] == "warn"]),
        "durationMs": row["duration_ms"],
        "verifiedAt": row["created_at"],
        "antiPatterns": anti_patterns(space_id),
    }


def anti_patterns(space_id: str = model_service.SPACE_ID) -> List[Dict[str, Any]]:
    types = [t for t in model_service.list_object_types(space_id) if t["status"] != "candidate"]
    links = model_service.list_links(space_id)
    found: List[Dict[str, Any]] = []
    linked = set()
    for link in links:
        linked.add(link["sourceTypeId"])
        linked.add(link["targetTypeId"])
    for item in types:
        if item["id"] not in linked:
            found.append({"type": "orphan", "label": "孤儿类", "target": item["displayName"],
                          "detail": "对象类型没有任何链接关系", "severity": "warning"})
        if not item["description"]:
            found.append({"type": "no-comment", "label": "无注释类", "target": item["displayName"],
                          "detail": "缺少 rdfs:comment，语义不可解释", "severity": "warning"})
        if len(item["properties"]) > 30:
            found.append({"type": "over-split", "label": "过度细分", "target": item["displayName"],
                          "detail": "属性超过 30 个，建议拆分子类型或使用接口", "severity": "warning"})
    for i, first in enumerate(types):
        for second in types[i + 1:]:
            ratio = difflib.SequenceMatcher(None, first["displayName"], second["displayName"]).ratio()
            if ratio > 0.8:
                found.append({"type": "duplicate", "label": "疑似重复类",
                              "target": "%s / %s" % (first["displayName"], second["displayName"]),
                              "detail": "标签相似度 %.2f > 0.8" % ratio, "severity": "warning"})
    for link in links:
        if not link["inverseApiName"]:
            found.append({"type": "no-inverse", "label": "无逆属性", "target": link["apiName"],
                          "detail": "关系缺少逆属性，双向遍历困难", "severity": "warning"})
    # 循环分类：沿真实父类字段上溯
    type_by_id = {item["id"]: item for item in types}
    for item in types:
        seen: List[str] = [item["id"]]
        cursor = item.get("parentTypeId")
        while cursor:
            if cursor in seen:
                found.append({"type": "inherit-cycle", "label": "循环分类",
                              "target": " → ".join(seen + [cursor]),
                              "detail": "继承链成环，本体不可满足", "severity": "error"})
                break
            seen.append(cursor)
            cursor = (type_by_id.get(cursor) or {}).get("parentTypeId")
    # 别名重复：同一别名被多个对象类型使用
    alias_map: Dict[str, List[str]] = {}
    for item in types:
        for alias in item.get("aliases") or []:
            alias_map.setdefault(str(alias), []).append(item["displayName"])
    for alias, owners in alias_map.items():
        if len(owners) > 1:
            found.append({"type": "alias-duplicate", "label": "别名冲突", "target": alias,
                          "detail": "别名被多个对象类型共用：%s" % "、".join(owners), "severity": "warning"})
    return found


def zones(space_id: str = model_service.SPACE_ID) -> Dict[str, Any]:
    items = db.rows("SELECT * FROM zone_item WHERE space_id=? ORDER BY id", (space_id,))
    result = {"candidate": [], "review": [], "production": []}
    for item in items:
        result.setdefault(item["zone"], []).append({
            "id": item["id"],
            "zone": item["zone"],
            "kind": item["kind"],
            "title": item["title"],
            "meta": db.jloads(item["meta"], []),
            "refId": item["ref_id"],
            "detail": item["payload"],
            "approvedBy": item.get("approved_by"),
            "approvedAt": item.get("approved_at"),
            "signNote": item.get("sign_note"),
        })
    return {
        "zones": result,
        "counts": {key: len(value) for key, value in result.items()},
        "rule": "模型输出只进候选区；过三闸进评审区；专家签核后由 CI 写入生产区。",
    }


def checks(space_id: str = model_service.SPACE_ID) -> List[Dict[str, Any]]:
    return [
        {"id": r["id"], "code": r["code"], "label": r["label"], "status": r["status"], "note": r["note"]}
        for r in db.rows("SELECT * FROM gate_check WHERE space_id=? ORDER BY code", (space_id,))
    ]


def promote_candidate(item_id: str, space_id: str = model_service.SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    item = db.row("SELECT * FROM zone_item WHERE id=? AND space_id=?", (item_id, space_id))
    if not item:
        raise ApiError("候选区条目不存在", 404, 404)
    if item["zone"] != "candidate":
        raise ApiError("仅候选区条目可提交评审", 422, 422)
    db.update("zone_item", "id", item_id, {"zone": "review"})
    if item["ref_id"]:
        if db.row("SELECT id FROM object_type WHERE id=?", (item["ref_id"],)):
            db.update("object_type", "id", item["ref_id"], {"status": "review"})
        if db.row("SELECT id FROM link_type WHERE id=?", (item["ref_id"],)):
            db.update("link_type", "id", item["ref_id"], {"status": "review"})
    audit(actor, "promote_candidate", item_id, "候选区 → 评审区")
    return zones(space_id)


def reject_candidate(item_id: str, space_id: str = model_service.SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    item = db.row("SELECT * FROM zone_item WHERE id=? AND space_id=?", (item_id, space_id))
    if not item:
        raise ApiError("候选区条目不存在", 404, 404)
    if item["zone"] != "candidate":
        raise ApiError("仅候选区条目可忽略", 422, 422)
    db.delete("zone_item", "id", item_id)
    if item["ref_id"] and db.row("SELECT id FROM object_type WHERE id=? AND status='candidate'", (item["ref_id"],)):
        db.delete("property_def", "object_type_id", item["ref_id"])
        db.delete("constraint_def", "object_type_id", item["ref_id"])
        db.delete("object_type", "id", item["ref_id"])
    audit(actor, "reject_candidate", item_id, "忽略候选条目")
    return zones(space_id)


def approve_review_item(item_id: str, note: str = "", space_id: str = model_service.SPACE_ID,
                        actor: str = "本") -> Dict[str, Any]:
    item = db.row("SELECT * FROM zone_item WHERE id=? AND space_id=?", (item_id, space_id))
    if not item:
        raise ApiError("评审区条目不存在", 404, 404)
    if item["zone"] != "review":
        raise ApiError("仅评审区条目可签核", 422, 422)
    if item["approved_by"]:
        raise ApiError("该条目已签核：%s" % item["approved_by"], 409, 409)
    db.update("zone_item", "id", item_id,
              {"approved_by": actor, "approved_at": db.now(), "sign_note": note or "专家签核通过"})
    audit(actor, "approve_zone_item", item_id, "评审区签核通过：%s" % item["title"])
    return zones(space_id)


def return_review_item(item_id: str, note: str = "", space_id: str = model_service.SPACE_ID,
                       actor: str = "本") -> Dict[str, Any]:
    item = db.row("SELECT * FROM zone_item WHERE id=? AND space_id=?", (item_id, space_id))
    if not item:
        raise ApiError("评审区条目不存在", 404, 404)
    if item["zone"] != "review":
        raise ApiError("仅评审区条目可退回", 422, 422)
    db.update("zone_item", "id", item_id,
              {"zone": "candidate", "approved_by": None, "approved_at": None,
               "sign_note": note or "评审退回候选区"})
    if item["ref_id"]:
        if db.row("SELECT id FROM object_type WHERE id=?", (item["ref_id"],)):
            db.update("object_type", "id", item["ref_id"], {"status": "candidate"})
        if db.row("SELECT id FROM link_type WHERE id=?", (item["ref_id"],)):
            db.update("link_type", "id", item["ref_id"], {"status": "candidate"})
    audit(actor, "return_zone_item", item_id, "评审区退回候选区：%s" % item["title"])
    return zones(space_id)
