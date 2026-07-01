#!/bin/bash
set -eu

CSV_OUT_PATH="$1"
SERVICE_NAME="$2"
REPO_OWNER="$3"
REPO_NAME="$4"

# Create CSV header
printf '%s\n' 'service,type,ghsa_id,cve_id,title,severity,created,due,url,Application,nonCompliant,ageDays' > "$CSV_OUT_PATH"

echo "Fetching alerts for service: $SERVICE_NAME from $REPO_OWNER/$REPO_NAME" >&2

# Temp files
_gh_out=$(mktemp)
_gh_err=$(mktemp)
trap 'rm -f "$_gh_out" "$_gh_err"' EXIT

dependabot_count=0
code_scan_count=0
secret_scan_count=0

# =======================
# Dependabot
# =======================
echo "  Fetching Dependabot alerts..." >&2
if gh api "repos/${REPO_OWNER}/${REPO_NAME}/dependabot/alerts?state=open&per_page=100" --paginate \
  --jq '.[] |
    .created_at as $created |
    (.security_advisory.severity // "") as $s |
    (if $s == "critical" then ($created | fromdateiso8601 + 1296000 | strftime("%Y-%m-%d"))
     elif $s == "high" then ($created | fromdateiso8601 + 2592000 | strftime("%Y-%m-%d"))
     elif $s == "medium" then ($created | fromdateiso8601 + 7776000 | strftime("%Y-%m-%d"))
     elif $s == "low" then ($created | fromdateiso8601 + 10368000 | strftime("%Y-%m-%d"))
     else "" end) as $due |
    (((now - ($created | fromdateiso8601)) / 86400) | floor) as $age |
    {
      type: "dependabot",
      ghsa_id: (.security_advisory.ghsa_id // ""),
      cve_id: ((.security_advisory.identifiers[]? | select(.type=="CVE") | .value) // ""),
      title: (.security_advisory.summary // ""),
      severity: $s,
      created: ($created | fromdateiso8601 | strftime("%Y-%m-%d")),
      due: $due,
      url: (.html_url // ""),
      non_compliant: (if $s=="critical" and $age>15 then 1
                      elif $s=="high" and $age>30 then 1
                      elif $s=="medium" and $age>90 then 1
                      elif $s=="low" and $age>120 then 1 else 0 end),
      age_days: $age
    }' > "$_gh_out" 2>"$_gh_err"; then

  jq -rc --arg svc "$SERVICE_NAME" --arg Application "$SERVICE_NAME" \
    '. | [$svc,.type,.ghsa_id,.cve_id,.title,.severity,.created,.due,.url,$Application,.non_compliant,.age_days] | @csv' \
    "$_gh_out" >> "$CSV_OUT_PATH"

  dependabot_count=$(wc -l < "$_gh_out" | tr -d ' ')
  echo "  Dependabot: $dependabot_count alerts" >&2
fi

# =======================
# Code Scanning
# =======================
echo "  Fetching Code Scanning alerts..." >&2
if gh api "repos/${REPO_OWNER}/${REPO_NAME}/code-scanning/alerts?state=open&per_page=100" --paginate \
  --jq '.[] |
    .created_at as $created |
    ((.rule.security_severity_level // .rule.severity // .severity //"") | ascii_downcase) as $s |
    (((now - ($created | fromdateiso8601)) / 86400) | floor) as $age |
    {
      type:"code-scanning",
      ghsa_id:"",
      cve_id:"",
      title:(.rule.description // .rule.name // ""),
      severity:$s,
      created:($created | fromdateiso8601 | strftime("%Y-%m-%d")),
      due:"",
      url:(.html_url // ""),
      non_compliant:0,
      age_days:$age
    }' > "$_gh_out" 2>"$_gh_err"; then

  jq -rc --arg svc "$SERVICE_NAME" --arg Application "$SERVICE_NAME" \
    '. | [$svc,.type,.ghsa_id,.cve_id,.title,.severity,.created,.due,.url,$Application,.non_compliant,.age_days] | @csv' \
    "$_gh_out" >> "$CSV_OUT_PATH"

  code_scan_count=$(wc -l < "$_gh_out" | tr -d ' ')
  echo "  Code Scanning: $code_scan_count alerts" >&2
fi

# =======================
# Secret Scanning
# =======================
echo "  Fetching Secret Scanning alerts..." >&2
if gh api "repos/${REPO_OWNER}/${REPO_NAME}/secret-scanning/alerts?state=open&per_page=100" --paginate \
  --jq '.[] |
    .created_at as $created |
    ((.severity // .rule.severity //"") | ascii_downcase) as $s |
    (((now - ($created | fromdateiso8601)) / 86400) | floor) as $age |
    {
      type:"secret-scanning",
      ghsa_id:"",
      cve_id:"",
      title:(.secret_type_display_name // .secret_type // ""),
      severity:$s,
      created:($created | fromdateiso8601 | strftime("%Y-%m-%d")),
      due:"",
      url:(.html_url // ""),
      non_compliant:0,
      age_days:$age
    }' > "$_gh_out" 2>"$_gh_err"; then

  jq -rc --arg svc "$SERVICE_NAME" --arg Application "$SERVICE_NAME" \
    '. | [$svc,.type,.ghsa_id,.cve_id,.title,.severity,.created,.due,.url,$Application,.non_compliant,.age_days] | @csv' \
    "$_gh_out" >> "$CSV_OUT_PATH"

  secret_scan_count=$(wc -l < "$_gh_out" | tr -d ' ')
  echo "  Secret Scanning: $secret_scan_count alerts" >&2
fi

total_count=$((dependabot_count + code_scan_count + secret_scan_count))
echo "Total alerts: $total_count" >&2
printf '%s\n' "Wrote CSV to: $CSV_OUT_PATH"
