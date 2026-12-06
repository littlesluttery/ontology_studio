$base = 'http://127.0.0.1:8000/api/v1'
function J($o) { $o | ConvertTo-Json -Depth 8 -Compress }

$types = Invoke-RestMethod "$base/object-types"
$tid = $types.data.items[0].id
$typeName = $types.data.items[0].apiName
"object-type=$tid ($typeName)"

# 1) resource grant narrows: viewer-only grant blocks editor
$g = Invoke-RestMethod -Method Post -Uri "$base/grants" -ContentType 'application/json' -Body (J @{ resourceType = 'object-type'; resourceId = $tid; principalType = 'role'; principalId = 'ontology-viewer'; access = 'viewer' })
"grant=$($g.data.principalId):$($g.data.access)"

try {
  Invoke-RestMethod -Method Patch -Uri "$base/object-types/$tid" -ContentType 'application/json' -Headers @{ 'X-Active-Role' = 'ontology-editor' } -Body (J @{ description = 'narrow test' }) | Out-Null
  "editor patch with viewer-grant: FAIL (allowed)"
} catch {
  "editor patch with viewer-grant: $($_.Exception.Response.StatusCode.value__) blocked"
}

$eff = Invoke-RestMethod "$base/grants/effective?resourceType=object-type&resourceId=$tid" -Headers @{ 'X-Active-Role' = 'ontology-viewer' }
"effective viewer=$($eff.data.level)"

Invoke-RestMethod -Method Delete -Uri "$base/grants/$($g.data.id)" | Out-Null
$patched = Invoke-RestMethod -Method Patch -Uri "$base/object-types/$tid" -ContentType 'application/json' -Headers @{ 'X-Active-Role' = 'ontology-editor' } -Body (J @{ description = 'fallback ok' })
"editor patch after revoke: $($patched.code) desc=$($patched.data.description)"

# 2) field policy ABAC
$props = (Invoke-RestMethod "$base/object-types/$tid").data.properties
$prop = ($props | Select-Object -First 1).apiName
$fp = Invoke-RestMethod -Method Post -Uri "$base/field-policies" -ContentType 'application/json' -Body (J @{ objectTypeId = $tid; property = $prop; label = 'financial'; minPermission = 'read:sensitive' })
"field-policy=$($fp.data.property)/$($fp.data.label)"
$policies = Invoke-RestMethod "$base/field-policies?objectTypeId=$tid"
"policies=$($policies.data.total)"
Invoke-RestMethod -Method Delete -Uri "$base/field-policies/$($fp.data.id)" | Out-Null
"policy deleted"

# 3) approval modes + confirm token
$actions = Invoke-RestMethod "$base/actions"
$a = $actions.data.items[0]
"action=$($a.id) mode=$($a.approvalMode) confirmRequired=$($a.confirmationRequired)"
$params = @{}
foreach ($p in $a.params) { if ($p.required) { $params[$p.name] = 'demo' } }
$propose = Invoke-RestMethod -Method Post -Uri "$base/actions/$($a.id)/propose" -ContentType 'application/json' -Body (J @{ params = $params; idempotencyKey = 'e2e-' + [guid]::NewGuid().ToString('N').Substring(0,8) })
$op = $propose.data.operationId
"propose status=$($propose.data.status) mode=$($propose.data.approvalMode) auto=$($propose.data.autoApproved)"

if ($propose.data.status -eq 'pending') {
  $appr = Invoke-RestMethod -Method Post -Uri "$base/executions/$op/approve" -ContentType 'application/json' -Body (J @{ note = 'e2e approval' })
  "approve -> $($appr.data.status) by=$($appr.data.record.approvedBy)"
}

$ch = Invoke-RestMethod "$base/confirm-channel"
"confirm channel emailConfigured=$($ch.data.emailConfigured) echo=$($ch.data.echoMode)"

if ($a.confirmationRequired) {
  try {
    Invoke-RestMethod -Method Post -Uri "$base/actions/$($a.id)/execute" -ContentType 'application/json' -Body (J @{ operationId = $op }) | Out-Null
    "execute without token: FAIL (allowed)"
  } catch {
    "execute without token: $($_.Exception.Response.StatusCode.value__) rejected"
  }
  $cfm = Invoke-RestMethod -Method Post -Uri "$base/executions/$op/confirm" -ContentType 'application/json' -Body (J @{ toEmail = 'ops@example.com' })
  "confirm tokenId=$($cfm.data.tokenId) echo=$($cfm.data.echo) hasToken=$([bool]$cfm.data.token)"
  if ($cfm.data.token) {
    try {
      $ex = Invoke-RestMethod -Method Post -Uri "$base/actions/$($a.id)/execute" -ContentType 'application/json' -Body (J @{ operationId = $op; confirmedToken = $cfm.data.token; approvedBy = 'e2e' })
      "execute with token -> status=$($ex.data.status)"
    } catch {
      "execute with token -> $($_.Exception.Response.StatusCode.value__) ($($_.ErrorDetails.Message.Substring(0,60)))"
    }
    try {
      Invoke-RestMethod -Method Post -Uri "$base/actions/$($a.id)/execute" -ContentType 'application/json' -Body (J @{ operationId = $op; confirmedToken = $cfm.data.token }) | Out-Null
      "token reuse: FAIL (accepted)"
    } catch {
      "token reuse: $($_.Exception.Response.StatusCode.value__) rejected"
    }
  }
} else {
  "action 未开启二次确认，跳过 token 流程"
}
