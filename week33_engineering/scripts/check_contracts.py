"""Check operation IDs, response schemas, auth declarations, and doc parity."""

import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from api_lab.app import app


def contract_issues(schema: dict[str, Any]) -> list[str]:
    issues = []
    operation_ids = []
    schemes = schema.get("components", {}).get("securitySchemes", {})
    if "APIKeyHeader" not in schemes:
        issues.append("API key security scheme is missing")

    for route, methods in schema.get("paths", {}).items():
        for method, operation in methods.items():
            if method.lower() not in {"get", "post", "patch", "delete", "put"}:
                continue
            operation_id = operation.get("operationId")
            if not operation_id:
                issues.append(f"{method.upper()} {route}: operationId is missing")
            else:
                operation_ids.append(operation_id)
            if not operation.get("security"):
                issues.append(f"{method.upper()} {route}: auth requirement is missing")
            success_responses = [
                response for code, response in operation.get("responses", {}).items()
                if code.startswith("2")
            ]
            if not success_responses:
                issues.append(f"{method.upper()} {route}: success response is missing")
            if any(not isinstance(response, dict) for response in success_responses):
                issues.append(f"{method.upper()} {route}: response schema is malformed")
            for response in success_responses:
                if response.get("description") is None:
                    issues.append(f"{method.upper()} {route}: response description is missing")
                content = response.get("content", {})
                if "204" not in operation.get("responses", {}) and not content:
                    issues.append(f"{method.upper()} {route}: response content schema is missing")

    if len(operation_ids) != len(set(operation_ids)):
        issues.append("operationIds are not unique")
    return issues


def runtime_signature(schema: dict[str, Any]) -> dict[str, Any]:
    signature = {}
    for path, methods in schema.get("paths", {}).items():
        signature[path] = {}
        for method, operation in methods.items():
            if method.lower() not in {"get", "post", "patch", "delete", "put"}:
                continue
            signature[path][method] = {
                "operationId": operation.get("operationId"),
                "security": operation.get("security"),
                "responses": operation.get("responses"),
                "parameters": operation.get("parameters"),
                "requestBody": operation.get("requestBody"),
            }
    return signature


def compare_to_runtime(documented: dict[str, Any], live: dict[str, Any]) -> list[str]:
    if runtime_signature(documented) != runtime_signature(live):
        return ["documented operations do not match the live app contract"]
    return []


def check_all() -> dict[str, Any]:
    live = app.openapi()
    result = {"versions": {}, "document_runtime_mismatch_detected": False}
    for version in ("v1", "v2"):
        path = ROOT / "docs" / "openapi" / f"openapi_{version}.json"
        documented = json.loads(path.read_text(encoding="utf-8"))
        expected_paths = {
            route: methods for route, methods in live["paths"].items()
            if route.startswith(f"/api/{version}/")
        }
        version_live = {**live, "paths": expected_paths}
        issues = contract_issues(documented)
        issues.extend(compare_to_runtime(documented, version_live))
        result["versions"][version] = {"path_count": len(documented["paths"]), "issues": issues, "valid": not issues}

    injected = json.loads(json.dumps(live))
    first_path = next(iter(injected["paths"]))
    first_method = next(iter(injected["paths"][first_path]))
    injected["paths"][first_path][first_method]["responses"].pop("200", None)
    result["document_runtime_mismatch_detected"] = bool(compare_to_runtime(injected, live))
    result["valid"] = all(item["valid"] for item in result["versions"].values()) and result["document_runtime_mismatch_detected"]
    return result


if __name__ == "__main__":
    result = check_all()
    report_path = ROOT / "docs" / "contract_check.json"
    report_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["valid"] else 1)
