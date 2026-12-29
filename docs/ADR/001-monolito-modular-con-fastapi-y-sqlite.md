# 001. Monolito modular con FastAPI y SQLite

**Estado:** aceptada

## Contexto

El proyecto lo mantiene una persona y debe instalarse en minutos.

## Decisión

Un solo proceso en Python con FastAPI, SQLite y migraciones en SQL.

## Alternativas

Django traía un panel ya hecho, pero ocultaba decisiones que este proyecto quiere mostrar. PostgreSQL exigía instalar otro servicio.

## Consecuencias

Instalación sencilla. SQLite admite una escritura a la vez: con muchos usuarios simultáneos habría que pasar a PostgreSQL.
