"""Constantes físicas compartidas del orquestador (#463)."""

# Peso unitario del concreto reforzado: 2400 kg/m³ (Tabla B.3.2-1) × 9,8 m/s² (B.3.2) = 23,52 kN/m³. Es el mismo valor
# de motor-concreto (viga.GAMMA_CONCRETO_REFORZADO_KN_M3) y de motor-cargas; tests/test_constantes.py lo verifica.
GAMMA_CONCRETO_KN_M3 = 2400 * 9.8 / 1000
