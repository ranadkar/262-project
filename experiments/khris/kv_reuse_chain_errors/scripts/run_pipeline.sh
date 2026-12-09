#!/bin/sh
cd "$(dirname "$0")/.."
date; echo "pid $$"
sh reproduce.sh g1 && sh reproduce.sh g4 && sh reproduce.sh g3 && sh reproduce.sh g2 && echo "ALL GATES PASS" && date && sh reproduce.sh main && echo "MAIN DONE"
date
