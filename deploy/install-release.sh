#!/usr/bin/env bash
set -euo pipefail
umask 022

release_id=${1:?Missing release ID}
bundle=${2:?Missing Git bundle}
revision=${3:?Missing Git commit}
[[ "$release_id" =~ ^[0-9]+-[0-9]+$ ]]
[[ "$revision" =~ ^[0-9a-f]{40}$ ]]

for command in git curl systemctl flock nginx; do
  command -v "$command" >/dev/null
done
python_bin=${RAG_PYTHON:-python3.11}
"$python_bin" -c 'import sys, venv; assert sys.version_info >= (3, 11), "Python 3.11 or later is required"'
api_key=$("$python_bin" -c '
import re
import sys

value = sys.stdin.read().strip()
value = re.sub(r"^(?:export\s+)?DASHSCOPE_API_KEY\s*[:=]\s*", "", value)
value = value.strip("\x22\x27").strip()
value = re.sub(r"^Bearer\s+", "", value, flags=re.IGNORECASE)
if not value or not value.isascii() or not value.isprintable() or any(c.isspace() for c in value):
    raise SystemExit("Set DASHSCOPE_API_KEY to one API token.")
print(value)
')

root=/opt/rag-demo/backend
release="$root/releases/$release_id"
repo=/root/RAG-demo-server
install -d -m 0755 "$root/releases" "$root/venvs"
exec 9>"$root/deployment.lock"
flock 9

if ! id rag-demo >/dev/null 2>&1; then
  useradd --system --user-group --shell /usr/sbin/nologin rag-demo
fi

mkdir "$release"
if [[ ! -d "$repo/.git" ]]; then
  git init "$repo"
  git -C "$repo" remote add origin https://github.com/liaox1204/RAG-demo-server.git
fi
git -C "$repo" diff --quiet
git -C "$repo" diff --cached --quiet
git -C "$repo" fetch "$(realpath "$bundle")" +HEAD:refs/remotes/origin/main
test "$(git -C "$repo" rev-parse origin/main)" = "$revision"
git -C "$repo" checkout -B main "$revision"
git -C "$repo" archive "$revision" fastapi deploy | tar -x -C "$release"
test -f "$release/fastapi/main.py"
chown -R rag-demo:rag-demo "$release/fastapi/data"
install -d -m 0755 -o rag-demo -g rag-demo "$release/fastapi/chroma"

torch_version=2.10.0
requirements_hash=$(sha256sum "$release/deploy/requirements.txt" | cut -d ' ' -f 1)
python_version=$("$python_bin" -c 'import sys; print(sys.implementation.cache_tag)')
venv="$root/venvs/$python_version-$torch_version-$requirements_hash"
if [[ ! -f "$venv/.ready" ]]; then
  "$python_bin" -m venv "$venv"
  "$venv/bin/python" -m pip install --upgrade pip
  "$venv/bin/python" -m pip install --no-deps --index-url https://download.pytorch.org/whl/cpu "torch==$torch_version"
  "$venv/bin/python" -m pip install -r "$release/deploy/requirements.txt"
  "$venv/bin/python" -m pip check
  touch "$venv/.ready"
fi
ln -s "$venv" "$release/.venv"

install -d -m 0755 /etc/rag-demo
key_file=$(mktemp /etc/rag-demo/api-key.XXXXXX)
escaped_key=${api_key//\\/\\\\}
escaped_key=${escaped_key//\"/\\\"}
escaped_key=${escaped_key//\$/\\\$}
escaped_key=${escaped_key//\`/\\\`}
printf 'DASHSCOPE_API_KEY="%s"\n' "$escaped_key" > "$key_file"
mv -f "$key_file" /etc/rag-demo/api-key.env
unset api_key escaped_key

service=rag-demo.service
install -m 0644 "$release/deploy/$service" "/etc/systemd/system/$service"
systemctl daemon-reload

activate() {
  ln -s "$1" "$root/current-$release_id"
  mv -Tf "$root/current-$release_id" "$root/current"
}

healthy() {
  for attempt in {1..120}; do
    if systemctl is-active --quiet "$service" &&
      curl --silent --fail --max-time 2 http://127.0.0.1:8080/healthz >/dev/null; then
      return 0
    fi
    sleep 2
  done
  return 1
}

publish_proxy() {
  local limits=/etc/nginx/conf.d/rag-demo-limits.conf
  local routes=/etc/nginx/default.d/rag-demo.conf
  local existing_site=/etc/nginx/conf.d/studyassistant.conf
  local site_include="    include $routes;"
  local backup
  backup=$(mktemp -d)
  if [[ -f "$limits" ]]; then cp "$limits" "$backup/limits"; fi
  if [[ -f "$routes" ]]; then cp "$routes" "$backup/routes"; fi
  if [[ -f "$existing_site" ]] && ! grep -qxF "$site_include" "$existing_site"; then
    if [[ $(grep -Ec '^server[[:space:]]*\{' "$existing_site") != 1 ]]; then
      echo "Could not identify the server block in $existing_site." >&2
      return 1
    fi
    cp -p "$existing_site" "$backup/site"
    sed "/^server[[:space:]]*{/a\\$site_include" "$backup/site" > "$existing_site"
  fi
  if install -m 0644 "$release/deploy/rag-demo-nginx-limits.conf" "$limits" &&
    install -m 0644 "$release/deploy/rag-demo-nginx.conf" "$routes" &&
    nginx -t && systemctl reload nginx &&
    curl --silent --fail --retry 3 --retry-delay 1 --max-time 5 http://127.0.0.1/rag/healthz |
      grep -Fxq '{"status":"ok"}'; then
    rm -f "$backup/limits" "$backup/routes" "$backup/site"
    rmdir "$backup"
    return 0
  fi
  if [[ -f "$backup/site" ]]; then cp -p "$backup/site" "$existing_site"; fi
  if [[ -f "$backup/limits" ]]; then cp "$backup/limits" "$limits"; else unlink "$limits"; fi
  if [[ -f "$backup/routes" ]]; then cp "$backup/routes" "$routes"; else unlink "$routes"; fi
  nginx -t && systemctl reload nginx
  return 1
}

previous=$(readlink "$root/current" || true)
activate "$release"
if systemctl restart "$service" && healthy && systemctl enable "$service" && publish_proxy; then
  echo "FastAPI commit $revision is serving via /rag/."
  exit 0
fi

journalctl --unit "$service" --lines 60 --no-pager >&2 || true
if [[ -n "$previous" ]]; then
  install -m 0644 "$previous/deploy/$service" "/etc/systemd/system/$service"
  systemctl daemon-reload
  activate "$previous"
  systemctl restart "$service"
  healthy
  echo "Restored $previous" >&2
else
  systemctl disable --now "$service" || true
  unlink "$root/current"
fi
exit 1
