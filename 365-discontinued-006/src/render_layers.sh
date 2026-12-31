#!/bin/sh
# Renders every layer of both watches (about 30.5 px per mm).  PY = a python that has bpy, numpy and shapely.
PY=${PY:-python3}; O=${1:-build/layers}; mkdir -p "$O"
r() { "$PY" src/watch3d.py "$@" >> "$O/log.txt" 2>&1; }
for w in gmt op; do
  r --watch $w --part body --width 1600 --samples 48 --out "$O/body$w.png" &
  r --watch $w --part second --width 1600 --samples 12 --out "$O/second$w.png" &
  r --watch $w --part body --flat --width 1600 --out "$O/flat$w.png" &
done
wait; echo done > "$O/done"
