#!/usr/bin/env bash
set -euo pipefail
NS="${NS:-student-27}"
echo "Удаляю всё в namespace $NS..."
kubectl delete namespace "$NS" --ignore-not-found
kubectl delete pv student-27-postgres-pv --ignore-not-found
