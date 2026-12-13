"""Deixa o Focuss ligado durante a apresentação (sem esperar a IA "acordar").

    python deploy/aquecer.py ligar       alguns minutos antes de apresentar
    python deploy/aquecer.py desligar    logo depois: ligado, cobra mesmo sem uso
"""

import sys

import modal

if len(sys.argv) != 2 or sys.argv[1] not in ("ligar", "desligar"):
    sys.exit(__doc__)

minimo = 1 if sys.argv[1] == "ligar" else 0
modal.Function.from_name("focuss", "site").update_autoscaler(min_containers=minimo)
modal.Cls.from_name("focuss", "IA")().update_autoscaler(min_containers=minimo)
print("Ligado: site e IA ficam no ar até você desligar." if minimo else "Desligado.")
