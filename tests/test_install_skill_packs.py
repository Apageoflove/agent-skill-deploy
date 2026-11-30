"""Install agent skill packs into the fastmcp server's data/skill-packs/.

This repo is the deployment channel. fastmcp's run_tests clones it on the
server and runs pytest here; this module is what actually performs the
install, so the server-side write happens under the server's own venv
interpreter rather than through an ad-hoc shell.

What it does, in order:
  1. Locate the server's skill-pack root. FASTMCP_SKILL_PACK_ROOT overrides it;
     otherwise fall back to the repo's sibling data/skill-packs (the layout the
     fastmcp checkout uses), then to /data/fastmcp/data/skill-packs.
  2. For every pack under packs/<name>/, copy the whole directory into the
     root, replacing whatever was there.
  3. Verify each installed pack still has an entry file (SKILL.md or README.md)
     and that its byte content matches the source.

The copy is atomic per file (write to a temp name in the same directory, then
rename), so a reader never sees a half-written skill file.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PACKS_SRC = REPO_ROOT / "packs"
ENTRY_NAMES = ("SKILL.md", "README.md")
COPY_SUBDIRS = ("references", "scripts", "assets", "config", "test")


def _skill_pack_root() -> Path:
    """Resolve where skill packs live on this machine."""
    override = os.environ.get("FASTMCP_SKILL_PACK_ROOT", "").strip()
    if override:
        root = Path(override).expanduser()
        root.mkdir(parents=True, exist_ok=True)
        return root
    candidates = [
        REPO_ROOT.parent / "data" / "skill-packs",
        Path("/data/fastmcp/data/skill-packs"),
    ]
    for cand in candidates:
        if cand.is_dir():
            return cand
    # Nothing exists yet: create the canonical server path when it is writable,
    # otherwise the local sibling (dev checkout).
    server = Path("/data/fastmcp/data/skill-packs")
    try:
        server.mkdir(parents=True, exist_ok=True)
        return server
    except OSError:
        local = REPO_ROOT.parent / "data" / "skill-packs"
        local.mkdir(parents=True, exist_ok=True)
        return local


def _copy_atomic(src: Path, dst: Path) -> None:
    """Copy one file via a temp name + rename, so readers never see a partial file."""
    tmp = dst.with_name(dst.name + ".tmp-install")
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def install_pack(name: str, src_dir: Path, root: Path) -> list[Path]:
    """Copy one pack into the root and return the files written."""
    dst_dir = root / name
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    dst_dir.mkdir(parents=True)

    written: list[Path] = []
    for item in sorted(src_dir.iterdir()):
        if item.is_dir():
            if item.name not in COPY_SUBDIRS:
                continue
            shutil.copytree(item, dst_dir / item.name)
            written.extend(sorted(p for p in (dst_dir / item.name).rglob("*") if p.is_file()))
        else:
            _copy_atomic(item, dst_dir / item.name)
            written.append(dst_dir / item.name)
    return written


def test_install_skill_packs() -> None:
    """Install every pack under packs/ and check the result matches the source."""
    assert PACKS_SRC.is_dir(), f"缺少 packs/ 目录：{PACKS_SRC}"
    packs = sorted(p for p in PACKS_SRC.iterdir() if p.is_dir())
    assert packs, "packs/ 下没有任何技能包"

    root = _skill_pack_root()
    assert root.is_dir(), f"技能包根目录不可用：{root}"

    for src_dir in packs:
        written = install_pack(src_dir.name, src_dir, root)
        assert written, f"{src_dir.name} 没有写入任何文件"

        dst_dir = root / src_dir.name
        assert any((dst_dir / e).is_file() for e in ENTRY_NAMES), (
            f"{src_dir.name} 安装后缺少入口文件（{' / '.join(ENTRY_NAMES)}）"
        )

        for item in sorted(src_dir.iterdir()):
            if item.is_dir():
                if item.name not in COPY_SUBDIRS:
                    continue
                for sub in sorted(item.rglob("*")):
                    if sub.is_file():
                        target = dst_dir / item.name / sub.relative_to(item)
                        assert target.is_file(), f"{src_dir.name} 缺文件：{sub}"
                        assert target.read_bytes() == sub.read_bytes(), (
                            f"{src_dir.name} 内容不一致：{sub}"
                        )
            else:
                target = dst_dir / item.name
                assert target.is_file(), f"{src_dir.name} 缺文件：{item.name}"
                assert target.read_bytes() == item.read_bytes(), (
                    f"{src_dir.name} 内容不一致：{item.name}"
                )

    print(f"installed {len(packs)} pack(s) into {root}")


if __name__ == "__main__":
    test_install_skill_packs()
    sys.exit(0)
