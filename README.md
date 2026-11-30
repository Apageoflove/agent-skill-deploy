# agent-skill-deploy

Deployment channel for agent skill packs that must reach the fastmcp server.

The fastmcp gateway exposes `run_tests`, which clones a GitHub repository on
the server and runs its pytest suite there. This repository uses that
mechanism as its install path: `tests/test_install_skill_packs.py` copies every
directory under `packs/` into the server's `data/skill-packs/`, then verifies
each installed file byte-for-byte against its source.

## Layout

```
packs/<pack-name>/SKILL.md     the skill packs themselves
tests/test_install_skill_packs.py   the installer (runs on the server)
```

## How a pack reaches the server

1. Add or change the pack under `packs/`.
2. Push to `main`.
3. Call `run_tests(repo="Apageoflove/agent-skill-deploy")` on the server.
   The clone runs in the server's own environment and pytest performs the copy.
4. Confirm with `skill_pack(action="list")` and `skill_pack(action="get", name="<pack>")`.

## Notes

- The installer writes files atomically (temp name plus rename), so a reader
  never observes a partially written skill file.
- `FASTMCP_SKILL_PACK_ROOT` overrides the destination. Without it the installer
  uses `/data/fastmcp/data/skill-packs`, falling back to the sibling
  `data/skill-packs` of a local checkout.
- Only the directory names listed in `COPY_SUBDIRS` are copied alongside a
  pack's entry file, so a stray directory cannot land in the server's data dir.
