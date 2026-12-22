def pytest_configure(config):
    config.addinivalue_line("markers", "cadena(*nodos): motores que la prueba recorre, en orden (docs/coherencia_motores.json)")
