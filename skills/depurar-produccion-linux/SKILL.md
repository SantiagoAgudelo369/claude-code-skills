---
name: depurar-produccion-linux
description: "Usar cuando un servicio falla en un servidor Linux en producción: caídas en bucle, fugas de memoria, picos de CPU, sockets, contenedores Docker que se portan raro, descriptores agotados. Diagnóstico con strace, lsof, journalctl, ss y tcpdump sin reiniciar a ciegas, y cómo escribir el postmortem."
---

# Skill · Debug Production Linux

## When to invoke

- Service down/crashloop en VPS
- Memory leak suspicion
- CPU spike debug
- Network connectivity issue
- Docker container behavior unexplained
- File descriptor exhaustion
- Production incident triage
- Postmortem writing

## Knowledge source

`references/debug-production-linux.md`
## Key directives

1. **NEVER restart blindly** · borra evidencia memoria · estados process
2. **SRE goal:** mitigate impact > root cause first · capture state for forensic
3. **strace -p PID -f -e trace=network,signal** · system calls debug
4. **lsof -p PID** · open files/sockets · file descriptor leaks
5. **journalctl -u <service> -f --since "5 min ago"** · service log
6. **ss -tlnp · netstat -tlnp** · sockets listening
7. **tcpdump -i any -nn 'port 8080'** · packet capture
8. **Docker exec/attach** · `docker logs <container> --tail 100 --follow`
9. **Memory leak: pmap -x PID | sort -k3 -n | tail**
10. **Blameless postmortem** culture · no nombres · lecciones
11. **systemd watchdog:** `WatchdogSec=30s` en service file · auto-restart sin perder state si se cuelga

## Cross-skills

- `systemd-defensivo`
