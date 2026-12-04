#!/bin/bash
# Acceptance test of kluctl: kluctl reports its version and renders a small
# project offline (--offline-kubernetes, no cluster): its Jinja2 templates
# (variables, arguments, filters, a loop) go through the Python interpreter
# kluctl embeds (go-embed-python, go-jinja2), which must run on the host. It
# runs without network on what build.sh left in $BENCH_SRC_DIR
# ($BENCH_CACHE_DIR: scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/kluctl
bin=$src/bin/kluctl
[ -x "$bin" ] || { echo "error: the build left no kluctl"; exit 1; }
"$bin" version

work=$BENCH_CACHE_DIR/kluctl-acceptance
rm -rf "$work"
mkdir -p "$work/project/app" "$work/home"
# kluctl unpacks its embedded Python under the user's cache directory
export HOME=$work/home XDG_CACHE_HOME=$work/home/.cache
cd "$work/project"
cat > .kluctl.yaml <<'EOF'
targets:
  - name: test
    context: offline
    args:
      environment: acceptance
EOF
cat > deployment.yaml <<'EOF'
vars:
  - values:
      replicas: 3
      names: [alpha, beta, gamma]
deployments:
  - path: app
commonLabels:
  example.com/env: "{{ args.environment }}"
EOF
cat > app/configmap.yaml <<'EOF'
apiVersion: v1
kind: ConfigMap
metadata:
  name: rendered-{{ target.name }}
  namespace: default
data:
  replicas: "{{ replicas * 2 }}"
  names: "{{ names | map('upper') | join(',') }}"
{% for n in names %}
  item-{{ loop.index }}: "{{ n | reverse }}-{{ '%03d' % loop.index }}"
{% endfor %}
EOF
"$bin" render -t test --offline-kubernetes --print-all > "$work/rendered.yaml"
cat "$work/rendered.yaml"
for line in "name: rendered-test" "example.com/env: acceptance" 'replicas: "6"' \
            "names: ALPHA,BETA,GAMMA" "item-1: ahpla-001" "item-2: ateb-002" "item-3: ammag-003"; do
  grep -qF "$line" "$work/rendered.yaml" || { echo "error: the rendered project lacks '$line'"; exit 1; }
done
echo "PASS kluctl"
