#!/usr/bin/env bash
set -euo pipefail

# Параметры можно переопределить через окружение:
#   NS=student-05 IMAGE=myuser/app:1.0 NODE_IP=172.16.2.88 ./scripts/deploy.sh
NS="${NS:-student-27}"
IMAGE="${IMAGE:-maccoffe27/number_app:3.0}"
NODE_IP="${NODE_IP:-172.16.2.88}"
HOST="${HOST:-student-27.local}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> Проверка kubectl"
kubectl get no >/dev/null

echo "==> Namespace $NS"
kubectl get ns "$NS" >/dev/null 2>&1 || kubectl create namespace "$NS"

echo "==> Secret database-auth"
if ! kubectl get secret database-auth -n "$NS" >/dev/null 2>&1; then
  read -rsp 'Пароль БД (тот же, что в postgres): ' P; echo
  kubectl create secret generic database-auth -n "$NS" \
    --from-literal=database-name=appdb \
    --from-literal=database-user=appuser \
    --from-literal=password="$P" \
    --from-literal=database-url="postgresql://appuser:$P@postgres:5432/appdb"
  unset P
else
  echo "    Secret уже есть — пропускаем"
fi

echo "==> PostgreSQL"
kubectl apply -f "$ROOT/k8s/02-postgres.yaml"
kubectl rollout status deployment/postgres -n "$NS" --timeout=180s

echo "==> Приложение"
# Подставляем актуальный образ, если IMAGE отличается от того, что в app.yaml
sed "s|image: .*number_app:.*|image: $IMAGE|" "$ROOT/k8s/03-app.yaml" \
  | kubectl apply -f -
kubectl rollout status deployment/application -n "$NS" --timeout=180s

echo "==> Ingress"
kubectl apply -f "$ROOT/k8s/04-ingress.yaml"

echo "==> HelloWorld"
kubectl apply -f "$ROOT/k8s/05-hello-world.yaml"

echo "==> Статус"
kubectl get pod,svc,ingress -n "$NS"

NP=$(kubectl get svc application -n "$NS" -o jsonpath='{.spec.ports[0].nodePort}')
NPHW=$(kubectl get svc myhelloworld -n "$NS" -o jsonpath='{.spec.ports[0].nodePort}')
TRAEFIK_NP=$(kubectl get svc -n traefik -o jsonpath='{range .items[*]}{.spec.ports[?(@.port==80)].nodePort}{"\n"}{end}' | head -1)

cat <<EOF

Готово. Команды для проверки:

  # приложение через NodePort
  curl -i -X POST http://$NODE_IP:$NP/increment \\
    -H "Content-Type: application/json" -d '{"number": 400}'

  # приложение через Ingress
  curl -i -X POST http://$NODE_IP:$TRAEFIK_NP/increment \\
    -H "Host: $HOST" -H "Content-Type: application/json" -d '{"number": 401}'

  # HelloWorld
  curl http://$NODE_IP:$NPHW
EOF
