#!/bin/sh
# usage: run_arm.sh <role-host-label> <target-host> <port> <snap-prefix>
# runs receiver locally if $LOCAL_RX=1, then sender for each delta
for d in 1 2 3 4 8; do
  if [ "$LOCAL_RX" = "1" ]; then
    python3 q5b_deadband.py receiver --port "$3" --snap "rx_$4_$d.json" > "rx_$4_$d.log" 2>&1 &
    sleep 3
  fi
  python3 q5b_deadband.py sender --host "$2" --port "$3" --delta "$d" --snap "tx_$4_$d.json"
  sleep 3
done
echo "ARM $4 DONE"
