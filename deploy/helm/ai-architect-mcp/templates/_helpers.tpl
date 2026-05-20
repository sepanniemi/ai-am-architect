{{- define "ai-architect-mcp.name" -}}
ai-architect-mcp
{{- end -}}

{{- define "ai-architect-mcp.fullname" -}}
{{- printf "%s-%s" .Release.Name (include "ai-architect-mcp.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "ai-architect-mcp.labels" -}}
app.kubernetes.io/name: {{ include "ai-architect-mcp.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
{{- end -}}
