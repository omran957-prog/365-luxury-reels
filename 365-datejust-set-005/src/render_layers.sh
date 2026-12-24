#!/bin/sh
# Renders every layer of both watches (about 32.5 px per mm).  PY = a python that has bpy, numpy and shapely.
PY=${PY:-python3}; O=${1:-build/layers}; mkdir -p "$O"
r() { "$PY" src/watch3d.py "$@" >> "$O/log.txt" 2>&1; }
for w in 41 31; do
  W=1600; [ $w = 31 ] && W=1248
  r --watch $w --part body --width $W --samples 48 --out "$O/body$w.png"
  r --watch $w --part second --width $W --samples 12 --out "$O/second$w.png"
  r --watch $w --part body --flat --width $W --out "$O/flat$w.png"
done
for k in 0 1 2 3 4 5 6 7; do
  r --watch 41 --part bezel --turn $((k*5)) --width 1344 --samples 16 --crop 0 0 20.7 20.7 --out "$O/bz41_$k.png"
  r --watch 31 --part bezel --turn $((k*5)) --width 1014 --samples 16 --crop 0 0 15.6 15.6 --out "$O/bz31_$k.png"
done
echo done > "$O/done"
