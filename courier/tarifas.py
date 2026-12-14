"""Cálculo de la tarifa de un envío (en pesos chilenos).

Se usa para fijar el costo de cada envío y en el servicio
``GET /api/v1/tarifas/`` que consultan otros sistemas.
"""
from decimal import ROUND_HALF_UP, Decimal

TARIFA_BASE = 4990          # costo fijo por envío
TARIFA_POR_KG = 700         # costo por kilo de peso
RECARGO_PRIORIDAD = {       # porcentaje extra según la prioridad
    'baja': Decimal('0'),
    'media': Decimal('0'),
    'alta': Decimal('0.20'),
    'urgente': Decimal('0.50'),
}


def calcular_tarifa(peso_kg, prioridad='media'):
    """Devuelve la tarifa redondeada a la decena más cercana."""
    peso = max(Decimal(str(peso_kg or 0)), Decimal('0'))
    subtotal = Decimal(TARIFA_BASE) + peso * TARIFA_POR_KG
    total = subtotal * (1 + RECARGO_PRIORIDAD.get(prioridad, Decimal('0')))
    return int((total / 10).quantize(Decimal('1'), rounding=ROUND_HALF_UP) * 10)
