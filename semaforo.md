# Semáforo — coordinación multiagente

Este repo usa el semáforo del repo central. Antes de cualquier `Edit`, `Write`, `git mv` o `rm`:

    py C:/xampp/htdocs/agentes-comun/sema.py tomar <ficheros> --desc "qué haces" --est 1|2|3 --agente claude-<tarjeta>

Spec completa (formato, TTL, zombis, rotación, casos límite): `C:/xampp/htdocs/2606-thestromboliproject/semaforo.md`,
sección «Desde el 2026-10-17». Nunca se escriben líneas en `semaforo.txt` a mano.
