#!/usr/bin/env bash
set -euo pipefail

release_id=${1:?Missing release ID}
bundle=${2:?Missing release archive}
[[ "$release_id" =~ ^[0-9]+-[0-9]+$ ]]
IFS= read -r api_key
if [[ ! "$api_key" =~ ^[[:alnum:]_-]+$ ]]; then
  echo 'DASHSCOPE_API_KEY is missing or contains unexpected characters.' >&2
  exit 1
fi

for command in python3 curl systemctl flock; do
  command -v "$command" >/dev/null
done
python3 -c 'import sys, venv; assert sys.version_info >= (3, 11), "Python 3.11 or later is required"'

root=/opt/rag-demo
release="$root/releases/$release_id"
install -d -m 0755 "$root/releases" "$root/venvs"
exec 9>"$root/deployment.lock"
flock 9

if ! id rag-demo >/dev/null 2>&1; then
  useradd --system --user-group --shell /usr/sbin/nologin rag-demo
fi

mkdir "$release"
tar --extract --gzip --file "$bundle" --directory "$release" --no-same-owner --no-same-permissions
test -f "$release/fastapi/main.py"
test -f "$release/project/dist/index.html"
chown -R rag-demo:rag-demo "$release/fastapi/data"

torch_version=2.10.0
requirements_hash=$(sha256sum "$release/fastapi/requirements.txt" | cut -d ' ' -f 1)
python_version=$(python3 -c 'import sys; print(sys.implementation.cache_tag)')
venv="$root/venvs/$python_version-$torch_version-$requirements_hash"
if [[ ! -f "$venv/.ready" ]]; then
  python3 -m venv "$venv"
  "$venv/bin/python" -m pip install --index-url https://download.pytorch.org/whl/cpu "torch==$torch_version"
  "$venv/bin/python" -m pip install -r "$release/fastapi/requirements.txt"
  "$venv/bin/python" -m pip check
  touch "$venv/.ready"
fi
ln -s "$venv" "$release/.venv"

install -d -m 0755 /etc/rag-demo
key_file=$(mktemp /etc/rag-demo/api-key.XXXXXX)
printf 'DASHSCOPE_API_KEY=%s\n' "$api_key" > "$key_file"
mv -f "$key_file" /etc/rag-demo/api-key.env
unset api_key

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
      curl --silent --fail --max-time 2 http://127.0.0.1:8080/healthz >/dev/null &&
      curl --silent --fail --max-time 2 http://127.0.0.1:8080/ >/dev/null; then
      return 0
    fi
    sleep 2
  done
  return 1
}

previous=$(readlink "$root/current" || true)
activate "$release"
if systemctl restart "$service" && healthy && systemctl enable "$service"; then
  echo "Release $release_id is serving the site and API on port 8080."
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
  systemctl stop "$service" || true
  unlink "$root/current"
fi
exit 1
