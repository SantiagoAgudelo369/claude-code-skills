---
name: comillas-bash-ssh-docker
description: "Usar al armar comandos que pasan por varias capas de shell: ssh a otra máquina, python -c, docker exec sh -c, heredocs y procesos en segundo plano. Dice cuándo escapar, cuándo usar heredoc con comillas simples y cuándo subir un archivo y ejecutarlo."
---

# Skill · Bash SSH Docker Escaping

## When to invoke

- SSH remote command con quoting
- Python `-c` inline en SSH
- Docker exec sh -c nested
- subprocess background
- Choose between inline command vs script file upload

## Knowledge source

`references/bash-ssh-docker-escaping.md`
## Key directives

1. **3 niveles escape SSH:** local shell → SSH transport → remote shell
2. **Single quotes** dentro de single quotes IMPOSIBLE direct · usar `'\''` o variables
3. **Python -c inline:** preferir HEREDOC `<<'PYEOF'` (single-quoted) en lugar de `-c "..."` con escapes
4. **Docker exec sh -c:** doble escape vs ssh single escape · usar script file upload (scp) y exec
5. **scp script + ssh exec** PATTERN ganador para Python complex con quotes/braces
6. **Avoid `{{}}` braces in heredoc:** bash trata como variable expansion · escape o usar single-quoted heredoc
7. **Background subprocess:** use `&` + `disown` o systemd-run para detach proper
8. **Test escaping local FIRST** antes de SSH remote
9. **`set -x` debug** muestra comandos expanded

## Cross-skills

- `depurar-produccion-linux`
- `systemd-defensivo`
