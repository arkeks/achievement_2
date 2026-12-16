#!/usr/bin/env bash
set -euo pipefail
NS="${NS:-student-27}"
NODE_IP="${NODE_IP:-172.16.2.88}"
NP=$(kubectl get svc application -n "$NS" -o jsonpath='{.spec.ports[0].nodePort}')
NPHW=$(kubectl get svc myhelloworld -n "$NS" -o jsonpath='{.spec.ports[0].nodePort}')
N=$((RANDOM % 1000 + 2000))   # свежее число, чтобы не попасть в дубликат

echo "== новое $N -> 200"
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://$NODE_IP:$NP/increment \
  -H "Content-Type: application/json" -d "{\"number\": $N}"
echo "== дубликат $N -> 4xx"
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://$NODE_IP:$NP/increment \
  -H "Content-Type: application/json" -d "{\"number\": $N}"
echo "== меньше последнего -> 4xx"
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://$NODE_IP:$NP/increment \
  -H "Content-Type: application/json" -d "{\"number\": $((N-1))}"
echo "== строка -> 400"
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://$NODE_IP:$NP/increment \
  -H "Content-Type: application/json" -d '{"number": "abc"}'
echo "== отрицательное -> 400"
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://$NODE_IP:$NP/increment \
  -H "Content-Type: application/json" -d '{"number": -1}'
echo "== > MAX_NUMBER -> 400"
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://$NODE_IP:$NP/increment \
  -H "Content-Type: application/json" -d '{"number": 2000000}'
echo "== HelloWorld"
curl -s http://$NODE_IP:$NPHW; echo
