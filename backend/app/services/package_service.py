"""模型资产打包（FR-1.6）：zip 导出 / 导入，支持内部 JSON 与 OWL(TTL) 两种装载路径。

TTL 导入只解析本平台导出的 OWL 子集（类、属性、domain/range）；由于 TTL 不携带映射键，
链接不自动落地，按 skipped 如实回报，绝不猜测。
"""
from __future__ import annotations

import io
import re
import zipfile
from typing import Any, Dict, List

from .. import db
from ..auth import audit
from ..core import ApiError
from . import model_service

XSD_TO_BASE = {
    "xsd:string": "string", "xsd:integer": "int", "xsd:decimal": "decimal",
    "xsd:date": "date", "xsd:boolean": "boolean", "xsd:anyURI": "media", "owl:Thing": "ref",
}
BLOCK_SPLIT = re.compile(r"\n\s*\n")
CLASS_RE = re.compile(r"^:([\w\-]+)\s+a\s+owl:Class\s*;?(.*)$", re.S)
PROP_RE = re.compile(r"^:([\w\-]+)\s+a\s+owl:(DatatypeProperty|ObjectProperty)\s*;?(.*)$", re.S)


def _manifest(space_id: str, model: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "format": "ontology-studio.model-package",
        "formatVersion": 1,
        "spaceId": space_id,
        "spaceName": model["space"]["name"],
        "workingVersion": model["space"].get("workingVersion"),
        "objectTypes": len(model["objectTypes"]),
        "properties": sum(len(t["properties"]) for t in model["objectTypes"]),
        "links": len(model["links"]),
        "interfaces": len(model.get("interfaces") or []),
        "constraints": len(model.get("constraints") or []),
        "exportedAt": db.now(),
        "files": ["manifest.json", "model.json", "model.ttl", "shapes.ttl", "README.md"],
    }


def export_package(space_id: str = model_service.SPACE_ID) -> Dict[str, Any]:
    model = model_service.build_model(space_id)
    manifest = _manifest(space_id, model)
    readme = (
        "# 模型资产包（%s）\n\n"
        "- model.json：内部模型全量（对象类型/属性/链接/接口/约束），可回灌本平台；\n"
        "- model.ttl：OWL 2 视图，可导入 Protégé 等工具；\n"
        "- shapes.ttl：SHACL 数据质量闸门；\n"
        "- 导入一律进候选区（candidate），需过三道闸与人工审批后才可发布。\n"
        % model["space"]["name"])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr("manifest.json", db.jdumps(manifest))
        bundle.writestr("model.json", db.jdumps(model))
        bundle.writestr("model.ttl", model_service.export_ttl(space_id))
        bundle.writestr("shapes.ttl", model_service.export_shacl(space_id))
        bundle.writestr("README.md", readme)
    content = buffer.getvalue()
    audit("导出", "export_model_package", space_id,
          "打包 %d 个对象类型、%d 条链接" % (manifest["objectTypes"], manifest["links"]))
    name = "%s-%s.modelpkg.zip" % (space_id, (model["space"].get("workingVersion") or "v1").strip())
    return {"filename": name, "content": content, "manifest": manifest, "sizeBytes": len(content)}


def _parse_ttl_value(block: str, key: str) -> str:
    match = re.search(r'%s\s+"([^"]*)"' % key, block)
    return match.group(1) if match else ""


def parse_ttl_owl(text: str) -> Dict[str, Any]:
    """解析本平台导出的 OWL/TTL 子集为 import_json 可消费的结构。"""
    if "@prefix" not in text or "owl:Class" not in text:
        raise ApiError("TTL 中未发现 owl:Class，无法识别为本平台模型导出格式", 422, 422)
    types: Dict[str, Dict[str, Any]] = {}
    pending_props: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for block in BLOCK_SPLIT.split(text.strip()):
        block = block.strip()
        if not block or block.startswith("#") or "@prefix" in block:
            continue
        class_hit = CLASS_RE.match(block)
        if class_hit:
            name = class_hit.group(1)
            body = class_hit.group(2)
            types[name] = {
                "apiName": name,
                "displayName": _parse_ttl_value(body, "rdfs:label") or name,
                "description": _parse_ttl_value(body, "rdfs:comment"),
                "properties": [],
            }
            parent = re.search(r"rdfs:subClassOf\s+:([\w\-]+)", body)
            if parent:
                types[name]["parentApiName"] = parent.group(1)
            continue
        prop_hit = PROP_RE.match(block)
        if prop_hit:
            full = prop_hit.group(1)
            kind = prop_hit.group(2)
            body = prop_hit.group(3)
            domain = re.search(r"rdfs:domain\s+:([\w\-]+)", body)
            if not domain:
                skipped.append({"item": full, "reason": "缺少 rdfs:domain，无法归属对象类型"})
                continue
            range_match = re.search(r"rdfs:range\s+([\w:]+)", body)
            pending_props.append({
                "owner": domain.group(1), "apiName": full, "kind": kind,
                "label": _parse_ttl_value(body, "rdfs:label") or full,
                "range": range_match.group(1) if range_match else "xsd:string",
            })
            continue
        if "owl:disjointWith" in block or "owl:ObjectProperty" in block:
            skipped.append({"item": block.split()[0] if block else "?", "reason": "链接/公理需人工在建模工作台配置"})
    for prop in pending_props:
        owner = types.get(prop["owner"])
        if not owner:
            skipped.append({"item": prop["apiName"], "reason": "domain 对象类型不在包内"})
            continue
        api_name = prop["apiName"]
        prefix = prop["owner"] + "-"
        if not api_name.startswith(prefix):
            skipped.append({"item": api_name, "reason": "属性命名不符合「类型-属性」约定"})
            continue
        base = XSD_TO_BASE.get(prop["range"], "string")
        if prop["kind"] == "ObjectProperty":
            base = "ref"
        owner["properties"].append({
            "apiName": api_name[len(prefix):], "label": prop["label"],
            "baseType": base, "required": False,
        })
    return {"objectTypes": list(types.values()), "links": [], "skipped": skipped}


def import_package(filename: str, content: bytes, space_id: str = model_service.SPACE_ID,
                   actor: str = "本") -> Dict[str, Any]:
    if not content:
        raise ApiError("资产包为空", 422, 422)
    if len(content) > 50 * 1024 * 1024:
        raise ApiError("资产包超过 50MB 上限", 413, 413)
    mode = "json"
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as bundle:
            names = set(bundle.namelist())
            if "model.json" in names:
                payload = db.jloads(bundle.read("model.json").decode("utf-8"), {})
            elif "model.ttl" in names:
                mode = "ttl"
                payload = parse_ttl_owl(bundle.read("model.ttl").decode("utf-8"))
            else:
                raise ApiError("资产包缺少 model.json / model.ttl", 422, 422)
    except zipfile.BadZipFile:
        raise ApiError("不是合法的 zip 资产包", 422, 422)
    result = model_service.import_json(payload, space_id, actor)
    if mode == "ttl":
        result.setdefault("skipped", []).extend(payload.get("skipped") or [])
    result["mode"] = mode
    result["filename"] = filename
    audit(actor, "import_model_package", space_id,
          "导入资产包 %s（%s）：新建 %d 个类型" % (filename, mode, len(result["createdObjectTypes"])))
    return result
