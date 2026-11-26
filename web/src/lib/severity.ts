/**
 * Shared severity styling and descriptions across ThreatCard and ThreatDetailModal.
 */

export interface SeverityBadgeStyle {
  text: string;
  classes: string;
}

export interface SeverityDetailStyle {
  label: string;
  color: string;
  meterBg: string;
  desc: string;
}

export function getSeverityBadgeStyle(sev: number): SeverityBadgeStyle {
  if (sev >= 9) {
    return {
      text: `CRITICAL ${sev}/10`,
      classes: "bg-red-500/20 text-red-400 border-red-500/40 animate-pulse",
    };
  }
  if (sev >= 7) {
    return {
      text: `HIGH ${sev}/10`,
      classes: "bg-orange-500/20 text-orange-400 border-orange-500/40",
    };
  }
  if (sev >= 4) {
    return {
      text: `MEDIUM ${sev}/10`,
      classes: "bg-amber-500/20 text-amber-400 border-amber-500/40",
    };
  }
  return {
    text: `LOW ${sev}/10`,
    classes: "bg-blue-500/20 text-blue-400 border-blue-500/40",
  };
}

export function getSeverityDetailStyle(sev: number): SeverityDetailStyle {
  if (sev >= 9) {
    return {
      label: `CRITICAL ZERO-DAY (${sev}/10)`,
      color: "text-red-400 bg-red-950/60 border-red-500/40",
      meterBg: "bg-red-500",
      desc: "Active exploitation in the wild, widespread ransomware, or unauthenticated RCE.",
    };
  }
  if (sev >= 7) {
    return {
      label: `HIGH THREAT LEVEL (${sev}/10)`,
      color: "text-orange-400 bg-orange-950/60 border-orange-500/40",
      meterBg: "bg-orange-500",
      desc: "High severity vulnerability, active privilege escalation, or confirmed malware campaign.",
    };
  }
  if (sev >= 4) {
    return {
      label: `MEDIUM THREAT LEVEL (${sev}/10)`,
      color: "text-amber-400 bg-amber-950/60 border-amber-500/40",
      meterBg: "bg-amber-500",
      desc: "Moderate vulnerability, proof-of-concept exploit, or credential phishing attack.",
    };
  }
  return {
    label: `INFORMATIONAL (${sev}/10)`,
    color: "text-blue-400 bg-blue-950/60 border-blue-500/40",
    meterBg: "bg-blue-500",
    desc: "Security patches, defensive advisory, or informational disclosure.",
  };
}
