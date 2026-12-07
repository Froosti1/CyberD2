#!/bin/bash
# Detached launcher for round 20: the panel keeps serving while the GPUs train.
cd /root || exit 1
exec bash /root/train_round.sh sft21 v34 glm-4.7-flash-ft:v34 > /root/chain20.out 2>&1
