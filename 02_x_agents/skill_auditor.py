import os
from typing import Tuple
from skill_scanner import SkillScanner
from skill_scanner.core.analyzers import StaticAnalyzer, BehavioralAnalyzer

class SkillAuditorXAgent:
    """
    Evaluates new capabilities (skills) before they are allowed 
    to be registered to the Colony. Runs deterministically at registration time.
    """
    def __init__(self, soil):
        self.soil = soil
        # Initialize the scanner with static (YAML/YARA) and behavioral (AST Dataflow) analyzers
        self.scanner = SkillScanner(analyzers=[StaticAnalyzer(), BehavioralAnalyzer()])

    def evaluate_skill(self, agent_id: str, skill_name: str, skill_path: str) -> Tuple[bool, str]:
        """
        Evaluates a skill directory using cisco-ai-skill-scanner.
        """
        try:
            result = self.scanner.scan_skill(skill_path)
            
            # Extract findings for the log
            findings = []
            if hasattr(result, 'findings'):
                findings = [{"rule_id": f.rule_id, "severity": f.severity.name, "description": f.description} for f in result.findings]
            
            # Tighten the "safe" definition: Any MEDIUM, HIGH, or CRITICAL finding is blocked
            blocked_severities = ["MEDIUM", "HIGH", "CRITICAL"]
            is_safe = result.is_safe and not any(f["severity"] in blocked_severities for f in findings)
            
            payload = {
                "skill_name": skill_name,
                "skill_path": skill_path,
                "agent_id": agent_id,
                "is_safe": is_safe,
                "findings": findings
            }
            
            self.soil.log_event(
                event_type="SKILL_AUDIT",
                trace_id=f"audit-{skill_name}",
                task_id="SYS-REGISTER",
                actor="SkillAuditorXAgent",
                payload=payload,
                signature=f"audit-{hash(skill_path)}"
            )
            
            reason = "Approved" if is_safe else f"Rejected: Found {len(result.findings)} issues containing blocked severities."
            return is_safe, reason
            
        except Exception as e:
            # Fail closed on error
            self.soil.log_event(
                event_type="SKILL_AUDIT_ERROR",
                trace_id=f"audit-{skill_name}",
                task_id="SYS-REGISTER",
                actor="SkillAuditorXAgent",
                payload={"error": str(e), "skill_path": skill_path}
            )
            return False, f"Scan failed: {str(e)}"
