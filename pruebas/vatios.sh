#!/bin/bash
# Vatios sostenidos de la CPU para cada pareja ventilador+potencia (root). Corta a 95 C.
E=/sys/class/powercap/intel-rapl:0/energy_uj; A=/sys/devices/platform/a16_ec; K=$(dirname $(grep -l k10temp /sys/class/hwmon/*/name)); H=$(dirname $(grep -l a16_ec /sys/class/hwmon/*/name)); S=${S:-9}
F0=$(cat $A/fan_mode); trap 'pkill openssl; echo $F0 > $A/fan_mode; echo balanced > $A/power_mode' EXIT
for par in "$@"; do f=${par%/*}; w=${par#*/}; echo $f > $A/fan_mode; echo $w > $A/power_mode; sleep 2
 openssl speed -multi 16 -seconds $S -bytes 16384 -evp sha256 >/tmp/o.v 2>/dev/null & j=$!; p=$(cat $E); q=$(date +%s%N); l=""; m=0
 for i in $(seq 1 $((S-1))); do sleep 1; n=$(cat $E); z=$(date +%s%N); c=$(( $(cat $K/temp1_input)/1000 )); [ $c -gt $m ] && m=$c; [ $c -ge 95 ] && { pkill openssl; l="$l CORTE"; break; }; l="$l $(( (n-p)*1000/(z-q) ))"; p=$n; q=$z; done
 r="$(cat $H/fan1_input)/$(cat $H/fan2_input)"; wait $j; echo "$par: W$l | max ${m}C | $r rpm | $(tail -1 /tmp/o.v | awk '{printf "%.1f GB/s",$NF/1e6}')"; done
