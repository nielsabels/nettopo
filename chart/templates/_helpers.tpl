{{- define "nettopo.fullname" -}}
{{- if contains .Chart.Name .Release.Name }}{{ .Release.Name | trunc 50 | trimSuffix "-" }}{{ else }}{{ printf "%s-%s" .Release.Name .Chart.Name | trunc 50 | trimSuffix "-" }}{{ end }}
{{- end }}

{{- define "nettopo.selector" -}}
app.kubernetes.io/name: nettopo
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{- define "nettopo.labels" -}}
{{ include "nettopo.selector" . }}
app.kubernetes.io/version: {{ .Values.image.tag | default .Chart.AppVersion | toString | trunc 63 | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end }}

{{- define "nettopo.image" -}}
{{ required "image.repository is required: build the image from the Dockerfile and push it to your registry" .Values.image.repository }}:{{ .Values.image.tag | default .Chart.AppVersion }}
{{- end }}

{{/* topology.json: what the simple values describe, with .Values.config on top */}}
{{- define "nettopo.topology" -}}
{{- $v := .Values }}
{{- $ssh := dict "host" $v.router.host "user" $v.router.user "key" "/secret/router/id_rsa" "known_hosts" "/secret/router/known_hosts" }}
{{- $nodes := list (dict "id" "internet" "label" "Internet" "type" "internet") (dict "id" "router" "label" "Router" "type" "router" "ip" $v.router.host) }}
{{- $links := list }}
{{- $t := dict "default_parent" "router" }}
{{- if $v.modem.url }}
{{- $nodes = append $nodes (dict "id" "modem" "label" "Modem" "type" "modem" "ip" (urlParse $v.modem.url).hostname) }}
{{- $links = list (dict "source" "internet" "target" "modem" "kind" "wan" "label" "coax") (dict "source" "modem" "target" "router" "kind" "wan" "label" "WAN") }}
{{- $m := dict "url" $v.modem.url }}
{{- if $v.modem.existingSecret }}{{ $_ := set $m "password_file" "/secret/modem/password" }}{{ end }}
{{- $_ := set $t "modem" $m }}
{{- else }}
{{- $links = list (dict "source" "internet" "target" "router" "kind" "wan" "label" "WAN") }}
{{- end }}
{{- $ssid := list $ssh }}
{{- range $v.router.meshNodes }}
{{- $ssid = append $ssid (dict "host" . "user" $v.router.user "password_file" "/secret/router/password" "known_hosts" "/secret/router/known_hosts") }}
{{- end }}
{{- $_ := set $t "nodes" (concat $nodes $v.nodes) }}
{{- $_ := set $t "links" (concat $links $v.links) }}
{{- $_ := set $t "router_sources" (dict "asus" (dict "ssh" $ssh)) }}
{{- $_ := set $t "ssid_sources" $ssid }}
{{- if $v.adguard.url }}{{ $_ := set $t "adguard" (dict "url" $v.adguard.url) }}{{ end }}
{{- if $v.kubernetes.enabled }}
{{- $k := dict "enabled" true "name" $v.kubernetes.name }}
{{- if $v.kubernetes.podMetrics }}{{ $_ := set $k "pod_metrics" $v.kubernetes.podMetrics }}{{ end }}
{{- $_ := set $t "kubernetes" $k }}
{{- end }}
{{- mergeOverwrite $t (deepCopy $v.config) | toPrettyJson }}
{{- end }}
