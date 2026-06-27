# 🧠 CONTROL DE CONTEXT - PROJECTE GASPRO

## DADES IMMUTABLES

- **Projecte:** GasPro (aplicació d'escriptori per a disseny de xarxes de gas)
- **SO:** Linux Mint
- **Python:** 3.8+
- **Framework GUI:** PyQt6
- **Arquitectura:** MVC (refactorització en curs)

## NORMES ACTIVES

- NC-01 a NC-05 (Protocol de comunicació)
- R01 (logging, type hints, docstrings)
- R02 (rutes Unix, pathlib)
- R04 (sense límit per fitxer, màxim 150 línies per missatge)

## ESTAT ACTUAL

- **Fase:** Acord per abordar totes les millores de cop, mitjançant un pla en 4 fases.
- **Últim mòdul aprovat:** Cap encara (es parteix del codi original proporcionat l'11 d'abril de 2026)
- **Pendent:** Inici de la Fase 1 (neteja estructural i base)

## LLISTA DE MILLORES ACORDADES (per ordre d'execució)

### Fase 1: Neteja estructural i base

- [ ] Crear `config.py` amb `pathlib` i directori de projectes configurable
- [ ] Crear `log_config.py` (logging centralitzat, eliminar `print()`)
- [ ] Afegir type hints i docstrings complets a `motor_dades.py` i `generador_isometric.py`
- [ ] Unificar `CalculadorGas` i `XarxaGas.calcular_tram` en una única classe `CalculadorHidraulic`

### Fase 2: Separació MVC estricta

- [ ] Crear `model.py` (només `Node`, `Tram`, `XarxaGas` sense DB ni PyQt)
- [ ] Crear `database_service.py` (accés SQLite per injecció)
- [ ] Refactoritzar `controlador.py` (eliminar lògica de model)
- [ ] Adaptar `main.py` perquè accedeixi al model només via controlador

### Fase 3: Rendiment i encapsulació

- [ ] Implementar càlcul incremental (recalcular només branques afectades)
- [ ] Moure `passamurs` dins del model amb mètodes específics
- [ ] Crear DTO `TramDTO` per desacoblar `generador_isometric.py`

### Fase 4: Millores d'UI i tests

- [ ] Substituir `QTextBrowser` per `QSvgWidget`
- [ ] Crear tests unitaris amb `pytest` (`test_calculs.py`, `test_model.py`, `test_db.py`)
- [ ] Diàleg per triar directori de projectes a la primera execució

## FITXERS ORIGINALS (punt de partida)

- `controlador.py`
- `generador_isometric.py`
- `main.py`
- `motor_dades.py`
- `gestor_catalegs.py`

## OBSERVACIONS ADDICIONALS

- Cal respectar el Semàfor de Validació (NC-04): després de cada fase, esperar el `✅ VALIDAT` de l'usuari.
- Els missatges de codi no poden superar les 150 línies. Utilitzar "Continua" si cal.
- Totes les rutes han de ser Unix (`/home/user/...`), mai `C:\`.
- Prohibit l'ús de `print()`, només `logging`.

## PROPERA ACCIÓ (a reprendre)

Iniciar la **Fase 1** lliurant:

1. `config.py`
2. `log_config.py`
3. `motor_dades.py` refactoritzat (type hints + docstrings + unificació càlculs)
4. `generador_isometric.py` amb type hints i docstrings
