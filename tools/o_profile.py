#!/usr/bin/env python3
"""O1/O2: расширенный профиль инструментов для локальных моделей (шим Ollama и llama.cpp)."""
import json, os, re, shutil, subprocess, sys, time

REGISTRY = """access_probe add_intel attack_script authn_test bash business_test ci_audit cipipe cloud_audit cloud_get_context cloud_record_asset cloud_record_edge cloud_record_exposure containerhook crypto_probe csrf_extract cve_lookup ebpf edit enrich_vulnerability ensure_tools error_probe generate_report get_coverage_notes glob graphql_introspect grep hackbrowser http_replay http_replay_raw http_smuggling iachook identity_probe iis_tilde inject_probe k8s_audit kubehook linuxhook list_loaded_tools llmhook load_tools login_probe machook memory_context memory_read memory_search memory_write methodology_status misconfig_test oob_check oob_generate propose_escalation question read recon_test record_coverage_note report_vulnerability scope_check session_probe skill ssrf_test task todowrite tool_search triage_vulnerability unload_tools update_vrt_check vortex_cross_role vortex_errors vortex_functions vortex_inject_points vortex_inspect vortex_leads vortex_objects vortex_probe vortex_query vortex_tech_playbook vortex_untested vortex_where_value web_action web_get_detail web_get_page_state web_get_request_detail web_get_session_context web_get_vuln_detail web_get_vulnerabilities web_update_credential web_update_credential_claims web_write_function web_write_object web_write_object_value web_write_role webfetch winhook write""".split()

CORE = {"bash", "read", "write", "edit", "glob", "grep", "webfetch", "todowrite", "question", "task", "skill"}
REPORT = {"report_vulnerability", "triage_vulnerability", "generate_report", "enrich_vulnerability",
          "update_vrt_check", "record_coverage_note", "get_coverage_notes"}
META = {"scope_check", "methodology_status", "propose_escalation", "tool_search", "load_tools",
        "unload_tools", "list_loaded_tools", "ensure_tools"}
NET = {"oob_generate", "oob_check", "http_replay", "http_replay_raw", "attack_script", "cve_lookup"}
SPECIAL = {"csrf_extract", "http_smuggling", "graphql_introspect", "iis_tilde"}
VORTEX = {"vortex_inspect", "vortex_probe", "vortex_query", "vortex_inject_points",
          "vortex_untested", "vortex_leads", "vortex_tech_playbook", "vortex_cross_role"}
WEB = {"hackbrowser", "web_action", "web_get_detail", "web_get_page_state", "web_get_request_detail",
       "web_get_session_context", "web_get_vuln_detail", "web_get_vulnerabilities"}


def build():
    keep = []
    for n in REGISTRY:
        if n in CORE | REPORT | META | NET | SPECIAL | VORTEX | WEB:
            keep.append(n)
        elif n.endswith("_test") or n.endswith("_probe"):
            keep.append(n)
    return sorted(set(keep))


def main():
    names = build()
    dropped = sorted(set(REGISTRY) - set(names))
    print(f"keep={len(names)} drop={len(dropped)}")
    print("KEEP:", ",".join(names))
    print("DROP:", ",".join(dropped))
    return names


if __name__ == "__main__":
    main()
