#!/bin/sh
# usage: run_rxloop.sh <port> <snap-prefix>
for d in 1 2 3 4 8; do
  python3 q5b_deadband.py receiver --port "$1" --snap "rx_$2_$d.json" > "rx_$2_$d.log" 2>&1
done
echo "RXLOOP $2 DONE"
