#!/bin/bash
set -u
PY=/home/liu/venv-b3d/bin/python
EXP=/mnt/e/muscle/ke9.0/kneeAI-ERAS/experiments
DATA="/mnt/e/muscle/ke9.0/open source data"
S="$1"
OUT="$EXP/results/run_addbiomech/$(echo $S | tr 'A-Z' 'a-z')_trials"
echo "== subject=$S =="
echo "== input=$DATA/$S =="
ls -la "$DATA/$S" | head -5
echo "== running extraction =="
$PY "$EXP/extract_all_ab06_trials.py" \
  --b3d_dir "$DATA/$S" \
  --output_dir "$OUT" \
  --subject "$S" 2>&1 | tail -40
echo "== exit=$? =="
ls -la "$OUT" 2>/dev/null | head -10
