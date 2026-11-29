---
name: permisos-docker-uid-gid
description: "Usar cuando hay 'permission denied' entre el host y un contenedor Docker: mapeo de uid y gid, contenedores sin root, permisos de volúmenes montados, secretos de solo lectura y ACL con setfacl."
---

# Skill · Docker UID/GID + Bind Mount Permissions

## When to invoke

- chmod a bind mount (volume host→container)
- Container running non-root user
- Secrets mounting read-only
- Permission denied errors entre host y container
- POSIX ACL setfacl
- Multi-user environments

## Knowledge source

`references/docker-uid-gid-permissions.md`
## Key directives

1. **Linux kernel ignora nombres user/group · solo uid/gid numerics**
2. **NEVER chmod 600 a bind mount sin verify uid container** (puede romper container)
3. **Pattern correcto:** `chown root:<container_gid>` + `chmod 640` + `docker exec` para verify
4. **`USER` directive Dockerfile** define uid/gid runtime · debe match permisos host
5. **`docker run --user 1000:1000`** override en runtime
6. **Secrets pattern:** `ro` mount + uid match + chmod 400 host-side
7. **setfacl `-m u:1000:rwx file`** para multi-user access sin chown
8. **`docker run --read-only --tmpfs /tmp`** hardening
9. **`PrivateTmp=true` systemd + Docker** double isolation
10. **NEVER bind /var/run/docker.sock** to non-trusted containers (root escape)

## Cross-skills

- `systemd-defensivo`
